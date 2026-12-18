"""Replay both sides of the BW 042 hand transition on disposable local saves."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.check_listener_upgrade import walk
from tools.check_live_session import client, journal, require


def verify(old, new, world):
    with tempfile.TemporaryDirectory(prefix="Mână ") as name:
        slot = Path(name).resolve() / "native.bwslot"
        previous = slot.with_suffix(".bwslot.previous")
        op = ("open", "bw120", 510, world, slot)
        with client(old) as command:
            command(*op)
            walk(command, 0, 580)
            command("intro", 580, 1601)
            walk(command, 580, 668)
            partial = command("save")
            command("step", 668, 1)
            terminal = command("save")
            require(terminal["state"]["stop"] == "intro_hand_model_required"
                    and terminal["state"]["instructions"] == 90241, "expected the 042 stop")
        raw, prefix = slot.read_bytes(), previous.read_bytes()
        with client(new) as command:
            opened = command(*op)
            s = opened["state"]
            require(opened.get("upgraded") and opened["dirty"] and not s["ended"] and
                    s["turns"] == 669 and s["intro_hand"]["elapsed_ms"] == 0 and
                    s["intro_hand"]["id"] == 2 and s["sounds"][-1] == [669,18,152,5,0,0,0,0],
                    "wrong pickup boundary")
            require(slot.read_bytes() == raw and previous.read_bytes() == prefix, "open modified a generation")
            earlier = command("previous")
            require(earlier["state"] == partial["state"] and earlier["hash"] == partial["hash"]
                    and not earlier.get("upgraded"), "the previous turn was advanced")
            require(command("step", 668, 1)["hash"] == opened["hash"], "partial replay diverged")
            require(command("load") == opened, "could not return to migrated result")
            for index in (-2, -3):
                lines = raw.splitlines(keepends=True)
                lines[index] = lines[index].split()[0] + b" " + b"0"*64 + b"\n"
                slot.write_bytes(journal(b"".join(lines[:-1])))
                try:
                    command(*op, error="Replay diverged.")
                    require(command("state") == opened and previous.read_bytes() == prefix,
                            "failed load damaged a generation")
                finally:
                    slot.write_bytes(raw)
            saved = command("save")
            require(saved["hash"] == opened["hash"] and not saved.get("upgraded") and
                    not saved["dirty"] and previous.read_bytes() == raw, "missing 042 rollback")
        with client(old) as command:
            require(command("restore", *op[1:]) == dict(terminal, dirty=True), "042 rollback failed")
        results = []
        turn = 669
        for stop, clip, ms in [(684,2,33),(692,2,765),(700,1,0),(718,1,2379),(724,1,2979),(725,0,0)]:
            with client(new) as command:
                require(command(*op) == saved, "new save failed")
                result = walk(command, turn, stop)
                hand = result["state"].get("intro_hand")
                require((hand["id"], hand["elapsed_ms"]) == (clip, ms) if clip else hand is None,
                        "wrong hand pose")
                saved = command("save")
                require(saved["hash"] == result["hash"], "save changed pose")
                turn = stop
                results.append([stop, clip, ms])
        with client(new) as command:
            require(command(*op) == saved, "release did not persist")
            earlier = command("previous")
            require(earlier["state"]["turns"] == 724 and
                    command("step",724,1)["hash"] == saved["hash"], "release replay diverged")
        return dict(start=669, partial=668, checkpoints=results, corrupt_rejected=2, rollback=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("old", "new", "world"):
        parser.add_argument(name, type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
