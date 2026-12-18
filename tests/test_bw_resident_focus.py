"""Live BW resident facing at rest, while walking and after a cold restart."""
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from sdk.landscape import prepare
from sdk.markers import words
from tools.check_level import level_bytes
from tools.check_live_session import client
from tools.bw_played_probe import program as played_control
from tools.check_world import editor, landscape
from tools.property_probe import bits


ROOT = Path(__file__).resolve().parents[1]


def control(*, walk=False, target_z=610., marker=False, animations=(), null=None):
    code = []

    def emit(op, kind, value=0, mode=0):
        code.append(words(op, mode, kind, value, len(code) + 1))

    def point(x, z):
        for component in (x, 17.5, z):
            emit(2, 2, bits(component))
            emit(23, 3)

    def face():
        emit(2, 2, 1, 1)
        emit(2, 2, 2, 1)
        emit(5, 0, 23)
        emit(5, 0, 34)

    emit(22, 1)
    emit(25, 1, 0, 1)
    for slot, z in ((1, 600.), (2, target_z)):
        placeholder = slot == 2 and marker
        emit(2, 1, 1 if placeholder else 4)
        emit(2, 1, 0 if placeholder else 51 + slot)
        point(500., z)
        emit(5, 0, 27)
        emit(3, 2, slot, 1)
    if walk:
        emit(2, 2, 1, 1)
        point(505., 600.)
        emit(2, 2)
        emit(5, 0, 33)
        emit(25, 1, 0, 1)
    if not animations or not marker:
        face()
    if null:
        emit(2, 2)
        if null == "object":
            emit(23, 4)
        emit(3, 2, 1, 1)
    for slot, reference, clip, repeats, state in animations:
        emit(2, 2, slot, 1)
        emit(2, 4, reference, 1)
        emit(2, 1, clip)
        emit(2, 2, bits(repeats))
        emit(23, 1)
        emit(5, 0, 20)
        emit(2, 1, state)
        emit(5, 0, 17)
    if walk:
        # A stride of 1472 moves the walker 0.224609375 m per turn.
        # The remaining route must complete without a second order.
        for _ in range(21):
            emit(25, 1, 0, 1)
        face()
    emit(25, 1)
    emit(20, 1, len(code)+2, 1)
    code[0] = words(22, 0, 1, len(code), 1)
    emit(27, 1)
    emit(0, 0)
    header = b"LHVM" + words(7, 2) + b"walker\0other\0" + words(len(code))
    scripts = words(1, 1, 1) + b"Facing\0test.txt\0" + words(1, 2, 0, 0, 0, 1, 0)
    return header + b"".join(code) + scripts


