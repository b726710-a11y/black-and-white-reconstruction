"""Private second pass over static and delay DLL names from a PE metadata report."""

import argparse
from collections import Counter
import hashlib
import os
from pathlib import Path
import stat
import sys

if __package__:
    from . import imports, inventory
else:
    import imports
    import inventory


WHEEL = Path.home() / ".local/share/black-and-white/cache/pefile.whl"
DIGEST = "76f8b485dcd3b1bb8166f1128d395fa3d87af26360c2358fb75b80019b957c6f"


def verified(path, digest):
    with inventory.directory(path.parent) as parent:
        flags = os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW
        with os.fdopen(os.open(path.name, flags, dir_fd=parent), "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError("regular files required")
            data = stream.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("SHA-256 mismatch")
    return data


def reader():
    # Keep zipimport pinned to the exact bytes that passed validation.
    wheel = verified(WHEEL, DIGEST)
    with os.fdopen(os.memfd_create("pefile.whl"), "wb") as stream:
        stream.write(wheel)
        stream.flush()
        location = f"/proc/self/fd/{stream.fileno()}"
        sys.path.insert(0, location)
        try:
            import pefile
            if pefile.__version__ != "2024.8.26" or pefile.__file__ != location + "/pefile.py":
                raise ValueError("unexpected pefile source")
            return pefile
        finally:
            sys.path.remove(location)
            sys.path_importer_cache.pop(location, None)


def names(image, key, index):
    entries = image.OPTIONAL_HEADER.DATA_DIRECTORY
    if index >= len(entries):
        return None
    directory = entries[index]
    if not directory.VirtualAddress and not directory.Size:
        return []
    descriptors = getattr(image, key, None)
    if not descriptors or any(not item.dll for item in descriptors):
        return None
    values = {item.dll.decode("ascii").lower() for item in descriptors}
    return sorted(values) if all(item.isprintable() for item in values) else None


def inspect(pefile, data, entry):
    row = dict(path=entry["path"], sha256=entry["sha256"], objdump_status=entry["status"],
               objdump_reason=entry.get("reason"), static=None, delay=None, agreement="unavailable")
    if not data:
        return dict(row, reason="empty")
    try:
        with pefile.PE(data=data, fast_load=True) as image:
            static = "IMAGE_DIRECTORY_ENTRY_IMPORT"
            delay = "IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"
            indices = [pefile.DIRECTORY_ENTRY[static], pefile.DIRECTORY_ENTRY[delay]]
            image.parse_data_directories(directories=indices.copy())
            row["static"] = names(image, static[6:], indices[0])
            row["delay"] = names(image, delay[6:], indices[1])
            row["warning_count"] = len(image.get_warnings())
    except (pefile.PEFormatError, UnicodeError, IndexError, ValueError, OverflowError):
        return dict(row, reason="unreadable_metadata")
    if row["static"] is not None and entry["status"] == "ok":
        prior = {name.lower() for name in entry["imports"]}
        row["agreement"] = "agree" if prior == set(row["static"]) else "different"
    return row


def report(root, manifest, output):
    inventory.check_output(output)
    old, fingerprint = imports.read_manifest(manifest)
    entries = old["files"]
    if not entries or len(entries) != old["file_count"]:
        raise ValueError("invalid candidate count")
    pefile = reader()
    with inventory.directory(root) as source, inventory.directory(output.parent) as destination:
        stamps = inventory.snapshot(source, destination)
        rows, seen = [], set()
        for entry in entries:
            path = entry["path"]
            if path not in stamps or path in seen or not stat.S_ISREG(stamps[path][2]):
                raise ValueError("unknown or duplicate candidate path")
            seen.add(path)
            data = verified(root / path, entry["sha256"])
            rows.append(inspect(pefile, data, entry))
        if stamps != inventory.snapshot(source, destination):
            raise ValueError("input changed during inspection")
        data = describe(old["profile"], fingerprint, rows)
        inventory.publish(destination, output.name, data)
    return len(rows), data["incomplete_count"]


def describe(profile, fingerprint, rows):
    counts = Counter(row["agreement"] for row in rows)
    partial = sum(row["agreement"] != "agree" or row["delay"] is None for row in rows)
    data = dict(schema=1, profile=profile, imports_sha256=fingerprint,
                tool="pefile 2024.8.26", wheel_sha256=DIGEST, file_count=len(rows),
                files=rows, incomplete_count=partial,
                agreement_counts={key: counts[key] for key in ("agree", "different", "unavailable")})
    for kind in ("static", "delay"):
        counts = Counter(name for row in rows for name in row[kind] or [])
        data[kind + "_dlls"] = dict(sorted(counts.items()))
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("pe_manifest", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        count, partial = report(args.root, args.pe_manifest, args.output)
    except OSError as error:
        parser.error(error.strerror or "filesystem error")
    except (ValueError, RuntimeError) as error:
        parser.error(str(error))
    except (ImportError, KeyError, TypeError, AttributeError):
        parser.error("check the pinned wheel and the PE metadata report")
    print(f"{count} candidates, {partial} incomplete")
    return int(bool(partial))


if __name__ == "__main__":
    raise SystemExit(main())
