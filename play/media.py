"""Expose the verified installation and the music on the original CD read-only."""
from collections import defaultdict, OrderedDict
import errno
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import stat
import sys
import time
import zipfile

from lab.catalog import identify, parse_listing, read7
from lab.verify import LAB, PROFILES, REFERENCE, ROOT
from tools.inventory import stamp


MODULE = LAB.parent / "play-deps/fuse.py"
FUSE_SHA256 = "7a7b60998bd459d5bbe6fcd8d4886fa4d3784d58bd8209db4f83ebee7299af87"
PROGRAMS = {"bw120": "runblack.exe", "ci": "CreatureIsle/CreatureIsle.exe"}
MAX_FILE = 128 * 1024**2


def load_fuse():
    if MODULE.is_symlink() or hashlib.sha256(MODULE.read_bytes()).hexdigest() != FUSE_SHA256:
        raise ValueError("Verifică modulul local python3-fusepy.")
    spec = importlib.util.spec_from_file_location("fuse", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def program(profile):
    """Only accept the exact local program already inventoried for this edition."""
    config = json.loads((LAB.parent / "play-deps/programs.json").read_bytes())[profile]
    archive = Path(config["archive"])
    if not archive.is_file() or archive.is_symlink() or archive.stat().st_size > 32 * 1024**2:
        raise ValueError("Verifică montarea mediul de instalare și arhiva locală.")
    data = archive.read_bytes()
    if hashlib.sha256(data).hexdigest() != config["archive_sha256"]:
        raise ValueError("Arhiva locală s-a schimbat.")
    with zipfile.ZipFile(io.BytesIO(data)) as container:
        info = container.getinfo(config["member"])
        if not 0 < info.file_size < 12 * 1024**2:
            raise ValueError("Dimensiune neașteptată pentru program.")
        raw = container.read(info)
    version = REFERENCE["versions"][PROFILES[profile][0]]
    expected, = [v for k, v in version["inputs_sha1"].items() if k.endswith(".exe")]
    if (hashlib.sha256(raw).hexdigest() != config["sha256"]
            or hashlib.sha1(raw, usedforsecurity=False).hexdigest() != expected):
        raise ValueError("Programul nu corespunde ediției alese.")
    return raw


def verified_disc(profile):
    disc = LAB / "discs" / f"{profile}.iso"
    hashes = (LAB / "discs.sha256").read_text().splitlines()
    expected, = [h for h, name in (line.split() for line in hashes)
                 if name == f"discs/{disc.name}"]
    info = disc.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o222:
        raise ValueError("CD-ul trebuie păstrat doar pentru citire.")
    digest = hashlib.sha256()
    with disc.open("rb") as stream:
        while chunk := stream.read(1024**2):
            digest.update(chunk)
    if digest.hexdigest() != expected:
        raise ValueError("Amprenta CD-ului s-a schimbat.")
    return disc, stamp(info)


class Files:
    """FUSE callbacks. Only a separate overlay in the Wine namespace is writable."""

    def __init__(self):
        self.children = defaultdict(set)
        self.items = {}
        self.sources = {}
        self.cache = OrderedDict()
        self.total = 0
        self.now = int(time.time())

    def add(self, name, source, selector, size):
        here = "/"
        for part in name.split("/"):
            if part in ("", ".", "..") or "\\" in part or here in self.items:
                raise ValueError("Cale ambiguă în imagine.")
            self.children[here].add(part)
            here = here.rstrip("/") + "/" + part
        if here in self.items or here in self.children or not 0 <= size <= MAX_FILE:
            raise ValueError("Intrare invalidă în imagine.")
        self.items[here] = (source, selector, size)

    def add_scenario(self, profile, project):
        """One original script, kept in memory for the lifetime of the read-only mount."""
        from mods.compiler import render
        from mods.package import filename
        from mods.terrain import landscape_path, parse
        project.validate()
        if profile != "bw120":
            raise ValueError("Terenul nu aparține ediției alese.")
        prefix = "game/"
        name = "/" + prefix + landscape_path(project.land)
        terrain = parse(self.read(name, self.items[name][2], 0, None))
        data = render(project, terrain)
        path = prefix + "Scripts/Playgrounds/" + filename(project)
        if ("/"+path).casefold() in {key.casefold() for key in self.items}:
            raise ValueError("Această hartă există deja în instalare.")
        self.add(path, None, data, len(data))

    def prepare(self, profile, project=None):
        snapshot = LAB / "patched-state.qcow2"
        self.sources[snapshot] = identify(snapshot)
        disc, original = verified_disc(profile)
        self.sources[disc] = original
        binary = program(profile)
        target = PROGRAMS[profile]
        optional_landscape = None
        if project is not None and profile=="bw120":
            from mods.terrain import landscape_path
            optional_landscape = ROOT+landscape_path(project.land)
        for edition, _, size, full in parse_listing(read7(snapshot, "l", ROOT.rstrip("/")).decode()):
            if edition == "ci" and profile != "ci" and full != optional_landscape:
                continue
            name = full[len(ROOT):]
            if name == target:
                self.add("game/" + name, None, binary, len(binary))
            else:
                self.add("game/" + name, snapshot, full, size)
        if "/game/" + target not in self.items:
            raise ValueError("Lipsește programul din instalare.")
        # Only the audio tree is listed under D:. The ISO itself is read-only.
        for block in read7(disc, "l", "Audio").decode().strip().split("\n\n"):
            fields = dict(line.split(" = ", 1) for line in block.splitlines() if " = " in line)
            if fields.get("Folder") == "-" and fields["Path"].startswith("Audio/"):
                name = fields["Path"]
                self.add("disc/" + name, disc, name, int(fields["Size"]))
        if "/disc/Audio/Music" not in self.children:
            raise ValueError("Lipsește muzica de pe CD.")
        if project is not None:
            self.add_scenario(profile, project)
        self.check_sources()
        return self

    def check_sources(self):
        for source, original in self.sources.items():
            if stamp(source.lstat()) != original:
                raise OSError(errno.EIO, "Imaginea s-a schimbat în timpul sesiunii.")

    def getattr(self, path, fh=None):
        info = dict(st_ctime=self.now, st_mtime=self.now, st_atime=self.now,
                    st_uid=os.getuid(), st_gid=os.getgid())
        if path in self.children:
            return dict(info, st_mode=stat.S_IFDIR | 0o755, st_nlink=2, st_size=0)
        if path in self.items:
            return dict(info, st_mode=stat.S_IFREG | 0o755, st_nlink=1, st_size=self.items[path][2])
        raise FileNotFoundError(errno.ENOENT, path)

    def readdir(self, path, fh):
        if path not in self.children:
            raise FileNotFoundError(errno.ENOENT, path)
        return [".", "..", *sorted(self.children[path])]

    def open(self, path, flags):
        if flags & os.O_ACCMODE != os.O_RDONLY or flags & (os.O_TRUNC | os.O_CREAT):
            raise OSError(errno.EROFS, path)
        if path not in self.items:
            raise FileNotFoundError(errno.ENOENT, path)
        return 0

    def read(self, path, size, offset, fh):
        if path not in self.cache:
            source, selector, expected = self.items[path]
            self.check_sources()
            raw = selector if source is None else read7(source, "x", selector)
            if len(raw) != expected:
                raise OSError(errno.EIO, path)
            while self.cache and self.total + expected > 256 * 1024**2:
                self.total -= len(self.cache.popitem(last=False)[1])
            self.total += len(raw)
            self.cache[path] = raw
        self.cache.move_to_end(path)
        return self.cache[path][offset:offset + size]


def mount(profile, directory, project=None):
    fuse = load_fuse()

    class View(Files, fuse.Operations):
        pass

    fuse.FUSE(View().prepare(profile, project), str(directory), foreground=True, ro=True,
              nothreads=True, nosuid=True, nodev=True, auto_unmount=True)


if __name__ == "__main__":
    mount(*sys.argv[1:])
