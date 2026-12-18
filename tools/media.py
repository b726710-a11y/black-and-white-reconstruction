"""Fingerprint selected containers and optionally ZIP members without extracting them."""
import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import stat
import unicodedata
import zipfile
import zlib

if __package__:
    from .inventory import BY_SUFFIX, check_output, directory, publish, stamp
else:
    from inventory import BY_SUFFIX, check_output, directory, publish, stamp

LIMIT = 4 * 1024**3


def fingerprint(stream, path, size, *, archive_checksums=False):
    sha1 = hashlib.sha1(usedforsecurity=False)
    sha256 = hashlib.sha256()
    md5 = hashlib.md5(usedforsecurity=False) if archive_checksums else None
    crc = 0
    actual = 0
    while part := stream.read(1024 * 1024):
        actual += len(part)
        sha256.update(part)
        sha1.update(part)
        if md5 is not None:
            md5.update(part)
            crc = zlib.crc32(part, crc)
    if actual != size:
        raise ValueError("unexpected file size")
    row = dict(path=path, size=size, sha1=sha1.hexdigest(), sha256=sha256.hexdigest(),
               kind=BY_SUFFIX.get(PurePosixPath(path).suffix.lower(), "other"))
    if md5 is not None:
        row.update(md5=md5.hexdigest(), crc32=f"{crc:08x}")
    return row


def scan(sources, expand, *, archive_checksums=False):
    rows = []
    skipped = 0
    budget = LIMIT
    for path in sources:
        if path.suffix.lower() not in {".zip", ".iso", ".bin", ".cue", ".img", ".ccd", ".sub", ".pdf", ".exe", ".dll"}:
            raise ValueError("unsupported container")
        with directory(path.parent) as parent:
            fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
            with os.fdopen(fd, "rb") as stream:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError("expected a regular file")
                rows.append(fingerprint(stream, path.name, info.st_size, archive_checksums=archive_checksums))
                if expand and path.suffix.lower() == ".zip":
                    with zipfile.ZipFile(stream) as archive:
                        for item in archive.infolist():
                            if item.is_dir():
                                continue
                            name = item.filename
                            if ("\\" in name or ":" in name or name.startswith("/") or
                                    any(x in (".", "..", "") for x in name.split("/")) or
                                    stat.S_ISLNK(item.external_attr >> 16)):
                                raise ValueError("unsafe ZIP entry")
                            if any(x in name.casefold() for x in ("serial", "key.", ".nfo", "password")):
                                skipped += 1
                                continue
                            budget -= item.file_size
                            if budget < 0:
                                raise ValueError("ZIP data exceeds 4 GiB budget")
                            with archive.open(item) as member:
                                rows.append(fingerprint(member, path.name + "!/" + name, item.file_size))
                if stamp(info) != stamp(os.fstat(fd)) or stamp(info) != stamp(
                        os.stat(path.name, dir_fd=parent, follow_symlinks=False)):
                    raise ValueError("input changed")
    keys = {unicodedata.normalize("NFC", row["path"].casefold()) for row in rows}
    if not rows or len(keys) != len(rows):
        raise ValueError("empty or ambiguous set")
    return sorted(rows, key=lambda x: x["path"]), skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, choices=["bw120", "ci"])
    parser.add_argument("--members", action="store_true", help="hash first-level ZIP members too")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        check_output(args.output)
        rows, skipped = scan(args.files, args.members)
        with directory(args.output.parent) as dest:
            publish(dest, args.output.name, dict(schema=1, profile=args.profile, files=rows,
                    file_count=len(rows), total_bytes=sum(r["size"] for r in rows),
                    scope="containers_and_members" if args.members else "containers",
                    skipped_members=skipped))
    except OSError as exc:
        parser.error(exc.strerror or "I/O failed")
    except (ValueError, RuntimeError, zipfile.BadZipFile, EOFError) as exc:
        parser.error(f"scan failed ({type(exc).__name__})")
    print(f"{args.profile}: {len(rows)} hashes, {skipped} filtered entries")


if __name__ == "__main__":
    main()
