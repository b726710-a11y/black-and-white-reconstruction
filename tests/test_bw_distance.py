"""Exercise BW resident position loops and the separate speech request in live_main."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from sdk.landscape import prepare
from sdk.markers import words
from tools.check_level import level_bytes
from tools.check_live_session import client
from tools.bw_speech_probe import inputs as speech_inputs, program as dialogue
from tools.check_world import editor, landscape
from tools.property_probe import bits


ROOT = Path(__file__).resolve().parents[1]


def walk(*, literal=False, moving=True, mismatch=False, text=4411, extra=0, spatial=0):
    """Five metres at subtype 53's initial rate. Both guards precede arrival."""
    code = []

    def emit(op, kind, value=0, mode=0):
        code.append(words(op, mode, kind, value, len(code) + 1))

    def point(x, y, z):
        for component in (x, y, z):
            emit(2, 2, bits(component))
            emit(23, 3)

    def position(slot):
        emit(2, 2, slot, 1)
        emit(5, 0, 23)

    emit(22, 1)
    emit(25, 1, 0, 1)
    for slot, kind, subtype, x in ((1, 4, 53, 500.), (2, 1, 0, 506. if mismatch else 505.)):
        emit(2, 1, kind)
        emit(2, 1, subtype)
        point(x, 17.5, 600.)
        emit(5, 0, 27)
        emit(3, 2, slot, 1)
    if moving:
        emit(2, 2, 1, 1)
        point(505., 17.5, 600.)
        emit(2, 2)
        emit(5, 0, 33)

    poll = len(code)
    position(1)
    if literal:
        point(506. if mismatch else 505., 17.5, 600.)
    else:
        position(2)
    emit(5, 0, 25)
    emit(2, 2, bits(1.) if literal else 0)
    emit(19 if literal else 14, 2)
    emit(1, 1, poll)
    emit(2, 6, extra)
    emit(2, 1, text)
    for _ in range(3):
        emit(2, 3)
    emit(2, 6, spatial)
    emit(5, 0, 340)
    emit(25, 1)
    emit(20, 1, len(code)+2, 1)
    code[0] = words(22, 0, 1, len(code), 1)
    emit(27, 1)
    emit(0, 0)
    header = b"LHVM" + words(7, 2) + b"walker\0goal\0" + words(len(code))
    scripts = words(1, 1, 1) + b"Walk\0test.txt\0" + words(1, 2, 0, 0, 0, 1, 0)
    return header + b"".join(code) + scripts


