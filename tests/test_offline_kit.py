"""Packaging tests use dummy stubs, never a downloaded editor or game."""
import hashlib
import json
import re
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from runtime import build, package


class OfflineKit(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.build = self.root / "build"
        binary = self.build / "Linux"
        binary.mkdir(parents=True)
        record = {"godot":"test"}
        for name, key in package.NAMES["Linux"].items():
            (binary/name).write_text(name)
            record[key] = package.sha(binary/name)
        (self.build/"build.json").write_text(json.dumps({"Linux":record}))
        self.notices = {}
        for notice in ("LICENSE.txt","COPYRIGHT.txt"):
            path = binary / ("GODOT_" + notice)
            path.write_text(notice)
            self.notices[notice] = package.sha(path)
        (binary/"private.glb").write_bytes(b"synthetic exclusion")
        (binary/"private.l3d").write_bytes(b"synthetic exclusion")
        (binary/"private.bwrig").write_bytes(b"synthetic exclusion")
        (binary/"unknown.zip").write_bytes(b"synthetic exclusion")
        self.target = self.root/"Result"

    def assemble(self):
        lock = {"releases":{"test":{"sha256":self.notices}}}
        mock = self.root/"project"
        (mock/"runtime").mkdir(parents=True, exist_ok=True)
        (mock/"runtime/toolchain.json").write_text(json.dumps(lock))
        # Pin the real allowlist of source files. Only the toolchain metadata is a fixture.
        for name in (*package.DOCUMENTS, *(f"sdk/{m}.py" for m in package.MODULES),
                     *(f"tools/{m}.py" for m in package.CHECKS), "tools/check_recovery.py",
                     "runtime/start.sh", "runtime/center.sh", "sdk/fixtures/base/manifest.json",
                     "sdk/fixtures/base/model.gltf","sdk/fixtures/bonus/manifest.json"):
            (mock/name).parent.mkdir(exist_ok=True, parents=True)
            (mock/name).write_bytes((package.ROOT/name).read_bytes())
        with patch.object(package, "ROOT", mock):
            package.assemble(self.build, "Linux", self.target)

    def test_explicit_files_only(self):
        project = self.root / "staged"
        build.stage_client(project)
        self.assertTrue((project/"free_hand.gd").is_file())
        self.assertFalse((project/"addons").exists())
        self.assertFalse((project/"export_presets.cfg").exists())
        for script in project.iterdir():
            if script.suffix not in (".gd", ".tscn", ".godot"):
                continue
            for path in re.findall(r"""["']res://([^"']+\.(?:gd|tscn|gdshader))["']""", script.read_text()):
                self.assertTrue((project/path).is_file(), f"{script.name} requires {path}")
        self.assemble()
        for row in (self.target/"SHA256SUMS").read_text().splitlines():
            sha, name = row.split("  ", 1)
            self.assertEqual(hashlib.sha256((self.target/name).read_bytes()).hexdigest(), sha)
        self.assertFalse(list(self.target.rglob("*.glb")))
        self.assertFalse(list(self.target.rglob("*.bwrig")))
        self.assertFalse(list(self.target.rglob("*.l3d")))
        self.assertFalse(list(self.target.rglob("*.zip")))
        label = (self.target/"VERSION.txt").read_text()
        self.assertIn("Git unverified", label)
        status = json.loads((package.ROOT/"STATUS.json").read_bytes())
        self.assertEqual(label.splitlines()[0].split("/")[1].strip(),
                         status["development_source"]["version"])
        self.assertIn("](docs/SESIUNE-NATIVA.md)", (self.target/"CITESTE.md").read_text())
        for part in ("center.sh","sdk/slots.py","sdk/center.py","Linux/chl-engine",
                     "sdk/play_residents.py","sdk/play_clips.py","sdk/play_free_hand.py","docs/IMPORT-SATENI.md",
                     "sdk/play_editor.py","Linux/live","docs/SESIUNE-NATIVA.md","tools/check_play_client.py",
                     "check_recovery.py","tools/check_center_gui.py","tools/check_world.py",
                     "tools/check_viewer.py","tools/check_creator.py","docs/NATIVE-LEVEL.md"):
            self.assertTrue((self.target/part).is_file())
        with self.assertRaises(FileExistsError):
            self.assemble()

    def test_refuse_a_different_revision(self):
        stamp = self.build/"build.json"
        data = json.loads(stamp.read_bytes())
        data["Linux"]["revision"] = "1" * 40
        stamp.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "clean checkout"):
            self.assemble()
        self.assertFalse(self.target.exists())

    def test_missing_notice_and_modified_binary_block_publication(self):
        with patch.dict(self.notices, {"LICENSE.txt":"0"*64}), self.assertRaises(ValueError):
            self.assemble()
        self.assertFalse(self.target.exists())
        (self.build/"Linux/kernel").write_bytes(b"replaced")
        with self.assertRaises(ValueError):
            self.assemble()
        self.assertFalse(self.target.exists())
