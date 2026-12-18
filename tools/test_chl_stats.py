"""Optional offline integration check using only the arithmetic fixture and pinned Java tools."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from check_authoring import PINS, audit, digest, sources


class MetadataTest(unittest.TestCase):
    def invoke(self, profile, *inputs):
        return subprocess.run([sys.executable, Path(__file__).with_name("chl_stats.py"),
                               "--profile", profile, *inputs],
                              text=True, capture_output=True, timeout=25)

    def test_synthetic_readers(self):
        for profile, (repo, pin, version) in PINS.items():
            with self.subTest(profile=profile), TemporaryDirectory() as work:
                root = Path(work)
                src = sources(repo, pin, root, False)
                _, evidence = audit(profile, src, root/"fixture")
                first, second = [root/"fixture"/name for name in ("first.chl", "second.chl")]
                ok = self.invoke(profile, first, second)
                self.assertEqual(ok.returncode, 0, ok.stderr)
                counters = json.loads(ok.stdout)
                self.assertEqual(counters["chl_version"], version)
                self.assertEqual(counters["instructions"], 10)
                self.assertEqual(counters["scripts"], 2)
                self.assertEqual(counters["distinct_opcodes"], 4)
                self.assertEqual(counters["distinct_native_ids"], 0)
                self.assertEqual(counters["control_notices"], 2)
                self.assertNotIn("arithmetic", ok.stdout + ok.stderr)
                self.assertNotIn(work, ok.stdout + ok.stderr)

                # Replace only the first instruction in a copy of this synthetic probe.
                invalid = bytearray(first.read_bytes())
                invalid[16:20] = (5).to_bytes(4, "little")
                invalid[28:32] = (99999).to_bytes(4, "little")
                bad = root/"bad.chl"
                bad.write_bytes(invalid)
                fail = self.invoke(profile, first, bad)
                self.assertEqual(fail.returncode, 2)
                self.assertEqual(fail.stdout, "")
                self.assertEqual(fail.stderr, "input 2 failed: InvalidNativeFunctionException\n")
                for path in (first, second):
                    self.assertEqual(digest(path), evidence["sha256"][path.name])


if __name__ == "__main__":
    unittest.main()
