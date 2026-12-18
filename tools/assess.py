"""Aggregate non-identifying kit counts and checksum evidence. No automatic version selection."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata

if __package__:
    from .imports import PE_SUFFIXES
else:
    from imports import PE_SUFFIXES


ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = json.loads((ROOT / "evidence/upstream.json").read_bytes())
TARGETS = {"bw120": "BW1W120", "ci": "BW1WCI"}
LAYERS = ("cab", "iso", "fixes", "repack", "disc", "addenda", "secondary", "installed")
SPECIAL = {
    "legacy-media": {"binkw32.dll", "qmixer.dll"},
    "legacy-platform": {"ddraw.dll", "dinput.dll", "dsetup.dll", "ifc22.dll", "wearasr.dll"},
    "game-modules": {"lhlogr.dll", "lhlogd.dll", "lhaudiodllr.dll", "lhdialoglib.dll",
                     "lhmultiplayerr.dll", "lhmultiplayerd.dll"},
    "legacy-runtime": {"msvcrt.dll", "msvcrtd.dll", "mfc42.dll", "mfc42d.dll"},
    "system-api": set(("advapi32 cfgmgr32 comctl32 comdlg32 gdi32 imagehlp imm32 kernel32 "
                       "lz32 mpr msacm32 ntdll ole32 oleaut32 oledlg olepro32 rpcrt4 setupapi "
                       "shell32 user32 version winmm wsock32").split()),
}
SPECIAL["system-api"] = {name + ".dll" for name in SPECIAL["system-api"]} | {"winspool.drv"}


def records(data, profile):
    files = data.get("files")
    if (type(data.get("schema")) is not int or data["schema"] != 1 or data.get("profile") != profile
            or not isinstance(files, list) or not files or type(data.get("file_count")) is not int
            or data["file_count"] != len(files)):
        raise ValueError("invalid inventory or wrong profile")
    return files


def validate(data, profile):
    files = records(data, profile)
    seen, payloads = set(), {}
    for row in files:
        path = row["path"]
        if not isinstance(path, str) or any(c in path for c in ("\\", ":", "\0")):
            raise ValueError("invalid inventory path")
        key = tuple(unicodedata.normalize("NFC", part.casefold()).rstrip(" .") for part in path.split("/"))
        if (not all(key) or key in seen or not isinstance(row["kind"], str) or not row["kind"]
                or type(row["size"]) is not int or row["size"] < 0
                or not re.fullmatch("[0-9a-f]{40}", row["sha1"])
                or not re.fullmatch("[0-9a-f]{64}", row["sha256"])):
            raise ValueError("bad evidence row")
        seen.add(key)
        identity = row["sha1"], row["size"]
        if payloads.setdefault(row["sha256"], identity) != identity:
            raise ValueError("inconsistent evidence for the same SHA-256")
    if type(data.get("total_bytes")) is not int or sum(r["size"] for r in files) != data["total_bytes"]:
        raise ValueError("inconsistent byte count")
    return files


def candidates(rows, expected_name):
    name = expected_name.lower()
    allowed = {name, name.replace("-decrypted.exe", ".exe")}
    return [r for r in rows if r["path"].rsplit("/", 1)[-1].lower() in allowed]


def installed_check(rows, version):
    """Classify each expected name in one validated directory inventory, relative to its root."""
    statuses = {}
    for name, sha1 in UPSTREAM["versions"][version]["inputs_sha1"].items():
        items = candidates(rows, name)
        if not items:
            status = "missing"
        elif len(items) != 1:
            status = "ambiguous"
        elif "/" in items[0]["path"]:
            status = "nested"
        elif not items[0]["size"]:
            status = "empty"
        else:
            status = "matched" if items[0]["sha1"] == sha1 else "different"
        statuses[name] = status
    return statuses


def assess(groups, version):
    """Match by digest and compatible basename. Keep all source layers separate."""
    parts = {}
    for expected_name, sha1 in UPSTREAM["versions"][version]["inputs_sha1"].items():
        matches, variants = {}, {}
        independent = set()
        for layer, rows in groups.items():
            items = candidates(rows, expected_name)
            found = [r for r in items if r["size"] and r["sha1"] == sha1]
            if found:
                matches[layer] = len(found)
                independent.update(r["sha256"] for r in found)
            if len(items) > len(found):
                variants[layer] = len(items) - len(found)
        parts[expected_name] = dict(matched=matches, different=variants,
                                    sha256_conflict=len(independent) > 1)
    count = sum(bool(v["matched"]) and not v["sha256_conflict"] for v in parts.values())
    return dict(matching_input_digests=count, expected=len(parts), parts=parts)


def dll_names(values):
    if not isinstance(values, list) or not all(isinstance(v, str) and v for v in values):
        raise ValueError("invalid DLL names")
    normalized = {v.lower() for v in values}
    if len(normalized) != len(values):
        raise ValueError("duplicate DLL name")
    return normalized


def validate_pe(report, rows, profile, fingerprint):
    images = records(report, profile)
    by_path = {r["path"]: r["sha256"] for r in rows}
    paths = {r["path"] for r in images}
    # MZ files may also be reported under other extensions.
    required = {path for path in by_path if Path(path).suffix.lower() in PE_SUFFIXES}
    if (report.get("inventory_sha256") != fingerprint or len(paths) != len(images)
            or not required <= paths or any(by_path[r["path"]] != r["sha256"] for r in images)):
        raise ValueError("stale or incomplete PE report")
    incomplete = 0
    for image in images:
        names = dll_names(image["imports"])
        delay = image["delay_imports"]
        if image["status"] == "ok":
            if (delay not in ("absent", "present_unresolved", "unknown") or "reason" in image
                    or image["import_count"] != len(names)):
                raise ValueError("invalid static import result")
        elif (image["status"] != "unsupported" or not image.get("reason") or delay != "unknown"
              or names or image["import_count"] is not None):
            raise ValueError("invalid unresolved import result")
        incomplete += delay != "absent"
    if report["incomplete_count"] != incomplete:
        raise ValueError("inconsistent PE counts")


def validate_cross(second, report, profile, pe_bytes):
    images = records(second, profile)
    if (second.get("imports_sha256") != hashlib.sha256(pe_bytes).hexdigest()
            or len(images) != len(report["files"])):
        raise ValueError("stale second pass")
    counts = dict(agree=0, different=0, unavailable=0)
    static, delay = Counter(), Counter()
    incomplete = 0
    for row, prior in zip(images, report["files"]):
        if (row["path"] != prior["path"] or row["sha256"] != prior["sha256"]
                or row["objdump_status"] != prior["status"] or row.get("objdump_reason") != prior.get("reason")):
            raise ValueError("mismatched second pass")
        agreement = "unavailable"
        if row["static"] is not None:
            names = dll_names(row["static"])
            static.update(names)
            if prior["status"] == "ok" and not row.get("reason"):
                agreement = "agree" if names == dll_names(prior["imports"]) else "different"
        if row["delay"] is not None:
            delay.update(dll_names(row["delay"]))
        if row["agreement"] != agreement:
            raise ValueError("inconsistent DLL comparison")
        counts[agreement] += 1
        incomplete += agreement != "agree" or row["delay"] is None
    if (second["agreement_counts"] != counts or second["incomplete_count"] != incomplete
            or second["static_dlls"] != dict(static) or second["delay_dlls"] != dict(delay)):
        raise ValueError("inconsistent second pass counts")


def inspect_layer(path, profile, layer, imported_names):
    raw = path.read_bytes()
    data = json.loads(raw)
    rows = validate(data, profile)
    if layer == "installed" and ("scope" in data or "skipped_members" in data):
        raise ValueError("an installed inventory must come from a directory scan")
    fingerprint = hashlib.sha256(raw).hexdigest()
    stats = dict(manifest_sha256=fingerprint, rows=len(rows), bytes_counted=data["total_bytes"],
                 distinct_payloads=len({r["sha256"] for r in rows}),
                 kinds=dict(sorted(Counter(r["kind"] for r in rows).items())))
    if layer in {"iso", "cab", "installed", "repack"}:
        suffixes = Counter(Path(r["path"]).suffix.lower() for r in rows)
        stats["selected_extensions"] = {k: suffixes[k] for k in (
            ".exe", ".dll", ".sys", ".chl", ".lnd", ".l3d", ".anm", ".bik", ".sad", ".txt")}
        stats["distinct_chl"] = len({r["sha256"] for r in rows if r["path"].lower().endswith(".chl")})
    pe = path.with_name("pe-" + path.name)
    cross = path.with_name("cross-" + path.name)
    if cross.exists() and not pe.exists():
        raise ValueError("second pass without PE report")
    if pe.exists():
        pe_bytes = pe.read_bytes()
        report = json.loads(pe_bytes)
        validate_pe(report, rows, profile, fingerprint)
        reasons = Counter(r.get("reason", r["delay_imports"]) for r in report["files"])
        stats["imports"] = dict(tool=report["tool"], images=report["file_count"],
                                incomplete=report["incomplete_count"], outcomes=dict(sorted(reasons.items())))
        if cross.exists():
            second = json.loads(cross.read_bytes())
            validate_cross(second, report, profile, pe_bytes)
            stats["crosscheck"] = {name: second[name] for name in (
                "tool", "wheel_sha256", "file_count", "incomplete_count", "agreement_counts", "delay_dlls")}
            stats["crosscheck"]["images_with_warnings"] = sum(
                bool(r.get("warning_count")) for r in second["files"])
        for image in report["files"]:
            imported_names.update(name.lower() for name in image["imports"])
    return stats, rows


def summary(folder, profile):
    result = {"target": TARGETS[profile], "layers": {}}
    groups = {}
    imported_names = set()
    for layer in LAYERS:
        file = folder / f"{layer}-{profile}.json"
        if file.exists():
            result["layers"][layer], groups[layer] = inspect_layer(file, profile, layer, imported_names)
        elif any(file.with_name(prefix + file.name).exists() for prefix in ("pe-", "cross-")):
            raise ValueError("PE metadata without inventory")
    if not groups:
        raise ValueError("no inventory for requested profile")
    result["observed_static_imports"] = {key: sorted(imported_names & names) for key, names in SPECIAL.items()}
    result["observed_static_imports"]["unclassified"] = sorted(imported_names - set.union(*SPECIAL.values()))
    result["versions"] = {
        v: assess(groups, v) for v in UPSTREAM["versions"] if (v == "BW1WCI") == (profile == "ci")
    }
    # Even five candidate hashes from different archives cannot establish one installed input set.
    parts = result["versions"][TARGETS[profile]]["parts"]
    statuses = installed_check(groups.get("installed", []), TARGETS[profile])
    result["single_installed_set_matches"] = all(
        statuses[name] == "matched" and not part["sha256_conflict"] for name, part in parts.items())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--profile", choices=TARGETS)
    parser.add_argument("--require-installed", action="store_true")
    args = parser.parse_args()
    profiles = [args.profile] if args.profile else TARGETS
    try:
        results = {p: summary(args.directory, p) for p in profiles}
    except (OSError, KeyError, ValueError, TypeError, AttributeError) as exc:
        print(f"inventory validation failed ({type(exc).__name__})", file=sys.stderr)
        return 2
    print(json.dumps({"reference": UPSTREAM["revision"], "profiles": results}, indent=2))
    if args.require_installed and not all(s["single_installed_set_matches"] for s in results.values()):
        print("Missing a unique set of matching inputs in a single installed inventory", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
