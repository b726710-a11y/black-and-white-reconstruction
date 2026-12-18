"""Public Qt controls exercised with isolated settings and no user dialogs."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


class CreatorEditorTest(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("PySide6"), "optional PySide6 unavailable")
    def test_creator_buttons_in_offscreen_process(self):
        with tempfile.TemporaryDirectory() as work:
            env = dict(os.environ, HOME=work, QT_QPA_PLATFORM="offscreen",
                       XDG_CONFIG_HOME=work, XDG_DATA_HOME=work, XDG_CACHE_HOME=work,
                       SDK_EDITOR_TEST_DIR=work)
            result = subprocess.run([sys.executable, "-c",
                                     "import runpy; runpy.run_path('tests/test_sdk_packages_editor.py')['exercise']()"],
                                    cwd=Path(__file__).resolve().parents[1], env=env,
                                    capture_output=True, text=True, timeout=16)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertNotIn("Traceback", result.stderr)
            manifest = json.loads((Path(work) / "instalat" / "manifest.json").read_bytes())
            self.assertEqual(manifest["version"], "1.1.0")
            self.assertEqual(manifest["changes"][0]["fields"]["step"], 21)
            runtime = json.loads((Path(work) / "exportat" / "runtime.json").read_bytes())
            self.assertEqual(runtime["profile"], "ci")
            self.assertEqual(runtime["objects"]["sample.counter"]["step"], 21)
            self.assertEqual(runtime["trace"]["sample.counter"]["owners"]["step"], "org.creator.example")
            triangle = json.loads((Path(work) / "exportat" / "model.gltf").read_bytes())
            self.assertEqual(triangle["accessors"][0]["max"], [1, 4, 0])


def exercise():
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QFileDialog
    from sdk.editor import Editor

    work = Path(os.environ["SDK_EDITOR_TEST_DIR"])
    app = QApplication([])
    editor = Editor()
    editor.show()
    app.processEvents()

    def save(action, name):
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(work / name), "")):
            editor.actions[action].click()
        return json.loads(editor.output.toPlainText())

    editor.actions["New package"].click()
    editor.identifier.setText("org.creator.example")
    editor.author.setText("Creator")
    editor.step.setValue(15)
    editor.height.setValue(4)
    save("Save to new folder", "inițial")
    editor.actions["Validate"].click()
    assert json.loads(editor.output.toPlainText())["id"] == "org.creator.example"
    editor.step.setValue(21)
    editor.version.setText("1.1.0")
    save("Save to new folder", "actualizare")
    assert editor.packages.item(0).checkState() == Qt.CheckState.Unchecked
    save("Pack ZIP", "distribuție.zip")
    editor.packages.currentItem().setCheckState(Qt.CheckState.Unchecked)
    with patch.object(QFileDialog, "getOpenFileName", return_value=(str(work / "distribuție.zip"), "")):
        editor.actions["Open ZIP"].click()
    save("Install copy", "instalat")
    editor.tabs.setCurrentIndex(1)
    editor.profile.setCurrentText("ci")
    editor.object_id.setCurrentText("sample.counter")
    editor.actions["Preview"].click()
    assert json.loads(editor.output.toPlainText())["final"]["step"] == 21
    save("Export runtime", "exportat")
    editor.tabs.setCurrentIndex(0)
    editor.actions["New package"].click()
    assert editor.source is None
    with patch.object(QFileDialog, "getExistingDirectory", return_value=str(work / "inițial")):
        editor.actions["Open folder"].click()
    editor.actions["Preview"].click()
    assert "duplicate package" in editor.output.toPlainText()
    editor.close()
