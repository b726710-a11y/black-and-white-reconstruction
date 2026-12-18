"""Generated samples and SAD records only. No user audio, game or external decoder required."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import wave

from sdk import play_audio as audio


def segment(tag, body):
    return struct.pack("<32sI", tag, len(body)) + body


def chunk(tag, body):
    return struct.pack("<4sI", tag, len(body)) + body + bytes(len(body) % 2)


LATER = ((4415, 61), (4416, 62), (4418, 64), (4419, 65), (4420, 66), (4421, 67), (4422, 68))


def generated(voice=False, *, fifth=False, later=False):
    """IDs 1 and 2 share one wave. Only requested voice IDs have silent MP2 frames."""
    waves = bytearray()
    count = 68 if later else 63 if fifth else 60
    voices = {57: (3, 3300), 58: (5, 4722), 59: (4, 4109), 60: (7, 7789), 63: (6, 6297)}
    if later:
        for frames, (_, cue) in enumerate(LATER, 8):
            voices[cue] = frames, frames*1152-cue
    rows = bytearray(640 * count)
    for cue in range(1, count + 1):
        row = (cue - 1) * 640
        wave_id = 1 if cue == 2 else cue
        if wave_id == cue:
            offset = len(waves)
            if voice and cue in voices:
                fmt = struct.pack("<HHIIHHHHIHHHHII", 80, 1, 22050, 8000, 417, 0, 22, 2, 64000, 8, 0, 1, 24, 0, 0)
                frames, samples = voices[cue]
                data = (bytes.fromhex("fff580c0") + bytes(413)) * frames
                fact = chunk(b"fact", struct.pack("<I", samples))
            else:
                fmt = struct.pack("<HHIIHH", 1, 1, 22050, 44100, 2, 16)
                data = struct.pack("<hh", cue, -cue)
                fact = b""
            body = b"WAVE" + chunk(b"fmt ", fmt) + fact + chunk(b"data", data) + chunk(b"LIST", b"omit")
            waves += struct.pack("<4sI", b"RIFF", len(body) - len(data) % 2) + body
        struct.pack_into("<260s4I", rows, row, b"../ignore.wav", cue, wave_id, len(waves)-offset, offset)
        rows[row+292:row+308] = fmt[:16]
        struct.pack_into("<I", rows, row + 632, 1)
    return (b"LiOnHeAd" + segment(b"LHFileSegmentBankInfo", bytes(532)) +
            segment(b"LHAudioWaveData", waves) + segment(b"LHAudioBankSampleTable", struct.pack("<I", count) + rows))


class TestAudio(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Probă audio ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.source = self.root / "Audio"
        self.dest = self.root / "local"
        self.decoder = self.root / "decoder"
        self.decoder.touch()
        pins = patch.dict(audio.BANK_HASHES)
        pins.start()
        self.addCleanup(pins.stop)
        self.write_bank(audio.SCRIPT, generated())

    def write_bank(self, name, data):
        path = self.source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        audio.BANK_HASHES[name] = sha256(data).hexdigest()

    def check_pcm(self, path, expected):
        data = path.read_bytes()
        self.assertEqual(len(data), 44 + len(expected))
        self.assertEqual(data[36:40], b"data")
        with wave.open(BytesIO(data), "rb") as wav:
            self.assertEqual(wav.getparams()[:4], (1, 2, 22050, len(expected)//2))
            self.assertEqual(wav.readframes(wav.getnframes()), expected)

    def test_exact_one_based_samples_cli_no_external_tool_and_no_metadata(self):
        with patch.object(subprocess, "run") as decoder, redirect_stdout(StringIO()):
            audio.main([str(self.source), str(self.dest)])
            decoder.assert_not_called()
        self.assertEqual(sorted(p.name for p in self.dest.iterdir()), ["49.wav", "50.wav", "54.wav"])
        for cue in (49, 50, 54):
            self.check_pcm(self.dest / f"{cue}.wav", struct.pack("<hh", cue, -cue))
        self.assertEqual((self.source / audio.SCRIPT).read_bytes(), generated())
        self.assertFalse((self.root / "ignore.wav").exists())

    def test_two_voice_cues_use_their_own_frames_and_fact(self):
        self.write_bank(audio.VILLAGERS, generated(True))
        pcm = [struct.pack("<h", value) * (frames * 1152) for value, frames in ((37, 3), (-42, 5))]
        responses = [subprocess.CompletedProcess([], 0, data) for data in pcm]
        with patch.object(subprocess, "run", side_effect=responses) as decode:
            audio.import_audio(self.source, self.dest, ffmpeg=self.decoder)
            self.assertEqual(decode.call_count, 2)
            for request, frames in zip(decode.call_args_list, (3, 5)):
                args = request.args[0]
                self.assertEqual(args[0], self.decoder)
                self.assertEqual(args[args.index("-protocol_whitelist")+1], "pipe")
                self.assertEqual(len(request.kwargs["input"]), frames * 417)
                self.assertLessEqual(request.kwargs["timeout"], 5)
        self.check_pcm(self.dest / "speech/7-57.wav", pcm[0][:3300 * 2])
        self.check_pcm(self.dest / "speech/7-58.wav", pcm[1][:4722 * 2])
        self.assertFalse((self.dest / "speech/7-60.wav").exists())

    def test_optional_4414_uses_sample_60_only_with_explicit_decoder(self):
        self.write_bank(audio.VILLAGERS, generated(True))
        with self.assertRaisesRegex(ValueError, "requires --ffmpeg"):
            audio.import_audio(self.source, self.dest, speech_4414=True)
        self.assertFalse(self.dest.exists())
        pcm = [struct.pack("<h", n) * (frames * 1152) for n, frames in ((37, 3), (-42, 5), (21, 7))]
        results = [subprocess.CompletedProcess([], 0, data) for data in pcm]
        with patch.object(subprocess, "run", side_effect=results) as decoder, redirect_stdout(StringIO()):
            audio.main([str(self.source), str(self.dest), "--ffmpeg", str(self.decoder), "--speech-4414"])
            self.assertEqual([len(c.kwargs["input"]) for c in decoder.call_args_list], [417 * n for n in (3, 5, 7)])
        self.assertEqual(sorted(p.name for p in (self.dest / "speech").iterdir()),
                         ["7-57.wav", "7-58.wav", "7-60.wav"])
        for cue, samples, data in zip((57, 58, 60), (3300, 4722, 7789), pcm, strict=True):
            self.check_pcm(self.dest / f"speech/7-{cue}.wav", data[:samples * 2])

    def test_extra_voice_is_imported_only_after_4414_and_preserves_its_fact_count(self):
        self.write_bank(audio.VILLAGERS, generated(True))
        with patch.object(subprocess, "run") as decode, self.assertRaisesRegex(ValueError, "requires --speech-4414"):
            audio.import_audio(self.source, self.dest, ffmpeg=self.decoder, speech_4413=True)
        decode.assert_not_called()
        self.assertFalse(self.dest.exists())
        cues = ((57, 3, 3300), (58, 5, 4722), (60, 7, 7789), (59, 4, 4109))
        pcm = [struct.pack("<h", cue) * (frames * 1152) for cue, frames, _ in cues]
        args = [str(self.source), str(self.dest), "--ffmpeg", str(self.decoder), "--speech-4414", "--speech-4413"]
        for damaged in (True, False):
            results = [subprocess.CompletedProcess([], 0, raw) for raw in pcm]
            if damaged:
                results[-1].stdout = results[-1].stdout[:-2]
            with patch.object(subprocess, "run", side_effect=results) as decode, redirect_stdout(StringIO()):
                if damaged:
                    with self.assertRaisesRegex(ValueError, "incomplete voice decode"):
                        audio.import_audio(self.source, self.dest, ffmpeg=self.decoder, speech_4414=True, speech_4413=True)
                    self.assertFalse(self.dest.exists())
                else:
                    audio.main(args)
                self.assertEqual([len(c.kwargs["input"]) for c in decode.call_args_list],
                                 [frames * 417 for _, frames, _ in cues])
        for (cue, _, count), data in zip(cues, pcm, strict=True):
            self.check_pcm(self.dest / f"speech/7-{cue}.wav", data[:count * 2])

    def test_incomplete_4414_never_publishes_partial_audio(self):
        self.write_bank(audio.VILLAGERS, generated(True))
        results = [subprocess.CompletedProcess([], 0, bytes(frames * 1152 * 2)) for frames in (3, 5, 6)]
        with patch.object(subprocess, "run", side_effect=results), self.assertRaisesRegex(ValueError, "incomplete"):
            audio.import_audio(self.source, self.dest, ffmpeg=self.decoder, speech_4414=True)
        self.assertFalse(self.dest.exists())

    def test_4417_uses_63_after_extra_and_skips_intervening_samples(self):
        self.write_bank(audio.VILLAGERS, generated(True, fifth=True))
        args = [str(self.source), str(self.dest), "--ffmpeg", str(self.decoder), "--speech-4414", "--speech-4413"]
        rows = ((57,3,3300), (58,5,4722), (60,7,7789), (59,4,4109), (63,6,6297))
        for enabled in (False, True):
            cues = rows if enabled else rows[:-1]
            pcm = [struct.pack("<h", cue) * (frames*1152) for cue, frames, _ in cues]
            results = [subprocess.CompletedProcess([], 0, raw) for raw in pcm]
            dest = self.dest if enabled else self.root / "prior"
            command = [args[0], str(dest), *args[2:]]
            if enabled:
                command.append("--speech-4417")
            with patch.object(subprocess, "run", side_effect=results) as decoder, redirect_stdout(StringIO()):
                audio.main(command)
            self.assertEqual([len(c.kwargs["input"]) for c in decoder.call_args_list],
                             [frames*417 for _, frames, _ in cues])
            self.assertEqual({p.name for p in (dest / "speech").iterdir()},
                             {f"7-{cue}.wav" for cue, _, _ in cues})
            for (cue, _, count), data in zip(cues, pcm, strict=True):
                self.check_pcm(dest / f"speech/7-{cue}.wav", data[:count*2])

    def test_4417_rejects_missing_prefix_or_sample_and_incomplete_decode(self):
        options = dict(ffmpeg=self.decoder, speech_4414=True, speech_4413=True, speech_4417=True)
        self.write_bank(audio.VILLAGERS, generated(True))
        with patch.object(subprocess, "run") as decoder:
            for change, error in (({"speech_4417": 1}, "boolean"), ({"speech_4413": False}, "requires --speech-4413"),
                                  ({"ffmpeg": None}, "requires --ffmpeg"), ({}, "missing requested sample")):
                with self.subTest(change=change), self.assertRaisesRegex(ValueError, error):
                    audio.import_audio(self.source, self.dest, **(options | change))
            decoder.assert_not_called()
        self.write_bank(audio.VILLAGERS, generated(True, fifth=True))
        responses = [subprocess.CompletedProcess([], 0, bytes(n*1152*2)) for n in (3,5,7,4,5)]
        with patch.object(subprocess, "run", side_effect=responses), self.assertRaisesRegex(ValueError, "incomplete"):
            audio.import_audio(self.source, self.dest, **options)
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.root.glob(".audio-*")))

    def test_progressive_speech_selection_keeps_the_prefix_and_one_based_order(self):
        self.write_bank(audio.VILLAGERS, generated(True, later=True))
        flags = ["--speech-4414", "--speech-4413", "--speech-4417"]
        rows = [(57, 3, 3300), (58, 5, 4722), (60, 7, 7789), (59, 4, 4109), (63, 6, 6297)]
        for frames, (text, cue) in enumerate(LATER, 8):
            dest = self.root / str(text)
            flags.append(f"--speech-{text}")
            rows.append((cue, frames, frames*1152-cue))
            pcm = [struct.pack("<h", n) * (f*1152) for n, f, _ in rows]
            replies = [subprocess.CompletedProcess([], 0, raw) for raw in pcm]
            with patch.object(subprocess, "run", side_effect=replies) as decoder, redirect_stdout(StringIO()):
                audio.main([str(self.source), str(dest), "--ffmpeg", str(self.decoder), *flags])
            self.assertEqual([len(c.kwargs["input"]) for c in decoder.call_args_list],
                             [f*417 for _, f, _ in rows])
            self.assertEqual({p.name for p in (dest / "speech").iterdir()},
                             {f"7-{n}.wav" for n, _, _ in rows})
            for (n, _, count), data in zip(rows, pcm, strict=True):
                self.check_pcm(dest / f"speech/7-{n}.wav", data[:count*2])

    def test_later_speech_rejects_gaps_bad_flags_or_short_last_decode(self):
        self.write_bank(audio.VILLAGERS, generated(True, later=True))
        options = dict(ffmpeg=self.decoder, speech_4414=True, speech_4413=True, speech_4417=True)
        previous = 4417
        with patch.object(subprocess, "run") as decoder:
            for text, _ in LATER:
                options[f"speech_{text}"] = True
                with self.assertRaisesRegex(ValueError, f"--speech-{text} requires --speech-{previous}"):
                    audio.import_audio(self.source, self.dest, **(options | {f"speech_{previous}": False}))
                with self.assertRaisesRegex(ValueError, f"boolean for speech_{text}"):
                    audio.import_audio(self.source, self.dest, **(options | {f"speech_{text}": 1}))
                previous = text
            decoder.assert_not_called()
        replies = [subprocess.CompletedProcess([], 0, bytes(f*1152*2)) for f in (3, 5, 7, 4, 6, *range(8, 15))]
        replies[-1].stdout = replies[-1].stdout[:-2]
        with patch.object(subprocess, "run", side_effect=replies), self.assertRaisesRegex(ValueError, "incomplete"):
            audio.import_audio(self.source, self.dest, **options)
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.root.glob(".audio-*")))

    def test_second_voice_failure_does_not_publish_a_partial_directory(self):
        self.write_bank(audio.VILLAGERS, generated(True))
        responses = [subprocess.CompletedProcess([], 0, bytes(3 * 1152 * 2)),
                     subprocess.CompletedProcess([], 0, bytes(5 * 1152 * 2 - 2))]
        with patch.object(subprocess, "run", side_effect=responses) as decode:
            with self.assertRaisesRegex(ValueError, "incomplete voice decode"):
                audio.import_audio(self.source, self.dest, ffmpeg=self.decoder)
        self.assertEqual(decode.call_count, 2)
        self.assertFalse(self.dest.exists())

    def test_refuse_modified_bank_before_any_decode(self):
        self.write_bank(audio.VILLAGERS, generated(True))
        (self.source / audio.VILLAGERS).write_bytes(generated())
        with patch.object(subprocess, "run") as decode, self.assertRaisesRegex(ValueError, "unverified"):
            audio.import_audio(self.source, self.dest, ffmpeg=self.decoder)
        decode.assert_not_called()
        self.assertFalse(self.dest.exists())

    def test_invalid_layout_alias_number_span_flag_and_riff(self):
        blob = generated()
        row = blob.index(b"LHAudioBankSampleTable") + 40
        requested = row + 48 * 640
        start = 612 + struct.unpack_from("<I", blob, requested + 272)[0]
        for offset in (0, 40, row+640+272, requested+260, requested+264, requested+268,
                       requested+272, requested+292, requested+632, start+4, start+40):
            with self.subTest(offset=offset):
                damaged = bytearray(blob)
                damaged[offset] ^= 1
                self.write_bank(audio.SCRIPT, damaged)
                with self.assertRaises(ValueError):
                    audio.import_audio(self.source, self.dest)
                self.assertFalse(self.dest.exists())

    def test_decoder_boundary_no_partial_import(self):
        self.write_bank(audio.VILLAGERS, generated(True))
        before = set(self.root.iterdir())
        for bad in (subprocess.CompletedProcess([], 1, b""), subprocess.CompletedProcess([], 0, b"xx"),
                    subprocess.TimeoutExpired("decoder", 5)):
            with patch.object(subprocess, "run", side_effect=[bad]), self.assertRaises(ValueError):
                audio.import_audio(self.source, self.dest, ffmpeg=self.decoder)
            self.assertEqual(set(self.root.iterdir()), before)
        for decoder in (Path("relative"), self.source / audio.SCRIPT):
            with patch.object(subprocess, "run") as decode, self.assertRaises(ValueError):
                audio.import_audio(self.source, self.dest, ffmpeg=decoder)
            decode.assert_not_called()

    def test_malformed_mp2_or_impossible_fact_rejected_before_decode(self):
        frame = bytes.fromhex("fff580c0") + bytes(413)
        for payload, samples in ((frame[:-1], 500), (frame, 1153), (frame, 0), (bytes(417), 100)):
            with patch.object(subprocess, "run") as decode, self.assertRaises(ValueError):
                audio._decode_voice(self.decoder, payload, samples)
            decode.assert_not_called()

    def test_new_output_only_and_no_files_left_after_failure(self):
        with self.assertRaises(ValueError):
            audio.import_audio(self.source, self.source / "new")
        with patch.object(audio.session, "_write", side_effect=OSError("disk full")), self.assertRaises(OSError):
            audio.import_audio(self.source, self.dest)
        self.assertFalse(self.dest.exists())
        self.dest.mkdir()
        (self.dest / "49.wav").write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            audio.import_audio(self.source, self.dest)
        self.assertEqual((self.dest / "49.wav").read_bytes(), b"keep")
