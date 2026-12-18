"""Offline owner save flow. The commands enter through the same CLI as an exported client."""
import errno
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from sdk import session
from sdk.packages import export_runtime

ROOT = Path(__file__).resolve().parents[1]
BASE, BONUS = [ROOT / "sdk/fixtures" / name for name in ("base", "bonus")]


class Saves(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.work = Path(temp.name) / "Încercare cu spații"
        cls.work.mkdir()
        cls.kernel = cls.work / "kernel"
        subprocess.run(["g++", "-std=c++20", ROOT/"runtime/kernel.cpp", ROOT/"runtime/main.cpp",
                        "-o", cls.kernel], timeout=25, check=True)
        for profile in ("bw120", "ci"):
            export_runtime([BASE, BONUS], profile, cls.work/profile)
        export_runtime([BASE], "ci", cls.work/"standard")
        patch_dir = cls.work/"v2-data"
        patch_dir.mkdir()
        original = json.loads((BONUS/"manifest.json").read_bytes())
        original.update(version="2.0.0", state_version=2)
        (patch_dir/"manifest.json").write_text(json.dumps(original))
        export_runtime([BASE, patch_dir], "ci", cls.work/"new")
        original["changes"][0]["fields"]["amount"] += 4
        (patch_dir/"manifest.json").write_text(json.dumps(original))
        export_runtime([BASE, patch_dir], "ci", cls.work/"invalid")

    def setUp(self):
        self.slot = self.work / (self._testMethodName + ".state")

    def launch(self, *commands, config="ci", slot=None, source=None, error=None):
        args = [sys.executable, "-m", "sdk.session", "--core", self.kernel,
                "--runtime", self.work/config, "--slot", slot or self.slot]
        if source:
            args.extend(["--copy-from", source])
        for command in commands:
            args.extend(["--command", command])
        p = subprocess.run(args, cwd=ROOT, timeout=7, capture_output=True, text=True)
        self.assertEqual(p.returncode, 2 if error else 0, p.stderr)
        if error:
            self.assertIn(error, p.stderr)
            return
        return json.loads(p.stdout)

    def test_profile_restore_disable_and_backup(self):
        standard = self.work/"standard.state"
        self.launch("zero add", config="standard", slot=standard)
        before = standard.read_bytes()
        self.launch("user add", "event queue 1")
        original = self.slot.read_bytes()
        self.launch(config="standard", error="org.sample.bonus")
        self.launch(config="bw120", error="profile")
        self.assertEqual(self.slot.read_bytes(), original)
        self.launch("user add", "next tick 1")
        self.assertIn(b"world sample.counter 4 6 1 ", self.slot.read_bytes())
        self.assertEqual(before, standard.read_bytes())
        backup = session.previous(self.slot)
        self.assertEqual(backup.read_bytes(), original)
        restored = self.work/"restored.state"
        self.launch(slot=restored, source=backup)
        self.assertEqual(restored.read_bytes(), original)

    def test_update_on_copy_or_cancel(self):
        self.launch("user add", "due queue 1")
        initial = self.slot.read_bytes()
        migrated = self.work/"updated.state"
        self.launch(config="invalid", source=self.slot, slot=migrated, error="rules")
        self.assertFalse(migrated.exists())
        self.launch(config="new", source=self.slot, slot=migrated)
        self.assertIn(b"org.sample.bonus 2.0.0 2 ", migrated.read_bytes())
        self.launch("user add", "next tick 1", config="new", slot=migrated)
        self.assertIn(b"world sample.counter 4 6 1 ", migrated.read_bytes())
        self.assertEqual(initial, self.slot.read_bytes())
        self.launch("user add")
        self.assertEqual(initial, self.slot.read_bytes())
        self.launch(config="new", source=self.slot, slot=migrated, error="exists")

    def test_interruption_full_disk_and_two_open_windows(self):
        self.launch("initial add")
        old = self.slot.read_bytes()
        second = session.run_core(self.kernel, (self.work/"ci/runtime.plan").read_bytes(),
                                  old + b"commands\nsecond add\n")
        for fault in [OSError(errno.ENOSPC, "disk full"), KeyboardInterrupt()]:
            with patch.object(session.os, "fsync", side_effect=fault), self.assertRaises(type(fault)):
                session.commit(self.slot, old, second)
            self.assertEqual(self.slot.read_bytes(), old)
        with patch.object(session.os, "replace", side_effect=KeyboardInterrupt()), \
                self.assertRaises(KeyboardInterrupt):
            session.commit(self.slot, old, second)
        self.assertEqual(self.slot.read_bytes(), old)
        with session.lock(self.slot), self.assertRaisesRegex(ValueError, "busy"):
            session.commit(self.slot, old, second)
        self.launch("third add")
        with self.assertRaisesRegex(ValueError, "changed"):
            session.commit(self.slot, old, second)
        self.assertIn(b"third add", self.slot.read_bytes())
        self.assertNotIn(b"second add", self.slot.read_bytes())

    def test_reject_bad_kernel_output_before_replacing_either_generation(self):
        self.launch("first add")
        self.launch("second add")
        backup = session.previous(self.slot)
        before = self.slot.read_bytes(), backup.read_bytes()
        # The real example kernel accepts the input. Simulate a damaged reply
        # on the trip back to the CLI, including one with a fresh checksum.
        helper = self.work/"return-path"
        helper.write_text(f"""#!{sys.executable}
import subprocess, sys, zlib
body = sys.stdin.buffer.read()
data = subprocess.check_output([{str(self.kernel)!r}], input=body)
if body.endswith(b'crc add\\n'):
    data = data[:-17] + b'crc ffffffff\\nend\\n'
for action, field, replacement in [(b'bad add', b'world sample.counter ', b'world '),
                                    (b'log add', b'log add', b'log extra')]:
    if body.endswith(action + b'\\n'):
        payload = data[:-17].replace(field, replacement)
        data = payload + b'crc %08x\\nend\\n' % zlib.crc32(payload)
sys.stdout.buffer.write(data)
""")
        helper.chmod(0o700)
        with patch.object(self, "kernel", helper):
            for command in ("crc add", "bad add", "log add"):
                with self.subTest(command=command):
                    self.launch(command, error="save")
                    self.assertEqual((self.slot.read_bytes(), backup.read_bytes()), before)
        self.launch("third add")
        self.assertEqual(backup.read_bytes(), before[0])

    def test_empty_corrupt_or_unrecognized_save_never_overwritten(self):
        for raw in [b"", b"save 2\nunknown\n", b"save 1\n\x00", b"a"*1048577]:
            self.slot.write_bytes(raw)
            self.launch("x add", error="save")
            self.assertEqual(self.slot.read_bytes(), raw)
