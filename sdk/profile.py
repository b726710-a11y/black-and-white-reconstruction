"""Preserve an offline profile tree, validating only the observed world and script boundaries."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import struct
import subprocess
import tempfile
import unicodedata
import zipfile

from . import landscape, session, slots
from .slots import require

MAGIC = b"BWPROFILE1\n"
MAX_ENTRIES = 2048
MAX_BODY = 64 << 20
MAX_HEADER = 1 << 20
MAX_ARCHIVE = len(MAGIC) + 4 + MAX_HEADER + MAX_BODY + 32
WORLDS = {"bw120": (183, ".\\Data\\Landscape\\Land1.lnd"),
          "ci": (199, ".\\Data\\Landscape\\CreatureIsles\\Isle01.lnd")}
RESERVED = {"aux","con","nul","prn","conin$","conout$"} | {
    prefix + suffix for prefix in ("com","lpt") for suffix in "0123456789¹²³"}


def safe_path(name):
    """Use one unambiguous relative spelling across both target filesystems."""
    require(isinstance(name,str) and 0 < len(name.encode("utf-8")) <= 768, "invalid path length")
    parts = name.split("/")
    require(len(parts) <= 16, "directory nesting over budget")
    for item in parts:
        require(item and len(item.encode("utf-8")) <= 255 and not item.endswith((" ", "."))
                and item.split(".",1)[0].rstrip(" ").casefold() not in RESERVED
                and all(ord(ch)>=32 and ch not in '\\:*?"<>|' for ch in item),
                "unsafe or non-portable profile path")


def check_tree(tree):
    require(0 < len(tree) <= MAX_ENTRIES, "invalid profile entry count")
    seen = set()
    for name in tree:
        safe_path(name)
        key = unicodedata.normalize("NFC",name).casefold()
        require(key not in seen, "case or Unicode collision")
        seen.add(key)
        parent = name.rpartition("/")[0]
        require(not parent or (parent in tree and tree[parent] is None), "invalid profile parent")


def snapshot(root):
    """Preserve file contents and empty directories. Never follow a link."""
    tree = {}
    remaining = MAX_BODY

    def visit(path):
        nonlocal remaining
        info = path.lstat()
        require(not stat.S_ISLNK(info.st_mode) and not
                getattr(info,"st_file_attributes",0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                "indirect profile entry")
        folder = stat.S_ISDIR(info.st_mode)
        if path == root:
            require(folder, "select an offline profile directory")
        else:
            require(len(tree) < MAX_ENTRIES, "too many profile entries")
            name = path.relative_to(root).as_posix()
            safe_path(name)
            if folder:
                tree[name] = None
            else:
                blob = slots.read(path,min(remaining,slots.MAX_FILE),allow_empty=True)
                remaining -= len(blob)
                tree[name] = blob
        if folder:
            slots.direct(path)
            for item in path.iterdir():
                visit(item)
            after = path.lstat()
            require(os.path.samestat(info,after) and info.st_mtime_ns==after.st_mtime_ns,
                    "directory changed while reading")
    visit(root)
    check_tree(tree)
    return tree


def world_header(profile, slot, info, blob):
    """Only compare the saved map path to a constant. Never open it."""
    require(len(info)==260 and int.from_bytes(info[:4],"little")==int(slot),
            "different SaveGame.inf slot or size")
    return world_identity(profile, blob)


def world_identity(profile, blob):
    """Verify the edition and map of a standalone world copy without opening a stored path."""
    require(blob[:4]==bytes(4), "unrecognized world header")
    cursor = 4

    def field():
        nonlocal cursor
        length = int.from_bytes(blob[cursor:cursor+4],"little")
        cursor += 4
        require(1 < length <= 260 and cursor+length <= len(blob), "truncated world field")
        part = blob[cursor:cursor+length]
        cursor += length
        require(part.endswith(b"\0") and b"\0" not in part[:-1], "invalid world string")
        return part[:-1].decode("ascii")

    revision, name = WORLDS[profile]
    require(field()==f"$Revision: {revision} $", "different world revision")
    require(field().casefold()==name.casefold(), "different landscape or unsafe map name")
    require(cursor<len(blob), "empty world payload")
    return {"revision":revision,"terrain":landscape.SOURCES[profile][1].split("/")[-1],
            "opaque_world_bytes":len(blob)-cursor}


def inspect(tree, profile, program, reader):
    reports = {}
    for number in ("19","20"):
        folder = "Saved Games/"+number
        if folder not in tree:
            continue
        required = slots.names(profile, number)
        files = {key:tree.get(folder+"/"+key) for key in required}
        require(all(files.values()), "missing or empty slot component in "+number)
        report = world_header(profile, number, files["SaveGame.inf"], files[number+".sav"])
        report.update(slots.inspect_script(reader,profile,program,files[f"Script_{number}.sav"]))
        require(report.get("state_roundtrip") is True, "script state rebuild required, update the reader")
        reports[number] = report
    require(reports, "select a profile with at least one complete slot 19 or 20")
    return reports


def encode(tree, identity):
    check_tree(tree)
    index = []
    parts = []
    for name,data in sorted(tree.items()):
        index.append([name,None if data is None else len(data)])
        if data is not None:
            parts.append(data)
    header = json.dumps([*identity,index],ensure_ascii=False,separators=(",",":")).encode()
    require(len(header)<=MAX_HEADER and sum(map(len,parts))<=MAX_BODY, "profile exceeds budget")
    raw = b"".join([MAGIC,struct.pack("<I",len(header)),header,*parts])
    return raw + sha256(raw).digest()


def decode(raw, identity):
    require(raw.startswith(MAGIC) and len(MAGIC)+36 < len(raw) <= MAX_ARCHIVE
            and sha256(memoryview(raw)[:-32]).digest()==raw[-32:], "damaged profile backup")
    size = int.from_bytes(raw[len(MAGIC):len(MAGIC)+4],"little")
    start = len(MAGIC)+4
    cursor = start+size
    end = len(raw)-32
    require(0 < size <= MAX_HEADER and 0 <= end-cursor <= MAX_BODY, "invalid profile limits")
    try:
        index = json.loads(raw[start:cursor].decode("utf-8"))
    except RecursionError as exc:
        raise ValueError("invalid index nesting") from exc
    require(isinstance(index,list) and len(index)==4 and index[:3]==list(identity),
            "different edition, program or landscape")
    rows = index[-1]
    require(isinstance(rows,list) and len(rows)<=MAX_ENTRIES, "invalid profile index")
    tree = {}
    for row in rows:
        require(isinstance(row,list) and len(row)==2, "invalid entry")
        name, length = row
        safe_path(name)
        require(name not in tree,"duplicate profile entry")
        if length is None:
            tree[name] = None
        else:
            require(type(length) is int and 0<=length<=slots.MAX_FILE and cursor+length<=end,
                    "invalid file length")
            tree[name] = raw[cursor:cursor+length]
            cursor += length
    require(cursor==end, "unclaimed profile bytes")
    check_tree(tree)
    return tree


def restore(tree, output):
    check_tree(tree)
    with tempfile.TemporaryDirectory(dir=output.parent,prefix=".profile-") as work:
        stage = Path(work)/"profile"
        stage.mkdir(mode=0o700)
        for name, blob in sorted(tree.items()):
            dest = stage/name
            if blob is None:
                dest.mkdir(mode=0o700)
            else:
                with dest.open("xb") as file:
                    file.write(blob)
                    file.flush()
                    os.fsync(file.fileno())
        for name in sorted(tree, reverse=True):
            if tree[name] is None:
                slots.sync_dir(stage/name)
        slots.sync_dir(stage)
        require(snapshot(stage)==tree, "restored bytes differ")
        slots.publish_directory(stage,output)
        slots.sync_dir(output.parent)
    require(snapshot(output)==tree,"published profile differs")


def compare(source,against,identity,program,reader):
    """Only the archive used as a baseline has to contain complete slots."""
    against=slots.direct(against)
    require(not source.samefile(against),"choose two distinct copies")
    profile=identity[0]
    raw=slots.read(against,MAX_ARCHIVE)
    saved=decode(raw,identity)
    reports=inspect(saved,profile,program,reader)
    digest=sha256(raw).hexdigest()
    del raw
    with slots.idle(source):
        if source.is_file():
            current=decode(slots.read(source,MAX_ARCHIVE),identity)
        else:
            current=snapshot(source)
            require(snapshot(source)==current,"profile changed during comparison")
    require(sha256(slots.read(against,MAX_ARCHIVE)).hexdigest()==digest,
            "backup changed during comparison")
    diff=dict(added=sorted(current.keys()-saved.keys()),
              missing=sorted(saved.keys()-current.keys()),
              changed=sorted(k for k in current.keys() & saved.keys() if current[k]!=saved[k]))
    return dict(profile=profile,baseline_sha256=digest,baseline_slots=reports,
                identical=not any(diff.values()),differences=diff,
                world_interpreted=False,game_resumed=False)


def process(action,profile,source,archive,reader,output=None,against=None):
    require(action in ("check","backup","restore","compare") and profile in WORLDS,
            "unsupported profile action")
    require((against is not None)==(action=="compare"),"choose a baseline backup only for compare")
    require((output is None)==(action in ("check","compare")),"choose a new destination for backup or restore")
    source = slots.direct(source)
    if output is not None:
        output = slots.direct(output.parent)/output.name
        if output.exists() or output.is_symlink():
            raise FileExistsError(17,"File exists",output)
        safe_path(output.name)
        require(not output.is_relative_to(source)
                and not any(p.name.casefold() in ("profiles","saved games") for p in (output,*output.parents)),
                "choose a private location outside game profiles")
        if action=="backup":
            require(output.suffix.lower()==".bwprofile","use the .bwprofile extension")
    archive = slots.direct(archive)
    program = landscape._source(archive,slots.EDITIONS[profile]+"/Challenge.chl")
    terrain_hash = sha256(landscape._source(archive,landscape.SOURCES[profile][1])).hexdigest()
    identity = (profile,sha256(program).hexdigest(),terrain_hash)
    if action=="compare":
        return compare(source,against,identity,program,reader)
    raw = None
    if action=="restore" or (action=="check" and source.is_file()):
        raw = slots.read(source,MAX_ARCHIVE)
        tree = decode(raw,identity)
        reports = inspect(tree,profile,program,reader)
        if action=="restore":
            restore(tree,output)
    else:
        with slots.idle(source):
            tree = snapshot(source)
            reports = inspect(tree,profile,program,reader)
            require(snapshot(source)==tree,"profile changed during verification")
            if action=="backup":
                raw = encode(tree,identity)
                require(decode(raw,identity)==tree,"profile self-check failed")
                session._write(output,raw,new=True)
                require(slots.read(output,MAX_ARCHIVE)==raw,"published backup differs")
    result = dict(profile=profile,slots=reports,files=sum(v is not None for v in tree.values()),
                  directories=sum(v is None for v in tree.values()),world_interpreted=False,game_resumed=False)
    if raw is not None:
        result["backup_sha256"] = sha256(raw).hexdigest()
    if output is not None:
        result["output"] = str(output)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check","backup","restore","compare"))
    parser.add_argument("profile", choices=WORLDS)
    parser.add_argument("source",type=Path)
    parser.add_argument("--archive",required=True,type=Path,help="trusted local reference ZIP")
    parser.add_argument("--reader",type=Path,default=slots.bundled_reader())
    parser.add_argument("--against",type=Path,help="trusted .bwprofile baseline for a read-only comparison")
    parser.add_argument("-o","--output",type=Path)
    try:
        print(json.dumps(process(**vars(parser.parse_args())),indent=2))
    except (ValueError,OSError,RuntimeError,zipfile.BadZipFile,subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__=="__main__":
    main()
