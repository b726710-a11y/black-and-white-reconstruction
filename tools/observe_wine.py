"""Fedora lab recorder for manual two-session tests of private Wine installations."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import secrets
import signal
import stat
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from play import start
from tools.start_events import parse, parse_probe, parse_frames, require
from tools.property_probe import mount_probe

METHODS = ("Initialise", "UnInitialise", "AutoStart", "StartScript", "FindScript", "GetScriptID",
           "LoadBinary", "Reboot", "RestoreState", "SaveState", "LookIn", "ParseFile",
           "StopAllTasks", "StopScripts")


def instrument(source, *, marker=False):
    """Only modify the throw-away launch script and Wine registry in this lab."""
    methods = METHODS + (("POP", "PUSH") if marker else ())
    names = ";".join("ScriptLibraryR." + method for method in methods)
    setup = (f"timeout 12s wine reg add 'HKCU\\Software\\Wine\\Debug' /v SnoopInclude "
             f"/t REG_SZ /d '{names}' /f >/dev/null\nexport WINEDEBUG=-all,err+all,+snoop\n")
    require(source.count("\nwine explorer ") == 1, "unexpected Wine launcher")
    return source.replace("\nwine explorer ", "\n" + setup + "wine explorer ")


def local(path):
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o077,
            "a private local directory is required")
    return path


def storage(root, profile, resume):
    require(profile in start.NAMES, "unknown profile")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    local(root)
    if resume is not None:
        require(re.fullmatch(profile+r"-[a-f0-9]{16}", resume), "invalid observation ID")
        directory = local(root / resume)
        for key in ("prefix", "upper", "work"):
            local(directory / key)
        require((directory / "prefix/.eden-1").is_file(), "missing completed Wine setup")
    else:
        directory = root / (profile + "-" + secrets.token_hex(8))
        directory.mkdir(mode=0o700)
        for key in ("prefix", "upper", "work"):
            (directory / key).mkdir(mode=0o700)
    return directory


def snapshot(directory, profile):
    folder = directory / "upper"
    if profile == "ci":
        folder = folder / "CreatureIsle"
    slots = list(folder.glob("Profiles/*/Saved Games/20/Script_20.sav"))
    require(len(slots) == 1, "expected one exit snapshot")
    path = slots[0]
    require(not path.is_symlink() and path.is_file() and path.resolve() == path,
            "indirect snapshot path")
    with path.open("rb") as stream:
        data = stream.read((16 << 20) + 1)
    require(0 < len(data) <= 16 << 20, "script state size")
    return data


def record(directory, profile, resume, seconds, *, marker=False, waits=None, objects=False):
    marker = marker or waits is not None or bool(objects)
    require(not marker or not resume or waits in ("restart", "pending") or objects=="influence",
            "marker requires a new scratch profile")
    runtime = Path(os.environ["XDG_RUNTIME_DIR"])
    label = "second" if resume else "first"
    with start.locked(directory):
        if resume:
            prior = snapshot(directory, profile)
            require((directory/"first.sha256").read_text() == hashlib.sha256(prior).hexdigest(),
                    "exit slot changed since previous observation")
        with (directory/(label+".log")).open("x+b", buffering=0) as log, \
                tempfile.TemporaryDirectory(prefix="eden-check-", dir=runtime) as temp:
            path = Path(temp)
            uid, gid = os.getuid(), os.getgid()
            (path/"passwd").write_text(f"lab:x:{uid}:{gid}:Lab:/home/lab:/bin/bash\n")
            (path/"group").write_text(f"lab:x:{gid}:\n")
            (path/"hosts").write_text("127.0.0.1 localhost\n127.0.1.1 eden\n::1 localhost\n")
            (path/"wine.sh").write_text(instrument((start.HERE/"wine.sh").read_text(), marker=marker))
            with start.mounted(profile, path, log) as source, start.display(path, log) as (n, auth, server):
                cmd = start.sandbox(profile, source, directory, n, auth)
                if marker:
                    cmd = mount_probe(cmd, source, directory, profile, waits=waits, resume=resume, objects=objects)
                with start.child(cmd, log) as proc:
                    deadline = time.monotonic() + seconds
                    while proc.poll() is None and server.poll() is None:
                        require(time.monotonic() < deadline, "timed out before normal exit")
                        require(log.tell() <= 32*1024**2, "trace budget exceeded")
                        time.sleep(.2)
                    require(start.wait_for_wine(proc, server) == "normal", "interrupted test")
            start.check_wine_output(log)
            log.seek(0)
            if waits or objects in ("triple", "influence", "scope"):
                event = parse_frames(log, profile, resume=resume)[0]
            elif marker:
                event = parse_probe(log, profile)[0]
            else:
                event = parse(log, profile, resume=resume)
            require(event["closed"] and event["exit_updates"][-1:] == [event["updates"]],
                    "missing exit save or incomplete session")
        data = snapshot(directory, profile)
        with (directory/(label+".sav")).open("xb") as target:
            target.write(data)
        with (directory/(label+".sha256")).open("x") as target:
            target.write(hashlib.sha256(data).hexdigest())
        return event["updates"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=start.NAMES)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--resume", metavar="OBSERVATION_ID")
    group.add_argument("--marker", action="store_true", help="fresh, isolated synthetic property probe")
    group.add_argument("--objects", action="store_true", help="retain and query synthetic object handles")
    parser.add_argument("--control", choices=("direct","single","triple","towns","select","buildings","policy","scene","height","influence","scope"),
                        help="resume control for --objects (default single)")
    group.add_argument("--waits", choices=("paired", "offset", "initial", "restart", "calls", "long", "shift", "pending", "continuous"),
                       help="synthetic timing probe with distinct signal tracks")
    group.add_argument("--resume-waits", metavar="OBSERVATION_ID", help="continue only a restart experiment")
    group.add_argument("--resume-call", metavar="OBSERVATION_ID", help="resume a suspended parent experiment")
    group.add_argument("--resume-influence", metavar="OBSERVATION_ID", help="resume the original marker field experiment")
    parser.add_argument("--seconds", type=int, default=480)
    args = parser.parse_args()
    if args.control and not args.objects:
        parser.error("--control requires --objects")
    if args.objects:
        args.objects = args.control or "single"
    if args.resume_waits is not None:
        args.resume, args.waits = args.resume_waits, "restart"
    if args.resume_call is not None:
        args.resume, args.waits = args.resume_call, "pending"
    if args.resume_influence is not None:
        args.resume, args.objects = args.resume_influence, "influence"
    if not 1 <= args.seconds <= 495:
        parser.error("session budget must be in 1..495 seconds")
    os.umask(0o077)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(124))
    root = Path.home()/".local/share/black-and-white/observations"
    try:
        if args.waits:
            root = root/("waits-" + args.waits)
        if args.objects:
            root = root/("objects" if args.objects=="single" else "objects-"+args.objects)
        directory = storage(root/"markers" if args.marker else root, args.profile, args.resume)
        print(directory, flush=True)
        steps = record(directory, args.profile, args.resume is not None, args.seconds,
                       marker=args.marker, waits=args.waits, objects=args.objects)
        print("Observed updates", steps)
        if args.objects == "influence" and not args.resume:
            print("Restart with --resume-influence", directory.name)
        elif args.waits == "pending" and not args.resume:
            print("Restart with --resume-call", directory.name)
        elif args.waits == "restart" and not args.resume:
            print("Restart with --resume-waits", directory.name)
        elif not (args.resume or args.marker or args.waits or args.objects):
            print("Restart with --resume", directory.name)
    except (ValueError, KeyError, OSError, RuntimeError, subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
