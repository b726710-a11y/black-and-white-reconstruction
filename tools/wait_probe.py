"""Original lab programs measuring CHL waits and task activation in host updates."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sdk.markers import PROFILES, words
from tools.property_probe import bits, snapshot, verify_snapshot
from tools.start_events import parse_frames, require

# Include binary32 values below, at and above suspected boundaries.
DELAYS = (0., .001, .01, .049, .05, .099, .1, .101, .15, .19, .2, .25, .3, .5, .75, 1., 1.25, 2.)
OFFSET = (.7, .9, .09999999, .10000001, .29999998, .30000004, .6, .4, .11, .31)
CASES = {"paired": ((1, 2), (DELAYS, DELAYS)),
         "pending": ((1,), (("start", .3, .5, "call", 2., .2), (1.5, 2.) * 5, (2., 1.5) * 4)),
         "calls": ((1,), (("start", .3, .5, "call", .4), (.3, .5, .5, .5), (.3, .2))),
         "long": ((1,), (("start", .3, .5, "call", 1.5, .2), (.3, .5, .5, .5), (.3, .2))),
         "shift": ((1,), (("start", .3, .5, "call", 2., .2), (.3, .5, .5, .5), (.6, .4))),
         "restart": ((2, 1), ((1.5, 2.) * 6, (2., 1.5) * 6)),
         "initial": ((1, 2), ((.1, .1, .2, .2, 1., .01, .1), (1., 1., .01, .1, .1, .2, .2))),
         "offset": ((2, 1), (OFFSET, tuple(reversed(OFFSET))))}
CASES["continuous"] = CASES["pending"]  # byte-identical control without the process restart


def program(profile, case, *, signals=False, cursors=None):
    version, prop, query, _, create = PROFILES[profile]
    plain = version - 7
    order, waits = CASES[case]
    code = []
    table = bytearray()

    def emit(op, kind, value=0, flags=plain):
        code.append(words(op, flags, kind, value, len(code)+1))

    for track in range(1, len(waits)+1):
        pc = len(code)
        table += f"Track{track}\0clock.txt\0".encode() + words(1,0,0,pc,0,track)
        emit(22, 1)
        emit(25, 1, 0, plain+1)
        for i, duration in enumerate((None, *waits[track-1])):
            if duration == "start":
                emit(24, 1, 2, plain+1)
            elif duration == "call":
                # The suspended parent's PC points at CALL itself.
                if cursors is not None:
                    cursors[len(code)] = (track, i, 3)
                emit(24, 1, 3)
            elif duration is not None:
                start = len(code)
                if cursors is not None:
                    cursors[start] = (track, i, 0)
                emit(2, 2, bits(duration))
                emit(21, 2)
                emit(1, 1, start)
            if signals:
                # The standalone reader receives no SYS or game identifiers.
                emit(2, 1, i)
                emit(3, 1)
                continue
            # Distinct positions let the trace identify track and event.
            emit(2, 1, prop)
            emit(2, 1, 1)
            emit(2, 1)
            for coordinate in (500. + 64*track+i, 0., 512.):
                emit(2, 2, bits(coordinate))
                emit(23, 3)
            emit(5, 0, create)
            emit(5, 0, query)
            emit(3, 2)
        emit(25, 1)
        emit(20, 1, len(code)+2, plain+1)
        code[pc] = words(22, plain, 1, len(code), pc+1)
        emit(27, 1)
        emit(0, 0, 0, 0)
    data = b"LHVM" + words(version, 0, len(code)) + b"".join(code)
    data += words(len(order), *order, len(waits)) + table + words(0)
    if version == 8:
        data += words(0) + bytes(4096) + words(1, 2, 0) + b"slot\0"
    return data, len(code)


def timeline(profile, case, frames):
    """Match all signals before comparing any prediction. POP arguments identify a signal."""
    prop = PROFILES[profile][1]
    expected = {bits(500.+64*track+i): (track, i)
                for track, waits in enumerate(CASES[case][1], 1)
                for i in range(len(waits)+1)}
    events = []
    first = min(frames)
    for tick, stack in frames.items():
        # Handles may be reused at the next update. They are never stable IDs.
        seen = set()
        require(len(stack) % 9 == 0, "partial wait signal")
        for start in range(0, len(stack), 9):
            group = stack[start:start+9]
            word = group[2][1]
            require(word in expected, "unknown or repeated wait signal")
            track, step = expected.pop(word)
            handle = group[5][1]
            result = group[8][1]
            require(handle and handle not in seen and group == [
                ("POP", bits(512.)), ("POP", 0), ("POP", word), ("POP", 0), ("POP", 1),
                ("PUSH", handle, 4), ("POP", handle), ("POP", prop), ("PUSH", result, 2)],
                "unexpected signal operand, tag or handle")
            value = struct.unpack("<f", words(result))[0]
            require(abs(value - (500.+64*track+step)) <= 1/1024, "inconsistent marker value")
            seen.add(handle)
            events.append([tick-first, track, step])
    require(not expected, "missing wait signal")
    return events


def check_restart(profile, before, after, origin, entries, first, last, case="restart"):
    """Validate every pending task and the final idle state across a cold restart."""
    task_count = len(CASES[case][1])
    for state, ticks in ((first, before), (last, before+after)):
        require(state["profile"] == profile and state["executed"] is False
                and state["program_prefix_matched"] is True and state["highest_task"] == task_count
                and state["globals"] == int(profile == "ci") and state["ticks"] == ticks,
                "mismatched restart snapshot")
    _, size = program(profile, case)
    order, waits = CASES[case]
    if case == "pending":
        tracks = [[origin+t for t, script, _ in entries if script == track] for track in (1, 2, 3)]
        parent = tracks[0]
        require(parent[3] < before < parent[4], "caller not suspended during exit")
        # Two prologue operations, four markers, START and two wait loops.
        pc = 2+4*12+1+2*3
        tasks = [dict(id=1, script=1, pc=pc, wait=3, timer=before-parent[3]+2)]
        partial = pc+2+4*(parent[3]-origin)
        base = 6+12*len(parent)+3*(len(parent)-3)+2
        for track in (2, 3):
            times = tracks[track-1]
            previous = [tick for tick in times if tick <= before]
            require(2 <= len(previous) < len(times), "exit while both children are sleeping")
            pc = 2+12*len(previous)+3*(len(previous)-1)
            tasks.append(dict(id=track, script=track, pc=base+pc, wait=0, timer=before-previous[-1]+2))
            partial += pc+4*(before-times[0]+1)
            base += 6+12*len(times)+3*(len(times)-1)
        require(first["tasks"] == tasks and first["instructions"] == partial,
                "mismatched parent dependency, child timing or execution count")
        span = sum(t[-1]-t[0] for t in tracks) - (parent[4]-parent[3])
        require(last["tasks"] == [] and last["instructions"] == size+4*span+1,
                "unfinished parent, child or counter mismatch")
        return
    tasks = []
    partial = 8*(before-origin+1)
    total = size
    for task, track in enumerate(order, 1):
        track_times = [origin+t for t, script, _ in entries if script == track]
        previous = [tick for tick in track_times if tick <= before]
        n = len(previous)
        require(2 <= n <= len(waits[track-1]), "exit while both tracks are waiting after their second signal")
        # Per track: two prologue instructions, twelve per signal, three per completed wait.
        pc = 2+12*n+3*(n-1)
        partial += pc
        total += 4*(track_times[-1]-origin)
        tasks.append(dict(id=task, script=track, pc=(track-1)*(size//2)+pc, wait=0,
                          timer=before-previous[-1]+2))
    require(first["tasks"] == tasks and first["instructions"] == partial,
            "unexpected pending tasks, timers or instruction counter")
    require(last["tasks"] == [] and last["instructions"] == total,
            "incomplete or duplicated execution after restore")


def predict_suffix(profile, case, state, scheduler):
    """Translate only known suspended PCs. No log or later snapshot is an input."""
    cursors = {}
    program(profile, case, cursors=cursors)
    count = len(CASES[case][1])
    require(case in ("restart", "pending") and state["profile"] == profile
            and state["program_prefix_matched"] is True and state["executed"] is False
            and state["highest_task"] == count and len(state["tasks"]) == count,
            "expected complete suspended test state")
    args = [*scheduler, profile, "--wait-continue"]
    for rank, task in enumerate(state["tasks"], 1):
        require(task["id"] == rank and task["pc"] in cursors, "unknown suspended instruction")
        track, index, wait = cursors[task["pc"]]
        require((task["script"], task["wait"]) == (track, wait), "wrong suspended script or child")
        args.extend(map(str, (track, index, wait, task["timer"])))
    result = subprocess.run(args, input=program(profile, case, signals=True)[0],
                            stdout=subprocess.PIPE, timeout=15, check=True)
    return json.loads(result.stdout)


def verify(profile, case, directory, engine, scheduler):
    source, size = program(profile, case)
    if case in ("restart", "pending"):
        first = snapshot(profile, directory, engine, source, "first")
        prediction = predict_suffix(profile, case, first, scheduler)
    with (directory/"first.log").open("rb") as log:
        event, frames = parse_frames(log, profile)
    if case in ("restart", "pending"):
        with (directory/"second.log").open("rb") as log:
            later, rest = parse_frames(log, profile, resume=True)
        require(event["_identity"] and event["_identity"] == later["_identity"],
                "different lab profiles after restore")
        frames.update({event["updates"]+tick: group for tick,group in rest.items()})
    entries = timeline(profile, case, frames)
    tracks = [[t for t, script, _ in entries if script == track]
              for track in range(1, len(CASES[case][1])+1)]
    spans = sum(t[-1]-t[0] for t in tracks)
    # For these synthetic programs only, the snapshot includes four further instructions
    # per waiting update per track. Do not assign arbitrary instructions a cost.
    if case in ("restart", "pending"):
        last = snapshot(profile, directory, engine, source, "second")
        check_restart(profile, event["updates"], later["updates"], min(frames), entries, first, last, case)
        cut = first["ticks"] - min(frames)
        suffix = [[tick-cut, track, step] for tick,track,step in entries if tick > cut]
        require(suffix and prediction == {"profile":profile, "unit":"host-update", "events":suffix},
                "predicted continuation differs from the reopened session")
    elif case in ("calls", "long", "shift", "continuous"):
        # A suspended caller spends these updates waiting for a task, without
        # testing SLEEP. The three call fixtures have exactly one synchronous child.
        blocked = tracks[0][4] - tracks[0][3]
        verify_snapshot(profile, directory, engine, source, event, size + 4*(spans-blocked) + 1, 3)
    else:
        verify_snapshot(profile, directory, engine, source, event, size + 4*spans, 2)
    result = subprocess.run([*scheduler, profile, "--wait-plan"], input=program(profile, case, signals=True)[0],
                            stdout=subprocess.PIPE, timeout=15, check=True)
    actual = json.loads(result.stdout)
    if actual != {"profile":profile, "unit":"host-update", "events":entries}:
        plan = actual.get("events") if isinstance(actual, dict) else None
        if isinstance(plan, list):
            for index, (expected, predicted) in enumerate(zip(entries, plan), 1):
                if expected != predicted:
                    raise ValueError(f"{profile} {case} signal {index}, observed {expected}, plan {predicted}")
        raise ValueError(f"{profile} {case} mismatched plan header or event count")
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--bw120", type=Path, required=True)
    parser.add_argument("--ci", type=Path, required=True)
    parser.add_argument("--control-bw120", type=Path)
    parser.add_argument("--control-ci", type=Path)
    args = parser.parse_args()
    if args.control_bw120 or args.control_ci:
        if args.case != "pending" or not (args.control_bw120 and args.control_ci):
            parser.error("paired controls require pending and both continuous observations")
    try:
        first = None
        for profile in PROFILES:
            entries = verify(profile, args.case, getattr(args, profile), args.engine.resolve(), [args.tasks.resolve()])
            if args.control_bw120:
                control = verify(profile, "continuous", getattr(args, "control_"+profile),
                                 args.engine.resolve(), [args.tasks.resolve()])
                require(entries == control, f"{profile} different signals after restart")
                print(profile, "cold restart matches uninterrupted execution")
            require(first is None or entries == first, "different edition timelines")
            first = entries
            print(profile, args.case, len(entries), "signals and exit snapshot verified")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
