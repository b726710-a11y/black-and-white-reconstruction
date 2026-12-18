"""Read-only local G0/G1 review. Does not launch, mount, convert or export any game."""
import argparse
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import sys
import zipfile


ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from lab import verify
from lab.catalog import identify
from play.media import program, verified_disc
from tools import inventory
from tools.inventory import stamp


DIRECTX_FOLDERS = ("orig/directx7.0/include", "orig/directx7.0/lib")
REQUIREMENTS = DIRECTX_FOLDERS + (
    "orig/libs/amaths-2.0/AMaths.h", "orig/libs/qmixer-5.00/Qmixer.h",
)
CHECK_ERRORS = (ValueError, KeyError, OSError, subprocess.SubprocessError, zipfile.BadZipFile)
# Both revisions declare the same aliases, MSVC packages and input manifests.
# The newer configure.py is inspected as data. It is never imported or executed.
CONFIGURATIONS = {
    verify.REFERENCE["configure_sha256"]: verify.REFERENCE["revision"],
    "64ac50eb59da767cc9782487ff745284422439dbc7ec2514bb9edb3cb4b3f753":
        "585d9c960b81bed830b6b21b2ab208bf9be9893f",
}
# Source: docs/getting_started.md at the two audited bw1-decomp revisions.
DOCUMENTED_SHA1 = {
    "orig/libs/msvc6.5/OLDNAMES.lib": "c1aa3076ed46f9a3750f8374d75ac059ee5188da",
    "orig/libs/qmixer-5.00/Qmixer.h": "dcd23c08d5ee425aa51e67aa6a43f19871e5d707",
}


def sha256(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def inspect_snapshot(path):
    before = identify(path)
    records = verify.inspect(path)
    if before != stamp(path.lstat()):
        raise ValueError("changed snapshot")
    return records


def measure(action):
    try:
        return action()
    except FileNotFoundError:
        return "missing"
    except CHECK_ERRORS:
        return "unverified"


def metadata(path):
    """Bounded, read-only metadata. Refuse indirect paths, pipes and edits."""
    limit = 1024 * 1024
    with inventory.directory(path.parent) as parent:
        before = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
        if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
            raise ValueError("invalid upstream metadata")
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open(path.name, flags, dir_fd=parent), "rb") as stream:
            raw = stream.read(limit + 1)
            if len(raw) != before.st_size or stamp(os.fstat(stream.fileno())) != stamp(before):
                raise ValueError("metadata changed during read")
    return raw


def scan_inputs(directory):
    if directory.is_symlink():
        return "unverified"
    return "nonempty-unverified" if any(directory.iterdir()) else "empty"


def dependency(source, relative, expected=None):
    """Match the Linux copy rule in tools/project.py, without copying files."""
    path = Path(relative)
    if not path.parts or path.is_absolute() or ".." in path.parts:
        raise ValueError("invalid requirement")
    with inventory.directory(source / path.parent) as parent:
        names = [n for n in os.listdir(parent) if n.casefold() == path.name.casefold()]
        if not names:
            return "missing"
        if len(names) != 1:
            return "unverified"
        name = names[0]
        info = os.stat(name, dir_fd=parent, follow_symlinks=False)
        if stat.S_ISLNK(info.st_mode):
            return "unverified"
        if path.parts[0] in ("orig", "build") and name != path.name:
            if path.suffix != ".lib" or name != path.with_suffix(".LIB").name:
                return "wrong-case"
        if relative in DIRECTX_FOLDERS:
            if not stat.S_ISDIR(info.st_mode):
                return "invalid"
            with inventory.directory(source / path) as folder:
                with os.scandir(folder) as entries:
                    return "present-unverified" if next(entries, None) else "empty"
        if not stat.S_ISREG(info.st_mode) or not info.st_size:
            return "invalid"
        if expected is None:
            return "present-unverified"
        if info.st_size > 128 * 1024**2:
            return "unverified"
        actual = inventory.measure(parent, name, relative, stamp(info))
        return "matched" if actual["sha1"] == expected else "different"


def build_inputs(source, version, hashes=None):
    hashes = hashes or {}
    locations = sorted(set(version["declared_static_libraries"].values()) | set(REQUIREMENTS))
    return {path: measure(lambda: dependency(source, path, hashes.get(path))) for path in locations}


def library_hashes(manifest, aliases):
    """The build/lib entries describe byte copies of the declared archives."""
    result = {}
    for line in manifest.decode("utf-8").splitlines():
        digest, location = line.split()
        if not location.startswith("build/lib/"):
            continue
        alias = location.removeprefix("build/lib/").removesuffix(".lib")
        if (alias not in aliases or not location.endswith(".lib")
                or not re.fullmatch("[0-9a-f]{40}", digest)):
            raise ValueError("unknown static library in manifest")
        if result.setdefault(aliases[alias], digest) != digest:
            raise ValueError("conflicting library aliases")
    return result


def available_inputs(target, xp, program_check):
    """Measure the union without treating the two origins as one installation."""
    files = xp["inputs"] if isinstance(xp, dict) and xp["target"] == target else {}
    names = verify.REFERENCE["versions"][target]["inputs_sha1"]
    dlls = sum(files.get(name, {}).get("match") is True for name in names if name.endswith(".dll"))
    return dict(patched_xp_dlls=dlls, fedora_executable=program_check,
                matched=dlls + int(program_check == "matched"), expected=len(names),
                scope="Separate sources only. No installation, staging or build.")


