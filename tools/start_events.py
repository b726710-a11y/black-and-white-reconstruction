"""Correlate a private Wine script-plugin trace, a supplied CHL and a lab save."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sdk.landscape import _source

DIRECTORIES = {"bw120":"Quests", "ci":"CreatureIsles"}
NAMES = ("Initialise","UnInitialise","Reboot","LoadBinary","AutoStart","StartScript","LookIn",
         "RestoreState","SaveState","ParseFile")
LINE = re.compile(rb"([0-9a-f]+):(CALL|RET) +ScriptLibraryR\.(\w+)\((.*)\)(?: retval=([0-9a-f]{8}))? ret=([0-9a-f]{8})", re.I)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def parse(stream, profile, *, resume=False):
    """Recognize one new game or restart. Do not copy addresses to the report."""
    return _parse(stream, profile, resume=resume, stack=None)


def parse_probe(stream, profile):
    """Only for the lab's autorun program, which has no named game entry."""
    event, frames = parse_frames(stream, profile)
    require(len(frames) == 1, "unexpected stack activity")
    return event, next(iter(frames.values()))


def parse_frames(stream, profile, *, resume=False, batch_limit=256, frame_limit=64):
    """Keep ordered frame numbers for a multi-step synthetic autorun probe."""
    frames = {}
    # The building control issues up to 90 requests of 11 host stack
    # operations per update. Keep ordinary programs at the smaller bound.
    require(1<=batch_limit<=990, "invalid stack budget")
    # Long fades issue one query per turn. Trade batch size for duration
    # while preserving the original 64 x 256 operation budget for this mode.
    require(type(frame_limit) is int and 1<=frame_limit<=146 and
            (frame_limit<=64 or frame_limit*batch_limit<=64*256),"invalid active frame budget")
    event = _parse(stream,profile,resume=resume,stack=frames,batch_limit=batch_limit,frame_limit=frame_limit)
    require(event["closed"] and event["exit_updates"] == [event["updates"]]
            and event["save_updates"] == event["exit_updates"], "expected a single exit save")
    require(frames, "missing stack observation")
    return event, frames


def parse_host_frames(stream,*,paired=False,standalone=False,interleaved=False):
    """Keep unsolicited host arguments separate from the running CHL script."""
    frames,pushes={},[]
    modes=(paired,standalone,interleaved)
    require(all(type(flag) is bool for flag in modes) and sum(modes)<=1,"conflicting host histories")
    pairs=[] if any(modes) else None
    event=_parse(stream,"ci",resume=False,stack=frames,external=pushes,pairs=pairs,
                 standalone=standalone,interleaved=interleaved)
    if any(modes):
        require(len(pairs)==1 and len(pushes)==(0 if standalone else 7),"missing host pair")
        if interleaved:
            require(pairs[0][0]<pushes[2][0],"host pair overlaps later arguments")
        event["host_reference_pairs"]=pairs
    require(frames and event["closed"] and event["exit_updates"]==event["save_updates"]==
            [event["updates"]],"expected one complete exit")
    return event,frames,pushes


def parse_startup_prefix(stream,profile,turns):
    """Validate a bounded prefix of a named entry, independent of exit status."""
    require(type(turns) is int and 1<=turns<=64,"invalid prefix length")
    frames={}
    event=_parse(stream,profile,resume=False,stack=frames,batch_limit=2048,prefix=turns)
    require(event["updates"]==turns and not event["closed"] and not event["save_updates"]
            and frames,"missing or unexpected prefix activity")
    return dict(entry=event["entry"],task=event["task"],updates=turns,prefix_only=True),frames


