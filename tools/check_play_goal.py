"""Verify BW objectives and, when supplied, a map beacon using isolated native saves."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sdk import terrain
from tools.check_live_session import client, journal, require
from tools.check_play_mod import f32, inventory


BEACON = 1 << 30
RULE = b"BW-GOAL-1\tcollect\t2\n"


def check(row, turn, target=0, picks=()):
    state = row["state"]
    require(state["turns"] == turn and not state["ended"] and not state["stop"], "unexpected dispatch")
    if target:
        expected = dict(target=target, picks=list(picks), complete=len(picks) == target)
        goal = state.get("goal")
        require(goal == expected and goal["complete"] is expected["complete"] and
                type(goal["target"]) is int and all(type(i) is int for i in goal["picks"]),
                f"unexpected goal at turn {turn}")
    else:
        require("goal" not in state, "objective leaked into an unrelated session")
    return state


def exercise(live, root, world):
    rule = world / "bw120.objective"
    saves = root / "player"
    saves.mkdir()
    bw = ("bw120", 510, world)
    ci = ("ci", 452, world, saves)
    timed = (world / "ci.display.ms").is_file()

    def ci_step(play, t):
        return play("frame", t, 37) if timed else play("step", t, 1)

    with client(live) as play:
        check(play("open", *ci), 0)
        check(ci_step(play, 0), 1)
        island = play("save")
        next_island = ci_step(play, 1)
        check(next_island, 2)

    with client(live) as play:
        plain = check(play("open", *bw, saves), 0)
        start = check(play("step", 0, 8), 8)
        choices = [o["id"] for o in start["objects"] if o["selectable"] and o["interaction"]]
        require(len(set(choices)) >= 3, "expected three interactive BW objects")
        a, b, c = choices[:3]
        invalid = next((o["id"] for o in start["objects"] if not o["selectable"]),
                       max(o["id"] for o in start["objects"]) + 1)
        commands = (("mix", 8, a, 32100, 0), ("pick", 9, a), ("step", 10, 1),
                    ("pick", 11, b), ("mix", 12, c, 7100, 0))
        baseline = [check(play(*cmd), t) for t, cmd in enumerate(commands, 9)]
        require(baseline[0]["clears"] == start["clears"] + 1, "first click did not reach the script")
        disabled = play("save")

    # One uninterrupted run supplies the comparison for each resumed dispatch.
    rule.write_bytes(RULE)
    control = root / "continuous.bwslot"
    with client(live) as play:
        initial = check(play("open", *bw, control), 0, 2)
        check(play("step", 0, 8), 8, 2)
        expected = []
        for t, cmd in enumerate(commands, 9):
            row = play(*cmd)
            state = check(row, t, 2, (a,) if t < 12 else (a, b))
            require(state["inputs"] == initial["inputs"] and
                    state == dict(baseline[t-9], inputs=initial["inputs"], goal=state["goal"]),
                    "objective changed the underlying script or selection")
            expected.append(row)
            if t == 12:
                play("save")
        require(state["last_pick"] == c, "post-completion selection was not accepted")

    slot = saves / ("bw120-" + initial["inputs"] + ".bwslot")
    previous = slot.with_suffix(".bwslot.previous")
    with client(live) as play:
        require(play("open", *bw, saves)["state"] == initial, "reused a different save")
        ready = play("step", 0, 8)
        play("pick", 8, invalid, error="Invalid selection.")
        play("mix", 8, a, 100000, 0, error="Expected camera phase 0-99999.")
        require(play("state") == ready and play(*commands[0]) == expected[0], "rejected click changed progress")
        partial = play("save")
        require(partial == dict(expected[0], dirty=False), "partial save changed state")
    first = slot.read_bytes()
    with client(live) as play:
        require(play("open", *bw, saves) == partial, "first selection lost on restart")
        for cmd, reference in zip(commands[1:4], expected[1:4], strict=True):
            require(play(*cmd) == reference, "resumed goal diverged")
        complete = play("save")
        require(complete == dict(expected[3], dirty=False), "completion changed on save")
    final = slot.read_bytes()
    require(final == control.read_bytes() and previous.read_bytes() == first, "different journal or backup")
    with client(live) as play:
        require(play("open", *bw, saves) == complete and play(*commands[4]) == expected[4],
                "completion did not survive a fresh process")
        require(play("previous") == dict(partial, dirty=True) and play("load") == complete,
                "wrong objective generation")
        slot.write_bytes(final[:-2] + b"!\n")
        play("load", error="Save checksum mismatch.")
        require(play("state") == complete and previous.read_bytes() == first, "damaged save replaced a valid state")
        require(play("previous") == dict(partial, dirty=True), "backup lost its progress")
        for cmd in commands[1:4]:
            play(*cmd)
        require(play("save") == complete, "backup did not reproduce completion")

    with client(live) as play:
        require(play("open", *ci) == island and ci_step(play, 1) == next_island, "BW objective affected CI")
    branches = {0: plain["inputs"], 2: initial["inputs"]}
    for target in (1, 3):
        rule.write_bytes(RULE.replace(b"2", str(target).encode("ascii")))
        with client(live) as play:
            fresh = check(play("open", *bw, saves), 0, target)
            branches[target] = fresh["inputs"]
            if target == 3:
                play("open", *bw, slot, error="Save schema, edition, entry or input digest mismatch.")
                require(play("state")["state"] == fresh, "incompatible slot replaced the new branch")
            check(play("step", 0, 8), 8, target)
            for i, item in enumerate((c, a, b)):
                check(play("pick", 8+i, item), 9+i, target, (c, a, b)[:min(target, i+1)])
            play("save")
    require(len(set(branches.values())) == 4 and
            all((saves / f"bw120-{key}.bwslot").is_file() for key in branches.values()),
            "disabled, one-, two- and three-object goals must have separate saves")
    rule.unlink()
    with client(live) as play:
        require(play("open", *bw, saves) == disabled, "disabling the rule lost the original save")

    malformed = (b"", RULE[:-1], RULE.replace(b"2", b"0"), RULE.replace(b"2", b"4"),
                 RULE.replace(b"1", b"9"), RULE.replace(b"collect", b"unknown"), RULE+b"\n")
    for payload in malformed:
        rule.write_bytes(payload)
        with client(live) as play:
            reason = "Session file too large." if len(payload) > len(RULE) else "Invalid BW objective."
            play("open", *bw, saves, error=reason)
    # Windows may require developer mode to create a symbolic link.
    linked = False
    rule.unlink()
    if sys.platform != "win32":
        alternate = root / "valid.objective"
        alternate.write_bytes(RULE)
        rule.symlink_to(alternate)
        with client(live) as play:
            play("open", *bw, saves, error="Missing or linked session input.")
        rule.unlink()
        linked = True
    rule.write_bytes(RULE)
    with client(live) as play:
        require(play("open", *bw, saves) == complete, "re-enabling the rule lost the completed goal")
    require(slot.read_bytes() == final and previous.read_bytes() == first, "an older generation changed")
    return dict(target=2, picks=[a, b], partial_turn=9, complete_turn=12, frozen_through=13,
                journal_sha256=sha256(final).hexdigest(), inputs=branches, same_as_continuous=True,
                previous_recovered=True, invalid_rules_rejected=len(malformed), linked_rule_rejected=linked,
                incompatible_slot_rejected=True, ci_unchanged=True)


def exercise_beacon(live, root, world, data):
    """Compare the author click with the same game tick without a script input."""
    marker = world / "bw120.beacon"
    saves = root / "beacon-player"
    saves.mkdir()
    bw = ("bw120", 510, world)
    prefix = b"BW-BEACON-1\t"

    def record(point):
        return prefix + f"{point[0]}\t{point[1]}\n".encode("ascii")

    _, x, z = data.split(b"\t")
    point = int(x), int(z)
    cells = terrain.decode((world / "bw120.lnd").read_bytes()).cells
    require(data == record(point) and point in cells and cells[point].dry, "expected a valid BW beacon")
    altitude = cells[point].altitude
    other = next(p for p in cells if cells[p].dry and p != point)
    water = next(p for p in cells if not cells[p].dry)
    del cells

    # The preceding test leaves a two-pick rule and no beacon in this private world.
    def clicks(obj, marker_id):
        return (("mix", 8, marker_id, 32100, 0), ("pick", 9, marker_id) if marker_id else ("step", 9, 1),
                ("pick", 10, obj), ("step", 11, 1))

    with client(live) as play:
        plain = check(play("open", *bw, saves), 0, 2)
        ready = check(play("step", 0, 8), 8, 2)
        play("pick", 8, BEACON, error="Invalid selection.")
        obj = next(o["id"] for o in ready["objects"] if o["selectable"] and o["interaction"])
        base = [check(play(*cmd), t, 2, () if t < 11 else (obj,))
                for t, cmd in enumerate(clicks(obj, 0), 9)]
        disabled = play("save")
    base_slot = saves / ("bw120-" + plain["inputs"] + ".bwslot")
    base_bytes = base_slot.read_bytes()
    marker.write_bytes(data)
    control = root / "continuous-beacon.bwslot"
    actions = clicks(obj, BEACON)
    with client(live) as play:
        opened = play("open", *bw, control)
        initial = check(opened, 0, 2)
        beacon = initial["beacon"]
        px, py, pz = beacon["position"]
        require((px, pz) == point and f32(py) == f32(altitude * f32(terrain.RISE)) and
                beacon == dict(id=BEACON, position=[px, py, pz], ready=False, lit=False)
                and initial["inputs"] != plain["inputs"] and
                initial == dict(plain, inputs=initial["inputs"], beacon=beacon), "unexpected initial beacon")
        play("mix", 0, BEACON, 32100, 0, error="Invalid selection.")
        require(play("state") == opened, "early beacon click changed the clock")
        at = check(play("step", 0, 8), 8, 2)
        require(at == dict(ready, inputs=initial["inputs"], beacon=dict(beacon, ready=True)),
                "beacon readiness affected game objects")
        expected = []
        lit = dict(beacon, ready=True, lit=True)
        for t, cmd in enumerate(actions, 9):
            row = play(*cmd)
            state = check(row, t, 2, (BEACON,) if t < 11 else (BEACON, obj))
            require(state == dict(base[t-9], inputs=initial["inputs"], beacon=lit, goal=state["goal"],
                                  last_pick=BEACON if t < 11 else obj),
                    "author click leaked into the script or changed the clock")
            expected.append(row)
            if t == 11:
                play("save")

    slot = saves / ("bw120-" + initial["inputs"] + ".bwslot")
    previous = slot.with_suffix(".bwslot.previous")
    with client(live) as play:
        require(play("open", *bw, saves) == opened, "reused the unmodified slot")
        play("step", 0, 8)
        require(play(*actions[0]) == expected[0], "beacon click diverged")
        partial = play("save")
    first = slot.read_bytes()
    with client(live) as play:
        require(play("open", *bw, saves) == partial, "lit beacon lost on restart")
        for cmd, row in zip(actions[1:3], expected[1:3], strict=True):
            require(play(*cmd) == row, "repeated beacon or second pick diverged")
        final = play("save")
    saved = slot.read_bytes()
    require(saved == control.read_bytes() and saved != base_bytes and previous.read_bytes() == first,
            "unexpected beacon journal or backup")
    token = f"\n{BEACON},32100,0 ".encode("ascii")
    require(saved.count(token) == 1, "beacon click missing from journal")
    with client(live) as play:
        require(play("open", *bw, saves) == final and play(*actions[3]) == expected[3],
                "completed beacon goal lost on restart")
        require(play("previous") == dict(partial, dirty=True) and play("load") == final,
                "wrong beacon save generation")
        altered = root / "different-event.bwslot"
        altered.write_bytes(journal(saved.rsplit(b"END ", 1)[0].replace(token, b"\n0,32100,0 ")))
        play("open", *bw, altered, error="Replay diverged.")
        marker.write_bytes(record(other))
        play("open", *bw, slot, error="Save schema, edition, entry or input digest mismatch.")
        require(play("state") == final, "incompatible journal replaced the current session")
        marker.unlink()
        require(play("open", *bw, saves) == disabled, "removing the beacon lost the original save")

    malformed = ((b"", "Invalid BW beacon."), (data[:-1], "Invalid BW beacon."),
                 (data.replace(b"-1", b"-2"), "Invalid BW beacon."),
                 (prefix + b"01\t0\n", "Invalid number."), (prefix + b"1\t0\n", "Invalid beacon coordinates."),
                 (record((0, 5120)), "Invalid beacon coordinates."), (record(water), "Beacon requires dry land."),
                 (record((5110, 5110)) + b"\n", "Session file too large."))
    for payload, reason in malformed:
        marker.write_bytes(payload)
        with client(live) as play:
            play("open", *bw, saves, error=reason)
    marker.write_bytes(data)
    with client(live) as play:
        require(play("open", *bw, saves) == final, "reactivating the beacon lost progress")
    require(slot.read_bytes() == saved and previous.read_bytes() == first and base_slot.read_bytes() == base_bytes,
            "an older save changed")
    return dict(marker=lit, picks=[BEACON, obj], early_click_refused=True, invalid_markers_rejected=len(malformed),
                script_matches_idle=True, replay_equal=True, different_event_refused=True,
                journal_sha256=sha256(saved).hexdigest(), inputs=initial["inputs"])


def verify(live, world):
    before = inventory(world)
    require({"bw120.camera", "audio/speech/7-57.wav", "audio/speech/7-58.wav"} <= before.keys(),
            "expected the prepared world with BW camera timing and both dialogue clips")
    with tempfile.TemporaryDirectory(prefix="BW goal ") as work:
        root = Path(work).resolve()
        copy = root / "world"
        for name in before:
            if name in ("bw120.objective", "bw120.beacon"):
                continue
            target = copy / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(world / name, target)
        report = exercise(live, root, copy)
        if "bw120.beacon" in before:
            report["beacon"] = exercise_beacon(live, root, copy, (world / "bw120.beacon").read_bytes())
    require(inventory(world) == before, "source inputs changed")
    return dict(live_sha256=sha256(live.read_bytes()).hexdigest(), **report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("live", "world"):
        parser.add_argument(key, type=lambda s: Path(s).resolve(strict=True))
    print(json.dumps(verify(**vars(parser.parse_args()))))
