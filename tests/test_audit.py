"""Offline regression checks with synthetic files and public checksums only."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from tools import assess, baseline

ROOT = Path(__file__).resolve().parents[1]


def cli(tool, *args):
    return subprocess.run([sys.executable, ROOT / "tools" / (tool + ".py"), *args],
                          timeout=5, capture_output=True, text=True)


class AuditTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def test_zip_member_privacy_and_overwrite(self):
        archive = self.folder / "sample.zip"
        output = self.folder / "fixes-ci.json"
        with ZipFile(archive, "w") as z:
            z.writestr("a/Test.DLL", b"sample")
            z.writestr("serial.txt", "skip")
        args = ["--members", "--profile", "ci", "--output", output, archive]
        self.assertEqual(cli("media", *args).returncode, 0)
        data = json.loads(output.read_bytes())
        self.assertEqual((data["file_count"], data["skipped_members"]), (2, 1))
        self.assertEqual(data["files"][1]["sha256"], hashlib.sha256(b"sample").hexdigest())
        self.assertNotIn("serial", output.read_text())
        self.assertEqual(cli("media", *args).returncode, 2)
        self.assertFalse((self.folder / "a").exists())

    def test_unsafe_archive(self):
        archive = self.folder / "sample.zip"
        output = self.folder / "output.json"
        with ZipFile(archive, "w") as z:
            z.writestr("../outside", b"bad")
        self.assertEqual(cli("media", "--members", "--profile", "bw120",
                             "--output", output, archive).returncode, 2)
        self.assertFalse(output.exists())

    def fixture(self, target):
        return [dict(path=n.replace("-decrypted", "").upper(), sha1=h,
                     size=1, kind="synthetic", sha256=hashlib.sha256(n.encode()).hexdigest())
                for n, h in assess.UPSTREAM["versions"][target]["inputs_sha1"].items()]

    def write(self, profile, layer, rows):
        path = self.folder / f"{layer}-{profile}.json"
        path.write_text(json.dumps(dict(profile=profile, schema=1, files=rows,
                                        file_count=len(rows), total_bytes=sum(r["size"] for r in rows))))
        return path

    def test_multiple_archives_do_not_make_a_valid_installation(self):
        for p, target in assess.TARGETS.items():
            items = self.fixture(target)
            self.write(p, "fixes", items[:1])
            self.write(p, "cab", items[1:])
            args = [self.folder, "--profile", p, "--require-installed"]
            result = cli("assess", *args)
            self.assertEqual(result.returncode, 1, result.stderr)
            row = json.loads(result.stdout)["profiles"][p]
            self.assertEqual(row["versions"][target]["matching_input_digests"], 5)
            self.assertFalse(row["single_installed_set_matches"])
            self.write(p, "installed", items)
            self.assertEqual(cli("assess", *args).returncode, 0)
            items[0]["sha256"] = "0"*64
            self.write(p, "installed", items)
            self.assertEqual(cli("assess", *args).returncode, 1)

    def test_require_installed_checks_the_actual_root(self):
        for profile, target in assess.TARGETS.items():
            first, *others = self.fixture(target)
            expected = next(iter(assess.UPSTREAM["versions"][target]["inputs_sha1"]))
            nested = dict(first, path="backup/" + first["path"])
            args = [self.folder, "--profile", profile, "--require-installed"]
            for status, candidates in [
                ("matched", [first]), ("missing", []), ("different", [dict(first, sha1="0" * 40)]),
                ("ambiguous", [first, nested]), ("nested", [nested]), ("empty", [dict(first, size=0)]),
            ]:
                with self.subTest(profile=profile, status=status):
                    rows = candidates + others
                    result = assess.installed_check(rows, target)
                    self.assertEqual(result.pop(expected), status)
                    self.assertEqual(list(result.values()), ["matched"] * len(others))
                    self.write(profile, "installed", rows)
                    run = cli("assess", *args)
                    self.assertEqual(run.returncode, int(status != "matched"), run.stderr)
            # Even one complete subfolder is outside the selected installation root.
            self.write(profile, "installed", [dict(r, path="old/" + r["path"]) for r in self.fixture(target)])
            self.assertEqual(cli("assess", *args).returncode, 1)

    def test_reject_mixed_or_malformed_installed_metadata(self):
        for profile, target in assess.TARGETS.items():
            args = [self.folder, "--profile", profile, "--require-installed"]
            first, *others = self.fixture(target)
            for path in ("../", "sub/../", "/", "C:/", "sub//", "sub\\"):
                rows = [dict(first, path=path + first["path"]), *others]
                with self.subTest(profile=profile, path=path):
                    self.write(profile, "installed", rows)
                    self.assertEqual(cli("assess", *args).returncode, 2)
            for row in [dict(first, sha256=others[0]["sha256"]),
                        dict(first, path=others[0]["path"].lower())]:
                self.write(profile, "installed", [row, *others])
                self.assertEqual(cli("assess", *args).returncode, 2)
            path = self.write(profile, "installed", [first, *others])
            data = json.loads(path.read_bytes())
            for scope in ("containers", "containers_and_members"):
                path.write_text(json.dumps(dict(data, scope=scope, skipped_members=0)))
                self.assertEqual(cli("assess", *args).returncode, 2)

    def test_version_mismatch_and_stale_imports(self):
        rows = self.fixture("BW1W100")
        self.assertEqual(assess.assess({"cab": rows}, "BW1W120")["matching_input_digests"], 2)
        p = self.write("bw120", "cab", rows)
        self.assertEqual(cli("assess", self.folder, "--profile", "bw120").returncode, 0)
        p.with_name("pe-" + p.name).write_text("{}")
        self.assertEqual(cli("assess", self.folder, "--profile", "bw120").returncode, 2)
        p.rename(self.folder / "cab-ci.json")
        self.assertEqual(cli("assess", self.folder, "--profile", "ci").returncode, 2)

    def test_import_metadata_cannot_mix_or_omit_candidates(self):
        for profile, target in assess.TARGETS.items():
            args = [self.folder, "--profile", profile, "--require-installed"]
            rows = self.fixture(target)
            inventory = self.write(profile, "installed", rows)
            pe = inventory.with_name("pe-" + inventory.name)
            cross = inventory.with_name("cross-" + inventory.name)
            images = [dict(path=r["path"], sha256=r["sha256"], status="ok", delay_imports="absent",
                           imports=["EXAMPLE.DLL"], import_count=1) for r in rows]
            images[0].update(status="unsupported", delay_imports="unknown", reason="objdump_warning",
                             imports=[], import_count=None)
            images[1].update(delay_imports="present_unresolved")
            report = dict(schema=1, profile=profile, tool="synthetic", files=images,
                          inventory_sha256=hashlib.sha256(inventory.read_bytes()).hexdigest(),
                          file_count=len(images), incomplete_count=2)
            for change in (dict(files=images[:-1], file_count=len(images) - 1),
                           dict(files=images[:-1] + [images[1]]), dict(incomplete_count=0)):
                pe.write_text(json.dumps(dict(report, **change)))
                self.assertEqual(cli("assess", *args).returncode, 2)
            pe.write_text(json.dumps(report))
            checks = [dict(path=r["path"], sha256=r["sha256"], objdump_status=r["status"],
                           objdump_reason=r.get("reason"), static=["example.dll"], delay=[],
                           agreement="agree") for r in images]
            checks[0].update(static=None, delay=None, agreement="unavailable")
            checks[1].update(delay=["late.dll"])
            second = dict(schema=1, profile=profile, tool="synthetic", files=checks, wheel_sha256="0" * 64,
                          imports_sha256=hashlib.sha256(pe.read_bytes()).hexdigest(), file_count=len(checks),
                          incomplete_count=1, static_dlls={"example.dll": len(checks) - 1}, delay_dlls={"late.dll": 1},
                          agreement_counts=dict(agree=len(checks) - 1, different=0, unavailable=1))
            cross.write_text(json.dumps(second))
            run = cli("assess", *args)
            self.assertEqual(run.returncode, 0, run.stderr)
            for change in (dict(delay_dlls={}), dict(file_count=0), dict(agreement_counts={}),
                           dict(files=[*checks[:-1], dict(checks[-1], static=["different.dll"])])):
                cross.write_text(json.dumps(dict(second, **change)))
                self.assertEqual(cli("assess", *args).returncode, 2)
            cross.write_text(json.dumps(second))
            pe.unlink()
            self.assertEqual(cli("assess", *args).returncode, 2)
            inventory.rename(self.folder / ("cab-" + profile + ".json"))
            self.assertEqual(cli("assess", *args).returncode, 2)

    def test_upstream_only(self):
        data = assess.UPSTREAM
        self.assertEqual(data["revision"], baseline.PIN)
        self.assertEqual(tuple(data["versions"]), baseline.VERSIONS)
        for key, version in data["versions"].items():
            self.assertEqual(len(version["inputs_sha1"]), 5)
            self.assertIn(baseline.PIN, version["report"])
            for scope in ("all", "game", "sdk", "modules"):
                row = version["categories"][scope]
                self.assertEqual(row, baseline.measures(row))
        with self.assertRaises(ValueError):
            baseline.inputs(b"0" * 40 + b"  build/BW1W120/runblack.exe", "BW1W120")

    def test_public_evidence_consistency(self):
        kits = json.loads((ROOT / "evidence/kits.json").read_bytes())
        self.assertEqual(kits["reference"], baseline.PIN)
        for p, profile in kits["profiles"].items():
            self.assertEqual(profile["target"], assess.TARGETS[p])
            for version, score in profile["versions"].items():
                self.assertEqual(set(score["parts"]), set(assess.UPSTREAM["versions"][version]["inputs_sha1"]))
                self.assertEqual(score["matching_input_digests"], sum(
                    bool(x["matched"]) and not x["sha256_conflict"] for x in score["parts"].values()))
            for layer in profile["layers"].values():
                self.assertEqual(layer["rows"], sum(layer["kinds"].values()))
                if "imports" in layer:
                    pe = layer["imports"]
                    self.assertEqual(pe["images"], sum(pe["outcomes"].values()))
                    self.assertEqual(pe["images"] - pe["outcomes"]["absent"], pe["incomplete"])


if __name__ == "__main__":
    unittest.main()
