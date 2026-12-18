"""Only generated color planes, hashes and directory names. No game required."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from sdk import play_audio, play_effect


class Trail(unittest.TestCase):
    def test_exact_row_channel_order_and_extent(self):
        rgb = bytes(b for y in range(256) for x in range(256) for b in (x, y, x ^ y))
        alpha = bytes((x+y) % 256 for y in range(256) for x in range(256))
        pixels = play_effect.pack(rgb, alpha)
        self.assertEqual(len(pixels), 12296)
        self.assertEqual(pixels[:8], b"BWFX01\r\n")
        for x, y in ((0, 0), (31, 31), (32, 0), (64, 15), (95, 31)):
            start = 8 + 4*(96*y+x)
            row = y+192
            self.assertEqual(pixels[start:start+4], bytes((x, row, x ^ row, (x + row) % 256)))
        for first, second in ((rgb[:-1], alpha), (rgb, alpha+b"0")):
            with self.assertRaises(ValueError):
                play_effect.pack(first, second)

    def test_each_plane_and_prepared_data_are_authenticated(self):
        rgb, alpha = bytes(196608), bytes([42])*65536
        frames = play_effect.pack(rgb, alpha)
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            planes = []
            for name, channels, block in (("misc0.raw",3,rgb), ("misc0a.raw",1,alpha)):
                (folder/name).write_bytes(block)
                planes.append((name, channels, sha256(block).hexdigest()))
            with patch.multiple(play_effect, _PLANES=planes, DIGEST=sha256(frames).hexdigest()):
                self.assertEqual(play_effect.read(folder), frames)
                for data in (frames[:-1], frames+b"0", b"A"+frames[1:], frames[:-1]+b"x"):
                    with self.assertRaises(ValueError):
                        play_effect.validate(data)
                (folder/"misc0a.raw").write_bytes(alpha[:-1]+b"x")
                with self.assertRaises(ValueError):
                    play_effect.read(folder)

    def test_neither_cue_can_be_substituted(self):
        wave = play_audio._canonical(bytes(8))
        required = {101:(4,sha256(wave).hexdigest()), 152:(4,"0"*64)}
        with patch.object(play_audio, "INTRO_CUES", required):
            self.assertEqual(play_audio.check_intro_sound(101, wave), wave)
            for cue, data in ((101, wave[:-1]), (152, wave), (101, wave[:-1]+b"x")):
                with self.assertRaises(ValueError):
                    play_audio.check_intro_sound(cue, data)
