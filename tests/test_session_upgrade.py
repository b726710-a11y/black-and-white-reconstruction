"""Build identity checks run before either exported application starts."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import check_session_upgrade as upgrade


class UpgradeInputs(unittest.TestCase):
    def test_same_directory_is_not_an_upgrade(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            with self.assertRaisesRegex(ValueError, "separate build"):
                upgrade.verify(root, root, root/".")

    def test_modified_artifact_prevents_both_launches(self):
        for system, files in (("Linux", ("kernel", "session.so", "session.x86_64")),
                              ("Windows", ("kernel.exe", "session.dll", "session.exe"))):
            with self.subTest(system=system), tempfile.TemporaryDirectory() as work:
                root = Path(work)
                for directory in (root/"prior", root/"current"):
                    (directory/system).mkdir(parents=True)
                    manifest = {}
                    for key, name in zip(("kernel", "extension", "export"), files):
                        path = directory/system/name
                        path.write_text(name)
                        manifest[key] = upgrade.digest(path)
                    (directory/"build.json").write_text(json.dumps({system: manifest}))
                (root/"current"/system/files[1]).write_bytes(b"changed")
                with patch.object(upgrade.platform, "system", return_value=system), patch.object(upgrade, "invoke") as run:
                    with self.assertRaisesRegex(ValueError, "extension differs"):
                        upgrade.verify(root, root/"prior", root/"current")
                    run.assert_not_called()
