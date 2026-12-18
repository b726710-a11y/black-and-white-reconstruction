"""Exercise a native live_main build on prepared private inputs and disposable slots."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
import tempfile
from threading import Timer


def require(condition, message):
    if not condition:
        raise ValueError(message)


@contextmanager
def client(program):
    """Keep clients alive across interleaved writes. Bound reads on both platforms."""
    with subprocess.Popen([program], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, encoding="utf-8") as process:
        deadline = Timer(15, process.kill)
        deadline.start()

        def send(*fields, error=None):
            values = list(map(str, fields))
            require(not any(c in value for value in values for c in "\t\r\n\0"),
                    "invalid command field")
            process.stdin.write("\t".join(values) + "\n")
            process.stdin.flush()
            line = process.stdout.readline()
            require(line, "live process stopped or timed out")
            result = json.loads(line)
            if error is not None:
                require(result.get("ok") is False and result.get("error") == error,
                        f"expected {error!r} from {fields[0]}, got {result.get('error')!r}")
            else:
                require(result.get("ok") is True, f"{fields[0]} failed: {result.get('error')}")
            return result

        try:
            yield send
            require(send("close").get("closed") is True, "session did not close")
            process.stdin.close()
            require(process.wait(timeout=5) == 0, "live process failed")
        finally:
            deadline.cancel()
            if process.poll() is None:
                process.kill()


def same(actual, reference, dirty):
    require(actual["state"] == reference["state"] and actual["hash"] == reference["hash"]
            and actual["dirty"] is dirty, "session state, digest or save flag diverged")


def journal(body):
    return body + b"END " + sha256(body).hexdigest().encode("ascii") + b"\n"


def exercise(program, world, folder, profile, entry):
    slot = folder / f"{profile}.bwslot"
    previous = slot.with_suffix(".bwslot.previous")
    control = folder / f"control-{profile}.bwslot"
    inputs = (profile, entry, world)
    timed = profile == "ci" and (world / "ci.display.ms").is_file()

    def step(play, turn, count):
        if not timed:
            return play("step", turn, count)
        for tick in range(turn, turn+count):
            result = play("frame", tick, (tick*31+7) % 100)
        return result

    # Derive the target from this VM, never assume a particular instance ID.
    # The uncalibrated CI opening can reach the flowers on turn 7 but requires
    # an external random state on turn 8. Keep that boundary explicit.
    with client(program) as play:
        initial = play("open", *inputs, control)
        calibrated = initial["state"]["calibrated"]
        require(calibrated == (profile == "ci" and (world / "ci.opening.tsv").is_file()),
                "unexpected calibration mode")
        start = 8 if profile == "bw120" else (7 if calibrated else 5)
        before = step(play, 0, start)
        if profile == "bw120":
            target = next((o for o in before["state"]["objects"]
                           if o["selectable"] and o["interaction"]), None)
            require(target is not None, "missing interactive BW object")
            action = ("pick", start, target["id"])
        else:
            action = ("frame", start, (start*31+7)%100) if timed else ("step", start, 1)
        middle = play(*action)
        after = step(play, start + 1, 1)
        state = after["state"]
        require(state["profile"] == profile and state["entry"] == str(entry)
                and state["turns"] == start + 2 and not state["ended"]
                and before["state"]["instructions"] < middle["state"]["instructions"] < state["instructions"],
                "expected two live dispatches and a running interpreter")
        if profile == "bw120":
            require(state["last_pick"] == target["id"] and
                    middle["state"]["clears"] == before["state"]["clears"] + 1,
                    "pick was not consumed by BW")
        else:
            flowers = {o["id"] for o in state["objects"] if o["type"] == 48 and o["subtype"] == 2}
            require(len(flowers) == 3, "missing or duplicate CI flower IDs after dispatch")
        same(play("save"), after, False)
    final = control.read_bytes()

    with client(program) as play:
        play("open", *inputs, slot)
        same(step(play, 0, start), before, True)
        same(play("save"), before, False)
        first = slot.read_bytes()
        with client(program) as other:
            same(other("open", *inputs, slot), before, False)
            step(other, start, 2)
            same(play(*action), middle, True)
            play(*action, error="Stale turn.")
            same(play("save"), middle, False)
            saved = slot.read_bytes()
            other("save", error="slot changed")
            require(slot.read_bytes() == saved and previous.read_bytes() == first,
                    "stale process damaged a generation")
            same(other("load"), middle, False)

    # No process from the first save remains. Replaying only the journal must
    # produce the exact next state and the same bytes as uninterrupted play.
    with client(program) as play:
        same(play("open", *inputs, slot), middle, False)
        same(step(play, start + 1, 1), after, True)
        same(play("save"), after, False)
        same(play("save"), after, False)
    require(slot.read_bytes() == final and previous.read_bytes() == saved,
            "restart or redundant save changed the journal or backup")

    # A valid outer checksum must not hide a different replay digest. A failed
    # open must leave both files and any previously loaded session untouched.
    header, *events, footer = final.splitlines(keepends=True)
    require(len(events) == state["turns"] and footer.startswith(b"END ") and
            journal(header + b"".join(events)) == final, "invalid saved journal")
    events[-1] = events[-1].split(b" ",1)[0] + b" " + b"0" * 64 + b"\n"
    diverged = journal(header + b"".join(events))
    with client(program) as play:
        same(play("open", *inputs, slot), after, False)
        for damaged, error in ((final[:-2] + b"!\n", "Save checksum mismatch."),
                               (diverged, "Replay diverged."), (b"", "slot size")):
            slot.write_bytes(damaged)
            play("open", *inputs, slot, error=error)
            same(play("state"), after, False)
            require(slot.read_bytes() == damaged and previous.read_bytes() == saved,
                    "failed open changed a generation")
            same(play("restore", *inputs, slot), middle, True)
            same(step(play, start + 1, 1), after, True)
            same(play("save"), after, False)
            require(slot.read_bytes() == final and previous.read_bytes() == saved,
                    "recovery replaced the valid backup or resumed a different branch")
    with client(program) as play:
        same(play("open", *inputs, slot), after, False)
        same(play("previous"), middle, True)
        same(play("load"), after, False)

    # The graphical application passes a directory. Its slot must be isolated
    # by edition and by the fingerprints of the imported data and active mod.
    automatic = folder / f"{profile}-{state['inputs']}.bwslot"
    with client(program) as play:
        same(play("open", *inputs, folder), initial, False)
        same(step(play, 0, start), before, True)
        same(play("save"), before, False)
        same(play("restart"), initial, True)
        require(automatic.read_bytes() == first, "restart overwrote the automatic slot")
        same(play("load"), before, False)

    return dict(entry=entry, inputs=state["inputs"], calibrated=calibrated,
                turns=state["turns"], action=action[0], objects=len(state["objects"]),
                instructions=state["instructions"], saved=sha256(final).hexdigest(),
                restart_exact=True, stale_write_rejected=True, recovery_exact=True,
                replay_divergence_rejected=True, automatic_slot=True)


def verify(program, world):
    program, world = (path.resolve(strict=True) for path in (program, world))
    require(program.is_file() and world.is_dir(), "expected a CLI executable and a prepared world")
    with tempfile.TemporaryDirectory(prefix="Sesiune fără instalare ") as temporary:
        folder = Path(temporary).resolve() / "Salvări temporare"
        profiles = {key: exercise(program, world, folder, key, entry)
                    for key, entry in (("bw120", 510), ("ci", 452))}
    return dict(platform=platform.system(), executable=sha256(program.read_bytes()).hexdigest(),
                profiles=profiles)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("world", type=Path)
    try:
        print(json.dumps(verify(**vars(parser.parse_args()))))
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as error:
        parser.error(str(error))
