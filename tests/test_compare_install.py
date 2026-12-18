"""Offline change counts on generated directory inventories only."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools import inventory


CLI = Path(__file__).resolve().parents[1] / "tools" / "compare_install.py"


class CompareInstallTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.before = root / "before"
        self.after = root / "after"
        self.target = self.after / "installed-bw120.json"
        for folder, documents in (
            (self.before, {"sub/É.DLL": b"old", "gone.chl": b"gone", "KEEP.secret": b"same"}),
            (self.after, {"SUB/e\u0301.dll": b"new", "new.LND": b"added", "keep.secret": b"same"}),
        ):
            folder.mkdir()
            for profile, files in [("bw120", documents), ("ci", {"private.chl": b"script"})]:
                source = root / (folder.name + "-" + profile)
                for name, data in files.items():
                    path = source / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                inventory.collect(source, profile, folder / f"installed-{profile}.json")

    def invoke(self, *, code=2, after=None):
        run = subprocess.run([sys.executable, CLI, self.before, after or self.after],
                             capture_output=True, text=True, timeout=5)
        self.assertEqual(run.returncode, code, run.stderr)
        for private in (str(self.after.parent), "secret", "private.chl", "gone.chl", "new.LND"):
            self.assertNotIn(private, run.stdout + run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        if code:
            self.assertEqual(run.stdout, "")
        return run.stdout

    def test_balanced_deterministic_private_counts(self):
        raw = self.invoke(code=0)
        self.assertEqual(raw, self.invoke(code=0))
        self.assertNotRegex(raw, r"[a-f0-9]{40}")
        profiles = json.loads(raw)["profiles"]
        self.assertEqual(set(profiles), {"bw120", "ci"})
        base = profiles["bw120"]
        self.assertEqual(base["before"], dict(file_count=3, total_bytes=11))
        self.assertEqual(base["after"], dict(file_count=3, total_bytes=12))
        for kind, state in [("library", "changed"), ("script", "removed"),
                            ("terrain", "added"), ("other", "unchanged")]:
            self.assertEqual(base["by_kind"][kind][state], 1)
            self.assertEqual(base[state], 1)
        self.assertEqual(base["bytes_by_change"]["changed"], {"before": 3, "after": 3})
        self.assertEqual(profiles["ci"]["unchanged"], 1)
        for profile in profiles.values():
            for side, unique in [("before", "removed"), ("after", "added")]:
                self.assertEqual(profile[side]["file_count"],
                                 profile[unique] + profile["changed"] + profile["unchanged"])
                self.assertEqual(profile[side]["total_bytes"],
                                 sum(v[side] for v in profile["bytes_by_change"].values()))
            for state in profile["bytes_by_change"]:
                self.assertEqual(profile[state], sum(v[state] for v in profile["by_kind"].values()))

    def test_incomplete_or_combined_profiles(self):
        original = json.loads(self.target.read_bytes())
        for patch in (dict(profile="ci"), dict(scope="containers"), dict(skipped_members=1),
                      dict(total_bytes=0), dict(file_count=42), dict(schema=2)):
            self.target.write_text(json.dumps(dict(original, **patch)))
            self.invoke()
        for name in ("CreatureIsle/data/file", "backup/CREATURE ISLE/x", "CreatureIsle.EXE", "../x"):
            original["files"][0]["path"] = name
            self.target.write_text(json.dumps(original))
            self.invoke()
        self.target.unlink()
        self.invoke()

    def test_separate_sources_and_metadata_integrity(self):
        self.invoke(after=self.before)
        old = self.before / "installed-bw120.json"
        data = json.loads(self.target.read_bytes())
        unchanged = next(row for row in data["files"] if row["path"] == "keep.secret")
        unchanged["sha1"] = "0" * 40
        self.target.write_text(json.dumps(data))
        self.invoke()
        self.target.write_text('{"schema": 1, ' + old.read_text()[1:])
        self.invoke()
        self.target.unlink()
        self.target.symlink_to(old)
        self.invoke()
