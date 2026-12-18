"""Cross-check CI display boundaries and final HelpSystem counters in closed controls."""
import argparse
import json
import math
from pathlib import Path
import struct
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.ci_distance_probe import program as distances
from tools.ci_transition_probe import CASES, program
from tools.property_probe import snapshot
from tools.start_events import parse_frames, require
from sdk.widescreen_info import read
from tools.world_probe import run


def terminal_time(data):
    """Inactive CI display with empty message history, as in the isolated controls.

    Derive the counter location from two six-word text arrays and the
    1024-entry history array. The timer precedes nine other words in the
    save. There is no assumption about the offset of this object in a slot.
    """
    require(0 < len(data) <= 16 << 20, "invalid CI slot size")
    marker = struct.pack("<I", 1024)
    texts = struct.pack("<I", 6)
    offset = 0
    history = None
    while True:
        at = data.find(marker, offset)
        if at < 0:
            break
        offset = at + 1
        if at < 152 or data[at-152:at-148] != texts or data[at-120:at-116] != texts:
            continue
        require(history is None, "ambiguous HelpSystem history")
        history = at
    require(history is not None, "missing HelpSystem history")
    at = history
    # In this controlled profile the history is empty. Do not recover
    # arbitrary live dialogues from an inactive save.
    end = at + 4 + 1024*16
    require(end <= len(data) and not any(data[at+4:end]) and not any(data[at-92:at-52]),
            "unexpected dialogue or truncated history")
    skip, enabled, owner, raw, help_level, text, creature, tip, immersion, active, bubble, head, used = (
        struct.unpack_from("<13I", data, at-52))
    require(skip <= 1 and enabled == owner == 0 and help_level <= 3 and text <= 2 and
            creature <= 1 and tip <= 3 and immersion <= 2 and active <= 1 and
            bubble == head == used == 0, "unsupported display state")
    if raw == 0xff7fffff:  # Negative FLT_MAX marks a disabled transition.
        return None
    value, = struct.unpack_from("<f", data, at-40)
    require(math.isfinite(value) and 0 <= value and value.is_integer(),
            "invalid elapsed display time")
    return int(value)


def flags(number, frames):
    """Recover both edges from the supplied program and its ordered host calls."""
    if number == 405:
        start, off = 3, max(frames)
        require(off > start, "no retry of the completion query")
        last = off
    else:
        delay, wide, normal = CASES[number]
        start = 2 + delay
        off = start + wide
        last = off + normal - 1
    require(list(frames) == list(range(start, last + 1)), "unexpected active turns")
    on, back = [], []

    def store(track, tick, item):
        require(item in (("PUSH", 0, 6), ("PUSH", 1, 6)) and
                (not track or item[1] >= track[-1][1]), "invalid display flag")
        track.append((tick, item[1]))

    for tick, row in frames.items():
        if tick == start:
            require(row[:3] == [("PUSH", 1, 6), ("PUSH", 1, 6), ("POP", 1)],
                    "different activation")
            row = row[3:]
        if tick == off:
            if number == 405:
                require(len(row) == 3 and row[0] == ("PUSH", 1, 6) and on[-1][1] == 0,
                        "unexpected retry result")
                store(on, tick, row[0])
                row = row[1:]
            require(row[:1] == [("POP", 0)], "different reversal")
            row = row[1:]
        require(len(row) == 1, "unexpected display traffic")
        store(on if tick < off else back, tick, row[0])
    require(on[0][1] == back[0][1] == 0, "missing initial transition")
    return on, back


def controlled(engine, level, camera, terrain, duration):
    """Inject our own samples, separately from any recorded display query."""
    require(duration >= 3, "too short for display boundary control")

    def query(number, points):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "clock.tsv"
            rows = [(0, duration), *points]
            path.write_bytes("".join(f"{i}\t{time}\n" for i, time in rows).encode("ascii"))
            state = run(engine, "ci", program(number)[0], "probe-scene", "auto",
                        level, camera, terrain, "--ci-transition", path,
                        "--session=0000,dialogue,trace")
        return state["widescreen_queries"]

    full = query(405, [(3, 0), (4, duration-1), (5, duration)])
    require(full == [[3, 0], [4, 0], [5, 1], [5, 0]], "different full-duration boundary")
    part = duration // 3
    points = [(i, 0 if i == 2 else part if i <= 20 else 2*part - int(i == 21))
              for i in range(2, 38)]
    reverse = query(401, points)
    require(reverse == [[i, int(i >= 22)] for i in range(2, 38)],
            "different partial reversal or stopped clock")
    return dict(full_ms=duration, partial_ms=part, checked_queries=len(full) + len(reverse))


def verify(engine, level, camera, terrain, observed, info):
    duration = read("ci", info)["transition_ms"]
    control = controlled(engine, level, camera, terrain, duration)
    rows = []
    for number in (492, *CASES, 405):
        folder = observed / f"sync{number}" / "ci"
        source, size = distances(492) if number == 492 else program(number)
        with (folder / "first.log").open("rb") as stream:
            event, frames = parse_frames(stream, "ci")
        saved = snapshot("ci", folder, engine, source, "first")
        require(saved["profile"] == "ci" and not saved["executed"] and
                saved["state_roundtrip"] and saved["program_prefix_matched"] and
                saved["ticks"] == event["updates"] and saved["tasks"] == [] and
                saved["highest_task"] == 1, "different CI exit state")
        elapsed = terminal_time(checked_slot(folder, "first", "ci", player="_T_e_s_t"))
        if number == 492:
            require(elapsed is None and saved["instructions"] == size and
                    list(frames) == [2] and len(frames[2]) == 168, "changed inactive control")
            continue
        on, back = flags(number, frames)
        count = size + (1 + 3*(len(on)-1) if number == 405 else len(frames) + CASES[number][0])
        require(saved["instructions"] == count and elapsed is not None and
                (not back[-1][1] or elapsed >= duration), "inconsistent exit counter or retries")
        first_on = next((tick for tick, done in on if done), None)
        first_off = next((tick for tick, done in back if done), None)
        # Reversing an incomplete transition starts at the complementary
        # distance. Only a completed activation guarantees a zero baseline.
        rows.append(dict(case=number, exit_update=saved["ticks"], exit_timer_ms=elapsed,
                         on_update=on[0][0], first_on_complete=first_on,
                         off_update=back[0][0], first_off_complete=first_off,
                         elapsed_after_reversal_ms=elapsed if first_on is not None else None))
    return dict(profile="ci", synthetic_inputs=control, disabled_control=492,
                closed_display=rows, display_samples_verified=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("engine", "level", "camera", "terrain", "observed", "info"):
        parser.add_argument(name, type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
