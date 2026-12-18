"""Round-trip synthetic profiles including entries outside the two understood slots."""
from hashlib import sha256
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from sdk import profile as app, slots


def world(edition, path=None):
    revision, name = (("183", "Land1.lnd") if edition=="bw120"
                      else ("199", "CreatureIsles\\Isle01.lnd"))
    raw = bytes(4)
    for value in (f"$Revision: {revision} $", path or ".\\Data\\Landscape\\" + name):
        raw += struct.pack("<I", len(value)+1) + value.encode() + b"\0"
    return raw + b"opaque world"


class Profile(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.ref = self.root/"Resurse private.zip"
        with zipfile.ZipFile(self.ref, "w") as archive:
            for pr, folder in slots.EDITIONS.items():
                archive.writestr(folder+"/Challenge.chl", folder.encode())
                archive.writestr(app.landscape.SOURCES[pr][1], b"geometry")
        self.new = self.root/"Test separat"
        self.copy = self.root/"Copie nouă.bwprofile"
        check = patch.object(slots, "inspect_script", return_value={"ticks":123, "active_tasks":2,
                                                                    "state_roundtrip":True})
        self.inspect = check.start()
        self.addCleanup(check.stop)

    def fake(self, pr="bw120"):
        root = self.root/"Profiles"/pr
        for slot in ("19", "20"):
            directory = root/"Saved Games"/slot
            directory.mkdir(parents=True)
            for name in slots.names(pr, slot):
                (directory/name).write_bytes(b"test")
            (directory/(slot+".sav")).write_bytes(world(pr))
            (directory/"SaveGame.inf").write_bytes(struct.pack("<I", int(slot))+bytes(256))
        (root/"Saved Games"/"empty").write_bytes(b"")
        (root/"Alte salvări").mkdir()
        (root/"necunoscut.dat").write_bytes(b"\0\xff")
        return root

    def request(self, action, source, output=None, pr="bw120"):
        return app.process(action, pr, source, self.ref, self.root/"unavailable", output)

    def test_compare_backup_and_offline_copy_without_replacing_either(self):
        for pr in slots.EDITIONS:
            src=self.fake(pr)
            ref=self.root/(pr+" reper.bwprofile")
            self.request("backup",src,ref,pr)
            original=ref.read_bytes()
            def compare(path=src,**kwargs):
                return app.process("compare",pr,path,self.ref,self.root/"unused",against=ref,**kwargs)
            result=compare()
            self.assertTrue(result["identical"])
            self.assertEqual(result["differences"],{"added":[],"missing":[],"changed":[]})
            self.assertFalse(result["game_resumed"])
            with self.assertRaises(ValueError):
                compare(ref)
            with self.assertRaises(ValueError):
                compare(output=self.copy)
            self.assertFalse(self.copy.exists())
            alternate=self.root/(pr+" copie.bwprofile")
            (src/"necunoscut.dat").write_bytes(b"\xff\0")
            (src/"Alte salvări").rmdir()
            (src/"Alte salvări").touch()
            (src/"Noutăți").mkdir()
            self.request("backup",src,alternate,pr)
            result=compare(alternate)
            self.assertFalse(result["identical"])
            self.assertEqual(result["differences"],dict(added=["Noutăți"],missing=[],
                             changed=["Alte salvări","necunoscut.dat"]))
            # A missing required file is precisely when a player needs a comparison.
            (src/"Saved Games/20/20.sav").unlink()
            before=app.snapshot(src)
            report=compare()
            self.assertEqual(report["differences"]["missing"],["Saved Games/20/20.sav"])
            self.assertFalse(report["identical"])
            self.assertNotIn("slots",report)
            self.assertEqual(app.snapshot(src),before)
            self.assertEqual(ref.read_bytes(),original)
            alternate.write_bytes(original[:-1])
            with self.assertRaisesRegex(ValueError,"damaged"):
                compare(alternate)

    def test_roundtrip_unknown_bytes_empty_file_and_directory(self):
        for pr in slots.EDITIONS:
            src = self.fake(pr)
            target = self.root/(pr+".bwprofile")
            out = self.root/(pr+" restaurat")
            saved = self.request("backup", src, target, pr)
            self.assertFalse(saved["game_resumed"])
            self.assertFalse(saved["world_interpreted"])
            self.assertEqual(self.request("check", target, pr=pr)["slots"], saved["slots"])
            loaded = self.request("restore", target, out, pr)
            self.assertEqual(list(loaded["slots"]), ["19", "20"])
            self.assertEqual(loaded["files"], 8 if pr=="bw120" else 24)
            self.assertEqual(loaded["backup_sha256"], saved["backup_sha256"])
            self.assertEqual(app.snapshot(out),app.snapshot(src))
            self.assertEqual((out/"necunoscut.dat").read_bytes(),b"\0\xff")
            self.assertTrue((out/"Alte salvări").is_dir())
            self.assertEqual((out/"Saved Games"/"empty").read_bytes(),b"")
            self.assertEqual(loaded["slots"]["19"]["ticks"],123)

    def test_reject_foreign_program_profile_terrain_and_corruption(self):
        src = self.fake()
        self.request("backup", src, self.copy)
        raw = self.copy.read_bytes()
        with self.assertRaises(ValueError):
            self.request("restore", self.copy, self.new, "ci")
        for bad in (raw[:-1], raw + b"a", raw[:-34]+b"xx"+raw[-32:]):
            self.copy.write_bytes(bad)
            with self.assertRaises(ValueError):
                self.request("restore", self.copy, self.new)
        self.copy.write_bytes(raw)
        for prog,land in ((b"other",b"geometry"),(b"BW120",b"changed")):
            with zipfile.ZipFile(self.ref,"w") as z:
                z.writestr("BW120/Challenge.chl",prog)
                z.writestr("BW120/Land1.lnd",land)
            with self.assertRaises(ValueError):
                self.request("restore", self.copy, self.new)
        self.assertFalse(self.new.exists())

    def test_reject_directory_escape_even_with_recomputed_hash(self):
        self.request("backup", self.fake(), self.copy)
        raw = self.copy.read_bytes()
        self.assertIn(b"necunoscut.dat",raw)
        body = raw[:-32].replace(b"necunoscut.dat",b"../outside.dat")
        self.copy.write_bytes(body + sha256(body).digest())
        with self.assertRaises(ValueError):
            self.request("restore", self.copy, self.new)
        self.assertFalse(self.new.exists())
        self.assertFalse((self.root/"outside.dat").exists())

    def test_slot_mismatch_and_invalid_header_never_published(self):
        src = self.fake()
        slot = src/"Saved Games"/"19"
        for blob in (world("ci"),world("bw120",r"..\Land1.lnd"),world("bw120")[:9],
                     world("bw120","C:\\Land1.lnd"),bytes(4)+b"\xff"*4):
            (slot/"19.sav").write_bytes(blob)
            with self.assertRaises(ValueError):
                self.request("backup", src, self.copy)
        (slot/"19.sav").write_bytes(world("bw120"))
        (slot/"SaveGame.inf").write_bytes(b"\x14"+bytes(259))
        with self.assertRaises(ValueError):
            self.request("backup",src,self.copy)
        self.assertFalse(self.copy.exists())

    def test_source_edit_mid_read_and_unsafe_output(self):
        src = self.fake()
        with self.assertRaises(ValueError):
            self.request("backup",src,src/"bad.bwprofile")
        with self.assertRaises(ValueError):
            self.request("backup",src,src.parent/"bad.bwprofile")
        def changed(*args):
            (src/"new").write_bytes(b"changed")
            return {"ticks":1,"active_tasks":0,"state_roundtrip":True}
        self.inspect.side_effect = changed
        with self.assertRaises(ValueError):
            self.request("backup",src,self.copy)
        self.assertFalse(self.copy.exists())

    def test_old_reader_cannot_certify_state_rebuild(self):
        self.inspect.return_value={"ticks":1,"active_tasks":0,"state_roundtrip":False}
        with self.assertRaisesRegex(ValueError,"update the reader"):
            self.request("backup",self.fake(),self.copy)
        self.assertFalse(self.copy.exists())

    def test_damaged_ext_slot_and_unportable_names(self):
        src = self.fake("ci")
        (src/"Saved Games"/"20"/"SavedCreature6").unlink()
        with self.assertRaises(ValueError):
            self.request("backup",src,self.copy,"ci")
        for name in ("..", "/a", "a\\b", "CON.txt", "a:b", "a.", "a//b", "a\0b", "LPT1", "c/../c"):
            with self.assertRaises(ValueError, msg=name):
                app.safe_path(name)
        with self.assertRaises(ValueError):
            app.check_tree({"A":None, "a":None})
        with self.assertRaises(ValueError):
            app.check_tree({"A":b"file", "A/file":b""})

    def test_link_refused(self):
        src = self.fake()
        if os.name=="nt":
            dest = self.root/"Outside"
            dest.mkdir()
            subprocess.run(["cmd.exe","/d","/c","mklink","/J",src/"indirect",dest],
                           capture_output=True,check=True,timeout=5)
        else:
            (src/"indirect").symlink_to(self.ref)
        with self.assertRaises(ValueError):
            self.request("backup",src,self.copy)
        self.assertFalse(self.copy.exists())

    def test_cannot_overwrite_and_failed_publish_keeps_both_inputs(self):
        src = self.fake()
        self.request("backup",src,self.copy)
        before = self.copy.read_bytes()
        with self.assertRaises(FileExistsError):
            self.request("backup",src,self.copy)
        with patch.object(slots,"publish_directory",side_effect=OSError(28,"full")):
            with self.assertRaises(OSError):
                self.request("restore",self.copy,self.new)
        self.assertFalse(self.new.exists())
        self.assertFalse(list(self.root.glob(".profile-*")))
        self.new.mkdir()
        with self.assertRaises(FileExistsError):
            self.request("restore",self.copy,self.new)
        self.assertEqual(before,self.copy.read_bytes())
        self.assertTrue((src/"necunoscut.dat").exists())
