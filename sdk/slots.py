"""Read, archive and restore complete copies of the observed 19/20 slot layouts."""
import argparse
from contextlib import contextmanager
import ctypes
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import stat
import struct
import subprocess
import sys
import tempfile
import zipfile

from . import landscape, session


EDITIONS = {"bw120":"BW120", "ci":"CreatureIsle"}
MAX_FILE = 16 << 20
MAX_SET = 32 << 20
MAX_ZIP = MAX_SET + 65536


def require(ok, message):
    if not ok:
        raise ValueError(message)


def direct(path):
    path = path.absolute()
    require(path.resolve(strict=True) == path, "choose a direct path without links or '..'")
    return path


def read(path, budget, *, allow_empty=False):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and int(not allow_empty) <= info.st_size <= budget,
            f"{path.name} is indirect, empty, not a regular file or over budget")
    flags = os.O_RDONLY | getattr(os,"O_BINARY",0) | getattr(os,"O_NOFOLLOW",0) | getattr(os,"O_NONBLOCK",0)
    with os.fdopen(os.open(path,flags), "rb") as stream:
        require(os.path.samestat(info,os.fstat(stream.fileno())), "input replaced during open")
        result = stream.read(info.st_size+1)
        current = os.fstat(stream.fileno())
    require(len(result) == info.st_size and current.st_mtime_ns == info.st_mtime_ns
            and current.st_size == info.st_size, "input changed during read")
    return result


def names(profile, slot):
    require(profile in EDITIONS and slot in ("19","20"), "supported slots are 19 and 20")
    result = {slot+".sav", "Script_"+slot+".sav", "SaveGame.inf"}
    if profile == "ci":
        result.update("SavedCreature"+str(i) for i in range(8))
    return result


def slot_files(folder, profile):
    expected = names(profile, folder.name)
    observed = {file.name for file in folder.iterdir()}
    require(expected == observed, f"missing {sorted(expected-observed)} or unexpected {sorted(observed-expected)}")
    files = {}
    remaining = MAX_SET
    for name in sorted(expected):
        files[name] = read(folder/name, min(remaining,MAX_FILE))
        remaining -= len(files[name])
    return files


@contextmanager
def idle(folder):
    # Cooperate with play/start.py without creating a lock in the source.
    if sys.platform.startswith("linux"):
        import fcntl
        for parent in folder.parents[:7]:
            lock = parent/"session.lock"
            if lock.is_symlink():
                raise ValueError("indirect session lock")
            if lock.is_file():
                with lock.open("rb") as stream:
                    try:
                        fcntl.flock(stream,fcntl.LOCK_SH | fcntl.LOCK_NB)
                    except OSError as exc:
                        raise ValueError("close the game before checking a slot") from exc
                    yield
                return
    yield


def inspect_script(reader, profile, program, blob):
    with tempfile.TemporaryDirectory(prefix="script-check-") as work:
        (Path(work)/"input.sav").write_bytes(blob)
        result = subprocess.run([reader.resolve(strict=True),"inspect-save",profile,"input.sav"],
                                cwd=work,input=program,capture_output=True,timeout=10)
        require(not result.returncode,result.stderr[:500].decode("utf-8","replace"))
        data = json.loads(result.stdout)
        require(data.get("profile")==profile and data.get("executed") is False
                and data.get("program_prefix_matched") is True
                and isinstance(data.get("tasks"),list) and type(data.get("ticks")) is int,
                "unexpected reader response")
        return {"ticks":data["ticks"],"active_tasks":len(data["tasks"]),
                "state_roundtrip":data.get("state_roundtrip") is True}


def encode(files,profile,slot,program):
    manifest = {"schema":1,"profile":profile,"slot":slot,"program_sha256":sha256(program).hexdigest(),
                "sha256":{name:sha256(data).hexdigest() for name,data in files.items()}}
    entries = dict(files, **{"manifest.json":json.dumps(manifest,sort_keys=True).encode("ascii")})
    output = BytesIO()
    with zipfile.ZipFile(output,"w",compression=zipfile.ZIP_STORED) as archive:
        for name in sorted(entries):
            item = zipfile.ZipInfo(name)
            item.create_system = 3
            item.external_attr = 0o100600 << 16
            archive.writestr(item,entries[name])
    return output.getvalue()


