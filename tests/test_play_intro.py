"""Synthetic pinned byte strings and a simulated encoder. No media or external tools."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from sdk import play_intro as intro


SOURCE = b"synthetic source"
VIDEO = b"synthetic display file"


class IntroImport(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Probă video ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.source = self.root / "fixture.bik"
        self.source.write_bytes(SOURCE)
        self.decoder = self.root / "encoder"
        self.decoder.touch()
        self.dest = self.root / "world" / "intro.ogv"
        self.dest.parent.mkdir()
        pins = patch.multiple(intro, SOURCE_SIZE=len(SOURCE), SOURCE_SHA256=sha256(SOURCE).hexdigest(),
                              LIMIT=len(VIDEO), SHA256=sha256(VIDEO).hexdigest())
        pins.start()
        self.addCleanup(pins.stop)
        run = patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, VIDEO))
        self.run = run.start()
        self.addCleanup(run.stop)

    def test_explicit_import_cli_and_reimport(self):
        output = StringIO()
        with redirect_stdout(output):
            intro.main([str(self.source), str(self.dest), "--ffmpeg", str(self.decoder)])
        self.assertEqual(output.getvalue().strip(), str(self.dest))
        self.assertEqual(self.source.read_bytes(), SOURCE)
        self.assertEqual(intro.FILE, self.dest.name)
        self.assertEqual(intro.validate(self.dest.read_bytes()), VIDEO)
        self.assertEqual(list(self.dest.parent.iterdir()), [self.dest])
        self.run.assert_called_once()
        command, = self.run.call_args.args
        self.assertEqual(command[0], self.decoder)
        self.assertNotIn(str(self.source), map(str, command))
        self.assertNotIn(str(self.dest), map(str, command))
        self.assertEqual(command[-3:], ["-f", "ogv", "pipe:1"])
        for flag, value in (("-protocol_whitelist", "pipe"), ("-f", "bink"), ("-i", "pipe:0"),
                            ("-c:v", "libtheora"), ("-g", "1"), ("-map", "0:v:0")):
            self.assertEqual(command[command.index(flag)+1], value)
        self.assertIn("-an", command)
        self.assertIn("-xerror", command)
        self.assertEqual([command[i+1] for i, x in enumerate(command) if x == "-threads"], ["1", "1"])
        self.assertEqual(command.count("+bitexact"), 4)
        self.assertEqual(self.run.call_args.kwargs, dict(input=SOURCE, stdout=subprocess.PIPE,
                                                         stderr=subprocess.DEVNULL, timeout=120))

    def test_invalid_source_before_conversion(self):
        for data in (b"", SOURCE[:-1], SOURCE+b"x", SOURCE[:-1]+b"x"):
            self.source.write_bytes(data)
            with self.assertRaises(ValueError):
                intro.import_intro(self.source, self.dest, ffmpeg=self.decoder)
            self.assertEqual(self.source.read_bytes(), data)
        self.run.assert_not_called()
        self.assertFalse(self.dest.exists())

    def test_explicit_separate_encoder_only(self):
        for decoder in (None, "ffmpeg", self.root, self.source):
            with self.assertRaises(ValueError):
                intro.import_intro(self.source, self.dest, ffmpeg=decoder)
        self.run.assert_not_called()

    def test_reject_links_at_each_boundary(self):
        link = self.root / "link"
        try:
            link.symlink_to(self.source)
        except OSError:
            self.skipTest("symlinks unavailable")
        for source, decoder in ((link, self.decoder), (self.source, link)):
            with self.assertRaises(ValueError):
                intro.import_intro(source, self.dest, ffmpeg=decoder)
        self.dest.symlink_to(self.root / "missing")
        with self.assertRaises(FileExistsError):
            intro.import_intro(self.source, self.dest, ffmpeg=self.decoder)
        self.run.assert_not_called()
        self.assertTrue(self.dest.is_symlink())
        self.assertFalse((self.root / "missing").exists())

    def test_failed_or_changed_output_never_published(self):
        for data in (b"", VIDEO[:-1], VIDEO+b"x", VIDEO[:-1]+b"x"):
            with self.assertRaises(ValueError):
                intro.validate(data)
            self.run.return_value = subprocess.CompletedProcess([], 0, data)
            with self.assertRaisesRegex(ValueError, "unverified"):
                intro.import_intro(self.source, self.dest, ffmpeg=self.decoder)
        self.run.return_value = subprocess.CompletedProcess([], 1, VIDEO)
        with self.assertRaisesRegex(ValueError, "failed"):
            intro.import_intro(self.source, self.dest, ffmpeg=self.decoder)
        self.run.side_effect = subprocess.TimeoutExpired("ffmpeg", 120)
        with self.assertRaisesRegex(ValueError, "timed out"):
            intro.import_intro(self.source, self.dest, ffmpeg=self.decoder)
        self.assertFalse(list(self.dest.parent.iterdir()))

    def test_existing_or_concurrent_output_survives(self):
        def finish(*args, **kwargs):
            self.dest.write_bytes(b"other")
            return subprocess.CompletedProcess([], 0, VIDEO)
        self.run.side_effect = finish
        for _ in range(2):
            with self.assertRaises(FileExistsError):
                intro.import_intro(self.source, self.dest, ffmpeg=self.decoder)
            self.assertEqual(self.dest.read_bytes(), b"other")
        self.run.assert_called_once()
        self.assertEqual(list(self.dest.parent.iterdir()), [self.dest])
