"""Upgrade a completed 041 movie. A partial seek must remain a partial seek."""
from pathlib import Path
import argparse
import json
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.check_listener_upgrade import walk
from tools.check_live_session import client, journal, require


def verify(old, new, world):
    with tempfile.TemporaryDirectory(prefix="Cinema ") as name:
        slot = Path(name).resolve() / "native.bwslot"
        previous = slot.with_suffix(".bwslot.previous")
        op = ("open", "bw120", 510, world, slot)
        with client(old) as command:
            command(*op)
            walk(command, 0, 580)
            command("intro", 580, 820)
            partial = command("save")
            command("intro", 580, 1601)
            terminal = command("save")
            require(terminal["state"]["pc"] == 46150 and terminal["state"]["stop"] == "unverified_special",
                    "expected the 041 special request")
        raw, prefix = slot.read_bytes(), previous.read_bytes()
        with client(new) as command:
            opened = command(*op)
            s = opened["state"]
            require(opened.get("upgraded") and opened["dirty"] and not s["ended"] and
                    s["turns"] == 580 and s["film_frame"] == 1601 and s["intro_effect"]["elapsed_ms"] == 0
                    and s["intro_effect"]["driver"] == 1, "wrong upgraded effect boundary")
            require(slot.read_bytes() == raw and previous.read_bytes() == prefix, "open modified a generation")
            earlier = command("previous")
            require(earlier["state"] == partial["state"] and earlier["hash"] == partial["hash"]
                    and not earlier.get("upgraded"), "a partial seek was advanced")
            require(command("intro", 580, 1601)["hash"] == opened["hash"], "partial seek diverged")
            require(command("load") == opened, "could not return to migrated result")
        for index in (-2, -3):
            lines = raw.splitlines(keepends=True)
            lines[index] = lines[index].split()[0] + b" " + b"0"*64 + b"\n"
            with client(new) as command:
                command(*op)
                slot.write_bytes(journal(b"".join(lines[:-1])))
                try:
                    command(*op, error="Replay diverged.")
                    require(command("state") == opened and previous.read_bytes() == prefix,
                            "failed load damaged a generation")
                finally:
                    slot.write_bytes(raw)
        with client(new) as command:
            require(command(*op) == opened, "migrated replay diverged")
            saved = command("save")
            require(saved["hash"] == opened["hash"] and not saved.get("upgraded") and
                    not saved["dirty"] and previous.read_bytes() == raw, "missing 041 rollback")
        with client(old) as command:
            require(command("restore", *op[1:]) == dict(terminal, dirty=True), "041 rollback failed")
        with client(new) as command:
            require(command(*op) == saved, "new save failed")
            next_state = command("step", 580, 22)["state"]
            require(next_state["turns"] == 602 and next_state["intro_effect"]["elapsed_ms"] == 2200,
                    "effect did not continue")
        return dict(start=580, partial=820, through=602, corrupt_rejected=2, rollback=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("old", "new", "world"):
        parser.add_argument(name, type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
