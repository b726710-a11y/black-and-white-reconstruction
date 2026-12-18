"""Generated CI highlight groups, including the negative second height offset."""
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
DRIVER = r"""
#include "highlight_records.hpp"
#include <iostream>
#include <iterator>
int main() {
    std::string bytes(std::istreambuf_iterator<char>{std::cin}, {});
    try {
        for (auto r : chl::entry::read_highlight_records(bytes))
            std::cout << r.saved_id << ' ' << r.info_id << ' ' << r.x << ' ' << r.z
                      << ' ' << r.script_id << ' ' << r.category << ' ' << r.scripted
                      << ' ' << r.height_offset << '\n';
    } catch (const std::runtime_error& error) {
        std::cerr << error.what();
        return 3;
    }
}
"""


def record(ref=5, identity=72, *, x=654321, z=876543, script_id=23, category=1,
           scripted=True, height_offset=-0.5):
    head = struct.pack("<IIIIIB", ref, 63, 0, 123, 0, 64 if scripted else 0)
    position = struct.pack("<IIfHI", x, z, 0., 0x8001, 2170)
    fields = struct.pack("<IIfIfff", x, z, height_offset, identity, 1., 1., 0.)
    return head + position + fields + struct.pack("<9I", 0, 0, 0, 0, 1, 0, script_id, category, 0xffffffff)


def group(*rows):
    return struct.pack("<I", len(rows)) + b"".join(rows)


@unittest.skipUnless(shutil.which("g++"), "C++20 compiler required")
class HighlightRecords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.binary = Path(work.name) / "highlights"
        subprocess.run(["g++", "-std=c++20", "-I", ROOT / "engine", "-x", "c++", "-",
                        "-o", cls.binary], input=DRIVER.encode(), check=True, timeout=20)

    def read(self, data, error=None):
        out = subprocess.run([self.binary], input=data, capture_output=True, timeout=4)
        if error:
            self.assertEqual(out.returncode, 3)
            self.assertFalse(out.stdout)
            self.assertIn(f"profile=ci version=8 stage=world cause={error} observed=", out.stderr.decode())
            self.assertIn(b" limit=", out.stderr)
            return
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertFalse(out.stderr)
        return [list(map(int, row.split())) for row in out.stdout.splitlines()]

    def test_distinct_identities_shared_coordinates_and_script_id(self):
        # A non-scripted entry can also carry a nonzero script identifier.
        original = bytearray(record(6, 12, category=2, scripted=False, height_offset=1.5))
        original[34] = 0x81
        data = group(record(), original, record(7, 63, script_id=0, category=0, height_offset=0.))
        self.assertEqual(self.read(b"x" + data + b"other"), [
            [72, 2170, 654321, 876543, 23, 1, 1, 0xbf000000],
            [12, 2170, 654321, 876543, 23, 2, 0, 0x3fc00000],
            [63, 2170, 654321, 876543, 0, 0, 1, 0],
        ])

    def test_incidental_tags_do_not_create_objects(self):
        noise = struct.pack("<III", 1, 7, 63) + bytes(95)
        other = record()[:4] + struct.pack("<I", 266) + record()[8:]
        self.assertEqual(self.read(noise + group(other) + bytes(50)), [])
        self.assertEqual(self.read(b""), [])
        self.assertEqual(len(self.read(noise + group(record()) + noise)), 1)

    def test_bad_streams_never_produce_a_partial_group(self):
        data = group(record(), record(6, 9))
        self.read(record(), "highlight_header")
        for end in (39, 101, 107, len(data)-1):
            with self.subTest(end=end):
                self.read(data[:end], "highlight_extent")
        self.read(struct.pack("<I", 0) + record(), "highlight_count")
        self.read(struct.pack("<I", 4097) + record(), "highlight_count")
        self.read(struct.pack("<I", 1) + data[4:], "highlight_group")
        self.read(group(record()) + group(record(6, 9)), "highlight_group")
        self.read(group(record(ref=0)), "highlight_reference")
        self.read(group(record(), record(8, 9)), "highlight_reference")
        self.read(group(record(identity=0)), "highlight_identity")
        self.read(group(record(), record(6, 72)), "highlight_identity")

    def test_malformed_fields(self):
        for offset in (4, 8, 16, 20, 33, 35, 55, 59, 63, 67, 83, 87, 102):
            with self.subTest(offset=offset):
                bad = bytearray(record(6, 9))
                bad[offset] ^= 1
                self.read(group(record(), bad), "highlight_layout")
        for offset in (29, 39, 43):
            with self.subTest(offset=offset):
                bad = bytearray(record())
                bad[offset] ^= 1
                self.read(group(bad), "highlight_position")
        self.read(group(record(height_offset=float("nan"))), "highlight_height")
        self.read(group(record(x=0xffffffff)), "highlight_cell")
        self.read(group(record(category=4)), "highlight_category")

    def test_category_three_requires_a_labelled_script_highlight(self):
        self.assertEqual(self.read(group(record(category=3)))[0][4:7],[23,3,1])
        self.read(group(record(category=3,scripted=False)), "highlight_category")
        self.read(group(record(category=3,script_id=0)), "highlight_category")