def _parse(stream, profile, *, resume, stack, batch_limit=256, external=None,prefix=None,frame_limit=64,pairs=None,standalone=False,interleaved=False):
    require(profile in DIRECTORIES, "unknown edition")
    size = 0
    calls = []
    pending = thread = instance = nested = None
    dispatch=False
    transient=None
    frame = 0
    closed = False
    while True:
        line = stream.readline(8193)
        if not line:
            break
        size += len(line)
        require(len(line) <= 8192 and size <= 32*1024**2, "trace budget exceeded")
        require(b"wine: unhandled" not in line.lower(), "fatal Wine error")
        if line.startswith(b"Wine exit "):
            require(not closed and line.strip() == b"Wine exit 0", "failed or repeated launcher exit")
            closed = True
        if b"scriptlibraryr." not in line.lower() or b"trace:snoop:SNOOP_SetupDLL" in line:
            continue
        match = LINE.fullmatch(line.rstrip(b"\r\n"))
        require(match and not closed, "unsupported plugin record")
        tid, kind, name, args, value, ret = match.groups()
        name = name.decode("ascii")
        thread = thread or tid
        require(thread == tid, "mixed execution threads")
        if transient is not None:
            require(name=="POP","unpaired host object")
        if dispatch:
            require(name=="StartScript" and kind==b"CALL","unpaired host argument")
            dispatch=False
        # Stack functions are nested in LookIn and have no instance argument.
        # Bound both active frames and individual operations in addition to bytes.
        if stack is not None and name in ("POP", "PUSH"):
            outside=external is not None and not pending and frame>0 and (
                name=="PUSH" or (name=="POP" and transient is not None))
            require(outside or (pending and pending[0] == "LookIn"),"stack operation outside update")
            batch = external if outside else stack.setdefault(frame, [])
            require(len(stack) <= frame_limit and len(batch) < batch_limit, "unexpected stack activity")
            if kind == b"CALL":
                # Wine can annotate the POP output pointer with printable
                # bytes found there before the call. Only RET supplies data.
                pattern = rb"[0-9a-fA-F]{8}" + (rb",[0-9a-fA-F]{8}" if name == "PUSH"
                                                else rb'(?: "(?:[\x20-\x21\x23-\x5b\x5d-\x7e]|\\\\){1,80}")?')
                require(nested is None and not value and re.fullmatch(pattern, args),
                        "invalid stack arguments")
                nested = name, args, ret
            else:
                require(nested and nested[0] == name and ret == nested[2] and not args
                        and value is not None, "invalid stack return")
                if outside:
                    if name=="POP":
                        require(transient==(frame,int(value,16)),"different host object")
                        pairs.append(transient)
                        transient=None
                    else:
                        word,kind_code=(int(arg,16) for arg in nested[1].split(b","))
                        if kind_code==4 and pairs is not None:
                            require(not pairs and word and
                                    (not batch if standalone else len(batch)==(2 if interleaved else 7) and frame>batch[-1][0]),
                                    "unexpected host object")
                            transient=(frame,word)
                        else:
                            require(not standalone and kind_code==2 and len(batch)<7,"unexpected external argument")
                            batch.append((frame,word))
                            dispatch=True
                elif name == "PUSH":
                    batch.append((name, *(int(arg, 16) for arg in nested[1].split(b","))))
                else:
                    batch.append((name, int(value, 16)))
                nested = None
            continue
        require(nested is None and name in NAMES, "unexpected plugin method")
        if kind == b"CALL":
            pointer, _, arguments = args.partition(b",")
            instance = instance or pointer
            require(not pending and not value and re.fullmatch(b"[0-9a-fA-F]{8}", pointer)
                    and instance == pointer, "ambiguous plugin call")
            pending = name, arguments, ret
            if name == "LookIn":
                frame += 1
        else:
            require(pending and pending[0] == name and ret == pending[2] and value is not None,
                    "mismatched plugin return")
            if name in ("LoadBinary", "AutoStart", "SaveState", "RestoreState", "LookIn"):
                require(int(value, 16) == 0, "unexpected return for " + name)
            calls.append((name, pending[1], int(value, 16)))
            require(len(calls) <= 65536, "too many plugin calls")
            pending = None
            if prefix is not None and name=="LookIn" and frame==prefix:
                break
    require(not pending and not nested and not dispatch and transient is None, "incomplete plugin call")
    sequence = [c[0] for c in calls]
    # On a normal close the host may load the same program for the menu.
    # Only accept a terminal reset, with no following work, after a save.
    menu = closed and sequence[-5:] == ["SaveState","Reboot","Reboot","LoadBinary","AutoStart"]
    if menu:
        require(calls[-2][1].partition(b' ')[2] == calls[sequence.index("LoadBinary")][1].partition(b' ')[2],
                "different program during shutdown")
        sequence, calls = sequence[:-4], calls[:-4]
    require(sequence[:1] == ["Initialise"] and sequence.count("Initialise") == 1,
            "expected one complete initialization")
    expected = (".\\Scripts\\"+DIRECTORIES[profile]+"\\Challenge.chl").encode()
    for name,args,_ in calls:
        if name == "LoadBinary":
            path = re.fullmatch(rb'[0-9a-fA-F]{8} "([^"]+)"', args)
            require(path and path[1].lower() in (expected.lower(), expected.lower().replace(b"\\",b"\\\\")),
                    "wrong configured program path")
    # Keep the identity private, even in result JSON. Repeated calls must
    # reference the same lab profile and a matching directory/file slot.
    person = None
    for name,args,_ in calls:
        if name in ("SaveState", "RestoreState"):
            path = re.fullmatch(rb'[0-9a-fA-F]{8} "\.\\Profiles\\([^"\\/]+)\\Saved Games\\'
                                rb'(19|20)\\Script_\2\.sav(\.tmp)?"', args.replace(b"\\\\", b"\\"))
            require(path and bool(path[3]) == (name == "SaveState"), "unrecognized save path")
            require(name != "RestoreState" or path[2] == b"20", "expected exit slot restore")
            person = person or path[1]
            require(person == path[1] and person not in (b".", b".."), "different lab profiles")
    if resume:
        start = sequence.index("RestoreState")
        require(sequence.count("RestoreState") == 1 and sequence[1:start] ==
                2*["Reboot","Reboot","LoadBinary","AutoStart"]+["Reboot"],
                "unknown restore sequence")
        offset = start + 1
    else:
        require(sequence.count("LoadBinary") == 1 and sequence.count("AutoStart") == 1,
                "expected one complete program load")
        start = sequence.index("LoadBinary")
        require(sequence[1:start] == ["Reboot", "Reboot"]
                and sequence[start+1:start+2] == ["AutoStart"], "unexpected setup sequence")
        offset = start + 2
    updates, entry, saves, exits = 0, None, [], []
    consumed=0
    for position, (name, args, result) in enumerate(calls[offset:], offset):
        if name == "LookIn":
            require(args.lower() == b"0000007f", "unexpected update mask")
            updates += 1
        elif name == "StartScript" and entry is None and not resume:
            match = re.fullmatch(rb'[0-9a-fA-F]{8} "([A-Za-z_][A-Za-z0-9_]{0,254})",([0-9a-fA-F]{8})', args)
            valid = 0 < result < 0x80000000 if stack is None or prefix is not None else result == 0
            require(match and int(match[2],16)==127 and valid,
                    "invalid named entry, mask or return")
            entry = {"entry":match[1].decode("ascii"), "task":result, "mask":int(match[2],16),
                     "updates_before_start":updates}
        elif name=="StartScript" and external is not None:
            require(consumed<len(external) and external[consumed][0]==updates and result==0 and
                    re.fullmatch(rb'[0-9a-fA-F]{8} "[A-Za-z_][A-Za-z0-9_]{0,254}",0000007f',args),
                    "unexpected external entry")
            consumed+=1
        elif name == "SaveState":
            require(entry or resume, "save before named entry")
            saves.append(updates)
            if args.endswith(b'Script_20.sav.tmp"'):
                exits.append(updates)
        elif name == "UnInitialise" and position == len(calls)-1:
            break
        else:
            require(name == "StartScript" and stack is None, "unexpected reload, restore or reboot")
    require(external is None or consumed==len(external),"unmatched external entry")
    require(updates and (resume or (entry and entry["updates_before_start"] == 0)),
            "no observed update after entry")
    return dict(entry or {}, profile=profile, updates=updates, save_updates=saves, exit_updates=exits,
                _identity=person, resumed=resume,
                closed=closed, shutdown_reload=menu)


