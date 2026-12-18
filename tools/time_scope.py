"""Paired host-update measurements with an original CHL program."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sdk.markers import PROFILES, autorun, words
from tools.property_probe import bits, verify_snapshot
from tools.start_events import parse_frames, require

X = 512.
DEPTHS = (525., 550., 575., 600.)


def program(profile, *, waits=True):
    version, _, _, position, create = PROFILES[profile]
    plain = version - 7
    dialogue, camera, speed = (120, 30, 128) if version == 7 else (114, 27, 122)
    code = []

    def emit(op, kind, value=0, mode=plain):
        code.append(words(op, mode, kind, value, len(code) + 1))

    emit(22, 1)
    emit(25, 1, 0, plain + 1)
    for service in (dialogue, camera):
        emit(5, 0, service)
        emit(3, 1)
    for i, z in enumerate(DEPTHS):
        if i >= 2:
            emit(5, 0, speed + i - 2)
        if i and waits:
            start = len(code)
            emit(2, 2, bits(.5))
            emit(21, 2)
            emit(1, 1, start)
        emit(2, 1, 1)
        emit(2, 1)
        for v in (X, z):
            emit(2, 2, bits(v))
            emit(23, 3)
        emit(2, 3)
        emit(29, 1)
        emit(5, 0, create)
        emit(5, 0, position)
        for _ in range(3):
            emit(3, 3)
    emit(5, 0, camera + 1)
    emit(5, 0, dialogue + 1)
    emit(25, 1)
    emit(20, 1, len(code) + 2, plain + 1)
    code[0] = words(22, plain, 1, len(code), 1)
    emit(27, 1)
    emit(0, 0, 0, 0)
    return autorun(version, b"".join(code)), len(code)


def verify(profile, directory, engine, level):
    import subprocess
    data, size = program(profile)
    result = subprocess.run([engine, "probe-level", profile, "auto", level, "--session=0000,dialogue,waits"],
                            input=data, capture_output=True, timeout=9, check=True)
    state = json.loads(result.stdout)
    require(state["completed"] and state["speed_events"] == ["begin", "end"]
            and not state["speed_owner"] and not state["camera_owner"] and not state["dialogue_owner"]
            and not state["clock_advanced"] and not state["world_loaded"], "incomplete probe")
    expected = [2]
    for delay in state["wait_updates"]:
        expected.append(expected[-1] + delay)
    with (directory/"first.log").open("rb") as stream:
        event, frames = parse_frames(stream, profile)
    require(list(frames) == expected and len(frames) == len(DEPTHS), "host timeline changed")
    coordinates = []
    for index, (z, batch) in enumerate(zip(DEPTHS, frames.values())):
        if index == 0:
            require(batch[:2] == [("PUSH", 1, 6)]*2, "dialogue or camera refused")
            batch = batch[2:]
        require(len(batch) == 10 and batch[:5] == [("POP", n) for n in (bits(z), 0, bits(X), 0, 1)],
                "point components or order differ")
        require(batch[5][0] == "PUSH" and batch[5][2] == 4 and batch[5][1]
                and batch[6] == ("POP", batch[5][1]), "incorrect marker handle")
        for value in batch[7:]:
            require(value[0] == "PUSH" and value[2] == 3, "missing coordinate")
            coordinates.append(value[1])
    require(state["position_words"] == coordinates and state["instructions"] == size+4*(expected[-1]-2),
            "coordinate or instruction counts differ")
    verify_snapshot(profile, directory, engine, data, event, state["instructions"], 1)
    return dict(profile=profile, updates=expected, instructions=state["instructions"],
                coordinate_words=len(coordinates), wall_time_measured=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("directory", type=Path)
    parser.add_argument("engine", type=Path)
    parser.add_argument("level", type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
