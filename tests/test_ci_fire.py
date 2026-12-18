"""Own CHL 8 controls for the first fire query in a concurrent follower."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from sdk.markers import words
from tools.check_level import level_bytes
from tools.check_world import editor, landscape
from tools.ci_prefix_probe import stack_events
from tools.ci_relative_creature_probe import program
from tools.ci_relative_values_probe import CHANGES
from tools.property_probe import bits
from tools.world_probe import run


def control(move=True, radius=None, destination=(777.5, 53., 740.)):
    return program(413, samples=1, relative_changes=CHANGES, switches=(1,),
                   delayed_settings=((498, 0), (496, 1, 1)), control=4,
                   target=(601.75, 23., 778.25), action=189, reads=(0,), pause=1.,
                   create_in_child=True, nested_settings=True, peers=(3, 2), receivers=2,
                   guard_keys=(35, 32, 1), guard_delay=3., refresh=True,
                   move=destination if move else None, follower_radius=radius)[0]


@unittest.skipUnless(shutil.which("g++"), "C++20 compiler required")
class FireQueryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        root = Path(work.name)
        cls.engine = root / "chl-engine"
        subprocess.run(["g++", "-std=c++20", "-ffp-contract=off", "main.cpp", "script.cpp",
                        "reader.cpp", "-o", cls.engine], check=True, timeout=30,
                       cwd=Path(__file__).resolve().parents[1] / "engine")
        cls.inputs = (root / "level.txt", root / "pose.edt", root / "ground.lnd")
        for path, data in zip(cls.inputs, (level_bytes("ci"), editor("ci"), landscape())):
            path.write_bytes(data)

    def probe(self, raw, trace=True):
        session = "--session=0000,dialogue,empty-player,no-import,waits"
        return run(self.engine, "ci", raw, "probe-scene", "auto", *self.inputs,
                   session + (",trace,markers" if trace else ""), status=3)

    def test_primary_fire_read_keeps_secondary_asleep(self):
        raw = control()
        state = self.probe(raw)
        primary = state["assigned_handle"]
        parked = state["parked_recipient"]
        self.assertNotEqual(primary, parked["handle"])
        self.assertEqual(parked["handle"], state["relative_handle"])
        self.assertFalse(parked["wake_verified"])
        valid, fire = state["sys_attempts"][-2:]
        self.assertEqual((valid[-1], fire[-1]), (249, 163))
        self.assertEqual(valid[:3], fire[:3])
        self.assertNotEqual(fire[1], parked["task"])
        self.assertEqual(state["sys_stacks"][-2:],
                         [["returned", [[4, primary]], [[6, value]]] for value in (1, 0)])
        self.assertEqual(state["stop"]["reason"], "recipient_clock_required")
        self.assertEqual(state["stack"], [[2, bits(3.)]])
        untraced = self.probe(raw, trace=False)
        for key in ("instructions", "stop", "stack", "parked_recipient"):
            self.assertEqual(untraced[key], state[key])

    def test_unmeasured_context_does_not_consume_the_handle(self):
        state = self.probe(control(move=False))
        self.assertEqual(state["stop"]["reason"], "follower_query_unverified")
        self.assertEqual(state["sys_stacks"][-1], ["stopped", [[4, state["assigned_handle"]]], []])
        self.assertEqual(state["stack"], state["sys_stacks"][-1][1])
        raw = control()
        query = raw.rindex(words(5, 1, 0, 163))
        for offset, replacement, key in (
            (-20, words(2, 2, 7, bits(2.)), "relative_handle"),
            (0, words(5, 1, 0, 168), "assigned_handle"),
        ):
            at = query + offset
            stopped = self.probe(raw[:at] + replacement + raw[at + 16:])
            self.assertEqual(stopped["stop"]["reason"], "loop_context")
            self.assertEqual(stopped["stack"], [[4, stopped[key]]])
            self.assertEqual(stopped["sys_attempts"][-1][-1], 249)

    def test_distance_under_false_boolean_and_independent_sleepers(self):
        for destination, radius in (((777.5, 53., 740.), 8.), ((634.25, 0., 700.), 1024.)):
            raw = control(radius=radius, destination=destination)
            state = self.probe(raw)
            self.assertEqual([a[-1] for a in state["sys_attempts"][-5:]], [249, 163, 20, 20, 22])
            self.assertEqual(state["stop"]["reason"], "follower_clock_required")
            self.assertEqual(state["stack"], [[2, bits(.1)]])
            self.assertEqual(state["parked_recipient"]["seconds_bits"], bits(3.))
            self.assertFalse(state["parked_recipient"]["wake_verified"])
            flag = [[6, 0]]
            vector = [[3, x] for x in state["assigned_position"]]
            marker = state["marker_offsets"][0][0]
            primary, target, distance = state["sys_stacks"][-3:]
            self.assertEqual(primary, ["returned", flag + [[4, state["assigned_handle"]]], flag + vector])
            self.assertEqual(target[1], flag + vector + [[4, marker]])
            self.assertEqual(distance[1], target[2])
            self.assertEqual(distance[2][0], flag[0])
            self.assertEqual(distance[2][1][0], 2)
            self.assertEqual(distance[2][1][1] < bits(radius), radius == 1024.)
            self.assertEqual(stack_events(state)[14][-1], ("PUSH", distance[2][1][1], 2))
            untraced = self.probe(raw, trace=False)
            for key in ("stop", "stack", "parked_recipient", "position_words"):
                self.assertEqual(untraced[key], state[key])

    def test_follower_rejects_secondary_reuse_and_bad_retry(self):
        raw = control(radius=8.)
        position = raw.rindex(words(5, 1, 0, 20)) - 20
        malformed = raw[:position] + words(2, 2, 7, bits(2.)) + raw[position + 16:]
        state = self.probe(malformed)
        self.assertEqual(state["stop"]["reason"], "loop_context")
        self.assertEqual(state["stack"][-1], [4, state["relative_handle"]])
        self.assertEqual(state["sys_attempts"][-1][-1], 20)
        retry = raw.rindex(words(21, 1, 2, 0)) + 20 + 12
        target = int.from_bytes(raw[retry:retry + 4], "little")
        state = self.probe(raw[:retry] + words(target + 1) + raw[retry + 4:])
        self.assertEqual(state["stop"]["reason"], "follower_retry")
        self.assertEqual(state["stack"], [[2, bits(.1)]])
        self.assertEqual(state["parked_recipient"]["handle"], state["relative_handle"])

    def test_strict_boundary_and_later_relative_trace_are_distinct(self):
        from tools.ci_clock_probe import relative_wait
        raw, _ = relative_wait()
        state = self.probe(raw)
        self.assertEqual((state["stop"]["reason"], state["stack"]),
                         ("follower_clock_required", [[2, bits(.1)]]))
        _, task, script, _, _ = state["sys_attempts"][-1]
        held = state["parked_recipient"]["handle"]
        calls = [[15, task, script, 25, 249], [16, task, script, 39, 249],
                 [16, task, script, 42, 163]]
        stacks = [["returned", [[4, handle]], [[6, result]]]
                  for handle, result in ((0, 0), (held, 1), (held, 0))]
        def events():
            return stack_events(dict(state, sys_attempts=state["sys_attempts"] + calls,
                                     sys_stacks=state["sys_stacks"] + stacks))
        self.assertEqual(events()[16], [("POP", held), ("PUSH", 1, 6), ("POP", held), ("PUSH", 0, 6)])
        for row, index, value in ((calls[0], 1, task+1), (calls[2], 0, 17), (calls[2], 3, 43),
                                  (stacks[1], 2, [[6, 0]]), (stacks[2], 1, [[4, state["assigned_handle"]]]),
                                  (stacks[2], 2, [[6, 1]]), (stacks[2], 2, [[6, False]])):
            old = row[index]
            row[index] = value
            with self.assertRaises(ValueError):
                events()
            row[index] = old

    def test_trace_requires_valid_primary_while_sibling_parked(self):
        state = self.probe(control(radius=8.))
        stack_events(state)
        for bad in (True, 2, 1.0):
            trace = list(state["sys_stacks"])
            trace[-4] = ["returned", trace[-4][1], [[6, bad]]]
            with self.assertRaises(ValueError):
                stack_events(dict(state, sys_stacks=trace))
        with self.assertRaises(ValueError):
            stack_events(dict(state, parked_recipient=None))
