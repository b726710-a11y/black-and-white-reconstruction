"""Exercise the CI flower reader directly with generated little-endian records."""
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
DRIVER = r"""
#include "flower_records.hpp"
#include <iostream>
#include <iterator>
int main() {
    std::string bytes(std::istreambuf_iterator<char>{std::cin}, {});
    try {
        for (auto r : chl::entry::read_flower_records(bytes))
            std::cout << r.saved_id << ' ' << r.info_id << ' ' << r.x << ' ' << r.z
                      << ' ' << r.life << ' ' << r.scale << ' ' << r.angle << '\n';
    } catch (const std::runtime_error& error) {
        std::cerr << error.what();
        return 3;
    }
}
"""


def record(ref=5, identity=72, info=301, x=654321, z=876543, flags=0x8003):
    """Deliberately unrelated reference, object and information indices."""
    header = struct.pack("<IIIIIB", ref, 266, 0, 123, 0, 0x40)
    position = struct.pack("<III", x, z, 0)
    data = position + struct.pack("<HI", flags, info) + position
    fields = struct.pack("<IfffI", identity, 0.75, 1.5, -0.5, 0)
    tail = struct.pack("<IBfff", 0, 8, 1.0, 0.0, 0.0)
    return header + data + fields + tail


@unittest.skipUnless(shutil.which("g++"), "C++20 compiler required")
class FlowerRecords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.binary = Path(work.name) / "flowers"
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

    def test_file_order_shared_positions_and_distinct_ids(self):
        data = b"x" + record() + record(6, 9, 266, flags=0x8103) + b"other" + record(266, 266, 301, 1, 0)
        values = [0x3f400000, 0x3fc00000, 0xbf000000]
        self.assertEqual(self.read(data), [
            [72, 301, 654321, 876543, *values],
            [9, 266, 654321, 876543, *values],
            [266, 301, 1, 0, *values],
        ])

    def test_incidental_tags_and_other_object_types(self):
        # A non-object word 266 followed by zeroes also has two equal triples.
        noise = struct.pack("<IIII", 45, 266, 0, 10) + bytes(128)
        other = record()[:4] + struct.pack("<I", 105) + record()[8:]
        self.assertEqual(self.read(noise + other), [])
        self.assertEqual(self.read(b""), [])

    def test_bad_record_after_good_one_does_not_return_partial_state(self):
        data = record(6, 9)
        for end in (21, 33, 54, 70, 87):
            with self.subTest(end=end):
                self.read(record() + data[:end], "flower_extent")
        self.read(record() + record(6, 72), "flower_identity")
        self.read(record() + record(5, 9), "flower_reference")
        self.read(record() + data[4:], "flower_reference")
        self.read(record(identity=0), "flower_identity")
        self.read(record(ref=0), "flower_reference")
        self.read(record(info=0), "flower_info")

    def test_position_layout_and_float_fields_are_validated(self):
        self.read(record(z=0xffffffff), "flower_cell")
        self.read(record(flags=0x8203), "flower_layout")
        for index, cause in ((8, "flower_layout"), (20, "flower_layout"),
                             (29, "flower_position"), (33, "flower_layout"),
                             (39, "flower_position"), (47, "flower_position"),
                             (67, "flower_layout"), (87, "flower_layout")):
            data = bytearray(record())
            data[index] ^= 1
            with self.subTest(index=index):
                self.read(data, cause)
        for index in (55, 59, 63):
            data = bytearray(record())
            struct.pack_into("<I", data, index, 0x7fc00000)
            self.read(data, "flower_float")

    def test_count_is_bounded_even_for_distinct_ids(self):
        self.read(b"".join(record(i, i) for i in range(1, 4098)), "flower_records")
