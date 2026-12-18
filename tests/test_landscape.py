"""Reference materials never enter these tests."""
import hashlib
from pathlib import Path
import struct
import tempfile
import unittest
import zipfile

from sdk import landscape, packages


class Landscape(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "Date de probă"
        self.root.mkdir()

    def test_external_layout_and_reversible_override(self):
        base, left, right = [self.root / p for p in ("base", "left", "right")]
        for path, altitude in [(base, 20), (left, 50), (right, 4)]:
            packages.create_terrain(path, "org.height." + path.name, {"x160_z320": altitude},
                                    author="acceptance", license="LicenseRef-Unassigned",
                                    patch="org.height.base" if path != base else None)
        archive = self.root/"Cota 50.zip"
        packages.pack(left, archive)
        reference = landscape.prepare(None, "bw120")
        self.assertEqual(landscape.prepare(None, "bw120", [base]), reference)
        with self.assertRaisesRegex(ValueError, "conflict"):
            landscape.prepare(None, "bw120", [right, base, archive])
        for winner, height, dry in [("left", 33.5, 256), ("right", 2.68, 255)]:
            data = landscape.prepare(None, "bw120", [right, archive, base],
                                     {"sample.terrain.x160_z320":"org.height." + winner})
            self.assertEqual(struct.unpack_from("<8s6I", data),
                             (b"BWVIEW01", 7, 289, 512, dry, 0, 0))
            x, y, z = struct.unpack_from("<3f", data, 32)
            self.assertEqual((x, z), (160, 320))
            self.assertAlmostEqual(height, y, places=5)
            self.assertEqual(hashlib.sha256(data[:-32]).digest(), data[-32:])
        self.assertEqual(landscape.prepare(None, "bw120"), reference)

    def test_distinct_profiles_and_bounded_sources(self):
        self.assertNotEqual(landscape.prepare(None, "bw120"), landscape.prepare(None, "ci"))
        with self.assertRaises(ValueError):
            landscape.prepare(None, "unknown")
        source = self.root/"input.zip"
        with zipfile.ZipFile(source, "w") as archive:
            archive.writestr("BW120/Land1.lnd", b"no terrain")
        for profile in ("bw120", "ci"):
            with self.assertRaises(ValueError):
                landscape.prepare(source, profile)

    def test_refuse_non_terrain_package(self):
        with self.assertRaisesRegex(ValueError, "terrain"):
            landscape.prepare(None, "ci", [Path(__file__).resolve().parents[1]/"sdk/fixtures/base"])