def decode(raw,profile,program):
    # Before zipfile builds its index bound the canonical EOCD and directory.
    require(22 <= len(raw) <= MAX_ZIP and raw[-22:-18]==b"PK\x05\x06"
            and raw[-2:] == b"\0\0","expected an SDK slot backup")
    disk, start, here, count, size, offset = struct.unpack_from("<4H2I",raw,len(raw)-18)
    require(disk==start==0 and here==count and count in (4,12) and size <= 4096
            and offset+size == len(raw)-22, "invalid backup index")
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        items = archive.infolist()
        listing = set(archive.namelist())
        require(len(items)==count==len(listing) and all(
            item.compress_type == zipfile.ZIP_STORED and item.flag_bits == 0
            and item.compress_size == item.file_size and 0 < item.file_size <= MAX_FILE for item in items
        ), "unexpected archive entries")
        slot = "19" if "19.sav" in listing else "20"
        expected = names(profile,slot)
        require(listing == expected | {"manifest.json"} and archive.getinfo("manifest.json").file_size < 4096,
                "wrong edition or unexpected backup layout")
        require(sum(archive.getinfo(name).file_size for name in expected) <= MAX_SET,"oversize slot")
        files = {name:archive.read(name) for name in sorted(expected)}
    require(encode(files,profile,slot,program)==raw,"backup changed or reference program differs")
    return slot, files


def publish_directory(stage, output):
    if sys.platform.startswith("linux"):
        rename = ctypes.CDLL(None,use_errno=True).renameat2
        rename.argtypes = [ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint]
        if rename(-100,os.fsencode(stage),-100,os.fsencode(output),1):  # RENAME_NOREPLACE
            error = ctypes.get_errno()
            raise OSError(error,os.strerror(error),output)
    elif os.name=="nt":
        from .packages import publish_windows
        publish_windows(stage, output)
    else:
        raise ValueError("atomic new-folder restoration needs Linux or Windows")


def sync_dir(folder):
    if os.name == "posix":
        fd = os.open(folder,os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def restore(files,profile,slot,output):
    with tempfile.TemporaryDirectory(dir=output.parent,prefix=".slot-") as work:
        stage = Path(work)/"copy"
        folder = stage/slot
        folder.mkdir(parents=True,mode=0o700)
        for name, data in files.items():
            session._write(folder/name,data,new=True)
        require(slot_files(folder,profile)==files,"restored bytes differ")
        sync_dir(stage)
        publish_directory(stage,output)
        sync_dir(output.parent)


def process(action,profile,source,archive,reader,output=None):
    require(action in ("check","backup","restore") and profile in EDITIONS,"unsupported request")
    source = direct(source)
    if action!="check":
        require(output is not None, "choose a new destination")
        output = direct(output.parent)/output.name
        if output.exists() or output.is_symlink():
            raise FileExistsError(17, "File exists", output)
        require(not any(p.name.casefold() in ("profiles","saved games") for p in output.parents),
                "choose a private location outside game profiles")
    program = landscape._source(direct(archive),EDITIONS[profile]+"/Challenge.chl")
    if action=="restore" or (action=="check" and source.suffix.lower()==".zip"):
        raw = read(source,MAX_ZIP)
        slot,files = decode(raw,profile,program)
        summary = inspect_script(reader,profile,program,files[f"Script_{slot}.sav"])
        require(read(source,MAX_ZIP)==raw,"backup changed during verification")
        if action=="restore":
            restore(files,profile,slot,output)
    else:
        folder = source if source.is_dir() else source.parent
        slot = folder.name
        require(source==folder or source.name==f"Script_{slot}.sav","select the slot or its script companion")
        require(output is None or not output.is_relative_to(folder),"do not write into a source slot")
        with idle(folder):
            files = slot_files(folder,profile)
            summary = inspect_script(reader,profile,program,files[f"Script_{slot}.sav"])
            require(files==slot_files(folder,profile),"slot changed during verification")
            if action=="backup":
                raw = encode(files,profile,slot,program)
                require(decode(raw,profile,program)==(slot,files),"archive self-check failed")
                session._write(output,raw,new=True)
                require(read(output,MAX_ZIP)==raw,"published backup differs")
    report = dict(summary,profile=profile,slot=slot,files=len(files),script_prefix_matched=True,
                  game_resumed=False,world_interpreted=False)
    if action != "check":
        report.update(output=str(output),backup_sha256=sha256(raw).hexdigest())
    return report


def bundled_reader():
    return Path(__file__).resolve().parents[1]/("Windows/chl-engine.exe" if os.name=="nt" else "Linux/chl-engine")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check","backup","restore"))
    parser.add_argument("profile", choices=EDITIONS)
    parser.add_argument("source",type=Path)
    parser.add_argument("--archive",required=True,type=Path,help="trusted local reference ZIP")
    parser.add_argument("--reader",type=Path,default=bundled_reader(),help="trusted chl-engine executable")
    parser.add_argument("-o","--output",type=Path,help="new backup ZIP or new restore directory")
    args = parser.parse_args()
    if (args.action=="check") != (args.output is None):
        parser.error("use -o only and always with backup or restore")
    try:
        print(json.dumps(process(**vars(args)),indent=2))
    except (ValueError,OSError,RuntimeError,zipfile.BadZipFile,subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__=="__main__":
    main()
