"""Companion waits through a live update port and isolated telemetry controls."""
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from sdk.landscape import prepare
from sdk.markers import words
from tools.check_level import level_bytes
from tools.check_live_session import client
from tools.check_world import editor, landscape
from tools.ci_clock_probe import RUNS, TAGS, compare, instructions, program, relative_wait, setup
from tools.property_probe import bits


def second_wait(*, slot=4, query=249, flag=4, operator=12, pause=.1, retry=0):
    """Insert a guarded second wait into our own two-observer control."""
    data, size = setup(8.)
    start = len(b"LHVM" + words(8, 3) + b"result\0item\0point\0")
    body = start + 4
    code = [row[:4] for row in struct.iter_unpack("<5I", data[body:body+20*size])]
    at = max(pc for pc, op in enumerate(code) if op[0] == 21) + 2
    # The body after the forward branch would issue an unrelated query.
    # An empty slot must reach the next delay without visiting that body.
    guard = [(2, 2, 7, bits(float(slot))), (23, 1, 4, 0), (5, 1, 0, query)]
    for key in (flag, 4):
        guard.extend([(2, 2, 7, bits(float(key))), (2, 1, 2, bits(1.)),
                      (14, 1, 2, 0), (operator, 1, 1, 0)])
    target = at + len(guard) + 3
    guard.extend([(1, 2, 1, target), (5, 1, 0, 114), (3, 1, 1, 0),
                  (2, 1, 2, bits(pause)), (21, 1, 2, 0), (1, 1, 1, target + retry)])
    for pc, (op, mode, kind, value) in enumerate(code):
        if op in (1, 20, 22) and value >= at:
            code[pc] = (op, mode, kind, value + len(guard))
    code[at:at] = guard
    table = data[body+20*size:]
    return data[:start] + words(len(code)) + b"".join(
        words(*op, pc + 1) for pc, op in enumerate(code)) + table


class TimingSignals(unittest.TestCase):
    def test_control_programs_and_exit_counts(self):
        programs = set()
        for i, variant in enumerate(RUNS.values()):
            raw, size = program(variant)
            programs.add(raw)
            self.assertEqual(raw.count(words(2, 1, 2, bits(.1))), 3)
            self.assertEqual(instructions(variant, size, 28, [1, 1, 1], 29-i),
                             [672, 706, 705, 704][i])
        self.assertEqual(len(programs), 4)
        for variant,extra,count in (("three",3,707),("four",4,706)):
            raw,size=program(variant)
            self.assertEqual((size,raw.count(words(24,1,1,11))),(614,extra))
            self.assertEqual(instructions(variant,size,28,[1,1,1],28-extra),count)
        with self.assertRaises(ValueError):
            program("other")

    def test_signals_include_operands_and_release(self):
        tags = {name: [("POP", i)] * 6 + [("PUSH", i, 2)] for name, i in TAGS.items()}
        before = [("POP", 3), ("PUSH", 1, 6)] + [("POP", 2)] * 28
        prefix = {14: before}
        frames = {14: before[:11] + tags["slow_begin"] + before[11:] + tags["fast_begin"],
                  15: tags["fast_one"],
                  16: tags["fast_two"] + [("POP", 3), ("PUSH", 1, 6), ("POP", 3), ("PUSH", 0, 6)],
                  17: tags["fast_end"], 43: tags["slow_end"] + [("POP", 3)]}

        def read(rows):
            return compare("paired", rows, prefix, 3, tags)

        self.assertEqual(read(frames), ([1, 1, 1], 29))
        for variant,wake in (("three",39),("four",38)):
            more=dict(frames)
            more[14]=frames[14]+tags["peer_start"]
            more[18]=tags["peer_done"]
            more[wake]=more.pop(43)
            self.assertEqual(compare(variant,more,prefix,3,tags),([1,1,1],wake-14))
            for old,new in ((18,19),(wake,wake-1),(wake,wake+1)):
                shifted=dict(more)
                shifted[new]=shifted.pop(old)
                with self.assertRaises(ValueError):
                    compare(variant,shifted,prefix,3,tags)
        for tick, replacement in ((14, frames[14] + tags["peer_start"]), (15, tags["wrong"]),
                                  (15, tags["fast_one"] * 2), (16, frames[16][:-1] + [("PUSH", 0, 2)]),
                                  (17, []), (43, tags["slow_end"] + [("POP", 1)])):
            with self.assertRaises(ValueError):
                read({**frames, tick: replacement})
        for old, new in ((17, 18), (43, 42)):
            changed = dict(frames)
            changed[new] = changed.pop(old)
            with self.assertRaises(ValueError):
                read(changed)


