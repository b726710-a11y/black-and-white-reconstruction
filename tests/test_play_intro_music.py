"""Synthetic music table and decoder responses. No owner audio or external decoder."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import wave

from sdk import play_intro_music as music


def generated():
    def segment(tag, body):
        return struct.pack("<32sI", tag, len(body)) + body
    frame = b"\xff\xf4\xc0\x00" + bytes(831)
    audio = frame * 3705
    info = bytes(8) + struct.pack("<I", 1) + bytes(520)
    table = bytearray(4 + 640 * 177)
    struct.pack_into("<HH", table, 0, 177, 0)
    for i in range(177):
        row = 4 + 640 * i
        struct.pack_into("<4I", table, row + 260, i + 1, i + 1, 17535 if i < 176 else 7515, 17535 * i)
        struct.pack_into("<HHIIHH", table, row + 292, 1, 2, 22050, 88200, 4, 16)
        struct.pack_into("<I", table, row + 632, 1)
    return (b"LiOnHeAd" + segment(b"LHFileSegmentBankInfo", info) + segment(b"LHAudioWaveData", audio)
            + segment(b"LHAudioBankSampleTable", table))


class MusicTest(unittest.TestCase):
    def test_layout(self):
        raw = generated()
        self.assertEqual(len(raw), music.BANK_SIZE)
        self.assertEqual(len(music._track(raw)), 3093675)
        for i in (0, 40, 52, 608, 612, 612 + 3704 * 835, -640 + 268, -640 + 272, -640 + 292, -640 + 632):
            altered = bytearray(raw)
            altered[i] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                music._track(altered)
        with self.assertRaises(ValueError):
            music._track(raw[:-1])

    def test_import(self):
        raw = generated()
        with tempfile.TemporaryDirectory() as work, patch.object(music.subprocess, "run") as run:
            source = Path(work).resolve() / "Audio"
            bank = source / music.BANK
            bank.parent.mkdir(parents=True)
            bank.write_bytes(raw)
            decoder = source.parent / "decoder"
            decoder.touch()
            with self.assertRaises(ValueError):
                music.intro_music(source, ffmpeg=decoder)
            run.assert_not_called()
            with patch.object(music, "BANK_SHA256", sha256(raw).hexdigest()):
                for program in (None, "ffmpeg", bank):
                    with self.assertRaises(ValueError):
                        music.intro_music(source, ffmpeg=program)
                run.assert_not_called()
                run.return_value = subprocess.CompletedProcess([], 0, bytes(4268160 * 4))
                wav = music.intro_music(source, ffmpeg=decoder)
                self.assertEqual(len(wav), 17072684)
                with wave.open(BytesIO(wav)) as reader:
                    self.assertEqual(reader.getparams()[:4], (2, 2, 22050, 4268160))
                self.assertEqual(run.call_args.kwargs["input"], music._track(raw))
                self.assertIn("pipe:0", run.call_args.args[0])
                self.assertIn("pipe:1", run.call_args.args[0])
                run.return_value = subprocess.CompletedProcess([], 0, b"")
                with self.assertRaises(ValueError):
                    music.intro_music(source, ffmpeg=decoder)
                run.side_effect = subprocess.TimeoutExpired("decoder", 6)
                with self.assertRaises(ValueError):
                    music.intro_music(source, ffmpeg=decoder)


if __name__ == "__main__":
    unittest.main()
