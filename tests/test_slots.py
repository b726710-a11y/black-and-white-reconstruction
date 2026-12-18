"""Documented layouts built from synthetic, non-game bytes only."""
from io import BytesIO
import errno
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from sdk import slots


class Copies(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.refs = self.root/"Cele două surse.zip"
        with zipfile.ZipFile(self.refs, "w") as archive:
            for folder in ("BW120", "CreatureIsle"):
                archive.writestr(folder + "/Challenge.chl", folder.encode())
        self.backup = self.root/"Păstrat ă.zip"
        self.copy = self.root/"Restaurat fără suprascriere"
        reader = patch.object(slots, "inspect_script", return_value={"ticks":123, "active_tasks":2})
        self.read = reader.start()
        self.addCleanup(reader.stop)

    def fake(self, profile="bw120", index="20"):
        target = self.root / profile / "Saved Games" / index
        target.mkdir(parents=True)
        for name in (f"Script_{index}.sav",f"{index}.sav","SaveGame.inf"):
            (target/name).write_bytes(b"synthetic " + name.encode())
        if profile == "ci":
            for i in range(8):
                (target/f"SavedCreature{i}").write_bytes(bytes([i]))
        return target

    def execute(self, action, source, output=None, profile="bw120"):
        return slots.process(action,profile,source,self.refs,Path("unused"),output)

    def test_roundtrip_rejects_reuse_and_wrong_edition(self):
        for profile in ("bw120", "ci"):
            original = self.fake(profile,"19")
            files = {f.name:f.read_bytes() for f in original.iterdir()}
            quick = self.execute("check",original/"Script_19.sav",profile=profile)
            self.assertEqual(quick["ticks"],123)
            self.assertEqual(quick["files"],3 if profile == "bw120" else 11)
            self.execute("backup",original,self.backup,profile)
            self.assertEqual(self.execute("check",self.backup,profile=profile), quick)
            other = "ci" if profile == "bw120" else "bw120"
            with self.assertRaises(ValueError):
                self.execute("restore",self.backup,self.copy,other)
            self.assertFalse(self.copy.exists())
            self.execute("restore",self.backup,self.copy,profile)
            restored = self.copy/"19"
            self.assertEqual({f.name:f.read_bytes() for f in restored.iterdir()},files)
            self.assertEqual({f.name:f.read_bytes() for f in original.iterdir()},files)
            with self.assertRaises(FileExistsError):
                self.execute("restore",self.backup,self.copy,profile)
            with self.assertRaises(FileExistsError):
                self.execute("backup",original,self.backup,profile)
            self.copy = self.root/"A doua copie"
            self.backup = self.root/"Altă copie.zip"

    def test_refuse_new_missing_or_indirect_data(self):
        folder = self.fake("ci")
        one = folder/"SavedCreature7"
        one.unlink()
        for kind in ("missing","link","unknown","temp"):
            with self.subTest(kind=kind):
                if kind=="link":
                    one.symlink_to(folder/"SavedCreature3")
                elif kind=="unknown":
                    one.unlink()
                    one.write_bytes(b"7")
                    (folder/"unknown").touch()
                elif kind=="temp":
                    (folder/"unknown").rename(folder/"Script_20.sav.tmp")
                with self.assertRaises(ValueError):
                    self.execute("backup",folder,self.backup,"ci")
                self.assertFalse(self.backup.exists())

    def test_mixed_and_tampered_archives(self):
        folder = self.fake()
        self.execute("backup",folder,self.backup)
        original = self.backup.read_bytes()
        with zipfile.ZipFile(BytesIO(original)) as archive:
            entries = {name:archive.read(name) for name in archive.namelist()}
        for entry in ("20.sav","../20.sav","EXTRA","manifest.json"):
            with zipfile.ZipFile(self.backup, "w") as altered:
                for name, body in dict(entries, **{entry:b"changed"}).items():
                    altered.writestr(name,body)
            with self.assertRaises(ValueError):
                self.execute("restore",self.backup,self.copy)
            self.assertFalse(self.copy.exists())
        self.backup.write_bytes(original)
        with zipfile.ZipFile(self.refs,"w") as archive:
            archive.writestr("BW120/Challenge.chl",b"other")
        with self.assertRaises(ValueError):
            self.execute("restore",self.backup,self.copy)

    def test_concurrent_change_and_space_failure_are_not_published(self):
        folder = self.fake()
        with patch("os.fsync",side_effect=OSError(errno.ENOSPC,"full")), self.assertRaises(OSError):
            self.execute("backup",folder,self.backup)
        self.assertFalse(self.backup.exists())
        self.execute("backup",folder,self.backup)
        with patch("os.fsync",side_effect=[None,OSError(errno.ENOSPC,"full")]), self.assertRaises(OSError):
            self.execute("restore",self.backup,self.copy)
        self.assertFalse(self.copy.exists())
        self.assertTrue(self.backup.is_file())
        self.backup.unlink()
        def change(*_):
            (folder/"20.sav").write_bytes(b"next state")
            return {"ticks":123,"active_tasks":2}
        self.read.side_effect = change
        with self.assertRaises(ValueError):
            self.execute("backup",folder,self.backup)
        self.assertFalse(self.backup.exists())

    @unittest.skipUnless(os.name=="posix", "Fedora launcher lock")
    def test_game_lock_and_output_inside_slot(self):
        import fcntl
        folder = self.fake()
        with (self.root/"bw120/session.lock").open("xb") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with self.assertRaises(ValueError):
                self.execute("backup",folder,self.backup)
        with self.assertRaises(ValueError):
            self.execute("backup",folder,folder/"oops.zip")
        self.assertFalse(self.backup.exists())

    def test_empty_destination_is_not_overwritten(self):
        folder = self.fake()
        self.execute("backup",folder,self.backup)
        self.copy.mkdir()
        with self.assertRaises(FileExistsError):
            self.execute("restore",self.backup,self.copy)
        self.assertEqual(list(self.copy.iterdir()),[])
