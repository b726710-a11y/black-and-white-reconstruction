"""Private, read-only POSIX file inventory. No executable files are loaded."""

import argparse
from contextlib import contextmanager, nullcontext
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import unicodedata


KINDS = {
    "executable": ".exe .com .scr .msi",
    "library": ".dll .so .dylib .ocx .sys .drv .asi",
    "object": ".obj .o .a .lib .class .jar",
    "script": ".chl .bat .cmd .ps1 .sh .py .lua .js",
    "save": ".sav .save",
    "archive": ".zip .7z .rar .tar .gz .iso .cab",
    "image": ".bmp .tga .png .jpg .jpeg .dds .gif .tif",
    "audio": ".wav .mp3 .ogg .flac .midi .mid",
    "video": ".avi .wmv .mp4 .mpg .mpeg .bik .mov",
    "text": ".txt .ini .cfg .xml .json .csv .md",
}
BY_SUFFIX = {ext: kind for kind, values in KINDS.items() for ext in values.split()}


@contextmanager
def directory(path):
    """Pin each component, refusing symlinks even in intermediate directories."""
    flags = os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW
    fd = os.open(".", flags)
    try:
        for part in path.parts:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def stamp(info):
    return info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def measure(fd, name, path, expected):
    sha1 = hashlib.sha1(usedforsecurity=False)
    sha256 = hashlib.sha256()
    size = 0
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(name, flags, dir_fd=fd), "rb") as stream:
        if stamp(os.fstat(stream.fileno())) != expected:
            raise ValueError("file changed before reading")
        while chunk := stream.read(1024 * 1024):
            sha1.update(chunk)
            sha256.update(chunk)
            size += len(chunk)
        actual = os.fstat(stream.fileno())
        if size != actual.st_size or stamp(actual) != expected:
            raise ValueError("file changed while reading")
    return dict(path=path, size=size, sha1=sha1.hexdigest(), sha256=sha256.hexdigest(),
                kind=BY_SUFFIX.get(Path(name).suffix.lower(), "other"))


def raise_error(error):
    raise error


def snapshot(source, destination, rows=None):
    """Capture metadata for both scans, reading file bytes only on the first."""
    metadata = {}
    for folder, dirs, files, fd in os.fwalk(".", dir_fd=source, onerror=raise_error):
        here = os.fstat(fd)
        if destination is not None and os.path.samestat(here, os.fstat(destination)):
            raise ValueError("output must be outside the input directory")
        metadata[Path(folder).as_posix()] = stamp(here)
        seen = set()
        for name in dirs + files:
            key = unicodedata.normalize("NFC", name.casefold()).rstrip(" .")
            if not key or "\\" in name or ":" in name:
                raise ValueError("non-portable input filename")
            name.encode("utf-8")
            if key in seen:
                raise ValueError("ambiguous filenames after case or Unicode normalization")
            seen.add(key)
            info = os.stat(name, dir_fd=fd, follow_symlinks=False)
            path = (Path(folder) / name).as_posix()
            metadata[path] = stamp(info)
            if stat.S_ISDIR(info.st_mode):
                continue
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("symlink or special file in input")
            if rows is not None:
                rows.append(measure(fd, name, path, metadata[path]))
    return metadata


def publish(directory_fd, filename, data):
    """Create only a new name. Link a completed file without replacing a target."""
    tmp = ".inventory-" + secrets.token_hex(16)
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW
    fd = os.open(tmp, flags, 0o600, dir_fd=directory_fd)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            if stat.S_IMODE(os.fstat(fd).st_mode) != 0o600:
                raise ValueError("destination cannot provide private file permissions")
            json.dump(data, output, ensure_ascii=False, indent=2)
            output.write("\n")
            output.flush()
            os.fsync(fd)
        os.link(tmp, filename, src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
    finally:
        os.unlink(tmp, dir_fd=directory_fd)


def check_output(output):
    """Refuse actual repositories, gitfiles, unresolved links and existing targets."""
    folder = output.parent.resolve(strict=True)
    for path in (folder, *folder.parents):
        if ((path / "HEAD").is_file() and (path / "objects").is_dir()
                and (path / "refs").is_dir()):
            raise ValueError("output must be outside bare Git repositories")
        marker = path / ".git"
        # An empty placeholder (e.g. in $HOME) is not a Git repository.
        if marker.is_symlink() or (marker.exists() and
                (not marker.is_dir() or any(marker.iterdir()))):
            raise ValueError("output must be outside Git")
    if os.path.lexists(output):
        raise ValueError("output already exists")


def collect(root, profile, output=None):
    if os.name != "posix" or not hasattr(os, "fwalk"):
        raise ValueError("run the private inventory on Fedora")
    if output is not None:
        check_output(output)
    rows = []
    dest = directory(output.parent) if output is not None else nullcontext()
    with directory(root) as source, dest as destination:
        before = snapshot(source, destination, rows)
        if not rows:
            raise ValueError("no input files")
        if before != snapshot(source, destination):
            raise ValueError("input changed during scan")
        rows.sort(key=lambda row: row["path"])
        total = sum(row["size"] for row in rows)
        report = dict(schema=1, profile=profile, files=rows, file_count=len(rows), total_bytes=total)
        if output is not None:
            publish(destination, output.name, report)
    return report


def inventory(root, profile, output):
    report = collect(root, profile, output)
    return report["file_count"], report["total_bytes"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--profile", required=True, choices=("bw120", "ci"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        count, total = inventory(args.root, args.profile, args.output)
    except OSError as error:
        parser.error(error.strerror or "filesystem error")
    except (ValueError, RuntimeError) as error:
        parser.error(str(error))
    print(f"{args.profile}: {count} files, {total} bytes")


if __name__ == "__main__":
    main()
