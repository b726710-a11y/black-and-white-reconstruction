"""Original CHL controls for influence queries across a cold start."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sdk.markers import PROFILES, autorun, words
from tools.property_probe import bits, snapshot
from tools.start_events import parse_frames, require

CENTER = (512., 0., 512.)
OFFSETS = (0., 15., 32.)
RADIUS = 30.
DELAY = 18.


def program(profile):
    version, _, _, _, create = PROFILES[profile]
    plain = version - 7
    influence = 60 if version == 7 else 57
    code = []

    def emit(op, kind, operand=0, mode=plain):
        code.append(words(op, mode, kind, operand, len(code) + 1))

    def point(dx):
        for v in (CENTER[0] + dx, CENTER[1], CENTER[2]):
            emit(2, 2, bits(v))
            emit(23, 3)

    def sample():
        for raw in (0, 1):
            for dx in OFFSETS:
                emit(2, 2, bits(1.))
                emit(2, 6, raw)
                point(dx)
                emit(5, 0, influence + 2)
                emit(3, 2)

    emit(22, 1)
    emit(25, 1, 0, plain + 1)
    sample()
    emit(2, 1, 1)
    emit(2, 1)
    point(0)
    emit(5, 0, create)
    emit(2, 2, bits(RADIUS))
    emit(2, 1)
    emit(2, 1)
    emit(5, 0, influence)
    emit(3, 2)
    sample()
    emit(25, 1, 0, plain + 1)
    sample()
    wait = len(code)
    emit(2, 2, bits(DELAY))
    emit(21, 2)
    emit(1, 1, wait)
    sample()
    emit(25, 1)
    emit(20, 1, len(code) + 2, plain + 1)
    code[0] = words(22, plain, 1, len(code), 1)
    emit(27, 1)
    emit(0, 0, 0, 0)
    return autorun(version, b"".join(code)), len(code)


def fixture(profile, timer):
    """Generate an independent empty-stack sleeper. No reference file is read."""
    data, size = program(profile)
    prefix = data if profile=="bw120" else data[:-(12+len(b"slot\0"))]
    slots = words(0) if profile=="bw120" else words(1,2,0)+b"slot\0"
    # Six reads, one wait loop and the four closing instructions remain.
    pc = size - (6*10 + 3 + 4)
    header = prefix + words(0,0,0) + slots + words(1,0)
    task = words(1,pc,0,0,0,1,timer,1,1) + bytes([0,0,255,255])
    return header + task + words(0,10,10,1,size-2,71,0,1,1,474)


def readings(frames, after):
    """Check all stack operations, including the marker passed back by the host."""
    require(list(frames) == [2, 3], "unexpected initial signal or duplicate")
    require(len(after) == 1, "expected exactly one signal after restart")

    def take(stream, expected):
        require(next(stream, None) == expected, "different argument order, type or value")

    def handle(stream):
        result = next(stream, None)
        require(result and result[0] == "PUSH" and result[2] == 4 and result[1],
                "missing object result")
        return result[1]

    def read(stream):
        results = []
        for raw in (0, 1):
            for dx in OFFSETS:
                for word in (bits(CENTER[2]), 0, bits(CENTER[0]+dx), raw, bits(1.)):
                    take(stream, ("POP", word))
                value = next(stream, None)
                require(value and value[0] == "PUSH" and value[2] == 2, "expected a float")
                number, = struct.unpack("<f", words(value[1]))
                require(0 <= number <= 1, "result outside probe range")
                results.append(value[1])
        return results

    stream = iter(frames[2])
    before = read(stream)
    for word in (bits(CENTER[2]), 0, bits(CENTER[0]), 0, 1):
        take(stream, ("POP", word))
    marker = handle(stream)
    for word in (0, 0, bits(RADIUS), marker):
        take(stream, ("POP", word))
    require(handle(stream) != marker, "object handles collided")
    active = read(stream)
    take(stream, None)
    require(before == [0]*6 and active[0] == bits(1.) and 0 < active[1] < active[0]
            and active[2] == 0 and active[:3] == active[3:], "unexpected response")
    for group in (frames[3], next(iter(after.values()))):
        stream = iter(group)
        require(read(stream) == active, "field changed on next update or restart")
        take(stream, None)
    return active


def verify(profile, directory, engine):
    source, size = program(profile)
    first = snapshot(profile, directory, engine, source, "first")
    require(len(first["tasks"]) == 1, "close the first session during the wait")
    task, = first["tasks"]
    require(task == dict(id=1, script=1, pc=size-67, wait=0, timer=first["ticks"]+1)
            and 3 <= first["ticks"] <= 180
            and first["instructions"] == task["pc"] + 4*(first["ticks"]-2) + 1,
            "wrong first task, timer or instruction count")
    # Predict before reading the resumed session. No log or terrain is supplied to the VM.
    call = subprocess.run([engine, "probe-wake", profile, "1", directory/"first.sav"],
                          input=source, capture_output=True, timeout=8)
    require(call.returncode == 3, "expected a stop before the first host query")
    state = json.loads(call.stdout)
    wake = state["wake_updates"]
    require(wake == 181-first["ticks"] and state["instructions"] == 4*wake+8
            and state["saved_pc"] == task["pc"] and state["snapshot_ticks"] == first["ticks"]
            and state["snapshot_instructions"] == first["instructions"]
            and state["stop"]["reason"] == "unbound_sys" and state["stop"]["pc"] == task["pc"]+11
            and state["stop"]["operand"] == (62 if profile == "bw120" else 59)
            and state["stack"] == [[2,bits(1.)],[6,0],[3,bits(512.)],[3,0],[3,bits(512.)]]
            and not state["world_loaded"] and not state["scheduler_advanced"], "wrong wake prediction")
    with (directory/"first.log").open("rb") as stream:
        start, frames = parse_frames(stream, profile)
    with (directory/"second.log").open("rb") as stream:
        event, after = parse_frames(stream, profile, resume=True)
    require(start["_identity"] and start["_identity"] == event["_identity"]
            and start["updates"] == first["ticks"] and list(after) == [wake],
            "reopened a different profile or update")
    active = readings(frames, after)
    last = snapshot(profile, directory, engine, source, "second")
    require(last["tasks"] == [] and first["highest_task"] == last["highest_task"] == 1
            and last["ticks"] == first["ticks"] + event["updates"]
            and last["instructions"] == first["instructions"]+4*wake+size-task["pc"]-4,
            "task or counter mismatch at second exit")
    return dict(profile=profile, saved_tick=first["ticks"], wake_updates=wake,
                observed_update=next(iter(after)), response_bits=active, final_count=last["instructions"],
                world_loaded=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("directory", type=Path)
    parser.add_argument("engine", type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