def reference_inputs(source, target, version):
    raw = measure(lambda: metadata(source / "config" / target / "build.sha1"))
    hashes = DOCUMENTED_SHA1.copy()
    if isinstance(raw, bytes):
        manifest = "matched" if hashlib.sha256(raw).hexdigest() == version["manifest_sha256"] else "different"
        if manifest == "matched":
            hashes.update(library_hashes(raw, version["declared_static_libraries"]))
    else:
        manifest = raw
    inputs = build_inputs(source, version, hashes)
    staged = {name: measure(lambda: dependency(source, f"orig/{target}/{name}", digest))
              for name, digest in version["inputs_sha1"].items()}
    # Default output paths. Neither a custom --compilers directory nor execution
    # of a downloaded toolchain is implied by these presence checks.
    drivers = ["MSVC/6.4/cl.exe", f"MSVC/{version['msvc_package']}/cl.exe", "ICC/5.0.1/icl.exe"]
    if target == "BW1W120":
        drivers.append("MSVC/7.0/cl.exe")
    compilers = {name: measure(lambda: dependency(source, f"build/compilers/{name}")) for name in drivers}
    incomplete = any(state not in ("matched", "present-unverified") for state in inputs.values())
    incomplete |= any(state != "matched" for state in staged.values())
    return dict(manifest=manifest, requirements=inputs, staged=staged,
                fingerprinted_requirements=sorted(hashes), default_compiler_paths=compilers,
                result="blocked" if incomplete or manifest != "matched" else "partial")


def review_profile(profile, revision, data, source, before, after, configuration, extra):
    target, _ = verify.PROFILES[profile]
    version = verify.REFERENCE["versions"][target]
    build = reference_inputs(source, target, version)
    disc = measure(lambda: "matched" if verified_disc(profile) else "unverified")
    program_check = measure(lambda: "matched" if program(profile) else "unverified")
    xp_previous = before[profile] if isinstance(before, dict) else before
    xp = after[profile] if isinstance(after, dict) else after
    local = measure(lambda: scan_inputs(data / "inputs" / profile))
    inputs = build["requirements"]
    missing = sum(value == "missing" for value in inputs.values())
    observed = (f"XP after update {xp['matched']}/{xp['expected']} matched"
                if isinstance(xp, dict) else f"XP capture {xp}")
    common = dict(
        domain="games", profile=profile, revision=revision, metric="gate",
        platform=f"{platform.system().lower()}-{platform.machine()}",
        engine="none (offline Python and 7z inspection)",
        command=f"timeout 90s /usr/bin/python3 -IB tools/progress_inventory.py --revision {revision}{extra}",
    )
    g0 = dict(
        common, id="G0", result="partial" if isinstance(xp, dict) else "blocked",
        origin="owner-installation",
        observed=f"{observed}, media SHA-256 {disc}, private program digest {program_check}",
        limit="Program and DLL fingerprints only. No campaign, save, fan or launch assessment.",
        target=target, xp_before=xp_previous, xp_after=xp, disc=disc, fedora_program=program_check,
        separate_input_directory=local, reference_manifest=build["manifest"],
        available_inputs=available_inputs(target, xp, program_check),
    )
    if configuration != "matched":
        build["result"] = "blocked"
    g1 = dict(
        common, id="G1", **build,
        origin="external-metadata",
        observed=(f"{missing}/{len(inputs)} distinct dependency paths missing in the reference checkout, "
                  f"{sum(v == 'matched' for v in build['staged'].values())}/{len(build['staged'])} "
                  "staged inputs matched"),
        limit="Only pinned hashes are checked. Compiler, linking and reproducibility unverified.",
        target=target, msvc_package=version["msvc_package"],
        aliases=version["declared_static_libraries"],
        compiler="unverified", reference_build="not-run", local_source_only_percent=None,
    )
    return {"G0": g0, "G1": g1}


def report(revision, reference=None):
    data = verify.LAB.parent
    source = reference or data / "sources/bw1-decomp"
    extra = ' --reference "$REFERENCE"' if reference is not None else ""
    raw = measure(lambda: metadata(source / "configure.py"))
    pin = CONFIGURATIONS.get(hashlib.sha256(raw).hexdigest()) if isinstance(raw, bytes) else None
    configuration = ("matched" if pin else "different") if isinstance(raw, bytes) else raw
    before = measure(lambda: inspect_snapshot(verify.LAB / "installed-state.qcow2"))
    after = measure(lambda: inspect_snapshot(verify.LAB / "patched-state.qcow2"))
    return {
        "schema": 1,
        "domain": "games",
        "date": date.today().isoformat(),
        "revision_scope": "Git baseline of inspected project inputs. Inventory script pinned separately.",
        "inventory_sha256": sha256(Path(__file__)),
        "reference": {
            "source": "openblack/bw1-decomp",
            "revision": pin,
            "manifest_baseline_revision": verify.REFERENCE["revision"],
            "manifest_source": "evidence/upstream.json",
            "configuration": configuration,
            "scope": "Revision identifies the pinned configure.py only. Each target manifest is checked separately.",
        },
        "profiles": {p: review_profile(p, revision, data, source, before, after, configuration, extra)
                     for p in verify.PROFILES},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True, help="Git baseline of reviewed inputs")
    parser.add_argument("--reference", type=Path, help="Local reference checkout to inspect read-only")
    args = parser.parse_args()
    baseline = args.revision
    if not re.fullmatch("[0-9a-f]{40}", baseline):
        parser.error("use the full Git SHA")
    print(json.dumps(report(baseline, args.reference), indent=2))
