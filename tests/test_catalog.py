"""Small synthetic NTFS metadata and checks on the redacted installation reports."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from lab import catalog


ROOT = Path(__file__).resolve().parents[1]


def block(path, size=1, **options):
    fields = {"Path": catalog.ROOT + path, "Size": size, "Folder": "-", "Deleted": "-",
              "Alternate Stream": "-", "Link": "", "Links": "", "Alternate Streams": ""}
    fields.update(options)
    return "\n".join(f"{key} = {value}" for key, value in fields.items())


class CatalogTest(unittest.TestCase):
    def test_split_roots(self):
        data = "\n\n".join([block("Data", Folder="+"), block("Data/a"), block("CreatureIsle/data/a")])
        entries = list(catalog.parse_listing(data))
        self.assertEqual([x[:3] for x in entries], [("bw120", "Data/a", 1), ("ci", "data/a", 1)])

    def test_refuse_ambiguous_partial_and_external_entries(self):
        for bad in [block("a", Deleted="+"), block("a", Link="file"), block("foo/../x"),
                    block("/test"), block("evil", Path="outside"), block("X:2"), block("*.txt"),
                    block("X", -1), block("Z", 200000000), block("a", **{"Alternate Stream": "+"}),
                    block("e\u0301") + "\n\n" + block("É"), block("x") + "\nSize = 2"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                list(catalog.parse_listing(bad))
        with patch.object(catalog, "read7", return_value=b"x"):
            with self.assertRaises(ValueError):
                catalog.inspect(None, ("ci", "entry", 5, "entry"), None)
            entry, first, second = catalog.inspect(None, ("ci", "a.txt", 1, "a.txt"), None)[1:]
        self.assertEqual(entry["sha256"], hashlib.sha256(b"x").hexdigest())
        self.assertIsNone(first)
        self.assertIsNone(second)

    def test_require_read_only_snapshot_and_valid_checksum(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d)/"blank.qcow2"
            file.write_bytes(b"fixture")
            digest = hashlib.sha256(file.read_bytes()).hexdigest()
            stamp = file.with_suffix(".sha256")
            stamp.write_text(f"{digest}  {file.name}\n")
            with self.assertRaises(ValueError):
                catalog.identify(file)
            file.chmod(0o400)
            self.assertEqual(catalog.identify(file), catalog.inventory.stamp(file.stat()))
            stamp.write_text("0"*64 + "  " + file.name)
            with self.assertRaises(ValueError):
                catalog.identify(file)

    def test_agreement_with_limited_lab_check_and_delta(self):
        def read(name):
            return json.loads((ROOT/"evidence"/name).read_bytes())
        lab = read("lab-xp.json")
        delta = read("changes-xp.json")["profiles"]
        report = read("installation-xp.json")
        self.assertEqual(report["reference"], lab["reference"])
        for stage, profiles in report["snapshots"].items():
            for profile, result in profiles.items():
                target = lab[stage][profile]
                source = result["layers"]["installed"]
                self.assertEqual(source["rows"], delta[profile][stage]["file_count"])
                self.assertEqual(source["bytes_counted"], delta[profile][stage]["total_bytes"])
                self.assertEqual(source["imports"]["images"], sum(source["crosscheck"]["agreement_counts"].values()))
                counts = result["versions"][target["target"]]
                self.assertEqual((counts["matching_input_digests"], counts["expected"]),
                                 (target["matched"], target["expected"]))
                self.assertFalse(result["single_installed_set_matches"])
        ghidra = read("proba-ghidra.json")
        self.assertEqual(ghidra["source_sha256"], hashlib.sha256((ROOT/ghidra["source"]).read_bytes()).hexdigest())
