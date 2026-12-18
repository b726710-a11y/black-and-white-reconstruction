"""Synthetic BW marker loops in the persistent VM. No game installation needed."""
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from sdk.landscape import prepare
from tools.bw_worker_probe import program, WAKE
from tools.check_level import level_bytes
from tools.check_live_session import client
from tools.check_world import editor, landscape
from tools.property_probe import bits


ROOT = Path(__file__).resolve().parents[1]


def marker_control(*, writer=7, signal=1., passes=1, target=9, decrement=1.):
    """Adapt our own final-wake control, retaining its original instruction addresses."""
    data = bytearray(program("bw120", **dict(WAKE[503], extra_signal=0, cues=(50,), effect=.5))[0])
    globals_count = struct.unpack_from("<I", data, 8)[0]
    start = 12
    for _ in range(globals_count):
        start = data.index(0, start) + 1
    size = struct.unpack_from("<I", data, start)[0]
    start += 4
    code = list(struct.iter_unpack("<5I", data[start:start + size * 20]))

    def replace(at, *instructions):
        for pc, instruction in enumerate(instructions, at):
            struct.pack_into("<4I", data, start + 20 * pc, *instruction)

    # The last sibling sets slot 8 on the wake update. Only the countdown
    # worker can signal the parent. Replace one diagnostic read at its exit
    # with a scalar assignment, leaving the following reads in place.
    branch = next(i for i, op in enumerate(code) if op[:4] == (1, 0, 1, i - 7))
    replace(branch - 4, (2, 1, 2, globals_count))
    first, short = [i - 1 for i, op in enumerate(code) if op[0] == 21]
    exit_pc = next(i for i in range(short, size) if code[i][0] == 27) + 1
    replace(exit_pc, (2, 1, 2, writer), (3, 0, 1, 0), (2, 0, 2, bits(signal)),
            (3, 1, 2, writer), (20, 1, 1, exit_pc + 5))

    if passes > 1:
        # A local counter selects the long sleep only on the first pass.
        # The short sleep follows a successful validity check and handoff.
        counter = globals_count + 7
        initial = next(i - 1 for i in range(first - 1, 0, -1) if code[i][:4] == (3, 1, 2, counter))
        replace(initial, (2, 0, 2, bits(float(passes))))
        replace(first, (2, 1, 2, counter), (2, 0, 2, bits(float(passes))),
                (14, 0, 2, 0), (1, 1, 1, first + 7),
                (2, 0, 2, bits(2.)), (21, 0, 2, 0), (1, 0, 1, first + 4),
                (20, 1, 1, short - 7))
        replace(short - 7, (2, 1, 2, 9), (23, 0, 4, 0), (5, 0, 0, 256),
                (1, 1, 1, short), (2, 1, 2, target), (24, 1, 1, 8), (20, 1, 1, short))
        replace(short + 4, (2, 0, 2, bits(decrement)))
    return bytes(data)


