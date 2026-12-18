"""Private static DLL inventory for PE images. Never loads the inspected code."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess

if __package__:
    from . import inventory
else:
    import inventory


OBJDUMP = "/usr/bin/objdump"
PE_SUFFIXES = {".exe", ".dll", ".com", ".ocx", ".sys", ".drv", ".scr", ".cpl", ".asi",
               ".pyd", ".acm", ".ax", ".efi", ".icd", ".vxd"}
ZERO_DESCRIPTOR = re.compile(r"^[ \t]*[\da-f]+(?:[ \t]+0{8}){5}[ \t]*$", re.M | re.I)


def parse_table(text):
    """Parse only the GNU PE static import table, never exports or delay names."""
    formats = re.findall(r"^.*?:[ \t]+file format (\S+)$", text, re.M)
    if formats not in (["pei-i386"], ["pei-x86-64"]):
        raise ValueError("unsupported_format")
    delay = re.search(r"^Entry d\s+([\da-f]+)\s+([\da-f]+)\s+Delay Import Directory", text, re.M | re.I)
    delay_status = "unknown"
    if delay:
        delay_status = "present_unresolved" if any(int(v, 16) for v in delay.groups()) else "absent"
    entry = re.search(r"^Entry 1\s+([\da-f]+)\s+([\da-f]+)\s+Import Directory", text, re.M | re.I)
    if not entry:
        raise ValueError("missing_import_directory")
    names = {}
    if any(int(v, 16) for v in entry.groups()):
        _, marker, table = text.partition("The Import Tables (")
        end = ZERO_DESCRIPTOR.search(table)
        if not marker or not end:
            raise ValueError("unresolved_table")
        table = table[:end.start()]
        descriptors = re.findall(r"^[ \t]*[\da-f]+(?:[ \t]+[\da-f]{8}){5}[ \t]*$", table, re.M | re.I)
        entries = re.findall(r"^[ \t]*DLL Name:[ \t]*(.*)$", table, re.M)
        if len(entries) != len(descriptors):
            raise ValueError("incomplete_table")
        for name in entries:
            if not name.strip() or not name.isascii() or not name.isprintable():
                raise ValueError("invalid_dll_name")
            names.setdefault(name.casefold(), name)
    return dict(format=formats[0], imports=[names[key] for key in sorted(names)],
                import_count=len(names), delay_imports=delay_status, status="ok")


def inspect_pe(fd, prefix):
    try:
        if prefix != b"MZ":
            raise ValueError("not_mz" if prefix else "empty")
        result = subprocess.run(
            [OBJDUMP, "-p", f"/proc/self/fd/{fd}"], pass_fds=(fd,), env={"LC_ALL": "C"},
            capture_output=True, timeout=5,
        )
        if result.returncode or result.stderr:
            raise ValueError("objdump_error" if result.returncode else "objdump_warning")
        return parse_table(result.stdout.decode("ascii", errors="replace"))
    except (ValueError, subprocess.TimeoutExpired) as error:
        return dict(status="unsupported", format=None, imports=[], import_count=None,
                    delay_imports="unknown", reason="timeout" if isinstance(error, subprocess.TimeoutExpired)
                    else str(error))


def read_manifest(path):
    with inventory.directory(path.parent) as directory:
        flags = os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW
        with os.fdopen(os.open(path.name, flags, dir_fd=directory), "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError("inventory must be a regular file")
            raw = stream.read()
    record = json.loads(raw)
    if not isinstance(record, dict) or record.get("schema") != 1 or record.get("profile") not in ("bw120", "ci"):
        raise ValueError("unsupported inventory schema or profile")
    return record, hashlib.sha256(raw).hexdigest()


def inspect_directory(source, rows, stamps):
    # Rows have already been rebuilt from disk and matched to the given inventory.
    images = []
    by_path = {row["path"]: row for row in rows}
    for folder, _, files, parent in os.fwalk(".", dir_fd=source, onerror=inventory.raise_error):
        for name in files:
            path = (Path(folder) / name).as_posix()
            flags = os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW
            with os.fdopen(os.open(name, flags, dir_fd=parent), "rb") as stream:
                fd = stream.fileno()
                if path not in by_path or inventory.stamp(os.fstat(fd)) != stamps[path]:
                    raise ValueError("source changed after hashing")
                prefix = os.pread(fd, 2, 0)
                if Path(name).suffix.lower() in PE_SUFFIXES or prefix == b"MZ":
                    images.append(dict(path=path, sha256=by_path[path]["sha256"], **inspect_pe(fd, prefix)))
    if not images:
        raise ValueError("no PE candidates found")
    return sorted(images, key=lambda row: row["path"])


def report(root, manifest, output):
    if not Path("/proc/self/fd").is_dir():
        raise ValueError("run the private inspector on Fedora with procfs")
    inventory.check_output(output)
    data, fingerprint = read_manifest(manifest)
    with inventory.directory(root) as source, inventory.directory(output.parent) as destination:
        rows = []
        before = inventory.snapshot(source, destination, rows)
        rows.sort(key=lambda row: row["path"])
        if (rows != data.get("files") or len(rows) != data.get("file_count")
                or sum(row["size"] for row in rows) != data.get("total_bytes")):
            raise ValueError("inventory mismatch, check the root and regenerate the private inventory")
        images = inspect_directory(source, rows, before)
        if before != inventory.snapshot(source, destination):
            raise ValueError("input changed during inspection")
        result = describe(data["profile"], fingerprint, images)
        inventory.publish(destination, output.name, result)
    return len(images), result["incomplete_count"]


def describe(profile, fingerprint, images):
    version = subprocess.run([OBJDUMP, "--version"], env={"LC_ALL": "C"}, check=True,
                             capture_output=True, text=True, timeout=5).stdout.split("\n", 1)[0]
    incomplete = sum(row["status"] != "ok" or row["delay_imports"] != "absent" for row in images)
    return dict(
        schema=1, profile=profile, inventory_sha256=fingerprint, tool=version,
        files=images, file_count=len(images), incomplete_count=incomplete)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        count, partial = report(args.root, args.manifest, args.output)
    except OSError as error:
        parser.error(error.strerror or "filesystem error")
    except subprocess.SubprocessError:
        parser.error("could not identify objdump")
    except (ValueError, RuntimeError) as error:
        parser.error(str(error))
    print(f"{count} candidates, {partial} incomplete")
    return int(bool(partial))


if __name__ == "__main__":
    raise SystemExit(main())
