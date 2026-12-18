"""Drive the native tab and its actual SDK worker with synthetic local inputs."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QProcess, QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from sdk.center import Center
from sdk.play_setup_dialog import WorldSetup
from tests.test_play_setup import sources


class FirstWorldDialog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Lume privată ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.install, self.inputs, self.seed, self.archive = sources(self.root)
        self.output = self.root / "Lume nouă"
        with patch("sdk.center.players", return_value=[]):
            self.ui = Center(self.archive)
        self.addCleanup(self.ui.close)
        self.ui.show()
        self.ui.tabs.setCurrentIndex(3)
        self.ui.player.setEditText("Ana")
        self.app.processEvents()

    def test_select_create_retry_and_launch_without_reimport(self):
        failures = []
        self.ui.bw_camera.setChecked(True)
        self.ui.play_mod.setText("Mod pregătit.zip")

        def finish():
            dialog = self.app.activeModalWidget()
            try:
                self.assertIsInstance(dialog, WorldSetup)
                self.assertEqual(dialog.reference.text(), str(self.archive))
                self.assertTrue(dialog.camera.isChecked())
                with patch.object(QFileDialog, "getExistingDirectory", return_value=str(self.install)):
                    QTest.mouseClick(dialog.file_rows[dialog.install].itemAt(1).widget(), Qt.LeftButton)
                with patch.object(QFileDialog, "getOpenFileName", return_value=(str(self.seed), "")):
                    QTest.mouseClick(dialog.file_rows[dialog.seed].itemAt(1).widget(), Qt.LeftButton)
                self.assertEqual(dialog.install.text(), str(self.install))
                self.assertEqual(dialog.seed.text(), str(self.seed))
                dialog.dest.setText(str(self.inputs))
                QTest.mouseClick(dialog.start, Qt.LeftButton)
                self.assertTrue(dialog.process.waitForFinished(7000))
                self.app.processEvents()
                self.assertTrue(dialog.isVisible() and dialog.start.isEnabled())
                self.assertIn("director nou", dialog.status.text())
                with patch.object(QFileDialog, "getSaveFileName", return_value=(str(self.output), "")):
                    QTest.mouseClick(dialog.file_rows[dialog.dest].itemAt(1).widget(), Qt.LeftButton)
                QTest.keyClick(dialog.dest, Qt.Key_Return)
                self.assertFalse(dialog.cancel.isEnabled())
                QTest.keyClick(dialog, Qt.Key_Escape)
                self.assertTrue(dialog.isVisible())
                self.assertTrue(dialog.process.waitForFinished(7000))
                self.app.processEvents()
                self.assertEqual(dialog.process.exitCode(), 0, dialog.status.text())
                self.assertFalse(dialog.isVisible())
            except BaseException as exc:
                failures.append(exc)
                if dialog:
                    dialog.reject()

        QTimer.singleShot(0, finish)
        QTest.mouseClick(self.ui.create_world, Qt.LeftButton)
        if failures:
            raise failures[0]
        self.assertEqual(self.ui.world.text(), str(self.output))
        self.assertEqual(self.ui.player.currentText(), "Ana")
        self.assertEqual(self.ui.play_mod.text(), "Mod pregătit.zip")
        self.assertTrue((self.output / "bw120.camera").is_file())
        self.assertFalse(self.ui.bw_camera.isChecked())
        self.ui.play_mod.clear()
        with patch.object(self.ui, "launch") as launch:
            for index, name in enumerate(("bw120", "ci")):
                self.ui.profile.setCurrentIndex(index)
                self.ui.play_button.click()
                module, args = launch.call_args.args
                self.assertEqual(module, "sdk.play_client")
                self.assertEqual(args, [str(self.output), "--profile", name, "--player", "Ana",
                                        "--archive", str(self.archive)])

    def test_switch_input_sets_and_cancel_without_changing_center(self):
        dialog = WorldSetup(self.ui)
        self.addCleanup(dialog.deleteLater)
        dialog.show()
        self.app.processEvents()
        self.assertTrue(dialog.seed.isVisible())
        self.assertFalse(dialog.inputs.isVisible() or dialog.calibration.isVisible() or dialog.ffmpeg.isVisible())
        dialog.mode.setCurrentIndex(1)
        self.assertTrue(dialog.inputs.isVisible())
        self.assertFalse(dialog.seed.isVisible())
        self.assertIn("land1begin.exc", dialog.guide.text())
        dialog.film.click()
        self.assertEqual(dialog.sound.currentIndex(), 9)
        self.assertTrue(dialog.ffmpeg.isVisible() and dialog.camera.isChecked())
        dialog.music.click()
        self.assertFalse(dialog.hand.isEnabled())
        dialog.effect.click()
        self.assertTrue(dialog.effect.isChecked())
        self.assertTrue(dialog.hand.isEnabled())
        dialog.hand.click()
        self.assertTrue(dialog.hand.isChecked())
        dialog.sound.setCurrentIndex(2)
        self.assertFalse(dialog.hand.isEnabled() or dialog.hand.isChecked())
        self.assertFalse(dialog.effect.isChecked() or dialog.effect.isEnabled())
        self.assertFalse(dialog.film.isChecked() or dialog.music.isChecked() or dialog.music.isEnabled())
        dialog.clock.setCurrentIndex(2)
        self.assertIn("ci.transition.tsv", dialog.calibration.placeholderText())
        dialog.start.click()
        self.assertEqual(dialog.process.state(), QProcess.NotRunning)
        self.assertIn("Intrări", dialog.status.text())
        QTest.keyClick(dialog, Qt.Key_Escape)
        self.assertFalse(dialog.isVisible())
        self.assertEqual(self.ui.player.currentText(), "Ana")
        self.assertEqual(self.ui.archive.text(), str(self.archive))

    def test_flat_inputs_ignore_hidden_fields(self):
        dialog = WorldSetup(self.ui)
        self.addCleanup(dialog.deleteLater)
        dialog.show()
        dialog.seed.setText("unused")
        dialog.ffmpeg.setText("unused")
        dialog.calibration.setText("unused")
        dialog.mode.setCurrentIndex(1)
        dialog.inputs.setText(str(self.inputs))
        dialog.dest.setText(str(self.output))
        dialog.start.click()
        self.assertTrue(dialog.process.waitForFinished(7000))
        self.app.processEvents()
        self.assertEqual(dialog.process.exitCode(), 0, dialog.status.text())
        self.assertTrue((self.output / "bw120.bwmesh").is_file())
        self.assertTrue((self.output / "ci.bwmesh").is_file())
        self.assertFalse((self.output / "ci.opening.tsv").exists())
