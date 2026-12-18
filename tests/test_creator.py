"""Independent acceptance fixture and safe cross-machine comparison."""
from pathlib import Path
import tempfile
import unittest

from sdk import packages
from tools.check_creator import compare_transfer, model


class CreatorCheck(unittest.TestCase):
    def test_external_model_bytes_survive_directory_and_zip(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root/"Dreptunghi înalt.gltf"
            model(source)
            packages.create(root/"base", "org.example.counter", model=source, step=8,
                            author="Independent", license="LicenseRef-Unassigned")
            packages.pack(root/"base", root/"Primul pachet.zip")
            for p in ("bw120", "ci"):
                packages.export_runtime([root/"Primul pachet.zip"], p, root/p)
                self.assertEqual((root/p/"model.gltf").read_bytes(), source.read_bytes())

    def test_exchange_detects_swaps_damage_and_links_without_mutation(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            source = folder/"ci.state"
            expected = b"example-ci"
            for bad in (expected + b"x", expected[:-1], b"example-bw"):
                source.write_bytes(bad)
                with self.assertRaisesRegex(ValueError, "different state"):
                    compare_transfer(source, expected)
                self.assertEqual(source.read_bytes(), bad)
            source.write_bytes(expected)
            self.assertEqual(compare_transfer(source, expected), expected)
            link = folder/"indirect.state"
            link.symlink_to(source)
            with self.assertRaisesRegex(ValueError, "different state"):
                compare_transfer(link, expected)
            self.assertEqual(source.read_bytes(), expected)
