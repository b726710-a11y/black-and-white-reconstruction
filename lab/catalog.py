"""Inventory two private, read-only XP captures. No program is launched from the images."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unicodedata

from lab.verify import LAB, ROOT
from tools import inventory, assess, imports, import_crosscheck, compare_install


def identify(image):
    info = image.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o222:
        raise ValueError("expected a read-only regular snapshot")
    expected = image.with_suffix(".sha256").read_text().split()
    if len(expected) != 2 or expected[1] != image.name:
        raise ValueError("unexpected snapshot identifier")
    digest = hashlib.sha256()
    with image.open("rb") as stream:
        while part := stream.read(1024 * 1024):
            digest.update(part)
    if digest.hexdigest() != expected[0]:
        raise ValueError("snapshot checksum mismatch")
    return inventory.stamp(info)


def parse_listing(text):
    """Treat the expansion as a different installation even inside the base directory."""
    seen = set()
    for block in text.strip("\n").split("\n\n"):
        fields = {}
        for line in block.splitlines():
            key, sep, value = line.partition(" = ")
            if not sep or key in fields:
                raise ValueError("ambiguous disk listing")
            fields[key] = value
        full = fields["Path"]
        if full == ROOT.rstrip("/") and fields["Folder"] == "+":
            continue
        if not full.startswith(ROOT) or fields["Deleted"] != "-" or fields["Alternate Stream"] != "-":
            raise ValueError("unrecognized file record")
        if fields["Link"] or fields["Alternate Streams"] or fields["Links"]:
            raise ValueError("links or additional streams require review")
        parts = full[len(ROOT):].split("/")
        key = tuple(unicodedata.normalize("NFC", p.casefold()).rstrip(" .") for p in parts)
        if key in seen or not all(key) or any(c in full for c in "\\:*?\x00"):
            raise ValueError("ambiguous file name")
        seen.add(key)
        if fields["Folder"] == "+":
            continue
        size = int(fields["Size"])
        if fields["Folder"] != "-" or not 0 <= size <= 128 * 1024**2:
            raise ValueError("unknown or oversized item")
        expansion = key[0] == "creatureisle"
        path = "/".join(parts[1:] if expansion else parts)
        if not path:
            raise ValueError("unexpected expansion root")
        yield "ci" if expansion else "bw120", path, size, full


def read7(image, action, selector):
    args = ["-ba", "-slt"] if action == "l" else ["-so"]
    result = subprocess.run(["/usr/bin/7z", action, *args, "-spd", "-ssc", "--", image, selector],
                            capture_output=True, timeout=16, check=True)
    if result.stderr:
        raise ValueError("archive warning")
    return result.stdout


def inspect(image, entry, pefile):
    profile, path, size, full = entry
    data = read7(image, "x", full)
    if len(data) != size:
        raise ValueError("short or ambiguous file read")
    ext = Path(path).suffix.lower()
    row = dict(path=path, size=size, sha256=hashlib.sha256(data).hexdigest(),
               sha1=hashlib.sha1(data, usedforsecurity=False).hexdigest(),
               kind=inventory.BY_SUFFIX.get(ext, "other"))
    if ext not in imports.PE_SUFFIXES and data[:2] != b"MZ":
        return profile, row, None, None
    with os.fdopen(os.memfd_create("lab-metadata"), "wb") as stream:
        stream.write(data)
        stream.flush()
        item = imports.inspect_pe(stream.fileno(), data[:2])
    item.update(path=path, sha256=row["sha256"])
    return profile, row, item, import_crosscheck.inspect(pefile, data, item)


def publish(folder, name, data):
    with inventory.directory(folder) as fd:
        inventory.publish(fd, name, data)
    return hashlib.sha256((folder / name).read_bytes()).hexdigest()


def inspect_snapshot(image, output, pefile):
    stamp = identify(image)
    entries = sorted(parse_listing(read7(image, "l", ROOT.rstrip("/")).decode("utf-8")))
    if not entries or sum(row[2] for row in entries) > 4 * 1024**3:
        raise ValueError("invalid input volume")
    results = {profile: ([], [], []) for profile in assess.TARGETS}
    with ThreadPoolExecutor(max_workers=2) as pool:
        for profile, row, first, second in pool.map(lambda e: inspect(image, e, pefile), entries):
            files, primary, cross = results[profile]
            files.append(row)
            if first is not None:
                primary.append(first)
                cross.append(second)
    if inventory.stamp(image.lstat()) != stamp:
        raise ValueError("snapshot changed")
    output.mkdir(mode=0o700)
    for profile, (files, primary, cross) in results.items():
        name = f"installed-{profile}.json"
        data = dict(schema=1, profile=profile, files=files, file_count=len(files),
                    total_bytes=sum(r["size"] for r in files))
        assess.validate(data, profile)
        fingerprint = publish(output, name, data)
        first = imports.describe(profile, fingerprint, primary)
        second_input = publish(output, "pe-" + name, first)
        publish(output, "cross-" + name, import_crosscheck.describe(profile, second_input, cross))
    return {p: assess.summary(output, p) for p in assess.TARGETS}


def audit(parent):
    inventory.check_output(parent / ".new-catalog")
    pefile = import_crosscheck.reader()
    with tempfile.TemporaryDirectory(dir=parent, prefix=".checking-") as tmp:
        path = Path(tmp)
        reports = {}
        for stage, name in (("before", "installed"), ("after", "patched")):
            reports[stage] = inspect_snapshot(LAB / f"{name}-state.qcow2", path / stage, pefile)
        changes = compare_install.compare(path / "before", path / "after")
        publish(path, "changes-xp.json", changes)
        publish(path, "installation-xp.json", dict(schema=1, reference=assess.UPSTREAM["revision"],
                                                  snapshots=reports))
        # Atomically expose a complete, verified pair. Keep the parent private and unshared.
        destination = Path(tempfile.mkdtemp(dir=parent, prefix="catalog-"))
        path.replace(destination)
    return destination.name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path, help="existing private output directory")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if (args.parent.is_symlink() or args.parent.stat().st_uid != os.getuid()
                or args.parent.stat().st_mode & 0o077):
            raise ValueError("private output directory required")
        with inventory.directory(args.parent):
            print(audit(args.parent))
    except (OSError, ValueError, KeyError, TypeError, ImportError, subprocess.SubprocessError) as error:
        parser.error(f"Cannot verify both installations ({type(error).__name__})")


if __name__ == "__main__":
    main()
