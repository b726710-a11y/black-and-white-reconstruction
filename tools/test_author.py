"""Verificare locală a atelierului pe cele două exemple aritmetice originale."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from check_authoring import ROOT, digest
from author import compare_roundtrip


EXAMPLES = ROOT / "examples/authoring"


def invoke(profile, target, source):
    return subprocess.run(
        [sys.executable, ROOT / "tools/author.py", "--profile", profile, "--output", target, source],
        capture_output=True, text=True, timeout=30,
    )


class TestAuthor(unittest.TestCase):
    def test_examples(self):
        for profile, version, extension, count in [
            ("bw120", 7, "txt", 16), ("bw120", 7, "asm", 5),
            ("ci", 8, "txt", 18), ("ci", 8, "asm", 5),
        ]:
            with self.subTest(profile=profile, extension=extension), TemporaryDirectory() as work:
                source = EXAMPLES / f"original.{extension}"
                before = digest(source)
                (Path(work) / ".git").mkdir()  # empty placeholder, as on this workstation
                target = Path(work) / "atelier privat"
                result = invoke(profile, target, source)
                self.assertEqual(result.returncode, 0, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report, json.loads((target / "report.json").read_text()))
                self.assertEqual(report["chl_version"], version)
                self.assertEqual(report["stats"]["instructions"], count)
                self.assertEqual(report["stats"]["scripts"], 1)
                self.assertEqual(report["stats"]["native_calls"], 0)
                self.assertEqual(report["stats"]["control_notices"], 1)
                self.assertFalse(report["reassembly_exact"])
                self.assertEqual(report["comparison"], {
                    "classification": "source_lines_only", "changed_bytes": count})
                first = (target / "script.chl").read_bytes()
                self.assertEqual(compare_roundtrip(first, first, report["stats"])["classification"], "exact")
                for pos in (4, 16, 28, len(first)-1):
                    altered = bytearray(first)
                    altered[pos] ^= 1
                    self.assertEqual(compare_roundtrip(first, altered, report["stats"])["classification"], "other")
                self.assertEqual(compare_roundtrip(first, first[:-1], report["stats"])["classification"],
                                 "different_lengths")
                self.assertEqual(report["source_sha256"], before)
                self.assertEqual(digest(source), before)
                self.assertEqual(report["script_sha256"], digest(target / "script.chl"))
                self.assertEqual(report["roundtrip_sha256"], digest(target / "roundtrip.asm"))
                self.assertEqual(target.stat().st_mode & 0o777, 0o700)
                self.assertEqual({f.name for f in target.iterdir()},
                                 {"script.chl", "roundtrip.asm", "report.json"})
                self.assertEqual(invoke(profile, target, source).returncode, 2)
                self.assertEqual(report["script_sha256"], digest(target / "script.chl"))

    def test_failures_leave_no_result(self):
        with TemporaryDirectory() as work:
            folder = Path(work)
            target = folder / "result"
            source = folder / "sample.asm"
            text = (EXAMPLES / "original.asm").read_text()
            for profile, edit, diagnostic in [
                ("ci", "SYS UNKNOWN_TEST_7", "Unknown native"),
                ("bw120", "ILLEGAL", "Unknown opcode"),
            ]:
                source.write_text(text.replace("SUBF", edit))
                result = invoke(profile, target, source)
                self.assertEqual(result.returncode, 2)
                self.assertIn(diagnostic, result.stderr)
                self.assertFalse(target.exists())
            source.write_text(text.replace("END", ""))
            self.assertIn("END", invoke("bw120", target, source).stderr)
            self.assertEqual(invoke("ci", target, ROOT / "README.md").returncode, 2)
            self.assertFalse(target.exists())
            (folder / ".git").mkdir()
            (folder / ".git/HEAD").write_text("ref: refs/heads/main\n")
            self.assertIn("Git", invoke("bw120", target, source).stderr)
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
