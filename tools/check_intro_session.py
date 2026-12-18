"""Resume the private BW intro with a nominal mixer and compare exact journals."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.check_listener_upgrade import walk
from tools.check_live_session import client, journal, require
from tools.check_sea_audio import position


def verify(binary, world):
    with tempfile.TemporaryDirectory(prefix="Intro ") as tmp:
        folder = Path(tmp).resolve()
        slot = folder / "film.bwslot"
        previous = slot.with_suffix(".bwslot.previous")
        fresh = folder / "continuous.bwslot"
        op = ("open", "bw120", 510, world, slot)

        def start(play, path):
            play(*op[:-1], path)
            play("intro", 0, 1, error="No pending BW intro.")
            walk(play, 0, 400)
            for t in range(401, 607):
                lines = ((401, 86962), (474, 100479), (529, 78898), (565, 73458))
                voice = sum(position(t, at, size) for at, size in lines if t > at)
                extra = position(t, 489, 71423) if t > 489 else 0
                state = play("mix", t - 1, 0, 32000, voice, extra)["state"]
            require(state["intro"] == {"id": 1, "tick": 606, "pending": True}
                    and state["film_frame"] == 0 and state["pc"] == 46057
                    and state["intro_music"] == [8, 54], "intro request or clock differs")

        with client(binary) as play:
            start(play, slot)
            begin = play("save")
            play("intro", 606, 820)
            mid = play("save")
            require(mid["state"]["film_frame"] == 820 and play("intro", 606, 820) == mid,
                    "same frame changed a clean slot")
            play("intro", 605, 900, error="Stale turn.")
            for frame in (819, 1602):
                play("intro", 606, frame, error="Invalid BW intro position.")
            play("step", 606, 1, error="BW intro is playing.")
            play("mix", 606, 0, 32000, 0, 0, error="BW intro is playing.")
            require(play("state") == mid, "bad command changed pending state")
        original = slot.read_bytes()
        backup = previous.read_bytes()
        require(original.startswith(b"BW-PLAY-6 ") and len(original.splitlines()) == 608,
                "unexpected save schema or turn count")
        with client(binary) as play:
            require(play(*op) == mid and play("previous") == dict(begin, dirty=True)
                    and play("load") == mid, "lost a movie generation")
            for row, frame, error in ((1, 1, "No pending BW intro."), (-2, 821, "Replay diverged."),
                                      (-2, 1602, "Invalid BW intro position.")):
                lines = original.splitlines(keepends=True)
                payload, _, digest = lines[row].partition(b" ")
                lines[row] = payload.rsplit(b",", 1)[0] + b"," + str(frame).encode() + b" " + digest
                slot.write_bytes(journal(b"".join(lines[:-1])))
                try:
                    play(*op, error=error)
                    require(play("state") == mid and previous.read_bytes() == backup,
                            "failed load damaged a generation")
                finally:
                    slot.write_bytes(original)
        with client(binary) as play:
            require(play(*op) == mid, "could not resume the saved movie")
            play("intro", 606, 1600)
            play("intro", 606, 1601)
            final = play("save")
            play("intro", 606, 1601, error="No pending BW intro.")
            state = final["state"]
            require(not state["intro"]["pending"] and state["turns"] == state["tick"] == 606
                    and state["film_frame"] == 1601 and state["pc"] == 46150
                    and state["stop"] == "unverified_special" and state["operand"] == 326,
                    "movie completion left the wrong dispatch")
            require(play(*op) == final and previous.read_bytes() == original, "lost the final slot")
        with client(binary) as play:
            start(play, fresh)
            play("intro", 606, 1601)
            require(play("save") == final and fresh.read_bytes() == slot.read_bytes(),
                    "completion differs after reload")
        edited = shutil.copytree(world, folder / "modified", symlinks=True)
        with client(binary) as play:
            for name, kind in (("intro.ogv", "video"), ("audio/music/54.wav", "music")):
                path = edited / name
                require(not path.is_symlink(), "linked media input")
                with path.open("r+b") as output:
                    byte = output.read(1)[0]
                    output.seek(0)
                    output.write(bytes([byte ^ 1]))
                play(*op[:3], edited, slot, error=f"Unverified BW intro {kind}.")
                path.unlink()
                if sys.platform != "win32":
                    path.symlink_to(world.resolve() / name)
                    play(*op[:3], edited, slot, error="Missing or linked session input.")
                    path.unlink()
                shutil.copyfile(world / name, path)
        return dict(tick=606, frames=[0, 820, 1600, 1601], pc=state["pc"], instructions=state["instructions"],
                    rejected_commands=7, invalid_slots=3, changed_media=2, previous=True, continuous=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("world", type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
