"""Inject observations into temporary ledgers. No game files or installed SDK needed."""
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from tools import progress, progress_inventory


ROOT = Path(__file__).resolve().parents[1]
DIR = progress.DIRECTORY


class ProgressTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / DIR).mkdir(parents=True)
        shutil.copyfile(ROOT / DIR / "initial.json", self.root / DIR / "initial.json")
        initial = progress.initial(self.root)
        self.status = initial["status"]
        self.rows = initial["rows"]
        self.row = next(r for r in self.rows if (r["id"], r["profile"]) == ("entities", "bw120"))
        for row in self.rows:
            if row["evidence"]:
                proof = self.root / row["evidence"]
                proof.parent.mkdir(exist_ok=True)
                proof.write_text("{}")
        self.games = {"schema": 1, "domain": "games", "events": []}
        self.save(DIR / "sdk.json", dict(self.games, domain="sdk"))
        self.info = dict(id="entities", profile="bw120", revision="a"*40, platform="test",
                         engine="fixture", command="check-fixture", origin="owner-installation",
                         limit="Fabricated metadata for temporary validator test only.", result="pass")

    def save(self, path, value):
        (self.root / path).write_text(json.dumps(value), encoding="utf-8")

    def verify(self):
        self.save("STATUS.json", self.status)
        self.save(DIR / "games.json", self.games)
        with (self.root / self.status["ledger"]).open("w", newline="", encoding="utf-8") as file:
            table = csv.DictWriter(file, self.rows[0].keys())
            table.writeheader()
            table.writerows(self.rows)
        return progress.check(self.root)

    def event(self, previous, metric="behaviour_verified", **fields):
        record = dict(self.info, domain="games", metric=metric, observed="synthetic test result")
        record.update(fields)
        proof = f"evidence/measurement-{len(self.games['events'])}.json"
        self.save(proof, {"sample": record})
        item = progress.game_event(self.root, proof, "/sample", previous)
        self.games["events"].append(item)
        return item

    def test_partial_pass_failure_and_recovery(self):
        self.verify()
        for result, expected in (("partial", "partial"), ("pass", "verified"),
                                 ("fail", "failed"), ("pass", "verified")):
            self.event(self.row["behaviour_verified"], result=result, revision=f"{len(self.games['events']):040x}")
            self.row["behaviour_verified"] = expected
            self.verify()
        self.games["events"][-1]["previous"] = "verified"
        with self.assertRaisesRegex(ValueError, "stale"):
            self.verify()

    def test_no_evidence_no_promotion(self):
        for metric in progress.METRICS:
            with self.subTest(metric=metric):
                old = self.row[metric]
                self.row[metric] = "verified"
                with self.assertRaisesRegex(ValueError, "unsupported"):
                    self.verify()
                self.row[metric] = old

    def test_stale_mismatched_and_reused_evidence(self):
        event = self.event("unassessed")
        self.row["behaviour_verified"] = "verified"
        for field in ("profile", "platform", "engine", "id", "metric", "revision", "command", "limit", "result"):
            old = event[field]
            event[field] = {"profile": "ci", "result": "fail", "revision": "b"*40}.get(field, "different")
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "mismatch"):
                self.verify()
            event[field] = old
        self.games["events"].append(dict(event, previous="verified"))
        with self.assertRaisesRegex(ValueError, "duplicate proof"):
            self.verify()
        self.games["events"].pop()
        self.save(event["proof"], {"sample": True})
        with self.assertRaisesRegex(ValueError, "changed"):
            self.verify()
        (self.root / event["proof"]).unlink()
        with self.assertRaisesRegex(ValueError, "absent"):
            self.verify()

    def test_wrong_kind_of_evidence(self):
        for origin in ("synthetic", "original", "external-metadata"):
            with self.subTest(origin=origin), self.assertRaisesRegex(ValueError, "coverage"):
                self.event("unassessed", origin=origin)
        with self.assertRaisesRegex(ValueError, "reference build"):
            self.event("unassessed", metric="compiled", engine="wine")
        with self.assertRaisesRegex(ValueError, "missing measured"):
            self.event("unassessed", observed="  ")

    def test_gate_requires_both_profiles_and_can_regress(self):
        gate = self.status["gates"]["G3"]
        gate["status"] = "verified"
        self.event("unassessed", metric="gate", id="G3")
        with self.assertRaisesRegex(ValueError, "unsupported gate"):
            self.verify()
        gate["status"] = "partial"
        self.verify()
        self.event("unassessed", metric="gate", id="G3", profile="ci")
        gate["status"] = "verified"
        self.verify()
        self.event("verified", metric="gate", id="G3", profile="ci", result="fail")
        with self.assertRaisesRegex(ValueError, "unsupported gate"):
            self.verify()
        gate["status"] = "failed"
        self.verify()

    def test_unsupported_summaries_and_measured_percentage(self):
        for key, claim in (("complete", True), ("local_reference_builds", ["BW1W120"]),
                           ("local_behavioural_equivalence", True), ("local_source_only_percent", 90)):
            old = self.status[key]
            self.status[key] = claim
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.verify()
            self.status[key] = old
        for profile, count, size in (("bw120", 2, 4), ("ci", 1, 6)):
            self.event("unassessed", metric="gate", id="G4", profile=profile, origin="reference-build",
                       source_only_bytes=count, total_bytes=size)
        self.status["gates"]["G4"]["status"] = "verified"
        self.status["local_source_only_percent"] = 30
        self.verify()
        self.status["local_source_only_percent"] = 50
        with self.assertRaisesRegex(ValueError, "percentage mismatch"):
            self.verify()

    def test_sdk_has_separate_scope_and_atomic_rejection(self):
        proof = "evidence/test-sdk.json"
        self.save(proof, {"profiles": {"bw120": {"checks": [True, False, 1]}}})
        observation = dict(self.info, id="save.resume", origin="original", proof=proof,
                           pointer="/profiles/bw120/checks/0")
        progress.record_sdk(self.root, observation)
        sdk = self.root / DIR / "sdk.json"
        before = sdk.read_bytes()
        self.save("evidence/other.json", {"domain": "games", "matched": True})
        lock = sdk.with_suffix(".lock")
        lock.touch()
        with self.assertRaises(FileExistsError):
            progress.record_sdk(self.root, observation)
        self.assertEqual(sdk.read_bytes(), before)
        lock.unlink()
        for change in ({}, {"profile": "ci"}, {"pointer": "/profiles/bw120/checks/1"},
                       {"proof": "evidence/other.json", "pointer": "/matched"},
                       {"pointer": "/profiles/bw120/checks/2"}, {"origin": "owner-installation"},
                       {"proof": "evidence/../STATUS.json"}, {"pointer": "/absent"}, {"limit": ""}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                progress.record_sdk(self.root, dict(observation, **change))
            self.assertEqual(sdk.read_bytes(), before)
        progress.record_sdk(self.root, dict(observation, result="fail", pointer="/profiles/bw120/checks/1"))
        checked = self.verify()
        self.assertEqual(checked["sdk"]["observations"], 2)
        self.assertEqual([x["result"] for x in checked["sdk"]["latest"]], ["fail"])
        self.assertEqual(checked["games"]["observations"], 0)
        self.row["behaviour_verified"] = "verified"
        with self.assertRaisesRegex(ValueError, "unsupported"):
            self.verify()

    def test_fixed_history_and_duplicate_json_key(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            progress.read('{"pass": false, "pass": true}')
        with self.assertRaisesRegex(ValueError, "invalid JSON number"):
            progress.read('{"count": NaN}')
        self.save(DIR / "initial.json", {})
        with self.assertRaisesRegex(ValueError, "historical fixture"):
            self.verify()


class InventoryTest(unittest.TestCase):
    def test_local_inventory_is_redacted_and_consistent(self):
        inventory = json.loads((ROOT / "evidence/g0-g1.json").read_bytes())
        lab = json.loads((ROOT / "evidence/lab-xp.json").read_bytes())
        upstream = json.loads((ROOT / "evidence/upstream.json").read_bytes())
        self.assertEqual(inventory["reference"]["revision"], upstream["revision"])
        for profile in progress.PROFILES:
            g0, g1 = (inventory["profiles"][profile][key] for key in ("G0", "G1"))
            self.assertEqual(g0["xp_before"], lab["before"][profile])
            self.assertEqual(g0["xp_after"], lab["after"][profile])
            aliases = upstream["versions"][g0["target"]]["declared_static_libraries"]
            self.assertEqual(g1["aliases"], aliases)
            self.assertEqual(set(g1["requirements"]), set(aliases.values()) | set(progress_inventory.REQUIREMENTS))
        for marker in ("/home/", "/mnt/", "C:\\", "programs.json", ".qcow2"):
            self.assertNotIn(marker, json.dumps(inventory))

    def test_existing_library_is_only_present_until_verified(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            version = {"declared_static_libraries": {"a": "x.lib", "b": "x.lib"}}
            self.assertEqual(progress_inventory.build_inputs(folder, version)["x.lib"], "missing")
            (folder / "X.LIB").write_text("test data")
            self.assertEqual(progress_inventory.build_inputs(folder, version)["x.lib"], "present-unverified")

    def test_cli_builds_reviewable_game_event(self):
        command = [sys.executable, "-IB", "tools/progress.py", "game-event", "--proof",
                   "evidence/g0-g1.json", "--pointer", "/profiles/ci/G1", "--previous", "blocked"]
        result = subprocess.run(command, cwd=ROOT, timeout=5, capture_output=True, check=True)
        event = json.loads(result.stdout)
        self.assertIn(event, progress.ledger(ROOT, "games")["events"])
