"""Only synthetic Info blocks, including unaligned candidate positions."""
import math
import struct
import unittest

from sdk.widescreen_info import decode


def block(*, seconds=1.75, profile="ci", offsets=(12001,)):
    size = {"ci": 627206, "bw120": 582022}[profile]
    data = bytearray(struct.pack("<40sI", b"LiOnHeAdInfo", size) + bytes(size))
    for at in offsets:
        pos = at - 24 - 22*136 - 12
        struct.pack_into("<6f", data, pos, 1., 1., .5, .2, -.1, .1)
        for i in range(22):
            struct.pack_into("<2I", data, pos + 24 + i*136, i + 1, i + 2)
        struct.pack_into("<5f2i", data, at - 12, 1., .25, .75, 120., seconds, 9, 3)
        struct.pack_into("<2f", data, at + 16, -.25, .25)
        for i in range(41):
            struct.pack_into("<7I2fIfI4f2ifI", data, at + 408 + 80*i,
                             i, 10, 4, 10, 7, 0, 1, 25., .5, 0, 0., 0, 1., 2.,
                             1.5, .003, -1, 4, .001, 2)
    return data


class WidescreenInfo(unittest.TestCase):
    def test_scans_both_editions_with_different_positions_and_durations(self):
        for profile, at, seconds, ms in (("ci", 12001, 1.75, 1750),
                                         ("ci", 190301, .1, 100),
                                         ("bw120", 99842, 3., 3000)):
            result = decode(profile, block(profile=profile, offsets=(at,), seconds=seconds))
            self.assertEqual(result["help_system_offset"], at)
            self.assertEqual(result["duration_offset"], at + 4)
            self.assertEqual(result["transition_ms"], ms)
            self.assertFalse(result["display_samples_verified"])

    def test_header_size_and_edition(self):
        data = block()
        for bad in (b"", data[:-1], data + b"x", b"X" + data[1:], data[:40] + bytes(4) + data[44:]):
            with self.assertRaises(ValueError):
                decode("ci", bad)
        for wrong in ("other", "bw120"):
            with self.assertRaises(ValueError):
                decode(wrong, data)

    def test_does_not_use_the_duration_to_resolve_ambiguity(self):
        data = block(offsets=(25000, 34000))
        struct.pack_into("<f", data, 34004, math.nan)
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            decode("ci", data)
        with self.assertRaisesRegex(ValueError, "missing"):
            decode("ci", block(offsets=()))

    def test_rejects_bad_neighbors_and_nonrepresentable_durations(self):
        at = 12001
        for offset, fmt, value in ((-12, "f", 0.), (-16, "I", 1), (16, "f", math.nan),
                                   (408 + 20, "I", 2), (408 + 80*40 + 76, "I", 3),
                                   (0, "f", -1.), (12, "i", -1)):
            data = block()
            struct.pack_into("<" + fmt, data, at + offset, value)
            with self.assertRaises(ValueError):
                decode("ci", data)
        for bad in (0., -1., math.inf, math.nan, 1.00025, 1.e10):
            with self.assertRaises(ValueError):
                decode("ci", block(seconds=bad))