@unittest.skipUnless(shutil.which("g++"), "C++20 compiler required")
class ResidentDistance(unittest.TestCase):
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
        return "open", "bw120", "auto", self.world, self.root / "walk.bwslot"

    def voiced(self):
        speech_inputs(self.world)
        self.addCleanup((self.world/"bw120.camera").unlink)
        self.addCleanup(shutil.rmtree,self.world/"audio")
        raw,_=dialogue("bw120",gap=5)
        return "open","bw120","auto",self.world,self.root/(self._testMethodName+".bwslot"),raw

    def test_voice_clock_retries_and_resumes_with_the_next_mixer_frame(self):
        *opening,raw=self.voiced()
        (self.world/"bw120.chl").write_bytes(raw)
        with client(self.cli) as play:
            play(*opening)
            play("mix",0,0,0,1,error="Invalid playback cursor.")
            for t in (0,64,128):
                play("step",t,64)
            first=play("step",192,37)["state"]
            self.assertEqual(first["voice_cursor"],1)
            self.assertEqual(first["speech"],[[229,3,4411,7,57]])
            for t in range(229,234):
                play("mix",t,0,1000,100*(t-228))
            saved=play("save")
            self.assertEqual(saved["state"]["speech_checks"][-1],[234,3,4411,1])
            self.assertTrue(opening[-1].read_bytes().startswith(b"BW-PLAY-4 "))
            for bad in (499,1025):
                play("mix",234,0,0,bad,error="Invalid playback cursor.")
                self.assertEqual(play("state"),saved)
        with client(self.cli) as play:
            self.assertEqual(play(*opening),saved)
            paused=play("mix",234,0,0,500)["state"]
            self.assertEqual(paused["speech_checks"][-1],[235,3,4411,1])
            resumed=play("mix",235,0,123,0)["state"]
            self.assertEqual(resumed["speech_checks"][-1],[236,3,4411,0])
            self.assertEqual(resumed["speech"][-1],[236,3,4412,7,58])
            play("mix",236,0,0,2048)
            play("mix",237,0,0,0)
            play("mix",238,0,0,1,error="Invalid playback cursor.")
            final=play("step",238,40)["state"]
            self.assertEqual(final["speech_checks"][-1],[276,3,4412,0])
            self.assertEqual((final["stop"],final["turns"]),("",278))

    def test_malformed_second_line_does_not_replace_a_running_session(self):
        *opening,raw=self.voiced()
        (self.world/"bw120.chl").write_bytes(raw)
        with client(self.cli) as play:
            before=play(*opening)
            (self.world/"audio/speech/7-58.wav").write_bytes(b"RIFF")
            play(*opening,error="Invalid BW dialogue PCM.")
            self.assertEqual(play("state"),before)

    def test_speaker_modes_and_guard_after_two_replacements(self):
        from tools.bw_played_probe import program, run
        raw,_=program("bw120",speaker=True,hold=156,guard=True)
        with tempfile.TemporaryDirectory() as root:
            state=run(self.cli,Path(root),raw)
        self.assertEqual((state["turns"],state["stop"],state["instructions"]),(267,"",658))
        self.assertEqual(state["detail_modes"],[[3,3,7,1],[252,3,8,0],[252,3,9,1],[267,3,8,1]])
        self.assertEqual(state["resident_played"],[[t,1,3,407,int(t==267)] for t in range(252,268)])

    def test_replacement_duration_and_signed_loop(self):
        from tools.bw_played_probe import program,run
        for repeat in (-1,1):
            with tempfile.TemporaryDirectory() as work:
                options=dict(ordered=(1,2),samples=96,replacement=repeat)
                raw,_=program("bw120",**options)
                state=run(self.cli,Path(work),raw)
                self.assertEqual((state["turns"],state["stop"],state["instructions"]),
                                 (98,"",846 if repeat<0 else 844))
                self.assertEqual(state["resident_played"],
                    [[tick,1,n,394-n,int(repeat>0 and tick>=end)]
                     for tick in range(3,99) for n,end in ((1,48),(2,43))])
                raw,_=program("bw120",**dict(options,samples=97))
                self.assertEqual(run(self.cli,Path(work),raw)["stop"],"resident_loop_unverified")
        with tempfile.TemporaryDirectory() as work:
            raw,_=program("bw120",ordered=(1,2),replacement=-1,repeat=2)
            self.assertEqual(run(self.cli,Path(work),raw)["stop"],"resident_animation_sequence")

    def test_speaker_resets_departure_clock(self):
        from tools.bw_played_probe import program,run
        for shift,delay,end,count in ((0,0,118,415),(156,2,274,723)):
            with tempfile.TemporaryDirectory() as work:
                raw,_=program("bw120",speaker=True,guard=True,hold=shift,post_wait=delay)
                state=run(self.cli,Path(work),raw)
                self.assertEqual((state["turns"],state["stop"],state["instructions"]),(end,"",count))
                self.assertEqual(state["resident_animations"][-2:],
                                 [[end-7,1,1,393,0xffffffff],[end-7,1,2,392,0xffffffff]])
                self.assertEqual(state["resident_played"][-1],[end-7,1,3,407,1])

    def test_unmeasured_detail_transition_does_not_change_other_modes(self):
        from tools.resident_probe import program
        from tools.bw_played_probe import run
        for changes,stop in [(((0,8,0),),"detail_mode_context"),
                             (((1,7,0),(1,9,0)),"detail_mode_unverified")]:
            raw,_=program("bw120",detail=((3,1),),detail_modes=changes)
            with tempfile.TemporaryDirectory() as root:
                state=run(self.cli,Path(root),raw)
            self.assertEqual(state["stop"],stop)
            self.assertNotIn("detail_modes",state)

    def test_distance_is_rechecked_until_horizontal_threshold(self):
        # 1472 fixed units per update. The first displacement within
        # 0.5 m takes 21 updates, the first within 1 m takes 18.
        with client(self.cli) as play:
            for literal, tick in ((False, 23), (True, 20)):
                with self.subTest(literal=literal):
                    play(*self.opening(walk(literal=literal)))
                    earlier = play("step", 0, tick-1)["state"]
                    self.assertFalse(earlier["ended"])
                    self.assertNotIn("speech", earlier)
                    end = play("step", tick-1, 1)["state"]
                    self.assertEqual((end["turns"], end["ended"], end["stop"]), (tick, True, ""))
                    self.assertEqual(end["speech"], [[tick, 1, 4411, 7, 57]])
                    self.assertEqual(end["sounds"], [])

    def test_no_retry_without_a_matching_active_route(self):
        with client(self.cli) as play:
            for options in (dict(moving=False), dict(mismatch=True), dict(literal=True, mismatch=True)):
                with self.subTest(**options):
                    play(*self.opening(walk(**options)))
                    end = play("step", 0, 6)["state"]
                    self.assertEqual((end["turns"], end["stop"]), (2, "resident_distance_route"))
                    self.assertNotIn("speech", end)

    def test_unbound_or_spatial_voice_is_not_queued(self):
        with client(self.cli) as play:
            for options, reason in ((dict(extra=1), "speech_variant"),
                                    (dict(spatial=1), "speech_variant"),
                                    (dict(text=1), "speech_binding_required")):
                with self.subTest(**options):
                    play(*self.opening(walk(**options)))
                    end = play("step", 0, 24)["state"]
                    self.assertEqual((end["turns"], end["stop"]), (23, reason))
                    self.assertNotIn("speech", end)
                    self.assertEqual(end["sounds"], [])