def confirm(event, script, state):
    require(state.get("program_prefix_matched") is True and state["executed"] is False
            and state["profile"] == event["profile"], "snapshot scope mismatch")
    require(state["ticks"] in event["save_updates"], "no matching observed save update")
    candidates = [t for t in state["tasks"] if t["id"] == event["task"]]
    require(len(candidates) == 1 and candidates[0]["script"] == script,
            "observed task and script not active together")
    return {"task_matches":True, "ticks":state["ticks"], "active_tasks":len(state["tasks"])}


def resume_check(event, start, before, after):
    require(event["profile"] == start["profile"] == before["profile"] == after["profile"]
            and event["resumed"] and event["closed"] and start["closed"], "incomplete restart")
    require(before["executed"] is False and after["executed"] is False
            and before["program_prefix_matched"] and after["program_prefix_matched"], "missing prefix match")
    require(start["_identity"] and event["_identity"] == start["_identity"], "different restart profile")
    require(start["exit_updates"][-1:] == [before["ticks"]] and before["ticks"] == start["updates"],
            "first snapshot not taken at exit")
    original = [row["script"] for row in before["tasks"] if row["id"] == start["task"]]
    restored = [row["script"] for row in after["tasks"] if row["id"] == start["task"]]
    require(len(original)==1 and original == restored, "entry task changed after restart")
    delta = after["ticks"]-before["ticks"]
    require(delta > 0 and event["exit_updates"][-1:] == [delta] and delta == event["updates"],
            "restart update count differs from saved clock")
    require(after["instructions"] > before["instructions"], "no additional script instructions recorded")
    return {"ticks_before":before["ticks"],"ticks_after":after["ticks"],"updates_to_save":delta,
            "instruction_delta":after["instructions"]-before["instructions"]}


