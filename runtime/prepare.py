"""Verify downloaded toolchain inputs, then extract only the chosen local host and templates."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import shutil
import sys
import urllib.request
import zipfile


def check(file, sha):
    with file.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != sha:
            raise ValueError(f"{file.name}: SHA-256 mismatch")


def prepare(release, dest, files, cross):
    lock = json.loads(Path(__file__).with_name("toolchain.json").read_bytes())["releases"][release]
    dest.mkdir(parents=True)
    windows = sys.platform == "win32"
    targets = {"windows_release_x86_64.exe"} if windows else {"linux_release.x86_64"}
    if cross:
        targets.add("windows_release_x86_64.exe")
    for name, metadata in lock["download"].items():
        if name.endswith(".zip") and ("win64" in name) != windows:
            continue
        path = dest / name
        if files:
            shutil.copyfile(files / name, path)
        else:
            with urllib.request.urlopen(metadata["url"], timeout=35) as response, path.open("xb") as out:
                shutil.copyfileobj(response, out)
        check(path, metadata["sha256"])
        if name.endswith(".txt"):
            continue
        members = ["templates/version.txt", *["templates/" + t for t in sorted(targets)]]
        if name.endswith(".zip"):
            members = [name[:-4]]
            if windows:
                members.append(name[:-8] + "_console.exe")
        with zipfile.ZipFile(path) as archive:
            for member in members:
                output = dest / member
                output.parent.mkdir(exist_ok=True)
                with archive.open(member) as source, output.open("xb") as target:
                    shutil.copyfileobj(source, target)
                if member in lock["sha256"]:
                    check(output, lock["sha256"][member])
                if not member.endswith(".txt"):
                    output.chmod(0o755)
    if (dest/"templates/version.txt").read_text().strip() != release+".stable":
        raise ValueError("editor/template mismatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=("4.7.2", "4.8"))
    parser.add_argument("dest", type=Path)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--files", type=Path, help="already downloaded files")
    choice.add_argument("--download", action="store_true", help="explicitly fetch the pinned files")
    parser.add_argument("--cross", action="store_true", help="also extract the Windows template")
    args = parser.parse_args()
    prepare(args.version, args.dest, args.files, args.cross)
