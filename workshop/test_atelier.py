"""Offscreen interaction test using the real compiler, sandbox and private synthetic drafts."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtTest import QTest
from atelier import Workshop, C, W


class WorkshopTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = W.QApplication.instance() or W.QApplication([])
        cls.app.setStyle("Fusion")

    def ready(self):
        stop = time.monotonic() + 35
        while self.w.pending and time.monotonic() < stop:
            QTest.qWait(50)
        self.assertIsNone(self.w.pending)
        self.assertTrue(self.w.actions[-1].isEnabled())
        self.assertFalse(self.w.editor.isReadOnly())

    def test_edit_build_inspect_reload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.w = w = Workshop(root)
            w.show()
            w.editor.setFocus()
            QTest.qWait(100)
            with self.assertRaises(RuntimeError):
                Workshop(root)
            text = w.editor.toPlainText().replace("18", "25")
            w.replace_text(text)
            QTest.keyClick(w.editor, C.Qt.Key_Return, C.Qt.ControlModifier)
            QTest.qWait(180)
            self.assertTrue(w.pending)
            self.assertFalse(w.target.isEnabled())
            self.ready()
            self.assertIsNotNone(w.result, w.summary.toPlainText())
            source = w.result / "script.chl"
            first = source.read_bytes()
            self.assertEqual(first[:8], b"LHVM\x07\0\0\0")
            w.tabs.setCurrentIndex(1)
            self.assertIn("PUSHF 25", w.assembly.toPlainText())
            w.tabs.setCurrentIndex(2)
            result = json.loads(w.raw.toPlainText())
            self.assertEqual(result["source_sha256"], hashlib.sha256(text.encode()).hexdigest())
            self.assertTrue(w.folder.isEnabled())
            self.assertTrue(w.decompile.isEnabled())
            QTest.keyClick(w.editor, C.Qt.Key_F5)
            self.ready()
            self.assertIs(w.tabs.currentWidget(), w.motor)
            self.assertIn("points = 28.5", w.engine_view.toPlainText())
            with patch("atelier.G.QDesktopServices.openUrl", return_value=True) as op:
                w.folder.click()
                self.assertEqual(op.call_args.args[0].toLocalFile(), str(w.result))
            w.use_asm.click()
            self.assertEqual(w.mode.currentData(), "asm")
            self.assertIn("PUSHF 25", w.editor.toPlainText())
            w.actions[-1].click()
            self.ready()
            self.assertIsNotNone(w.result, w.summary.toPlainText())
            self.assertEqual(json.loads(w.raw.toPlainText())["script_sha256"], result["reassembly_sha256"])
            w.mode.setCurrentIndex(0)
            self.assertEqual(w.editor.toPlainText(), text)
            with patch.object(W.QFileDialog, "getOpenFileName", return_value=(str(source), "")):
                w.actions[-2].click()
                self.ready()
                self.assertIn("inspectat", w.summary.toPlainText())
                self.assertFalse(w.folder.isEnabled())
                self.assertFalse(w.execute.isEnabled())
                self.assertFalse(w.decompile.isEnabled())
                w.target.setCurrentIndex(1)
                w.actions[-2].click()
                self.ready()
                self.assertTrue(w.status.property("error"))
                self.assertFalse(w.assembly.toPlainText())
            w.mode.setCurrentIndex(1)
            w.actions[-1].click()
            self.ready()
            self.assertIsNotNone(w.result, w.summary.toPlainText())
            self.assertEqual((w.result / "script.chl").read_bytes()[:8], b"LHVM\x08\0\0\0")
            self.assertIn("SUBF", w.assembly.toPlainText())
            w.execute.click()
            self.ready()
            self.assertIn("30.5", w.engine_view.toPlainText())
            w.decompile.click()
            self.ready()
            self.assertIn("discard", w.engine_view.toPlainText())
            self.assertFalse(w.use_source.isEnabled())
            self.assertEqual(source.read_bytes(), first)
            w.replace_text(w.editor.toPlainText().replace("SUBF", "BAD_OPCODE"))
            self.assertFalse(w.folder.isEnabled())
            w.actions[-1].click()
            self.ready()
            self.assertIn("Unknown opcode", w.summary.toPlainText())
            self.assertIsNone(w.result)
            w.actions[2].click()
            copy = root / "new.asm"
            with patch.object(W.QFileDialog, "getSaveFileName", return_value=(str(copy), "")):
                w.actions[1].click()
                self.assertIn("SUBF", copy.read_text())
                w.replace_text("modificare")
                w.actions[1].click()
                self.assertTrue(w.status.property("error"))
                self.assertIn("SUBF", copy.read_text())
            with patch.object(W.QFileDialog, "getOpenFileName", return_value=(str(copy), "")):
                w.actions[0].click()
                self.assertEqual(w.editor.toPlainText(), copy.read_text())
            w.close()
            other = Workshop(root)
            self.assertEqual(other.editor.toPlainText(), text)
            other.target.setCurrentIndex(1)
            other.mode.setCurrentIndex(1)
            self.assertIn("SUBF", other.editor.toPlainText())
            other.close()

    def test_orchard(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.w = w = Workshop(Path(tmp))
            w.show()
            w.tabs.setCurrentWidget(w.motor)
            w.call_example.click()
            self.assertIn("run script Collect", w.editor.toPlainText())
            self.assertFalse(w.island.isEnabled())
            w.actions[-1].click()
            self.ready()
            w.decompile.click()
            self.ready()
            self.assertIn("Collect((roofs + 2), groves)", w.engine_view.toPlainText())
            w.execute.click()
            self.ready()
            self.assertIn("waterYield = 10", w.engine_view.toPlainText())
            self.assertTrue(w.island.isEnabled())
            with patch("atelier.C.QProcess.startDetached", return_value=(True, 123)) as launch:
                w.island.click()
                self.assertEqual(launch.call_args.args[1], ["--script", "bw120", str(w.result / "script.chl")])
                (w.result / "script.chl").write_bytes(b"corrupt")
                w.island.click()
                self.assertEqual(launch.call_count, 1)
                self.assertTrue(w.status.property("error"))
            w.editor.insertPlainText(" ")
            self.assertFalse(w.island.isEnabled())
            w.close()

    def test_loop_decompile_edit_rebuild_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.w = w = Workshop(Path(tmp))
            w.show()
            QTest.qWait(80)
            w.target.setCurrentIndex(1)
            w.tabs.setCurrentWidget(w.motor)
            w.control_example.click()
            draft = w.editor.toPlainText()
            self.assertIn("while indexValue", draft)
            w.actions[-1].click()
            self.ready()
            self.assertIsNotNone(w.result, w.summary.toPlainText())
            first = (w.result / "script.chl").read_bytes()
            w.tabs.setCurrentWidget(w.motor)
            w.decompile.click()
            self.ready()
            recovered = w.engine_view.toPlainText()
            self.assertIn("else", recovered)
            self.assertIn("end while", recovered)
            w.use_source.click()
            self.assertEqual(w.editor.toPlainText(), recovered)
            self.assertFalse(w.execute.isEnabled())
            w.editor.undo()
            self.assertEqual(w.editor.toPlainText(), draft)
            w.editor.redo()
            w.actions[-1].click()
            self.ready()
            source = w.result / "script.chl"
            self.assertEqual(source.read_bytes(), first)
            w.execute.click()
            self.ready()
            self.assertIn("scoreValue = 17", w.engine_view.toPlainText())
            source.write_bytes(first[:-1])
            w.execute.click()
            self.assertTrue(w.status.property("error"))
            self.assertIn("modificat", w.engine_view.toPlainText())
            self.assertIsNone(w.pending)
            w.close()


if __name__ == "__main__":
    unittest.main()
