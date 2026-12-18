"""Synthetic inactive HelpSystem records and typed completion sequences."""
import math
import struct
import unittest

from tools.ci_display_probe import flags, terminal_time


def inactive(value, offset=347):
    data = bytearray(offset + 4 + 16 * 1024)
    for position in (offset - 152, offset - 120):
        struct.pack_into("<I", data, position, 6)
    struct.pack_into("<f10I", data, offset - 40, value, 2, 1, 0, 3, 0, 1, 0, 0, 0, 1024)
    return data


class ClosedDisplay(unittest.TestCase):
    def test_inactive_slot_and_sentinel(self):
        for offset in (152, 301, 1420):
            self.assertEqual(terminal_time(inactive(3421., offset)), 3421)
        self.assertIsNone(terminal_time(inactive(-float.fromhex("0x1.fffffep127"))))

    def test_incomplete_duplicate_and_inconsistent_history(self):
        data = inactive(401.)
        for bad in (data[:-1], data + data, inactive(math.inf), inactive(-1.), inactive(.25)):
            with self.assertRaises(ValueError):
                terminal_time(bad)
        for offset in (-152, -120, -92, -48, -44, -36, -4, 0, 4):
            bad = bytearray(data)
            struct.pack_into("<I", bad, 347 + offset, 7)
            with self.assertRaises(ValueError):
                terminal_time(bad)

    def test_polling_requires_a_success_before_the_reversal(self):
        yes, no = ("PUSH", 1, 6), ("PUSH", 0, 6)
        start = [yes, yes, ("POP", 1), no]
        end = [yes, ("POP", 0), no]
        sample = {3: start, 4: [no], 5: end}
        self.assertEqual(flags(405, sample), ([(3, 0), (4, 0), (5, 1)], [(5, 0)]))
        for bad in ({3: start, 5: end}, {**sample, 4: [yes]}, {**sample, 4: [("PUSH", 0, 2)]},
                    {**sample, 5: [no, ("POP", 0), no]}, {**sample, 5: [yes, ("POP", 1), no]}):
            with self.assertRaises(ValueError):
                flags(405, bad)
