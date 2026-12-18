"""Synthetic CHL task scheduling only. Every launch uses a new native process."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
# Entry 41 is not the first script in either synthetic file.
PROFILES = (("bw120", (), 0), ("ci", ("--entry", "41"), 9))


def tagged(payload):
    checksum = 14695981039346656037
    for value in payload:
        checksum = ((checksum ^ value) * 1099511628211) & ((1 << 64) - 1)
    return payload + b"TAG %d\n" % checksum


class SchedulerTest(unittest.TestCase):
    def test_wait_continuation_uses_saved_timers_and_never_replays_past_signals(self):
        from tools.wait_probe import program
        for profile, _, _ in PROFILES:
            data = program(profile, "restart", signals=True)[0]
            def continue_from(timer):
                return json.loads(self.invoke(profile, "--wait-continue", "2","3","0",timer,
                                              "1","4","0","5", saved=data))["events"]
            suffix = continue_from("20")
            self.assertEqual(suffix[:2], [[2,2,3], [17,2,4]])
            self.assertEqual(suffix[2], [17,1,4])
            self.assertEqual(continue_from("19")[:2], [[3,2,3], [17,1,4]])
            for invalid in ("1", "22", "4294967295"):
                self.invoke(profile, "--wait-continue", "2","3","0",invalid, "1","4","0","5",
                            saved=data, error=b"timer")
            self.invoke(profile, "--wait-continue", "2","3","0","20", saved=data, error=b"cursor")
            self.invoke(profile, "--wait-continue", "2","3","0","20", "2","4","0","5",
                        saved=data, error=b"cursor")
            self.invoke(profile, "--wait-continue", "2","14","0","20", "1","4","0","5",
                        saved=data, error=b"cursor")

    def test_wait_continuation_includes_only_the_return_and_unfinished_children(self):
        from tools.wait_probe import program
        for profile, _, _ in PROFILES:
            data = program(profile, "pending", signals=True)[0]
            args = ["1","4","3","51", "2","4","0","8", "3","3","0","16"]
            suffix = json.loads(self.invoke(profile, "--wait-continue", *args, saved=data))["events"]
            self.assertEqual(suffix[:2], [[6,3,3], [14,2,4]])
            self.assertEqual(suffix[-5:], [[92,1,4],[92,1,5],[94,1,6],[98,2,9],[118,2,10]])
            for i, bad in [(1,"3"),(2,"0"),(2,"2"),(6,"1"),(9,"0")]:
                modified = args.copy()
                modified[i] = bad
                self.invoke(profile,"--wait-continue", *modified, saved=data, error=b"cursor")

    def test_suspended_caller_does_not_restart_the_sibling_timer(self):
        from tools.wait_probe import check_restart, predict_suffix, program
        for profile, _, _ in PROFILES:
            data = program(profile, "pending", signals=True)[0]
            self.assertEqual(program(profile,"continuous")[0], program(profile,"pending")[0])
            events = json.loads(self.invoke(profile, "--wait-plan", saved=data))["events"]
            times = [[t for t, script, _ in events if script == n] for n in (1, 2, 3)]
            self.assertEqual(times, [[0,0,2,7,148,148,150], [1,15,35,50,70,85,105,120,140,154,174],
                                     [8,27,42,62,77,97,112,132,147]])
            state = {"profile":profile, "executed":False, "highest_task":3,
                     "globals":int(profile == "ci"), "program_prefix_matched":True}
            before = dict(state, ticks=58, instructions=610, tasks=[
                dict(id=1, script=1, pc=57, wait=3, timer=51),
                dict(id=2, script=2, pc=163, wait=0, timer=8),
                dict(id=3, script=3, pc=316, wait=0, timer=16)])
            after = dict(state,ticks=210, instructions=1695, tasks=[])
            suffix = predict_suffix(profile, "pending", before, [self.tool])
            self.assertEqual(suffix["events"], [[t-56,track,step] for t,track,step in events if t>56])
            check_restart(profile, 58, 152, 2, events, before, after, "pending")
            for change in (dict(wait=2), dict(wait=0), dict(timer=0), dict(pc=58)):
                altered = [dict(t) for t in before["tasks"]]
                altered[0].update(change)
                if "timer" not in change:
                    with self.assertRaises(ValueError):
                        predict_suffix(profile, "pending", dict(before, tasks=altered), [self.tool])
                with self.assertRaises(ValueError):
                    check_restart(profile, 58, 152, 2, events, dict(before,tasks=altered), after, "pending")

    def test_wait_plan_calls_defer_child_and_wait_for_return(self):
        from tools.wait_probe import program
        import struct
        for profile, _, _ in PROFILES:
            data = program(profile, "calls", signals=True)[0]
            report = json.loads(self.invoke(profile, "--wait-plan", saved=data))
            self.assertEqual(report["events"], [
                [0,1,0], [0,1,1], [1,2,0], [2,1,2], [3,2,1], [7,1,3], [8,2,2],
                [8,3,0], [10,3,1], [12,3,2], [13,1,4], [13,1,5], [13,2,3], [18,2,4]])
            for case, expected in (("long", [0,0,2,7,13,20,22]), ("shift", [0,0,2,7,18,25,27])):
                plan = program(profile, case, signals=True)[0]
                result = json.loads(self.invoke(profile, "--wait-plan", saved=plan))
                self.assertEqual([tick for tick,track,_ in result["events"] if track == 1], expected)
            for mode in (0,1,2):
                at = 16 + 4*20 + 4
                modified = data[:at] + struct.pack("<II", mode, 1) + struct.pack("<I", 1) + data[at+12:]
                if mode == (1 if profile == "bw120" else 2):
                    error = b"recursive"
                elif mode == (0 if profile == "bw120" else 1):
                    error = b"expected START"
                else:
                    error = b"call_mode"
                self.invoke(profile, "--wait-plan", saved=modified, error=error)

    def test_wait_cut_crosschecks_suspended_tasks_and_final_ticks(self):
        from tools.wait_probe import check_restart, predict_suffix, program
        for profile, _, _ in PROFILES:
            data = program(profile, "restart", signals=True)[0]
            events = json.loads(self.invoke(profile, "--wait-plan", saved=data))["events"]
            state = {"profile":profile, "executed":False, "highest_task":2,
                     "globals":int(profile == "ci"), "program_prefix_matched":True}
            before = dict(state, ticks=54, instructions=527, tasks=[
                dict(id=1, script=2, pc=242, wait=0, timer=20),
                dict(id=2, script=1, pc=59, wait=0, timer=5)])
            after = dict(state, ticks=230, instructions=2068, tasks=[])
            suffix = predict_suffix(profile, "restart", before, [self.tool])
            self.assertEqual(suffix["events"], [[t-52,track,step] for t,track,step in events if t>52])
            check_restart(profile, 54, 176, 2, events, before, after)
            for key in ("id", "script", "pc", "timer", "wait"):
                altered = [dict(t) for t in before["tasks"]]
                altered[1][key] += 1
                with self.assertRaises(ValueError):
                    check_restart(profile, 54, 176, 2, events, dict(before, tasks=altered), after)
            for change in (dict(ticks=231), dict(instructions=2067), dict(tasks=before["tasks"])):
                with self.assertRaises(ValueError):
                    check_restart(profile, 54, 176, 2, events, before, dict(after, **change))

    def test_wait_trace_rejects_bad_markers_and_accepts_reuse_on_a_new_update(self):
        from tools.wait_probe import PROFILES, bits, timeline
        for profile in PROFILES:
            frames = {}
            for step in range(8):
                group = []
                for track in (1, 2):
                    word = bits(500. + 64*track+step)
                    group.extend([("POP", bits(512.)), ("POP", 0), ("POP", word), ("POP", 0),
                                  ("POP", 1), ("PUSH", track, 4), ("POP", track),
                                  ("POP", PROFILES[profile][1]), ("PUSH", word, 2)])
                frames[step+4] = group
            self.assertEqual(timeline(profile, "initial", frames)[-1], [7, 2, 7])
            for change in ([], group[:3], group[9:]+group[9:], group[:-1]+[("PUSH",0,2)],
                           group[:14]+[("PUSH",1,4),("POP",1)]+group[16:]):
                with self.assertRaises(ValueError):
                    timeline(profile, "initial", {**frames,11:change})

    def test_wait_plan_first_check_and_reversed_start_order(self):
        from tools.wait_probe import program
        cases = {
            "offset": [(2,[0,2,3,7,13,16,18,19,19,28,35]), (1,[0,6,15,15,16,18,21,27,31,32,35])],
            "initial": [(1,[0,0,1,3,5,15,15,16]), (2,[0,9,19,19,20,21,23,25])],
        }
        for profile, _, _ in PROFILES:
            for case, inputs in cases.items():
                data = program(profile, case, signals=True)[0]
                report = json.loads(self.invoke(profile, "--wait-plan", saved=data))
                expected = [[tick, track, step] for track,times in inputs for step,tick in enumerate(times)]
                self.assertEqual(report["events"], sorted(expected, key=lambda row:row[0]))

    def test_wait_plan_two_tracks_and_invalid_boundaries(self):
        from tools.wait_probe import program
        import struct
        for profile, _, _ in PROFILES:
            data, _ = program(profile, "paired", signals=True)
            report = json.loads(self.invoke(profile, "--wait-plan", saved=data))
            times = [0,0,0,0,0,0,0,1,2,3,4,6,8,11,16,23,33,45,65]
            events = sorted([tick, track, step] for track in (1, 2)
                            for step, tick in enumerate(times))
            self.assertEqual(report["events"], events)
            self.assertEqual(report["profile"], profile)
            self.assertEqual(report["unit"], "host-update")
            for value in (float("inf"), float("nan"), -1., 2.01):
                at = 16 + 4*20 + 12
                bad = data[:at] + struct.pack("<f", value) + data[at+4:]
                self.invoke(profile, "--wait-plan", saved=bad, error=b"duration")
            self.invoke(profile, "--wait-plan", saved=data[:-1], error=b"CHL")
            self.invoke(profile, "--wait-plan", saved=program(profile, "paired")[0], error=b"signal")

    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)
        cls.tool = cls.folder / "tasks"
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                        ROOT / "runtime/tasks/main.cpp", ROOT / "engine/reader.cpp", "-o", cls.tool],
                       check=True, timeout=30)

    def invoke(self, profile, *options, saved=b"", error=None):
        proc = subprocess.run([self.tool, profile, *options], cwd=self.folder, input=saved,
                              capture_output=True, timeout=4)
        if error is not None:
            self.assertEqual(proc.returncode, 2)
            self.assertIn(f"profile={profile}".encode(), proc.stderr)
            self.assertIn(error, proc.stderr)
            self.assertEqual(proc.stdout, b"")
            return
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, b"")
        return proc.stdout

    def snapshot(self, profile, *options, tick, saved=b""):
        raw = self.invoke(profile, *options, "--save-at", str(tick), saved=saved)
        head, state, _ = raw.splitlines(keepends=True)
        self.assertTrue(head.startswith(b"TASK1 "))
        self.assertEqual(raw, tagged(head + state))
        report = json.loads(state)
        self.assertEqual(report["tick"], tick)
        return raw, report

    def test_explicit_and_absent_entry_never_guess_the_first_script(self):
        idle = json.loads(self.invoke("ci"))
        self.assertEqual(idle["startup"], "none")
        self.assertFalse(idle["executed"])
        self.assertEqual((idle["entry"], idle["steps"], idle["global"]), (0, 0, 9))
        self.assertEqual((idle["tasks"], idle["journal"]), ([], []))
        for profile, _, seed in PROFILES:
            worker = json.loads(self.invoke(profile, "--entry", "7"))
            self.assertEqual(worker["startup"], "explicit")
            self.assertEqual(worker["entry"], 7)
            self.assertEqual(worker["global"], seed + 100)
            self.assertEqual(len(worker["tasks"]), 1)
            self.invoke(profile, "--entry", "99", error=b"unknown script")
            self.invoke(profile, "--entry", "0", error=b"positive")

    def test_exact_trace_and_equal_time_wake_order(self):
        for profile, entry, seed in PROFILES:
            raw = self.invoke(profile, *entry)
            report = json.loads(raw)
            self.assertEqual(report["origin"], "synthetic")
            self.assertEqual(report["initial_global"], seed)
            self.assertEqual(report["global"], seed + 116)
            self.assertEqual(report["version"], 8 if entry else 7)
            self.assertEqual(report["journal"], [
                [0, 1, "entry" if entry else "autorun", 41], [0, 2, "start", 7],
                [0, 1, "call", 53], [0, 1, "global", seed + 2], [0, 1, "sleep", 1],
                [0, 2, "sleep", 3], [1, 1, "wake", 53], [1, 1, "global", seed + 5],
                # Task 2 scheduled first for tick 3. Task 1 wakes first by stable ID.
                [1, 1, "sleep", 3], [3, 1, "wake", 53], [3, 1, "global", seed + 15],
                [3, 1, "return", 53], [3, 1, "global", seed + 16], [3, 1, "done", 41],
                [3, 2, "wake", 7], [3, 2, "global", seed + 116], [3, 2, "done", 7],
            ])
            self.assertEqual(raw, self.invoke(profile, *entry))

    def test_restart_during_nested_sleep_reproduces_state_and_journal(self):
        for profile, entry, seed in PROFILES:
            uninterrupted = self.invoke(profile, *entry)
            earlier = None
            for tick in (0, 1, 2):
                saved, state = self.snapshot(profile, *entry, tick=tick)
                self.assertEqual(state["global"], seed + (2 if tick == 0 else 5))
                self.assertEqual([task["status"] for task in state["tasks"]], ["sleeping", "sleeping"])
                self.assertEqual([task["due"] for task in state["tasks"]], [1 if tick == 0 else 3, 3])
                self.assertEqual([[frame[0] for frame in task["frames"]] for task in state["tasks"]],
                                 [[41, 53], [7]])
                self.assertEqual(self.invoke(profile, "--resume", saved=saved), uninterrupted)
                if earlier is not None:
                    chained, _ = self.snapshot(profile, "--resume", tick=tick, saved=earlier)
                    self.assertEqual(saved, chained)
                earlier = saved

    def test_cancel_pending_and_at_wake_is_deterministic(self):
        for profile, entry, seed in PROFILES:
            for task, when, increment in (("2", "2", 16), ("2", "3", 16), ("1", "1", 102)):
                command = ("--cancel", task, when)
                direct = self.invoke(profile, *entry, *command)
                planned, _ = self.snapshot(profile, *entry, *command, tick=0)
                self.assertEqual(self.invoke(profile, "--resume", saved=planned), direct)
                plain, _ = self.snapshot(profile, *entry, tick=0)
                self.assertEqual(self.invoke(profile, "--resume", *command, saved=plain), direct)
                result = json.loads(direct)
                self.assertEqual(result["global"], seed + increment)
                cancelled = result["tasks"][int(task) - 1]
                self.assertEqual(cancelled, {"id": int(task), "status": "cancelled", "frames": [], "due": 0})
                last = [e for e in result["journal"] if e[1] == int(task)][-1]
                self.assertEqual(last[:3], [int(when), int(task), "cancel"])

    def test_checkpoint_rejects_truncation_wrong_profile_and_retagged_edits(self):
        original, _ = self.snapshot("ci", "--entry", "41", "--cancel", "2", "3", tick=2)
        self.invoke("bw120", "--resume", saved=original, error=b"profile mismatch")
        self.invoke("ci", "--resume", saved=original[:-2], error=b"checksum")
        self.invoke("ci", "--resume", saved=b"", error=b"incomplete")
        self.invoke("ci", "--resume", saved=b"0" * 16385, error=b"16 KiB")
        # A pending action can change the future without changing the present state.
        mutated = original.replace(b" 41 2 3 2\n", b" 41 1 3 2\n")
        self.assertNotEqual(mutated, original)
        self.invoke("ci", "--resume", saved=mutated, error=b"checksum")
        payload = original.rsplit(b"TAG ", 1)[0]
        for old, new in ((b'"global":14', b'"global":99'), (b"[41,", b"[42,"), (b'"due":3', b'"due":4')):
            changed = payload.replace(old, new, 1)
            self.assertNotEqual(payload, changed)
            self.invoke("ci", "--resume", saved=tagged(changed), error=b"replay mismatch")
        self.assertEqual(json.loads(self.invoke("ci", "--resume", saved=original))["global"], 25)

    def test_impossible_schedule_has_no_partial_output(self):
        self.invoke("bw120", "--cancel", "2", "4", "--save-at", "1", error=b"after completion")
        self.invoke("bw120", "--entry", "7", "--cancel", "2", "1", error=b"sleeping task")
        self.invoke("bw120", "--cancel", "1", "-1", error=b"unsigned")
        self.invoke("bw120", "--save-at", "3", error=b"sleeping task")
        self.invoke("ci", "--save-at", "0", error=b"sleeping task")
        self.invoke("ci", "--entry", "41", "--resume", error=b"conflicting")
        saved, _ = self.snapshot("bw120", tick=2)
        self.invoke("bw120", "--resume", "--save-at", "1", saved=saved, error=b"backwards")
        self.invoke("bw120", "--resume", "--cancel", "1", "2", saved=saved, error=b"cancellation")
