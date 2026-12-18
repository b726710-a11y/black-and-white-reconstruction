"""Private Fedora audit of a single ISO or single-image ZIP. Emit only manifests and statistics."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

from inventory import check_output, directory, inventory, publish
from imports import report

HERE = Path(__file__).resolve().parent
LIMIT = 2 * 1024**3


def inspect(image, profile, dest, unshield, cross_check):
    if image.is_symlink() or not image.is_file():
        raise ValueError("expected an ISO or ZIP file")
    check_output(dest)
    if not (unshield / "bin/unshield").is_file():
        raise ValueError("unshield not found in configured prefix")
    with directory(dest.parent):
        dest.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(dir=dest) as scratch:
        tmp = Path(scratch)
        disc, extracted = tmp / "disc", tmp / "cab"
        disc.mkdir()
        extracted.mkdir()
        if image.suffix.lower() == ".zip":
            with zipfile.ZipFile(image) as archive:
                members = [i for i in archive.infolist() if not i.is_dir()]
                if len(members) != 1 or not members[0].filename.lower().endswith(".iso"):
                    raise ValueError("expected exactly one ISO in ZIP")
                if members[0].file_size > LIMIT:
                    raise ValueError("image exceeds 2 GiB")
                image = tmp / "image.iso"
                with archive.open(members[0]) as src, image.open("xb") as out:
                    shutil.copyfileobj(src, out, 1024**2)
        if image.suffix.lower() != ".iso" or not 0 < image.stat().st_size <= LIMIT:
            raise ValueError("unexpected image type or size")
        box = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
               "--setenv", "PATH", "/usr/bin", "--setenv", "LANG", "C.UTF-8",
               "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib64", "/lib64",
               "--symlink", "usr/lib", "/lib", "--dev", "/dev", "--tmpfs", "/tmp",
               "--chdir", "/out"]
        def unpack(args):
            subprocess.run(box + args, check=True, timeout=70,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        unpack(["--ro-bind", image.resolve(), "/disc.iso", "--bind", disc, "/out",
                "/usr/bin/7z", "x", "-ssc-", "-aos", "-o/out", "/disc.iso",
                "-xr!*serial*", "-xr!*key*", "-xr!*.nfo"])
        unpack(["--ro-bind", unshield.resolve(), "/tools", "--setenv", "LD_LIBRARY_PATH",
                "/tools/lib64", "--ro-bind", disc, "/in", "--bind", extracted, "/out",
                "/tools/bin/unshield", "-d", "/out", "x", "/in/data1.cab"])
        partial = 0
        for layer, source in (("iso", disc), ("cab", extracted)):
            manifest = dest / f"{layer}-{profile}.json"
            count, _ = inventory(source, profile, manifest)
            candidates, missing = report(source, manifest, dest / ("pe-" + manifest.name))
            if cross_check:
                extra = subprocess.run([sys.executable, HERE / "import_crosscheck.py",
                                        source, dest / ("pe-" + manifest.name), "--output",
                                        dest / ("cross-" + manifest.name)], timeout=40)
                if extra.returncode not in (0, 1):
                    raise ValueError("secondary import inspection failed")
                partial += extra.returncode
            partial += missing
            print(f"{profile} {layer}: {count} files, {candidates} PE candidates, {missing} unresolved")
        rows = json.loads(manifest.read_bytes())["files"]
        scripts = [r for r in rows if r["path"].lower().endswith(".chl")]
        unique = {row["sha256"]: extracted / row["path"] for row in scripts}
        if not unique:
            raise ValueError("no CHL in cabinet")
        metadata = subprocess.run([sys.executable, HERE / "chl_stats.py", "--profile", profile,
                                   *unique.values()], capture_output=True, timeout=45, check=True)
        stats = json.loads(metadata.stdout)
        stats["cab_manifest_sha256"] = hashlib.sha256(manifest.read_bytes()).hexdigest()
        stats["before_deduplication"] = len(scripts)
        with directory(dest) as fd:
            publish(fd, f"stats-{profile}.json", stats)
        print(f"{profile}: {len(scripts)} CHL, {len(unique)} distinct, structural scan only")
        return int(partial > 0)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, choices=["bw120", "ci"])
    parser.add_argument("--output", type=Path, required=True, help="new directory outside Git")
    parser.add_argument("--unshield", type=Path, default=Path("/usr"), help="prefix with bin/unshield")
    parser.add_argument("--cross-check", action="store_true")
    parser.add_argument("image", type=Path)
    args = parser.parse_args()
    try:
        sys.exit(inspect(args.image, args.profile, args.output, args.unshield, args.cross_check))
    except (OSError, ValueError, zipfile.BadZipFile, subprocess.SubprocessError) as err:
        parser.error(f"scan incomplete ({type(err).__name__}), use a fresh destination")
