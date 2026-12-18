"""Verify 029 to 030 on the timed BW opening, using disposable automatic slots."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.check_live_session import client, require


def exercise(old, current, world, folder, pick):
    folder.mkdir()
    args = ("bw120", 510, world, folder)
    phase = 96321 if pick else 0
    with client(old) as play:
        play("open", *args)
        opening = play("step", 0, 8)["state"]
        target = next(o["id"] for o in opening["objects"] if o["interaction"] and o["selectable"])
        play("shot", 8, target if pick else 0, phase)
        play("step", 9, 64)
        play("step", 73, 64)
        play("step", 137, 21)
        play("shot", 158, 0, phase)
        play("step", 159, 14)
        prefix = play("save")
    before = prefix["state"]
    require(before["turns"] == 173 and not before["ended"] and before["clears"] == int(pick)
            and len(before["resident_focus"]) == 4 and len(before["resident_animations"]) == 3,
            "unexpected 029 prefix")
    slot = folder / ("bw120-" + before["inputs"] + ".bwslot")
    previous = slot.with_suffix(".bwslot.previous")
    raw = slot.read_bytes()
    require(raw.startswith(b"BW-PLAY-3 bw120 510 ") and not previous.exists(), "unexpected initial slot")
    last = ("shot", 173, 0, phase)
    commands = (last, ("step", 174, 14), ("step", 188, 5), ("shot", 193, 0, phase),
                ("step", 194, 17), ("shot", 211, 0, phase))
    with client(current) as play:
        require(play("open", *args) == prefix, "029 prefix changed")
        expected = [play(*command) for command in commands]
    wake, cue, waiting, first, last_read, end = [row["state"] for row in expected]
    require([r["state"]["turns"] for r in expected]==[174,188,193,194,211,212] and
            all(not s["ended"] and not s["stop"] for s in (wake,cue,waiting,first,last_read)),
            "wrong dispatch order")
    reads = [[t,18,53,224,int(t==212)] for t in range(194,213)]
    require(first["resident_played"]==reads[:1] and last_read["resident_played"]==reads[:-1] and
            end["resident_played"]==reads, "different resident timing")
    require(wake["effects"] == before["effects"] and wake["sounds"] == before["sounds"] and
            wake["reads"] > before["reads"] and wake["camera_phase"] == phase,
            "writer wake lost input or repeated a command")
    require(cue["effects"][:-1] == wake["effects"] and cue["sounds"][:-1] == wake["sounds"] and
            cue["effects"][-1] == [188, 10, 11, .5] and cue["sounds"][-1][0:3:2] == [188, 54] and
            cue["effects"] == end["effects"] and cue["sounds"] == end["sounds"], "missing or repeated handoff")
    require(waiting["resident_animations"] == before["resident_animations"] and
            end["resident_animations"] == before["resident_animations"] + [[194, 18, 55, 229, 1]] and
            end["ended"] and end["stop"] == "unbound_sys" and end["script"] == 185 and
            end["pc"] == 45383 and end["operand"] == 458 and end["clears"] == int(pick),
            "unexpected dialogue boundary")
    with client(old) as play:
        require(play("open", *args) == prefix, "unsaved replay changed the 029 slot")
        stopped = play(*last)["state"]
        require(stopped["ended"] and stopped["turns"] == 174 and stopped["script"] == 216 and
                stopped["pc"] == 53291 and stopped["stop"] == "loop_jump", "expected the 029 boundary")
        play("save")
    terminal = slot.read_bytes()
    require(previous.read_bytes() == raw and terminal != raw, "missing 029 backup")
    with client(current) as play:
        play("open", *args, error="Replay diverged.")
        require(slot.read_bytes() == terminal and previous.read_bytes() == raw, "rejected open changed a slot")
        require(play("restore", *args) == dict(prefix, dirty=True), "failed to restore turn 173")
        for command, reference in zip(commands, expected, strict=True):
            require(play(*command) == reference, "recovery diverged after the writer wake")
        require(slot.read_bytes() == terminal and previous.read_bytes() == raw, "recovery saved prematurely")
        saved = play("save")
        require(saved == dict(expected[-1], dirty=False), "save changed the new terminal state")
    recovered = slot.read_bytes()
    require(recovered != terminal and previous.read_bytes() == raw, "valid previous generation was lost")
    with client(current) as play:
        require(play("open", *args) == saved and play("previous") == dict(prefix, dirty=True) and
                play("load") == saved, "new terminal or retained backup cannot be reopened")
    require(slot.read_bytes() == recovered and previous.read_bytes() == raw, "reopen wrote to a generation")
    return dict(compatible_through=173, rejected_at=174, previous_recovered=True,
                prefix_sha256=sha256(raw).hexdigest(), terminal_sha256=sha256(recovered).hexdigest(),
                resumed_at=wake["turns"], next_cue=cue["sounds"][-1][2], terminal_reopened=end["turns"],
                **{k: end[k] for k in ("pc", "operand", "instructions", "reads", "clears", "stop")})


def verify(old, current, world):
    require((world / "bw120.camera").is_file(), "expected a timed BW world")
    with TemporaryDirectory(prefix="Upgrade BW 030 ") as work:
        return {name: exercise(old, current, world, Path(work).resolve() / name, name == "pick")
                for name in ("idle", "pick")}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for arg in ("old", "current", "world"):
        parser.add_argument(arg, type=Path)
    options = vars(parser.parse_args())
    print(json.dumps(verify(**{k: path.resolve(strict=True) for k, path in options.items()})))