@unittest.skipUnless(shutil.which("g++"), "C++20 compiler required")
class MarkerSession(unittest.TestCase):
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

    def commands(self, raw):
        (self.world / "bw120.chl").write_bytes(raw)
        return "open", "bw120", "auto", self.world, self.root / (self._testMethodName + ".bwslot")

    def test_paired_paths_use_the_second_guide_and_survive_a_restart(self):
        from tools.bw_whale_probe import program
        image = editor("bw120")
        edt = self.world / "bw120.edt"
        self.addCleanup(edt.write_bytes, bytes(image))

        def guide(n, x, height, z):
            # A straight line with an independently chosen time guide.
            dt = 1279
            length = 36 + 44*n
            raw = bytearray(length)
            struct.pack_into("<II8xI", raw, 0, (99 << 16) | length, n, dt*(n-1))
            for i in range(n):
                def point(k, advance):
                    struct.pack_into("<3f", raw, 36 + 12*k, x+12.79*(i+advance), height, z)
                point(i, 0)
                point(n+2*i, 1/3)
                point(n+2*i+1, 2/3)
                struct.pack_into("<f", raw, 36 + 36*n + 4*i, dt*i)
                struct.pack_into("<f", raw, 36 + 40*n + 4*i, 10.0)
            return bytes(raw)

        def block(title, data):
            return struct.pack("<32sI", title, len(data)) + data

        after = 44 + struct.unpack_from("<I", image, 40)[0]
        for track, row in ((21, 221), (20, 230)):
            # Focus entries are indexed from zero, across camera groups.
            n = 30 - track
            origin = (float(track*10), 0.0, float(track*5))
            struct.pack_into("<3f", image, 52+2*452+row*76+48, *origin)
            path = bytes(4) + guide(n, 100, 8, 24) + guide(n, *origin)
            chunk = block(f"Track{track}".encode(), path)
            image[after:after+len(chunk)] = chunk
            after += len(chunk)
        image[after:] = block(b"End", bytes(len(image)-after-36))
        edt.write_bytes(image)
        op = self.commands(program("bw120", index=599)[0])
        with client(self.cli) as play:
            play(*op)
            first = play("step", 0, 2)["state"]["whales"]
            self.assertEqual([(w["track"],w["elapsed"],w["position"]) for w in first],
                             [(21,1,[210,0,105]),(20,1,[200,0,100])])
            play("step", 2, 20)
            mid = play("save")
            play("step", 22, 50)
            end = play("step", 72, 26)["state"]
            self.assertTrue(end["ended"])
            self.assertEqual((end["turns"],end["stop"],end["instructions"]),(98,"",1966))
            for w in end["whales"]:
                self.assertEqual(w["elapsed"],96)
                self.assertAlmostEqual(w["position"][0],10*w["track"]+95,delta=.001)
        with client(self.cli) as play:
            self.assertEqual(play(*op),mid)
            play("step",22,50)
            self.assertEqual(play("step",72,26)["state"],end)
        # A longer playback window may hold a completed guide, but must
        # still reject a short clock with no coverage beyond sample 96.
        short = bytearray(image)
        clock = short.index(b"Track21") + 40
        struct.pack_into("<I",short,clock+16,9500)
        struct.pack_into("<f",short,clock+36+36*9+4*8,9500.)
        edt.write_bytes(short)
        with client(self.cli) as play:
            play(*op[:-1],self.root/"short.bwslot")
            refused = play("step",0,2)["state"]
            self.assertEqual(refused["stop"],"whale_arguments")
            self.assertNotIn("whales",refused)
        # A corrupt guide must stop before creating the first whale.
        image[image.index(b"Track20")+40] ^= 1
        edt.write_bytes(image)
        with client(self.cli) as play:
            play(*op[:-1],self.root/"damaged.bwslot")
            refused = play("step",0,2)["state"]
            self.assertEqual(refused["stop"],"whale_arguments")
            self.assertNotIn("whales",refused)

    def test_overlapping_voices_resume_at_their_own_pcm_positions(self):
        from sdk.markers import autorun, words
        from tools.bw_speech_probe import inputs

        inputs(self.world)
        self.addCleanup((self.world / "bw120.camera").unlink)
        self.addCleanup(shutil.rmtree, self.world / "audio")
        speech = self.world / "audio/speech"
        # Generated mono PCM with different limits, 2048 main and 1024 extra.
        shutil.copyfile(speech / "7-58.wav", speech / "7-60.wav")
        shutil.copyfile(speech / "7-57.wav", speech / "7-59.wav")

        pause = (25, 1, 1, 0)
        code = [(22, 0, 1, 0), pause]

        def say(text, extra=0):
            code.extend([(2, 0, 6, extra), (2, 0, 1, text)] + [(2, 0, 3, 0)] * 3 +
                        [(2, 0, 6, 0), (5, 0, 0, 340)])

        def read(text, extra=0):
            code.extend([(2, 0, 6, extra), (2, 0, 1, text), (5, 0, 0, 458), (3, 0, 1, 0)])

        say(4412)
        code.append(pause)
        read(4412)
        say(4414)
        code.extend([pause] * 4)
        say(4413, 1)
        for _ in range(3):
            code.append(pause)
            read(4414)
            read(4413, 1)
        handler = len(code) + 2
        code[0] = (22, 0, 1, handler)
        code.extend([(25, 0, 1, 0), (20, 1, 1, handler + 1), (27, 0, 1, 0), (0, 0, 0, 0)])
        opening = self.commands(autorun(7, b"".join(words(*op, i) for i, op in enumerate(code, 1))))

        with client(self.cli) as play:
            play(*opening)
            play("step", 0, 3)
            for t in range(3, 7):
                started = play("mix", t, 0, 500, 200 * (t - 2), 0)
            self.assertEqual((started["state"]["voice_cursor"], started["state"]["extra_cursor"]), (800, 1))
            play("mix", 7, 0, 500, 1200, 400)
            saved = play("save")
            state = saved["state"]
            self.assertEqual(state["speech"][-2:], [[3, 1, 4414, 7, 60], [7, 1, 4413, 7, 59]])
            self.assertEqual((state["voice_cursor"], state["extra_cursor"]), (1200, 400))
            self.assertEqual(state["speech_checks"][-2:], [[8, 1, 4414, 1], [8, 1, 4413, 1]])
            self.assertTrue(opening[-1].read_bytes().startswith(b"BW-PLAY-5 "))
            for bad in (399, 1025):
                play("mix", 8, 0, 999, 1300, bad, error="Invalid extra playback cursor.")
                self.assertEqual(play("state"), saved)
            tail = play("mix", 8, 0, 900, 0, 1024)
        with client(self.cli) as play:
            self.assertEqual(play(*opening), saved)
            self.assertEqual(play("mix", 8, 0, 900, 0, 1024), tail)
            self.assertEqual(tail["state"]["speech_checks"][-2:], [[9, 1, 4414, 0], [9, 1, 4413, 1]])
            only_extra = play("save")
        with client(self.cli) as play:
            self.assertEqual(play(*opening), only_extra)
            play("mix", 9, 0, 0, 1, 0, error="Invalid playback cursor.")
            end = play("mix", 9, 0, 0, 0, 0)["state"]
            self.assertEqual((end["ended"], end["stop"], end["speech"]), (True, "", state["speech"]))
            self.assertEqual(end["speech_checks"][-2:], [[10, 1, 4414, 0], [10, 1, 4413, 0]])
            self.assertEqual(play("previous"), dict(saved, dirty=True))

    def test_later_dual_dialogue_uses_the_requested_channel_and_requires_a_complete_set(self):
        from sdk.markers import autorun, words
        from tools.bw_speech_probe import inputs
        inputs(self.world)
        self.addCleanup((self.world/"bw120.camera").unlink)
        self.addCleanup(shutil.rmtree,self.world/"audio")
        speech=self.world/"audio/speech"
        for cue in range(59,69):
            shutil.copyfile(speech/("7-57.wav" if cue in (59,62) else "7-58.wav"),speech/f"7-{cue}.wav")
        pause=(25,1,1,0)
        code=[(22,0,1,0),pause]

        def say(text,extra=0):
            code.extend([(2,0,6,extra),(2,0,1,text)]+[(2,0,3,0)]*3+[(2,0,6,0),(5,0,0,340)])

        def query(text,extra=0):
            code.extend([(2,0,6,extra),(2,0,1,text),(5,0,0,458),(3,0,1,0)])

        say(4412)
        code.append(pause)
        query(4412)
        say(4414)
        code.extend([pause]*4)
        say(4413,1)
        code.append(pause)
        say(4417)
        code.append(pause)
        query(4417)
        say(4415)
        code.append(pause)
        say(4416,1)
        for _ in range(2):
            code.append(pause)
            query(4415)
            query(4416,1)
        for text in range(4418,4423):
            code.append(pause)
            say(text)
        handler=len(code)+2
        code[0]=(22,0,1,handler)
        code.extend([(25,0,1,0),(20,1,1,handler+1),(27,0,1,0),(0,0,0,0)])
        opening=self.commands(autorun(7,b"".join(words(*op,i) for i,op in enumerate(code,1))))
        with client(self.cli) as play:
            play(*opening)
            issued=play("step",0,9)["state"]
            self.assertEqual(issued["speech"][-2:],[[8,1,4417,7,63],[9,1,4415,7,61]])
            play("mix",9,0,50,1234,0)
            pair=play("mix",10,0,50,2000,511)["state"]
            self.assertEqual(pair["speech_checks"][-2:],[[11,1,4415,1],[11,1,4416,1]])
            saved=play("save")
        with client(self.cli) as play:
            self.assertEqual(play(*opening),saved)
            for main,extra,err in [(2049,600,"Invalid playback cursor."),
                                   (2001,1025,"Invalid extra playback cursor.")]:
                play("mix",11,0,60,main,extra,error=err)
                self.assertEqual(play("state"),saved)
            ended=play("mix",11,0,60,0,970)["state"]
            self.assertEqual(ended["speech_checks"][-2:],[[12,1,4415,0],[12,1,4416,1]])
            tail=play("step",12,5)["state"]
            self.assertEqual([r[4] for r in tail["speech"]],[58,60,59,63,61,62,64,65,66,67,68])
            self.assertEqual(tail["stop"],"")
            (speech/"7-63.wav").unlink()
            play(*opening,error="Incomplete BW dialogue sequence.")
            self.assertEqual(play("state")["state"],tail)

    def test_parent_reads_the_child_signal_on_the_following_update(self):
        with client(self.cli) as play:
            play(*self.commands(marker_control()))
            waiting = play("step", 0, 30)["state"]
            self.assertFalse(waiting["ended"])
            self.assertEqual(waiting["reads"], 75)
            final = play("step", 30, 1)["state"]
            self.assertTrue(final["ended"])
            self.assertEqual((final["stop"], final["instructions"]), ("", 2626))

    def test_wrong_signal_or_writer_does_not_extend_the_wait(self):
        with client(self.cli) as play:
            for raw in (marker_control(writer=8), marker_control(signal=0.)):
                play(*self.commands(raw))
                stopped = play("step", 0, 40)["state"]
                self.assertEqual((stopped["stop"], stopped["turns"]), ("worker_wait_budget", 30))
            play(*self.commands(marker_control(passes=2, target=10)))
            stopped = play("step", 0, 40)["state"]
            self.assertEqual((stopped["stop"], stopped["turns"]), ("placed_start_scope", 30))
            self.assertEqual(len(stopped["effects"]), 1)

    def test_repeated_handoffs_survive_a_cold_restart_without_duplicate_effects(self):
        opening = self.commands(marker_control(passes=3))
        with client(self.cli) as play:
            play(*opening)
            play("step", 0, 29)
            waiting = play("save")
            final = play("step", 29, 11)
            state = final["state"]
            self.assertTrue(state["ended"])
            self.assertEqual((state["stop"], state["turns"]), ("", 39))
            self.assertEqual([row[0] for row in state["effects"]], [26, 31, 34])
            self.assertEqual([(t, task, cue) for t, task, cue, *_ in state["sounds"]],
                             [(26, 8, 50), (31, 9, 50), (34, 10, 50)])
        with client(self.cli) as play:
            self.assertEqual(play(*opening), waiting)
            self.assertEqual(play("step", 29, 11), final)

    def test_waking_writer_can_return_to_its_guard_after_eighteen_passes(self):
        # Keep the initial counter within its ordinary range. Twenty decrements
        # by a half include two returns beyond the unassisted loop budget.
        opening = self.commands(marker_control(passes=10, decrement=.5))
        with client(self.cli) as play:
            play(*opening)
            play("step", 0, 64)
            play("step", 64, 52)
            before = play("save")
            wake = play("step", 116, 1)
            self.assertFalse(wake["state"]["ended"])
            self.assertEqual(len(wake["state"]["effects"]), 19)
            self.assertEqual(before["state"]["effects"], wake["state"]["effects"])
            final = play("step", 117, 12)
            state = final["state"]
            self.assertTrue(state["ended"])
            self.assertEqual((state["stop"], state["turns"]), ("", 124))
            self.assertEqual([r[0] for r in state["effects"]], [26, 31, *range(34, 120, 5)])
            self.assertEqual([r[1] for r in state["sounds"]], list(range(8, 28)))
        with client(self.cli) as play:
            self.assertEqual(play(*opening), before)
            self.assertEqual(play("step", 116, 1), wake)
            self.assertEqual(play("step", 117, 12), final)

    def test_ended_children_do_not_exhaust_the_live_start_budget(self):
        opening = self.commands(marker_control(passes=8, decrement=.25))
        with client(self.cli) as play:
            play(*opening)
            for tick in (0, 64):
                play("step", tick, 64)
            before = play("save")
            final = play("step", 128, 56)
        state = final["state"]
        self.assertTrue(state["ended"])
        self.assertEqual((state["stop"], state["turns"], state["instructions"]), ("", 184, 6562))
        self.assertEqual([row[0] for row in state["effects"]], [26, 31, *range(34, 180, 5)])
        self.assertEqual([row[1] for row in state["sounds"]], list(range(8, 40)))
        with client(self.cli) as play:
            self.assertEqual(play(*opening), before)
            self.assertEqual(play("step", 128, 56), final)

    def test_timer_retries_and_starts_a_new_interval_after_thirty_two_waits(self):
        from tools.bw_wait_probe import program as wait_program
        raw, _ = wait_program("bw120", 5, nested=True, guarded=True, repeated=True)
        opening = self.commands(raw)
        # The second guarded pause ends at 229. Twenty-eight further pauses
        # of 35 updates take us to the start of interval 32.
        commands = ((1209, 1), (1210, 34), (1244, 35), (1279, 2))
        with client(self.cli) as play:
            play(*opening)
            for turn in range(0, 1209, 64):
                play("step", turn, min(64, 1209-turn))
            before = play("save")
            states = [play("step", *pair) for pair in commands]
        self.assertEqual([row["state"]["turns"] for row in states], [1210, 1244, 1279, 1281])
        self.assertEqual([row["state"]["script"] for row in states], [3, 3, 2, 0])
        self.assertTrue(all(not row["state"]["ended"] for row in states[:-1]))
        final = states[-1]["state"]
        self.assertTrue(final["ended"])
        self.assertEqual((final["stop"], final["instructions"]), ("", 5217))
        with client(self.cli) as play:
            self.assertEqual(play(*opening), before)
            self.assertEqual([play("step", *pair) for pair in commands], states)
