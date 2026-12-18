"""Only data-only fixtures created here, never a user's files."""

import hashlib
import json
from pathlib import Path
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import imports, inventory


CLI = Path(__file__).resolve().parents[1] / "tools" / "imports.py"


def fixture(x64=False):
    """Data-only synthetic PE import directory. No executable section."""
    data = bytearray(1024)
    def write(offset, layout, *values):
        struct.pack_into("<" + layout, data, offset, *values)
    write(0, "2s", b"MZ")
    write(60, "I", 128)
    size = 240 if x64 else 224
    write(128, "4sHHIIIHH", b"PE", 0x8664 if x64 else 0x14C, 1, 0, 0, 0, size, 0x2002)
    header = 152
    write(header, "H", 0x20B if x64 else 0x10B)
    write(header + 32, "II", 4096, 512)
    write(header + 56, "II", 8192, 512)
    write(header + size - 132, "I", 16)
    write(header + size - 120, "II", 4096, 40)
    write(header + size, "8sIIII12xI", b".idata", 512, 4096, 512, 512, 0x40000040)
    write(512, "IIIII", 4144, 0, 0, 4160, 4176)
    write(560, "I", 4192)
    write(576, "12s", b"example.dll")
    write(592, "I", 4192)
    write(608, "H8s", 0, b"example")
    return bytes(data)


class ImportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.root = self.directory / "input"
        self.root.mkdir()
        self.manifest = self.directory / "inventory.json"
        self.output = self.directory / "imports.json"

    def run_cli(self, code, output=None):
        completed = subprocess.run(
            [sys.executable, CLI, self.root, self.manifest, "--output", output or self.output],
            capture_output=True, text=True, timeout=8,
        )
        self.assertEqual(completed.returncode, code, completed.stderr + completed.stdout)
        self.assertNotIn(str(self.directory), completed.stdout + completed.stderr)
        self.assertNotIn("Traceback", completed.stderr)
        if code < 2:
            self.assertEqual(stat.S_IMODE(self.output.stat().st_mode), 0o600)
            return json.loads(self.output.read_text())

    def test_real_objdump_on_synthetic_headers(self):
        (self.root / "sub").mkdir()
        (self.root / "sub" / "test.DLL").write_bytes(fixture())
        (self.root / "renamed.bin").write_bytes(fixture(True))
        (self.root / "note").write_text("no metadata")
        inventory.inventory(self.root, "ci", self.manifest)
        result = self.run_cli(0)
        self.assertEqual(result["profile"], "ci")
        self.assertEqual(result["file_count"], 2)
        self.assertEqual(result["incomplete_count"], 0)
        self.assertEqual(result["inventory_sha256"], hashlib.sha256(self.manifest.read_bytes()).hexdigest())
        self.assertTrue(result["tool"].startswith("GNU objdump"))
        for row, fmt in zip(result["files"], ["pei-x86-64", "pei-i386"]):
            self.assertEqual(row["format"], fmt)
            self.assertEqual(row["status"], "ok")
            self.assertEqual(row["imports"], ["example.dll"])
            self.assertEqual(row["import_count"], 1)
            self.assertEqual(row["delay_imports"], "absent")

    def test_partial_report_includes_failures(self):
        (self.root / "empty.EXE").touch()
        (self.root / "valid.dll").write_bytes(fixture())
        (self.root / "invalid.dll").write_text("MZ missing")
        (self.root / "other.sys").write_text("other")
        inventory.inventory(self.root, "bw120", self.manifest)
        data = self.run_cli(1)
        self.assertEqual(data["file_count"], 4)
        self.assertEqual(data["incomplete_count"], 3)
        self.assertEqual([row.get("reason") for row in data["files"]],
                         ["empty", "objdump_error", "not_mz", None])
        self.assertIsNone(data["files"][0]["import_count"])

    def test_stale_inventory_and_no_candidates(self):
        item = self.root / "sample"
        item.write_bytes(b"AB")
        inventory.inventory(self.root, "ci", self.manifest)
        self.run_cli(2)
        item.write_bytes(b"MZ")
        with patch.object(imports.subprocess, "run") as call:
            with self.assertRaisesRegex(ValueError, "mismatch"):
                imports.report(self.root, self.manifest, self.output)
            call.assert_not_called()
        self.run_cli(2)
        self.assertFalse(self.output.exists())

    def test_protect_output(self):
        (self.root / "file.dll").write_bytes(fixture())
        inventory.inventory(self.root, "ci", self.manifest)
        self.run_cli(2, self.root / "out.json")
        self.assertFalse((self.root / "out.json").exists())
        (self.directory / ".git").write_text("gitfile")
        self.run_cli(2)
        self.assertFalse(self.output.exists())
        (self.directory / ".git").unlink()
        self.output.write_text("owner")
        self.run_cli(2)
        self.assertEqual(self.output.read_text(), "owner")

    def test_table_scope_and_delays(self):
        text = """sample: file format pei-i386
Entry 1 00001000 00000028 Import Directory
Entry d 00004000 00000028 Delay Import Directory
The Import Tables (data)
 00001000 00001030 00000000 00000000 00001040 00001050
 DLL Name: one.dll
 00001014 00001030 00000000 00000000 00001040 00001050
 DLL Name: ONE.dll
 00001028 00000000 00000000 00000000 00000000 00000000
The Delay Import Tables
 DLL Name: delayed.dll
"""
        data = imports.parse_table(text)
        self.assertEqual(data["delay_imports"], "present_unresolved")
        self.assertEqual(data["imports"], ["one.dll"])
        self.assertEqual(data["import_count"], 1)
        with self.assertRaises(ValueError):
            imports.parse_table(text.replace("DLL Name: one.dll", ""))
        missing = imports.parse_table("sample: file format pei-i386\nEntry 1 0 0 Import Directory\n")
        self.assertEqual(missing["imports"], [])
        self.assertEqual(missing["delay_imports"], "unknown")

    def test_timeout_keeps_candidate_visible(self):
        with patch.object(imports.subprocess, "run", side_effect=subprocess.TimeoutExpired("objdump", 5)):
            self.assertEqual(imports.inspect_pe(0, b"MZ")["reason"], "timeout")
