"""Cross-check released metadata and the two embedded original Orchard programs."""
import json
from pathlib import Path
import tempfile
import unittest

from island import embed
from tools.export_modkit import MODULES, PUBLIC

ROOT = Path(__file__).resolve().parents[1]


class ReleaseTests(unittest.TestCase):
    def test_orchard_requires_accepted_source_and_exact_header(self):
        source = embed.EXAMPLE.read_bytes()
        self.assertEqual(embed.verified_fixture(source),embed.FIXTURE.read_text())
        with self.assertRaises(ValueError):
            embed.verified_fixture(source+b" ")
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/"changed.hpp"
            for data in (embed.FIXTURE.read_text().replace("76,72,86,77","75,72,86,77",1),
                         embed.FIXTURE.read_text()+"unexpected\n"):
                path.write_text(data)
                with self.assertRaises(ValueError):
                    embed.verified_fixture(source,path)

    def test_editor_release_matches_verified_maps(self):
        kit = json.loads((ROOT/"community/STATUS.json").read_text())
        source = json.loads((ROOT/"STATUS.json").read_text())["map_editor"]
        tested = json.loads((ROOT/"evidence/mod-workshop.json").read_text())
        self.assertEqual(source["version"],kit["version"])
        self.assertEqual(kit["version"],tested["standalone"]["version"])
        self.assertEqual(len(PUBLIC)+len(MODULES),tested["standalone"]["tracked_files"])
        self.assertEqual({name for name in PUBLIC if name.startswith("examples/")},
                         {"examples/"+e["file"] for e in kit["examples"]})
        self.assertEqual({m["land"]:m["zip_sha256"] for m in tested["bw120"]},
                         {e["terrain"]:e["zip_sha256"] for e in kit["examples"]})
        self.assertEqual(set(source["in_game_terrains"]),{e["terrain"] for e in kit["examples"]})
        self.assertFalse(tested["ci"]["enabled"])
        self.assertFalse(kit["game_included"])
        for name in PUBLIC:
            self.assertTrue((ROOT/"community"/name).is_file(),name)

    def test_recovery_keeps_the_installed_game_and_editor_in_sync(self):
        demo = json.loads((ROOT/"evidence/island.json").read_text())
        for key in ("damaged_auto_preserved","recovered_manual","auto_repaired"):
            self.assertTrue(demo["desktop"][key])
        self.assertEqual(demo["desktop"]["exit"],[0]*demo["desktop"]["launches"])
        self.assertEqual(demo["level_editor"]["keyboard_saved_capacity"],7)
        self.assertEqual(set(demo["challenges"]),{p.name for p in (ROOT/"examples/insula").glob("*.livada")})
        for result in demo["challenges"].values():
            self.assertTrue(result["completed"] and result["manual_resume"] and result["automatic_resume"])
