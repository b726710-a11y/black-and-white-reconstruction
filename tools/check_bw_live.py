"""Replay BW marker calls, resident travel, speech and facing in fresh processes."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.check_live_session import client, require


def verify(program, world):
    program, world = (path.resolve(strict=True) for path in (program, world))
    report = dict(platform=platform.system(), executable=sha256(program.read_bytes()).hexdigest(),
                  profile="bw120", entry=510, cases={})
    with tempfile.TemporaryDirectory(prefix="Reluare marcaje ") as root:
        for case in ("idle", "pick"):
            slot = Path(root).resolve() / (case + ".bwslot")
            opening = ("open", "bw120", 510, world, slot)
            turns = (33, 34, 35, 39, 57, 58, 68, 74, 91, 92, 95, 100, 123, 154, 155, 158, 159)
            commands = [("step", a, b-a) for a, b in zip(turns, turns[1:])]
            with client(program) as play:
                play(*opening)
                state = play("step", 0, 8)["state"]
                report["inputs"] = state["inputs"]
                if case == "pick":
                    target = next((o for o in state["objects"] if o["selectable"] and o["interaction"]), None)
                    require(target is not None, "no selectable object in the first group")
                    play("pick", 8, target["id"])
                else:
                    play("step", 8, 1)
                play("step", 9, 24)
                saved = play("save")
                states = [play(*command) for command in commands]
            with client(program) as resume:
                require(resume(*opening) == saved, "scheduler state changed at reload")
                for command, expected in zip(commands, states):
                    require(resume(*command) == expected, "marker handoff diverged after reload")
                    if expected["state"]["turns"] == 155:
                        spoken = resume("save")
            with client(program) as resume:
                require(resume(*opening) == spoken, "speech changed at reload")
                for command, expected in zip(commands[-2:], states[-2:]):
                    require(resume(*command) == expected, "next resident test diverged after reload")

            (before, second, miss, empty, third, last, cycle, awake, moving, repeat1, repeat2,
             repeat3, waiting, voice, nearer, final) = [row["state"] for row in states]
            require(all(row["state"]["turns"] == turn and not row["state"]["ended"]
                        and not row["state"]["stop"] for row, turn in zip(states[:-1], turns[1:-1])),
                    "worker did not advance through the marker cycle")
            require(second["clears"] == int(case == "pick") and
                    second["reads"] > before["reads"] > saved["state"]["reads"],
                    "lost listener or duplicated selection")
            objects = {o["id"] for o in second["objects"] if o["selectable"]}
            effects = second["effects"][-2:]
            sounds = second["sounds"][-2:]
            require(before["effects"] == second["effects"][:-1] and before["sounds"] == second["sounds"][:-1]
                    and [(tick, kind, value) for tick, kind, _, value in effects] == [(30, 10, .5), (35, 10, .5)]
                    and len({effect[2] for effect in effects} & objects) == 2
                    and [(sound[0], sound[2]) for sound in sounds] == [(30, 49), (35, 50)]
                    and sounds[0][1] != sounds[1][1], "expected two distinct marker recipients and aligned cues")
            require(all(row["effects"] == second["effects"] and row["sounds"] == second["sounds"]
                        for row in (miss, empty)), "empty marker search produced a cue")
            effect, sound = third["effects"][-1], third["sounds"][-1]
            require(third["effects"][:-1] == empty["effects"] and third["sounds"][:-1] == empty["sounds"]
                    and effect == [58, 10, effect[2], .5] and effect[2] in objects
                    and effect[2] not in {e[2] for e in effects} and sound[0] == 58 and sound[2] == 54,
                    "missing or repeated sixth marker cue")
            require(all(row["effects"] == third["effects"] and row["sounds"] == third["sounds"]
                        and row["objects"] == second["objects"] for row in (last, cycle, awake))
                    and awake["reads"] > cycle["reads"] > last["reads"] > third["reads"]
                    and awake["clears"] == second["clears"], "marker cycle changed inputs or objects")
            require(moving["reads"] > awake["reads"] and moving["instructions"] > awake["instructions"]
                    and waiting["reads"] > repeat3["reads"], "resident wait starved the marker workers")
            for i, current in enumerate((repeat1, repeat2, repeat3)):
                require(current["effects"][-1] == [current["turns"], *third["effects"][i-3][1:]]
                        and current["sounds"][-1][2:] == third["sounds"][i-3][2:],
                        "wrong recipient or cue in second marker cycle")
            require(not any("speech" in row["state"] for row in states[:-3])
                    and all(row["speech"] == [[155, 18, 4411, 7, 57]] for row in (voice, nearer, final))
                    and voice["sounds"] == waiting["sounds"] and nearer["reads"] > voice["reads"]
                    and final["turns"] == 159, "missing, premature or duplicated speech")
            require(not any("resident_focus" in row["state"] or "resident_animations" in row["state"]
                            for row in states[:-1]), "early resident command")
            directions = ((55, 54, 1.76617861, 575, 1), (53, 54, 2.54367518, 829, 0),
                          (54, 53, 5.68526793, 1853, 0))
            if (world / "bw120.camera").is_file():
                directions += ((55, 53, 1.20198095, 391, 1),)
                require(final["camera_phase"] == 0 and len(final["camera_pose"]) == 2 and
                        final["camera_pose"] != nearer["camera_pose"], "camera retarget was not displayed")
            require(len(final.get("resident_focus", ())) == len(directions), "wrong resident focus count")
            for facing, (subject, target, yaw, angle, moving) in zip(final["resident_focus"], directions):
                require(facing[:4] == [159, 18, subject, target] and facing[5:] == [angle, moving]
                        and math.isclose(facing[4], yaw, abs_tol=1e-6), "wrong resident facing")
            require(final.get("resident_animations") == [[159, 18, 55, 418, 2], [159, 18, 53, 224, 1],
                                                         [159, 18, 54, 223, 1]],
                    "wrong animation recipient, clip or repetition count")
            report["cases"][case] = dict(replayed_from=33, resumed_after_speech=155, replay_exact=True,
                                         targets=[e[2] for e in third["effects"][-3:]],
                                         restarts_cycle_at=cycle["turns"],
                                         speech=final["speech"],
                                         resident_focus=final["resident_focus"],
                                         resident_animations=final["resident_animations"],
                                         **{k: final[k] for k in ("turns", "instructions", "reads", "clears",
                                                                  "script", "pc", "operand", "stop")})
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("world", type=Path)
    try:
        print(json.dumps(verify(**vars(parser.parse_args()))))
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as error:
        parser.error(str(error))
