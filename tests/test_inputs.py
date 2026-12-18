"""Private file checks with synthetic byte strings only. No external requests."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import assess, check_install, compare_media, media

TOOLS = Path(__file__).resolve().parents[1] / "tools"


class InputsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "private"
        self.root.mkdir()

    def cli(self, name, *args, status):
        result = subprocess.run([sys.executable, TOOLS / name, *args], text=True,
                                capture_output=True, timeout=5)
        self.assertEqual(result.returncode, status, result.stderr)
        self.assertNotIn(str(self.base), result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return json.loads(result.stdout) if result.stdout else None

    def test_check_new_scan_each_time(self):
        for profile in assess.TARGETS:
            with self.subTest(profile=profile):
                root = self.root / profile
                root.mkdir()
                target = assess.TARGETS[profile]
                ref = assess.UPSTREAM["versions"][target]
                names = list(ref["inputs_sha1"])
                synthetic = {name: hashlib.sha1(name.encode(), usedforsecurity=False).hexdigest()
                             for name in names}
                for name in names:
                    (root / name).write_bytes(name.encode())
                output = self.base / ("installed-" + profile + ".json")
                with patch.dict(ref, inputs_sha1=synthetic):
                    result = check_install.check(root, profile, output)
                    self.assertTrue(result["target_inputs_match"])
                    self.assertFalse(result["game_execution_verified"])
                    self.assertEqual(output.stat().st_mode & 0o777, 0o600)
                    self.assertEqual(result["versions"][target]["matched"], 5)
                    previous = output.read_bytes()
                    (root / names[0]).write_bytes(b"changed")
                    after = check_install.check(root, profile)
                    self.assertFalse(after["target_inputs_match"])
                    self.assertEqual(after["versions"][target]["matched"], 4)
                    self.assertEqual(output.read_bytes(), previous)

    def test_real_entry_reports_only_public_names(self):
        (self.root / "private-filename.save").write_bytes(b"user data")
        for profile in assess.TARGETS:
            result = self.cli("check_install.py", self.root, "--profile", profile, status=1)
            self.assertNotIn("private-filename", json.dumps(result))
            self.assertEqual(len(result["versions"]), 4 if profile == "bw120" else 1)
            self.assertFalse(result["target_inputs_match"])
        self.assertEqual(len(list(self.root.iterdir())), 1)

    def test_unsafe_output_and_empty_input(self):
        args = ["check_install.py", self.root, "--profile", "ci"]
        self.cli(*args, status=2)
        (self.root / "f").write_bytes(b"sample")
        bare = self.base / "git"
        bare.mkdir()
        (bare / "HEAD").touch()
        for d in ("objects", "refs"):
            (bare / d).mkdir()
        for name in (self.root / "bad", self.root / "missing" / "bad", bare / "bad"):
            self.cli(*args, "--output", name, status=2)
            self.assertFalse(name.exists())
        self.assertEqual(list(self.root.iterdir()), [self.root / "f"])

    def test_metadata_and_media_match(self):
        local = self.root / "personal.zip"
        local.write_bytes(b"123456789")
        rows, _ = media.scan([local], False, archive_checksums=True)
        self.assertEqual(rows[0]["crc32"], "cbf43926")
        self.assertEqual(rows[0]["md5"], "25f9e794323b453885f5181f1b624d0b")
        entry = dict(rows[0], size="9", name="public.zip", source="original")
        meta = dict(metadata=dict(identifier="black-white-win"), files=[entry])
        ref = compare_media.catalog(meta, "bw120")
        self.assertEqual(compare_media.compare(rows, ref), {".zip": "matched"})
        self.assertNotIn("personal", json.dumps(ref))
        for key in ("size", "sha1", "md5", "crc32"):
            self.assertEqual(compare_media.compare([dict(rows[0], **{key: 0})], ref)[".zip"], "different")
        self.assertRaises(ValueError, compare_media.catalog, meta, "ci")
        self.assertRaises(ValueError, compare_media.compare, rows * 2, ref)
        meta["files"].append(entry)
        self.assertRaises(ValueError, compare_media.catalog, meta, "bw120")

    def test_unrelated_containers_and_changed_snapshot(self):
        local = self.root / "personal.zip"
        local.write_bytes(b"not a zip")
        report = self.cli("compare_media.py", "--profile", "ci", local, status=1)
        self.assertEqual(report["containers"][".zip"], "incomparable")
        self.assertEqual(report["containers"][".img"], "missing")
        self.assertFalse(report["all_containers_match"])
        self.assertNotIn("personal", json.dumps(report))
        report = self.cli("compare_media.py", "--profile", "bw120", local, status=1)
        self.assertEqual(report["containers"][".zip"], "different")
        meta = self.root / "meta.json"
        meta.write_text('{"files": []}')
        self.cli("compare_media.py", "--profile", "bw120", local, "--metadata", meta, status=2)

    def test_published_references(self):
        root = TOOLS.parent
        review = json.loads((root / "evidence/input-review.json").read_bytes())
        sources = json.loads((root / "metadata/sources.json").read_bytes())
        for name, metadata in sources.items():
            self.assertEqual(review["git"][name]["commit"], metadata["commit"])
        self.assertEqual(hashlib.sha256(compare_media.INDEX.read_bytes()).hexdigest(),
                         review["media_catalog_sha256"])
        data = json.loads(compare_media.INDEX.read_bytes())
        for profile, (item, roles) in compare_media.ITEMS.items():
            self.assertEqual(data[profile]["identifier"], item)
            self.assertEqual(set(data[profile]["records"]), set(roles))
        for check in review["local_archive_checks"]:
            self.assertFalse(check["installed_version_verified"])
            self.assertEqual(check["identifier"], data[check["profile"]]["identifier"])

    def test_multiple_file_roles(self):
        for suffix in compare_media.ITEMS["ci"][1]:
            (self.root / ("disc" + suffix)).write_bytes(suffix.encode())
        rows, _ = media.scan(list(self.root.iterdir()), False, archive_checksums=True)
        entries = [dict(r, source="original", size=str(r["size"]), name=r["path"]) for r in rows]
        ref = compare_media.catalog(dict(metadata=dict(identifier="bnwci_202601"), files=entries), "ci")
        self.assertEqual(set(compare_media.compare(rows, ref).values()), {"matched"})
        partial = compare_media.compare(rows[1:], ref)
        self.assertIn("missing", partial.values())
        entries[0]["crc32"] = "invalid"
        with self.assertRaises(ValueError):
            compare_media.catalog(dict(metadata=dict(identifier="bnwci_202601"), files=entries), "ci")
