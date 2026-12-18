import json
from pathlib import Path
import unittest

from tools import progress


ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((ROOT / path).read_bytes())


class CheckpointTest(unittest.TestCase):
    def test_historical_scopes_and_profiles(self):
        fixture = progress.initial(ROOT)
        status = fixture["status"]
        self.assertEqual(list(status["gates"]), ["G" + str(i) for i in range(9)])
        self.assertFalse(status["complete"])
        self.assertIsNone(status["local_source_only_percent"])
        entries = fixture["rows"]
        self.assertEqual(len(entries), 44)
        self.assertEqual(len({(e["id"], e["profile"]) for e in entries}), 44)
        self.assertEqual(len({e["id"] for e in entries}), 22)
        for e in entries:
            self.assertEqual(status["profiles"][e["profile"]], e["target"])
            self.assertEqual(e["behaviour_verified"], "unassessed")

    def test_current_claims_reconcile_with_evidence(self):
        progress.check(ROOT)

    def test_real_and_synthetic_evidence(self):
        src = read("metadata/sources.json")
        authoring = read("evidence/authoring.json")
        catalog = read("evidence/authoring-catalog.json")
        kits = read("evidence/kits.json")
        for p in ("bw120", "ci"):
            data = read(f"evidence/corpus-{p}.json")
            files = kits["profiles"][p]["layers"]["cab"]
            for layer in ("iso", "cab"):
                source = kits["profiles"][p]["layers"][layer]
                second = source["crosscheck"]
                self.assertEqual(second["file_count"], source["imports"]["images"])
                self.assertEqual(sum(second["agreement_counts"].values()), second["file_count"])
            declarations = catalog["profiles"][p]
            tool = authoring["profiles"][p]
            self.assertEqual(src[tool["tool"]]["commit"], data["tool_commit"])
            self.assertEqual(tool["commit"], declarations["commit"])
            self.assertEqual(data["chl_version"], tool["version"])
            self.assertEqual(files["manifest_sha256"], data["cab_manifest_sha256"])
            self.assertEqual(files["selected_extensions"][".chl"], data["before_deduplication"])
            self.assertEqual(files["distinct_chl"], data["files"])
            self.assertLessEqual(data["distinct_opcodes"], declarations["OPCode"]["count"])
            self.assertLess(data["distinct_native_ids"], declarations["NativeFunction"]["count"])
            self.assertLessEqual(data["native_calls"], data["instructions"])