@unittest.skipUnless(shutil.which("g++"), "C++20 compiler required")
class LiveWait(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name).resolve()
        cls.cli = cls.root / "live"
        subprocess.run(["g++", "-std=c++20", "-ffp-contract=off", "-pthread", "runtime/live.cpp",
                        "runtime/live_main.cpp", "engine/reader.cpp", "engine/script.cpp", "-o", cls.cli],
                       cwd=Path(__file__).resolve().parents[1], timeout=45, check=True)
        cls.world = cls.root / "world"
        cls.world.mkdir()
        for extension, data in (("txt", level_bytes("ci")), ("edt", editor("ci")),
                                ("lnd", landscape()), ("bwmesh", prepare(None, "ci"))):
            (cls.world / ("ci." + extension)).write_bytes(data)

    def opening(self, raw):
        (self.world / "ci.chl").write_bytes(raw)
        return "open", "ci", "auto", self.world, self.root / (self._testMethodName + ".bwslot")

    def test_child_town_references_outlive_the_caller(self):
        from tools.ci_town_workers_probe import program
        opening = self.opening(program(True)[0])
        with client(self.cli) as play:
            play(*opening)
            held = play("step", 0, 10)
            self.assertEqual([t["id"] for t in held["state"]["created_towns"]], [8, 9])
            saved = play("save")
            closed = play("step", 10, 1)
            self.assertEqual(closed["state"]["created_towns"], [])
            self.assertEqual(closed["state"]["instructions"], 249)
            self.assertTrue(closed["state"]["ended"])
        with client(self.cli) as play:
            self.assertEqual(play(*opening), saved)
            self.assertEqual(play("step", 10, 1), closed)

    def test_towns_follow_their_live_references_across_reopen(self):
        from tools.ci_create_town_probe import program
        opening = self.opening(program(526, self.world / "ci.txt")[0])
        with client(self.cli) as play:
            play(*opening)
            self.assertNotIn("created_towns", play("step", 0, 9)["state"])
            held = play("step", 9, 1)
            self.assertEqual(held["state"]["created_towns"], [
                dict(id=8, player=0, tribe=3, xz=[2800, 2270]),
                dict(id=9, player=0, tribe=3, xz=[2890, 2060])])
            saved = play("save")
            closed = play("step", 10, 1)
            self.assertTrue(closed["state"]["ended"])
            self.assertEqual(closed["state"]["created_towns"], [])
        with client(self.cli) as play:
            self.assertEqual(play(*opening), saved)
            self.assertEqual(play("step", 10, 1), closed)

    def test_recorded_frames_reach_the_same_next_update(self):
        duration = self.world / "ci.display.ms"
        timeline = self.world / "ci.transition.tsv"
        self.addCleanup(duration.unlink, missing_ok=True)
        self.addCleanup(timeline.unlink, missing_ok=True)
        opening = self.opening(setup(8.)[0])
        duration.write_bytes(b"1750\n")
        timeline.write_bytes(b"0\t1750\n1\t0\n")
        with client(self.cli) as play:
            play(*opening, error="Choose one CI display clock.")
            timeline.unlink()
            initial = play(*opening)
            self.assertEqual(initial["state"]["display"]["duration"], 1750)
            play("step", 0, 1, error="Unknown command.")
            play("frame", 0, 100, error="Expected frame phase 0-99.")
            self.assertEqual(play("state"), initial)
            for i, phase in enumerate((0, 99, 2, 26, 10, 7, 99, 81, 43)):
                step = play("frame", i, phase)
                self.assertEqual(step["state"]["display"]["ms"], i*100+phase)
                self.assertEqual(play("state"), step)
            saved = play("save")
            later = play("frame", 9, 37)
        self.assertTrue(opening[-1].read_bytes().startswith(b"BW-PLAY-2 ci "))
        with client(self.cli) as play:
            self.assertEqual(play(*opening), saved)
            self.assertEqual(play("frame", 9, 37), later)
            self.assertEqual(play("load"), saved)
            self.assertNotEqual(play("frame", 9, 38)["hash"], later["hash"])

    def test_two_handlers_retry_and_reopen(self):
        opening = self.opening(setup(8.)[0])
        with client(self.cli) as play:
            play(*opening)
            play("step", 0, 14)
            parked = play("save")
            first = parked["state"]
            self.assertEqual((first["dispatch"], first["task"], first["instructions"]), (15, 11, 397))
            short = play("step", 14, 1)
            self.assertEqual(short["state"]["instructions"] - first["instructions"], 15)
            before = play("step", 15, 27)["state"]
            self.assertFalse(before["ended"])
            self.assertEqual(before["instructions"] - short["state"]["instructions"], 27 * 5)
            final = play("step", 42, 1)
            state = final["state"]
            self.assertTrue(state["ended"])
            self.assertEqual((state["dispatch"], state["instructions"], state["stop"]), (43, 557, ""))
        with client(self.cli) as play:
            self.assertEqual(play(*opening), parked)
            self.assertEqual(play("step", 14, 1), short)
            self.assertEqual(play("step", 15, 28), final)

    def test_unmeasured_duration_and_bad_retries_stay_pending(self):
        raw = setup(8.)[0]
        short = raw.rindex(words(21, 1, 2, 0))
        slow = raw.rindex(words(21, 1, 2, 0), 0, short)
        # Keep the negative jump inside its own script so the interpreter
        # reaches the retry check after the static verifier has accepted it.
        def skipped_push(at):
            return int.from_bytes(raw[at + 32:at + 36], "little") + 1

        with client(self.cli) as play:
            for at, value, reason in ((short - 8, bits(.2), "follower_clock_required"),
                                      (slow - 8, bits(2.), "recipient_timer"),
                                      (short + 32, skipped_push(short), "follower_retry"),
                                      (slow + 32, skipped_push(slow), "recipient_retry")):
                play(*self.opening(raw[:at] + words(value) + raw[at + 4:]))
                stopped = play("step", 0, 16)["state"]
                self.assertEqual((stopped["dispatch"], stopped["stop"]), (14, reason))

    def test_empty_guard_yields_again_while_the_companion_keeps_sleeping(self):
        opening = self.opening(second_wait())
        with client(self.cli) as play:
            play(*opening)
            play("step", 0, 15)
            parked = play("save")
            state = parked["state"]
            self.assertEqual((state["dispatch"], state["task"], state["instructions"]), (16, 11, 422))
            final = play("step", 15, 28)
            state = final["state"]
            self.assertTrue(state["ended"])
            self.assertEqual((state["dispatch"], state["instructions"], state["stop"]), (43, 577, ""))
        with client(self.cli) as play:
            self.assertEqual(play(*opening), parked)
            self.assertEqual(play("step", 15, 28), final)

    def test_third_wait_keeps_the_held_relative_and_reopens(self):
        raw, size = relative_wait()
        self.assertEqual(size, 418)
        opening = self.opening(raw)
        with client(self.cli) as play:
            play(*opening)
            before = play("step", 0, 15)["state"]
            self.assertEqual((before["dispatch"], before["instructions"]), (16, 422))
            play("step", 15, 1)
            saved = play("save")
            third = saved["state"]
            self.assertEqual((third["dispatch"], third["task"], third["instructions"]), (17, 11, 443))
            awake = play("step", 16, 1)["state"]
            self.assertEqual((awake["dispatch"], awake["instructions"]), (18, 458))
            final = play("step", 17, 26)
            state = final["state"]
            self.assertTrue(state["ended"])
            self.assertEqual((state["dispatch"], state["instructions"], state["stop"]), (43, 593, ""))
        with client(self.cli) as play:
            self.assertEqual(play(*opening), saved)
            self.assertEqual(play("step", 16, 1)["state"], awake)
            self.assertEqual(play("step", 17, 26), final)

    def test_held_relative_requires_its_own_validation_and_exact_retry(self):
        raw, _ = relative_wait()
        base = raw.rindex(words(5, 1, 0, 163)) - 5*20
        pc = int.from_bytes(raw[base+16:base+20], "little") - 1
        with client(self.cli) as play:
            for index, field, value in ((0, 3, bits(1.)), (2, 3, 163), (3, 3, pc+13),
                    (4, 3, bits(1.)), (5, 3, 249), (6, 3, pc+14), (7, 3, bits(3.)),
                    (8, 3, 249), (10, 2, 1), (12, 3, pc+14), (13, 3, pc+15),
                    (14, 3, bits(.2)), (15, 2, 1), (16, 3, pc+15)):
                with self.subTest(index=index):
                    at = base + 20*index + 4*field
                    play(*self.opening(raw[:at] + words(value) + raw[at+4:]))
                    state = play("step", 0, 16)["state"]
                    self.assertEqual((state["dispatch"], state["pc"], state["stop"]),
                                     (16, pc+1, "relative_follower_guard"))

    def test_resumed_guard_refuses_other_operands_and_services(self):
        with client(self.cli) as play:
            for change in (dict(slot=1), dict(slot=2), dict(query=163), dict(operator=13),
                           dict(pause=.2), dict(retry=1)):
                play(*self.opening(second_wait(**change)))
                stopped = play("step", 0, 16)["state"]
                self.assertEqual((stopped["dispatch"], stopped["stop"]), (15, "follower_guard"))
            # The flag load is legal. Its object value cannot be compared
            # as a scalar, even under a false boolean on the same stack.
            play(*self.opening(second_wait(flag=1)))
            stopped = play("step", 0, 16)["state"]
            self.assertEqual((stopped["dispatch"], stopped["stop"]), (15, "numeric_operand"))
