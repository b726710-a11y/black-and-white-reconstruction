"""Private inventory entry point with synthetic temporary inputs only."""

import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import inventory


CLI = Path(__file__).resolve().parents[1] / "tools" / "inventory.py"


@unittest.skipUnless(os.name == "posix", "private Fedora tool")
class TestInventory(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.source = self.base / "input"
        self.source.mkdir()
        self.output = self.base / "result.json"

    def invoke(self, *, source=None, profile="bw120", output=None, valid=False):
        target = output or self.output
        result = subprocess.run(
            [sys.executable, CLI, source or self.source, "--profile", profile, "--output", target],
            capture_output=True, text=True, timeout=5,
        )
        self.assertEqual(result.returncode, 0 if valid else 2, result.stderr)
        self.assertNotIn(str(self.base), result.stdout + result.stderr)
        if valid:
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
            return json.loads(target.read_text(encoding="utf-8"))
        self.assertNotIn("Traceback", result.stderr)

    def test_digest_order_privacy_profiles(self):
        (self.source / "Ș").mkdir()
        examples = {"Ș/test.CHL": ("script", b"script"),
                    "A.ExE": ("executable", bytes(range(256)) * 4097),
                    "B.Dll": ("library", b"kit"), "file.org": ("other", b""),
                    "demo.obj": ("object", b"test")}
        for name, (_, data) in examples.items():
            (self.source / name).write_bytes(data)
        expected = [dict(path=name, kind=kind, size=len(data),
                         sha1=hashlib.sha1(data, usedforsecurity=False).hexdigest(),
                         sha256=hashlib.sha256(data).hexdigest())
                    for name, (kind, data) in sorted(examples.items())]
        for profile in ("bw120", "ci"):
            dest = self.base / profile
            record = self.invoke(profile=profile, valid=True, output=dest)
            self.assertEqual(record, dict(schema=1, profile=profile, files=expected,
                                          file_count=len(expected),
                                          total_bytes=sum(row["size"] for row in expected)))
            again = self.base / (profile + "-again")
            self.invoke(profile=profile, output=again, valid=True)
            self.assertEqual(dest.read_bytes(), again.read_bytes())
        for name, (_, data) in examples.items():
            self.assertEqual((self.source / name).read_bytes(), data)

    def test_empty_missing_special(self):
        self.invoke()
        self.invoke(source=self.base / "missing")
        self.invoke(output=self.base / "missing" / "output")
        os.mkfifo(self.source / "pipe")
        self.invoke()
        self.assertFalse(self.output.exists())

    def test_collisions(self):
        for first, second in [("A.dll", "a.DLL"), ("é", "e\u0301"), ("X", "x.")]:
            (self.source / first).touch()
            (self.source / second).touch()
            self.invoke()
            self.assertFalse(self.output.exists())
            (self.source / first).unlink()
            (self.source / second).unlink()

    def test_symlinks(self):
        file = self.source / "item"
        file.write_text("test")
        alias = self.base / "alias"
        alias.symlink_to(self.source)
        self.invoke(source=alias)
        self.invoke(output=alias / "result")
        for target in [self.source, file, self.base / "missing"]:
            link = self.source / "link"
            link.symlink_to(target)
            self.invoke()
            link.unlink()
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.source.iterdir()), [file])

    def test_destination_protection(self):
        nested = self.source / "subdirectory"
        nested.mkdir()
        (self.source / "item").write_text("test")
        self.invoke(output=self.source / "result")
        self.invoke(output=nested / "result")
        self.assertFalse((self.source / "result").exists())
        self.assertFalse((nested / "result").exists())
        (self.base / ".git").mkdir()
        self.invoke(output=self.base / "placeholder.json", valid=True)
        (self.base / ".git" / "HEAD").touch()
        self.invoke()
        self.assertFalse(self.output.exists())
        (self.base / ".git" / "HEAD").unlink()
        (self.base / ".git").rmdir()
        (self.base / ".git").write_text("gitdir: elsewhere")
        self.invoke()
        (self.base / ".git").unlink()
        self.output.write_text("keep this")
        self.invoke()
        self.assertEqual(self.output.read_text(), "keep this")
        self.output.unlink()
        self.output.symlink_to(self.base / "missing")
        self.invoke()
        self.assertTrue(self.output.is_symlink())
        self.assertFalse(self.output.exists())

    def test_publish_race_leaves_new_owner_file_intact(self):
        (self.source / "item").touch()
        real_link = os.link

        def create_before_link(*args, **kwargs):
            self.output.write_text("concurrent")
            return real_link(*args, **kwargs)

        with patch.object(os, "link", side_effect=create_before_link):
            with self.assertRaises(FileExistsError):
                inventory.inventory(self.source, "bw120", self.output)
        self.assertEqual(self.output.read_text(), "concurrent")
        self.assertEqual(list(self.base.glob(".inventory-*")), [])

    def test_changed_during_inventory(self):
        item = self.source / "file"
        item.write_text("initial")
        real_measure = inventory.measure

        def change_after_read(*args):
            row = real_measure(*args)
            item.write_text("changed bytes")
            return row

        with patch.object(inventory, "measure", side_effect=change_after_read):
            with self.assertRaisesRegex(ValueError, "changed"):
                inventory.inventory(self.source, "bw120", self.output)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