def observe(archive, engine, profile, trace, snapshot=None, second_trace=None, second_snapshot=None):
    """Private result for one profile. Always keep original files read-only."""
    folder = "BW120" if profile == "bw120" else "CreatureIsle"
    program = _source(archive, folder + "/Challenge.chl")
    engine = engine.resolve(strict=True)
    require(bool(second_trace) == bool(second_snapshot) and (not second_trace or snapshot),
            "restart requires both snapshots and a second log")
    with trace.open("rb") as stream:
        event = parse(stream, profile)
    with tempfile.TemporaryDirectory() as work:
        directory = Path(work)

        def run(action, *args):
            response = subprocess.run([engine, action, profile, *args], input=program, capture_output=True,
                                      timeout=9, cwd=directory)
            require(not response.returncode, response.stderr.decode("utf-8","replace")[:500])
            result = json.loads(response.stdout)
            require(result["profile"] == profile and result["executed"] is False, "wrong reader mode")
            return result

        def inspect(path, label):
            require(path.is_file() and not path.is_symlink(), "select an ordinary copy of a lab script save")
            with path.open("rb") as feed:
                blob = feed.read((16 << 20)+1)
            require(0 < len(blob) <= 16 << 20, "script state size")
            (directory/label).write_bytes(blob)
            result = run("inspect-save", label)
            result["sha256"] = hashlib.sha256(blob).hexdigest()
            return result

        names = run("lookup", event["entry"])["matching_ids"]
        require(len(names)==1, "entry not unique in program")
        script = names[0]
        (directory/"entries.tsv").write_text(f"external {script}\n", encoding="ascii")
        static = run("classify", "entries.tsv")
        sources = run("dependencies", "entries.tsv")["sources"]
        require(sources["external"]["reachable"] == static["entry_sources"]["external"]["reachable"]
                and sources["autorun"]["reachable"] == static["static_call_graph_from_autorun_including_roots"],
                "inconsistent entry scopes")
        for scope in sources.values():
            require(sum(item["sites"] for item in scope["unbound"]) == scope["sites"]
                    and all(item["reason"] == "no_verified_binding"
                            and str(item["id"]) in static["native_sites_by_id"] for item in scope["unbound"]),
                    "unaccounted native site")
        output = {"profile":profile, "executed_by_reader":False, "entry_script":script,
                  "reader_sha256":hashlib.sha256(engine.read_bytes()).hexdigest(),
                  "static_dependencies":{key:sources[key] for key in ("autorun","external","combined")},
                  "program_sha256":hashlib.sha256(program).hexdigest(),
                  "first_run":{key:value for key,value in event.items() if key not in ("entry","_identity")},
                  "static_external_reachable":static["entry_sources"]["external"]["reachable"],
                  "static_autorun_reachable":static["static_call_graph_from_autorun_including_roots"]}
        if snapshot:
            first = inspect(snapshot,"first.sav")
            output["initial_save"] = confirm(event,script,first)
            output["initial_save"]["sha256"] = first["sha256"]
            if second_trace:
                with second_trace.open("rb") as stream:
                    later = parse(stream,profile,resume=True)
                second = inspect(second_snapshot,"second.sav")
                output["restart"] = resume_check(later,event,first,second)
                output["restart"]["sha256"] = second["sha256"]
                output["second_run"] = {key:value for key,value in later.items() if key != "_identity"}
        return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("profile", choices=DIRECTORIES)
    parser.add_argument("trace", type=Path)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--second-trace", type=Path)
    parser.add_argument("--second-snapshot", type=Path)
    try:
        print(json.dumps(observe(**vars(parser.parse_args())), indent=2))
    except (ValueError, KeyError, OSError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        parser.error(str(exc))
