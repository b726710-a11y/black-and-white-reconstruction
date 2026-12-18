"""Use invented files and a disposable home. No game, display or XP image required."""
import errno
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from play import install, media, start
from tools.inventory import stamp


class PlayTest(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)

    def test_read_only_and_ambiguous_names(self):
        view = media.Files()
        view.add("game/Fiction", None, b"example", 7)
        self.assertEqual(view.read("/game/Fiction", 3, 2, 0), b"amp")
        for path in ("game/../bad", "game//bad", "game/Fiction", "game/Fiction/child", "game"):
            with self.assertRaises(ValueError):
                view.add(path, None, b"", 0)
        with self.assertRaises(OSError) as exc:
            view.open("/game/Fiction", os.O_RDWR)
        self.assertEqual(exc.exception.errno, errno.EROFS)
        self.assertTrue(view.getattr("/game")["st_mode"] & 0o200)

    def test_source_change_and_short_read(self):
        view = media.Files()
        source = self.root / "source"
        source.write_bytes(b"abcd")
        view.sources[source] = stamp(source.stat())
        view.add("demo", source, "file", 4)
        with patch.object(media, "read7", return_value=b"abc"):
            with self.assertRaises(OSError):
                view.read("/demo", 4, 0, 0)
        source.write_bytes(b"changed")
        with self.assertRaises(OSError):
            view.check_sources()

    def test_one_session_per_profile(self):
        with start.locked(self.root / "a"), start.locked(self.root / "b"):
            with self.assertRaises(RuntimeError):
                with start.locked(self.root / "a"):
                    self.fail("duplicate launch")
        with start.locked(self.root / "a"):
            pass
        (self.root / "link").symlink_to(self.root / "a")
        with self.assertRaises(RuntimeError):
            with start.locked(self.root / "link"):
                self.fail("unexpected link")

    def test_program_pinned_to_edition_and_archive(self):
        private = self.root / "play-deps"
        private.mkdir()
        archive = self.root / "test.zip"
        raw = b"synthetic version one"
        with zipfile.ZipFile(archive, "w") as data:
            data.writestr("a", raw)
        config = dict(archive=str(archive), member="a",
                      archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
                      sha256=hashlib.sha256(raw).hexdigest())
        (private / "programs.json").write_text(json.dumps({"bw120": config, "ci": config}))
        reference = {"versions": {
            "BW1W120": {"inputs_sha1": {"a.exe": hashlib.sha1(raw, usedforsecurity=False).hexdigest()}},
            "BW1WCI": {"inputs_sha1": {"b.exe": "0"*40}}}}
        with patch.object(media, "LAB", self.root / "lab"), patch.object(media, "REFERENCE", reference):
            self.assertEqual(media.program("bw120"), raw)
            with self.assertRaises(ValueError):
                media.program("ci")
            archive.write_bytes(b"modified")
            with self.assertRaises(ValueError):
                media.program("bw120")

    def test_no_network_or_shared_home(self):
        cmd = list(map(str, start.sandbox("ci", self.root / "view", self.root / "ci",
                                          "77", self.root / "auth", self.root / "silent")))
        for word in ("--unshare-all", "--clearenv", "--overlay", "--die-with-parent", "eden"):
            self.assertIn(word, cmd)
        self.assertNotIn("--share-net", cmd)
        self.assertNotIn(str(Path.home()), cmd)
        self.assertNotIn("/tmp/.X11-unix", cmd)
        self.assertIn("/tmp/.X11-unix/X77", cmd)
        self.assertEqual(cmd[cmd.index("/opt/wine.sh") - 1], str(self.root / "wine.sh"))
        self.assertNotIn(str(start.HERE / "wine.sh"), cmd)
        self.assertEqual(cmd[-1], "ci")

    @unittest.skipUnless(shutil.which("desktop-file-validate"), "Fedora desktop validation")
    def test_desktop_entries_and_existing_shortcut(self):
        outputs = install.install(self.root)
        self.assertEqual(install.install(self.root), outputs)
        for path, profile in zip(outputs, ("bw120", "bw120", "ci", "ci"), strict=True):
            entry = dict(row.split("=", 1) for row in path.read_text().splitlines() if "=" in row)
            self.assertTrue(Path(entry["Icon"]).is_file())
            self.assertEqual(shlex.split(entry["Exec"]), [
                "/usr/bin/python3", "-I", str(start.HERE / "start.py"), profile, "--desktop"])
        outputs[0].write_text("local shortcut")
        with self.assertRaises(RuntimeError):
            install.install(self.root)
        self.assertEqual(outputs[0].read_text(), "local shortcut")