@unittest.skipUnless(shutil.which("g++"), "C++20 compiler required")
class ResidentFacing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name).resolve()
        cls.cli = cls.root / "live"
        subprocess.run(["g++", "-std=c++20", "-ffp-contract=off", "-pthread", "runtime/live.cpp",
                        "runtime/live_main.cpp", "engine/reader.cpp", "engine/script.cpp", "-o", cls.cli],
                       cwd=ROOT, timeout=30, check=True)
        cls.world = cls.root / "world"
        cls.world.mkdir()
        for extension, data in (("txt", level_bytes("bw120")), ("edt", editor("bw120")),
                                ("lnd", landscape()), ("bwmesh", prepare(None, "bw120"))):
            (cls.world / ("bw120." + extension)).write_bytes(data)

    def opening(self, raw):
        (self.world / "bw120.chl").write_bytes(raw)
        return "open", "bw120", "auto", self.world, self.root / (self._testMethodName + ".bwslot")

    def test_camera_journal_is_separate_and_rejects_bad_frames_before_input(self):
        opening = self.opening(control(walk=True))
        clock = self.world / "bw120.camera"
        self.addCleanup(clock.unlink, missing_ok=True)
        with client(self.cli) as play:
            base = play(*opening)
            self.assertNotIn("camera_phase", base["state"])
            play("shot", 0, 0, 0, error="Unknown command.")
            clock.write_bytes(b"bad")
            play(*opening, error="Invalid BW camera clock.")
            self.assertEqual(play("state"), base)
            clock.write_bytes(b"frame-us-v1\n")
            fresh = play(*opening)
            self.assertNotEqual(base["state"]["inputs"], fresh["state"]["inputs"])
            play("shot", 0, 0, 100000, error="Expected camera phase 0-99999.")
            play("shot", 0, 7, 501, error="Invalid selection.")
            self.assertEqual(play("state"), fresh)
            first = play("shot", 0, 0, 99999)
            self.assertEqual(first["state"]["camera_phase"], 99999)
            play("shot", 0, 0, 10, error="Stale turn.")
            self.assertEqual(play("state"), first)
            play("shot", 1, 0, 0)
            saved = play("save")
            raw = opening[-1].read_bytes()
            self.assertTrue(raw.startswith(b"BW-PLAY-3 bw120 auto "))
            self.assertEqual([line.split()[0] for line in raw.splitlines()[1:-1]], [b"0,99999", b"0,0"])
            advanced = play("shot", 2, 0, 43210)
        with client(self.cli) as play:
            self.assertEqual(play(*opening), saved)
            self.assertEqual(play("shot", 2, 0, 43210), advanced)
            clock.unlink()
            play(*opening, error="Save schema, edition, entry or input digest mismatch.")
            self.assertEqual(opening[-1].read_bytes(), raw)

    def test_both_listeners_keep_separate_clocks_across_a_replacement(self):
        for repeat in (1, 2):
            with self.subTest(repeat=repeat), client(self.cli) as play:
                raw,_=played_control("bw120",repeat=repeat,ordered=(1,2),samples=110)
                play(*self.opening(raw))
                play("step",0,64)
                end=play("step",64,55)["state"]
                self.assertEqual((end["turns"],end["stop"]),(112,""))
                expected=[[t,1,i,225-i,int(t>=3+53*repeat)] for t in range(3,113) for i in (1,2)]
                self.assertEqual(end["resident_played"],expected)

    def test_played_guard_replays_last_negative_result_and_wakes_once(self):
        raw,_=played_control("bw120",hold=156,guard=True)
        opening=self.opening(raw)
        with client(self.cli) as play:
            play(*opening)
            for tick in (0,64,128):
                play("step",tick,64)
            play("step",192,19)
            before=play("save")
            self.assertEqual(before["state"]["resident_played"],[[t,1,1,224,0] for t in range(194,212)])
            final=play("step",211,1)
            s=final["state"]
            self.assertEqual((s["turns"],s["stop"],s["instructions"]),(212,"",529))
            self.assertTrue(s["ended"])
            self.assertEqual(s["resident_played"][-1],[212,1,1,224,1])
        with client(self.cli) as play:
            self.assertEqual(play(*opening),before)
            self.assertEqual(play("step",211,1),final)

    def test_unmeasured_clip_does_not_inherit_duration_from_its_peers(self):
        with client(self.cli) as play:
            play(*self.opening(played_control("bw120")[0]))
            end=play("step",0,3)["state"]
            self.assertEqual((end["turns"],end["stop"],end["operand"]),(3,"resident_played_context",64))
            self.assertEqual(end["resident_played"],[[3,1,1,224,0],[3,1,2,223,0]])

    def test_idle_uses_normalized_horizontal_heading(self):
        with client(self.cli) as play:
            play(*self.opening(control(target_z=590.)))
            end = play("step", 0, 2)["state"]
            self.assertEqual(end["stop"], "")
            event, = end["resident_focus"]
            self.assertEqual(event[:4], [2, 1, 1, 2])
            self.assertAlmostEqual(event[4], 1.5 * math.pi, places=6)
            self.assertEqual(event[5:], [1536, 0])

    def test_facing_uses_the_current_position_and_preserves_the_route(self):
        opening = self.opening(control(walk=True))
        with client(self.cli) as play:
            play(*opening)
            self.assertNotIn("resident_focus", play("step", 0, 2)["state"])
            first, = play("step", 2, 1)["state"]["resident_focus"]
            self.assertEqual(first[:4], [3, 1, 1, 2])
            self.assertAlmostEqual(first[4], math.atan2(10., -.224609375), places=6)
            self.assertEqual(first[5:], [519, 1])
            saved = play("save")
            end = play("step", 3, 21)
            self.assertTrue(end["state"]["ended"])
            self.assertEqual(end["state"]["stop"], "")
            earlier, arrival = end["state"]["resident_focus"]
            self.assertEqual(earlier, first)
            self.assertEqual(arrival[:4], [24, 1, 1, 2])
            self.assertAlmostEqual(arrival[4], math.atan2(10., -5.), places=6)
            self.assertEqual(arrival[5:], [663, 0])
        with client(self.cli) as play:
            self.assertEqual(play(*opening), saved)
            self.assertEqual(play("step", 3, 21), end)

    def test_coincident_or_nonresident_target_is_rejected(self):
        with client(self.cli) as play:
            for raw, reason in ((control(target_z=600.), "resident_focus_coincident"),
                                (control(marker=True), "resident_focus_target")):
                play(*self.opening(raw))
                end = play("step", 0, 2)["state"]
                self.assertEqual(end["stop"], reason)
                self.assertNotIn("resident_focus", end)

    def test_paired_commands_keep_order_identity_and_integer_counts(self):
        requests = ((2, 2, 40, 2., 200), (1, 1, 30, 1., 200))
        opening = self.opening(control(animations=requests))
        with client(self.cli) as play:
            play(*opening)
            self.assertNotIn("resident_animations", play("step", 0, 1)["state"])
            end = play("step", 1, 1)["state"]
            self.assertEqual(end["stop"], "")
            self.assertTrue(end["ended"])
            self.assertEqual(end["resident_animations"], [[2, 1, 2, 40, 2], [2, 1, 1, 30, 1]])
            saved = play("save")
        with client(self.cli) as play:
            self.assertEqual(play(*opening), saved)

    def test_invalid_animation_pair_cannot_publish_a_request(self):
        valid = (1, 1, 30, 1., 200)
        cases = ((valid, dict(null="scalar"), "target"),
                 (valid, dict(null="object"), "target"),
                 ((2, 2, 40, 2., 200), dict(marker=True), "target"),
                 ((1, 2, 30, 1., 200), {}, "pair"),
                 ((1, 1, 30, 1., 4), {}, "sequence"),
                 ((1, 1, 0, 1., 200), {}, "data"),
                 ((1, 1, 30, 0., 200), {}, "repeats"),
                 ((1, 1, 30, 1.5, 200), {}, "repeats"))
        with client(self.cli) as play:
            for request, options, reason in cases:
                with self.subTest(request=request, **options):
                    play(*self.opening(control(animations=(request,), **options)))
                    end = play("step", 0, 2)["state"]
                    self.assertEqual(end["stop"], "resident_animation_" + reason)
                    self.assertNotIn("resident_animations", end)
