"""Verify the 027 -> 028 journal boundary with real clients and disposable slots."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.check_live_session import client, require


def exercise(old, current, world, folder, profile, entry, boundary, old_pc, new_field):
    slot = folder / (profile + ".bwslot")
    previous = slot.with_suffix(".bwslot.previous")
    args = (profile, entry, world, slot)
    timed = profile == "ci"
    last = ("frame", boundary-1, 41) if timed else ("step", boundary-1, 1)
    with client(old) as play:
        play("open", *args)
        if timed:
            for turn in range(boundary-1):
                play("frame", turn, turn*7 % 100)
        else:
            first = play("step", 0, 8)
            target = next(item for item in first["state"]["objects"] if item["selectable"] and item["interaction"])
            play("pick", 8, target["id"])
            for turn in range(9, boundary-1, 64):
                play("step", turn, min(64, boundary-1-turn))
        prefix = play("save")
        require(prefix["state"]["turns"] == boundary-1 and not prefix["state"]["ended"], "bad prefix")
        raw = slot.read_bytes()
    with client(current) as play:
        loaded = play("open", *args)
        require(loaded["state"] == prefix["state"] and loaded["hash"] == prefix["hash"]
                and not loaded["dirty"], "compatible prefix changed")
        next_turn = play(*last)
        require(next_turn["state"]["turns"] == boundary and next_turn["state"].get(new_field),
                "new behaviour missing")
    with client(old) as play:
        require(play("open", *args) == prefix, "old journal was modified")
        play(*last)
        prior = play("save")
        require(prior["state"]["ended"] and prior["state"]["pc"] == old_pc
                and previous.read_bytes() == raw, "old boundary changed")
        original = slot.read_bytes()
    with client(current) as play:
        play("open", *args, error="Replay diverged.")
        restored = play("restore", *args)
        require(restored["dirty"] and restored["hash"] == prefix["hash"]
                and play(*last) == next_turn, "previous generation did not recreate the same next turn")
        require(slot.read_bytes() == original and previous.read_bytes() == raw, "recovery wrote before confirmation")
        saved = play("save")
    with client(current) as play:
        require(play("open", *args) == saved, "new terminal state was not replayable")
    return dict(compatible_through=boundary-1, old_pc=old_pc, new_pc=saved["state"]["pc"],
                original_unchanged_before_save=True, previous_recovered=True,
                next_hash=saved["hash"], terminal_reopened=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for opt in ("old", "current", "world"):
        parser.add_argument(opt, type=Path)
    args = parser.parse_args()
    paths = [path.resolve(strict=True) for path in (args.old, args.current, args.world)]
    with TemporaryDirectory(prefix="Upgrade 027 ") as tmp:
        print(json.dumps({row[0]: exercise(*paths, Path(tmp).resolve(), *row)
                          for row in (("bw120", 510, 159, 45306, "resident_focus"),
                                      ("ci", 452, 16, 108413, "created_towns"))}))
