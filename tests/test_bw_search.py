"""Synthetic marker search and move in the persistent BW worker group."""
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from sdk.landscape import prepare
from tools.check_level import level_bytes
from tools.check_live_session import client
from tools.check_world import editor, landscape
from tools.property_probe import bits

if __package__:
    from .test_bw_live_marker import marker_control
else:
    from test_bw_live_marker import marker_control


ROOT = Path(__file__).resolve().parents[1]


def search_control(first=508., second=511., *, exclude=0, radius=2.5, wrong_marker=False):
    """Spend three spare diagnostic reads in our wake fixture on a second-pass search."""
    data = bytearray(marker_control(passes=2))
    count = struct.unpack_from("<I", data, 8)[0]
    start = 12
    for _ in range(count):
        start = data.index(0, start) + 1
    size = struct.unpack_from("<I", data, start)[0]
    start += 4
    rows = [op[:4] for op in struct.iter_unpack("<5I", data[start:start + size * 20])]

    def write(pc, *ops):
        for i, op in enumerate(ops, pc):
            struct.pack_into("<4I", data, start + i * 20, *op)

    def load(slot):
        return (2, 1, 2, slot)

    def store(slot):
        return (3, 1, 2, slot)

    # Objects 1 and 2 start on markers 2 and 5. Marker 4 is independent.
    # Their heights differ, so a 3D radius would miss the intended target.
    markers = [i for i, op in enumerate(rows) if op == (5, 0, 0, 27)][:6]
    for number, x in ((2, first), (4, 510.), (5, second)):
        write(markers[number-1]-6, (2, 0, 2, bits(x)))
        write(markers[number-1]-2, (2, 0, 2, bits(610.)))

    long_wait, pause = [i for i, op in enumerate(rows) if op[0] == 21]
    old = pause - 8
    inner = next(i for i in range(long_wait, 0, -1) if rows[i][0] == 22)
    handler = rows[inner][3]
    delta = 15
    for pc in range(old, handler + 6):
        op, mode, kind, value = rows[pc]
        if op in (1, 20) and value >= old:
            value += delta
        write(pc + delta, (op, mode, kind, value))
    write(inner, (22, 0, 1, handler + delta))
    write(inner + 8, (1, 1, 1, handler - 2 + delta))
    center, direction, result = count + 1, count + 3, count + 4
    check = old + delta
    position = (5, 0, 0, 23)
    valid = (23, 0, 4, 0), (5, 0, 0, 256)
    # On the first pass, send object 1. Later, look for a placed 8/5
    # near the supplied marker. Only a live result may move and turn.
    write(long_wait - 2, (1, 1, 1, long_wait + 5))
    write(long_wait + 2, load(9), store(result), (20, 1, 1, check),
          (2, 0, 1, 8), (2, 0, 1, 5), load(center), position, (2, 0, 2, bits(radius)),
          (2, 0, 6, exclude), (5, 0, 0, 51), store(result),
          load(result), *valid, (1, 1, 1, check - 3),
          load(result), load(direction if wrong_marker else center), position, (5, 0, 0, 24),
          load(result), load(direction), position, (5, 0, 0, 34), (20, 1, 1, check),
          (2, 0, 6, 1), (1, 1, 1, check), (20, 1, 1, check))
    write(check, load(result))
    write(check + 4, load(result))
    return bytes(data)


@unittest.skipUnless(shutil.which("g++"), "C++20 compiler required")
class MarkerSearch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.world = Path(temp.name).resolve()
        cls.cli = cls.world / "live"
        subprocess.run(["g++", "-std=c++20", "-ffp-contract=off", "-pthread", "runtime/live.cpp",
                        "runtime/live_main.cpp", "engine/reader.cpp", "engine/script.cpp", "-o", cls.cli],
                       cwd=ROOT, timeout=30, check=True)
        for extension, data in (("edt", editor("bw120")), ("lnd", landscape()),
                                ("bwmesh", prepare(None, "bw120"))):
            (cls.world / ("bw120." + extension)).write_bytes(data)

    def exercise(self, raw, extra=b""):
        (self.world / "bw120.chl").write_bytes(raw)
        (self.world / "bw120.txt").write_bytes(level_bytes("bw120") + extra)
        with tempfile.TemporaryDirectory() as slots, client(self.cli) as play:
            play("open", "bw120", "auto", self.world, Path(slots).resolve() / "test.bwslot")
            before = play("step", 0, 29)["state"]
            return before, play("step", 29, 12)["state"]

    def test_selects_nearest_moves_same_instance_and_keeps_other(self):
        for a, b, target in ((508., 511., 2), (509., 512., 1)):
            with self.subTest(target=target):
                before, after = self.exercise(search_control(a, b))
                self.assertEqual(after["stop"], "")
                self.assertTrue(after["ended"])
                self.assertEqual([e[2] for e in after["effects"]], [1, target])
                self.assertEqual(len(after["objects"]), 2)
                self.assertEqual(before["objects"][2-target], after["objects"][2-target])
                moved = after["objects"][target-1]
                self.assertEqual(moved["id"], target)
                self.assertEqual(moved["position"][::2], [510., 610.])
                self.assertNotEqual(moved["position"][1], 12.)

    def test_miss_skips_handoff_but_finishes_the_pause(self):
        before, after = self.exercise(search_control(507., 613.))
        self.assertEqual(after["stop"], "")
        self.assertTrue(after["ended"])
        self.assertEqual(after["objects"], before["objects"])
        self.assertEqual(after["effects"], before["effects"])
        self.assertEqual(after["sounds"], before["sounds"])

    def test_ambiguous_or_unindexed_input_stops_before_moving(self):
        declared = b'CREATE_MOBILE_STATIC("510,610", 5, 0, 0, 0, 0, 1)\r\n'
        for raw, extra, reason in (
                (search_control(509., 511.), b"", "placed_near_tie"),
                (search_control(), declared, "placed_near_initial"),
                (search_control(exclude=1), b"", "placed_near_arguments"),
                (search_control(radius=0.), b"", "placed_near_arguments"),
                (search_control(wrong_marker=True), b"", "placed_near_scope")):
            with self.subTest(reason=reason):
                before, after = self.exercise(raw, extra)
                self.assertEqual(after["stop"], reason)
                self.assertEqual(after["objects"], before["objects"])
                self.assertEqual(after["effects"], before["effects"])
