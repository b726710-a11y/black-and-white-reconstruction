"""An original, bounded CHL autorun program and its Wine observation checks."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sdk.markers import PROFILES, autorun, queries, words
from tools.start_events import parse_probe, require

TARGETS = {"bw120": "Scripts/Quests/challenge.chl",
           "ci": "CreatureIsle/Scripts/CreatureIsles/Challenge.chl"}
SAMPLES = (512.0, 512.25, 575.875)
DEPTH = 512.0


def bits(number):
    return struct.unpack("<I", struct.pack("<f", number))[0]


def program(profile):
    """No campaign entry. Query a separate identically placed marker as a control."""
    version, prop, query, position, create = PROFILES[profile]
    mode = version - 7
    code = []

    def emit(op, kind, value=0, flags=mode):
        code.append(words(op, flags, kind, value, len(code)+1))

    def marker(x):
        emit(2, 1, 1)
        emit(2, 1, 0)
        for value in (x, 0.0, DEPTH):
            emit(2, 2, bits(value))
            emit(23, 3)
        emit(5, 0, create)

    emit(22, 1)
    emit(25, 1, 0, mode+1)
    for x in (*SAMPLES, None):
        if x is not None:
            marker(x)
            emit(5, 0, position)
            for _ in range(3):
                emit(3, 3)
        for encoding in (0, 2):
            emit(2, 1, prop)
            if x is None:
                emit(2, 4)
            else:
                marker(x)
            emit(5, encoding, query)
            emit(3, 2 if encoding == 0 else 1)
    emit(25, 1)
    emit(20, 1, len(code)+2, mode+1)
    code[0] = words(22, mode, 1, len(code), 1)
    emit(27, 1)
    emit(0, 0, 0, 0)
    return autorun(version, b"".join(code)), len(code)


def mount_probe(cmd, source, directory, profile, *, waits=None, resume=False, objects=False):
    """Called only for new scratch profiles. Do not accept a replacement script path."""
    target = TARGETS[profile]
    require((source / "game" / target).is_file(), "missing program in isolated media")
    own = directory / "marker.chl"
    if objects in ("influence", "scope"):
        from tools import influence_probe, time_scope
        require(waits is None and (not resume or objects=="influence"), "incompatible probe or restart")
        data, _ = (influence_probe if objects=="influence" else time_scope).program(profile)
    elif objects in ("towns","select","buildings","policy","scene","height"):
        from tools.town_probe import program as town_program
        require(waits is None and not resume,"level probe requires a fresh session")
        level = source/"game"/("Scripts/Land1.txt" if profile=="bw120"
                               else "CreatureIsle/Scripts/CreatureIsles/Isle01.txt")
        data,_ = town_program(profile,level,select=objects=="select",controls=objects=="buildings",
                              services=objects=="policy",scene=objects=="scene",height=objects=="height")
    elif objects:
        require(waits is None and not resume, "object probe requires a fresh session")
        from tools.object_probe import CONTROLS, program as object_program
        control = "single" if objects is True else objects
        require(control in CONTROLS, "unknown resume control")
        pauses, signal = CONTROLS[control]
        data, _ = object_program(profile,yields=pauses,signal=signal)
    elif waits is not None:
        from tools.wait_probe import program as wait_program
        data, _ = wait_program(profile, waits)
    else:
        data, _ = program(profile)
    if resume:
        require((waits in ("restart", "pending") or objects=="influence")
                and own.is_file() and not own.is_symlink(),
                "expected the restart experiment")
        with own.open("rb") as stream:
            require(stream.read(len(data)+1) == data, "different restart program")
    else:
        with own.open("xb") as out:
            out.write(data)
    at = cmd.index("--chdir")
    return cmd[:at] + ["--ro-bind", own, "/media/game/" + target] + cmd[at:]


def observations(profile, stack):
    """Match every popped argument and returned value, without guessing POP tags."""
    prop = PROFILES[profile][1]
    operations = iter(stack)
    handles = set()

    def pop(expected):
        require(next(operations, None) == ("POP", expected), "wrong input word or order")

    def push(tag):
        op = next(operations, None)
        require(op and op[0] == "PUSH" and op[2] == tag, "missing or mistyped result")
        return op[1]

    def marker(x):
        for arg in (bits(DEPTH), 0, bits(x), 0, 1):
            pop(arg)
        handle = push(4)
        require(handle and handle not in handles, "missing or reused marker handle")
        handles.add(handle)
        return handle

    def close(word, expected):
        value = struct.unpack("<f", struct.pack("<I", word))[0]
        require(abs(value - expected) <= 1/1024, "unexpected reference position")

    rows = []
    for x in (*SAMPLES, None):
        position = 0
        if x is not None:
            pop(marker(x))
            position = push(3)
            close(position, x)
            require(push(3) & 0x7f800000 != 0x7f800000, "nonfinite height")
            close(push(3), DEPTH)
        results = []
        for encoding in (0, 2):
            pop(marker(x) if x is not None else 0)
            pop(prop)
            result = push(2)
            require(result == position, f"X differs from control for encoding {encoding}")
            results.append(result)
        rows.append((x, position, *results))
    require(next(operations, None) is None, "additional stack operations")
    return rows


def verify(profile, directory, engine):
    source, count = program(profile)
    with (directory/"first.log").open("rb") as log:
        event, stack = parse_probe(log, profile)
    rows = observations(profile, stack)
    verify_snapshot(profile, directory, engine, source, event, count, 1)
    return rows


def snapshot(profile, directory, engine, source, label):
    with (directory/"marker.chl").open("rb") as stream:
        require(stream.read(len(source)+1) == source, "different marker program")
    save = directory/(label+".sav")
    with save.open("rb") as stream:
        saved = stream.read((16 << 20)+1)
    require(0 < len(saved) <= 16 << 20, "script state size")
    with (directory/(label+".sha256")).open("rb") as check:
        require(check.read(65) == hashlib.sha256(saved).hexdigest().encode(), "exit snapshot changed")
    with tempfile.TemporaryDirectory(prefix="wait-state-") as work:
        # Inspect exactly the bytes that passed the hash check, even on a racing edit.
        copy = Path(work)/"exit.sav"
        copy.write_bytes(saved)
        result = subprocess.run([engine, "inspect-save", profile, copy], input=source, timeout=6,
                                check=True, stdout=subprocess.PIPE)
        return json.loads(result.stdout)


def verify_snapshot(profile, directory, engine, source, event, count, tasks):
    state = snapshot(profile, directory, engine, source, "first")
    require(state["profile"] == profile and state["executed"] is False
            and state["program_prefix_matched"] is True and state["tasks"] == []
            and state["ticks"] == event["updates"] and state["highest_task"] == tasks
            and state["instructions"] == count and state["globals"] == int(profile == "ci"),
            "unmatched exit snapshot, program or instruction count")


def compare_reader(profile, rows, command):
    """Only recorded control positions become inputs. Never seed the host with query results."""
    identifiers = [index if x is not None else 0 for index, (x, *_) in enumerate(rows, 1)]
    with tempfile.TemporaryDirectory(prefix="marker-") as work:
        path = Path(work)/"repere țintă.tsv"
        with path.open("x", encoding="ascii") as output:
            for entity, (_, position, *_) in zip(identifiers, rows):
                if entity:
                    number = struct.unpack("<f", struct.pack("<I", position))[0]
                    output.write(f"{entity}\t{number!r}\n")
        result = subprocess.run([*command, "marker-x", profile, path.name], cwd=work,
                                input=queries(profile, identifiers), check=True, timeout=15,
                                stdout=subprocess.PIPE)
        expected = [word for _, _, a, b in rows for word in (a, b)]
        require(json.loads(result.stdout) == {"profile":profile, "type":"float32", "bits":expected},
                "independent marker query differs from the lab")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--bw120", type=Path, required=True)
    parser.add_argument("--ci", type=Path, required=True)
    parser.add_argument("--wine-reader", type=Path, help="additional Win64 check in a test prefix")
    args = parser.parse_args()
    commands = [[args.engine.resolve()]]
    if args.wine_reader:
        if not os.environ.get("WINEPREFIX"):
            parser.error("set WINEPREFIX to a dedicated scratch directory first")
        commands.append(["wine", args.wine_reader.resolve()])
    try:
        first = None
        for profile in PROFILES:
            rows = verify(profile, getattr(args, profile), args.engine.resolve())
            for command in commands:
                compare_reader(profile, rows, command)
            require(first is None or rows == first, "profile results differ")
            first = rows
            print(profile, "verified exit and", 2*len(rows), "X queries per reader")
        print("Exact float32 match on stored marker positions. No campaign or world simulation.")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
