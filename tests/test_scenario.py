"""Public CLI checks, using two synthetic counters only."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/scenario.py"
BW = ROOT / "examples/scenario-bw120.json"
CI = ROOT / "examples/scenario-ci.json"


class ScenarioCLI(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.other = Path(directory.name) / "repeat.json"
        self.data = json.loads(BW.read_text(encoding="utf-8"))

    def write(self, data):
        self.other.write_text(json.dumps(data, sort_keys=True), encoding="utf-8")
        return self.other

    def check_cli(self, status, message, *args):
        process = subprocess.run([sys.executable, SCRIPT, *args], text=True,
                                 capture_output=True, timeout=5)
        output = process.stdout + process.stderr
        self.assertEqual(process.returncode, status, output)
        self.assertIn(message, output)
        return output

    def test_examples(self):
        for path, profile in ((BW, "bw120"), (CI, "ci")):
            self.check_cli(0, f"{profile} synthetic valid", "validate", path)
            repeat = self.write(json.loads(path.read_text(encoding="utf-8")))
            self.check_cli(0, "exact event match", "compare", path, repeat)

    def test_reject_mixed_metadata(self):
        for field, value in (("profile", "ci"), ("provenance", "private"),
                             ("scenario", "other"), ("duration_ms", 110),
                             ("build_sha256", "0" * 64), ("initial_state_sha256", "0" * 64)):
            with self.subTest(field=field):
                other = self.write(self.data | {field: value})
                self.check_cli(2, f"metadata ({field})", "compare", BW, other)

    def test_report_difference_without_observation_value(self):
        for value in (True, "private-data", 2):
            self.data["events"][-1]["value"] = value
            output = self.check_cli(1, "events[7].value differs", "compare", BW, self.write(self.data))
            self.assertNotIn("private-data", output)
        self.data["events"].pop(2)
        self.check_cli(1, "events[2]", "compare", BW, self.write(self.data))

    def test_invalid_records(self):
        for field, value in (("mode", "stochastic"), ("schema", True), ("extra", 0),
                             ("initial_state_sha256", "0"), ("events", []), ("duration_ms", 1)):
            with self.subTest(field=field):
                self.check_cli(2, "invalid", "validate", self.write(self.data | {field: value}))
        self.other.write_text('{"schema": 1, "schema": 1}', encoding="utf-8")
        self.check_cli(2, "duplicate JSON key", "validate", self.other)

    def test_invalid_events(self):
        for i, patch, message in ((0, {"at_ms": True}, "at_ms"),
                                  (1, {"value": 1.0}, "integer"),
                                  (2, {"at_ms": 10}, "at_ms"),
                                  (2, {"kind": "unknown"}, "expected input"),
                                  (5, {"kind": "exit"}, "expected restart"),
                                  (6, {"state_sha256": "0" * 64}, "differs from save")):
            with self.subTest(i=i):
                events = self.data["events"].copy()
                events[i] = events[i] | patch
                self.check_cli(2, message, "validate", self.write(self.data | {"events": events}))

    def test_require_complete_persistence_cycle(self):
        self.data["events"].pop()
        self.check_cli(2, "final process", "validate", self.write(self.data))
        self.data["events"].pop()
        self.check_cli(2, "unfinished cycle", "validate", self.write(self.data))


if __name__ == "__main__":
    unittest.main()
