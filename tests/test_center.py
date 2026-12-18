"""Route the visible controls through the same public commands as the CLI."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication,QFileDialog
from sdk.center import Center


class CenterFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.archive = self.root/"Materiale proprii.zip"
        self.archive.write_bytes(b"synthetic")
        self.ui = Center(self.archive)
        self.addCleanup(self.ui.close)
        self.ui.show()
        self.app.processEvents()

    def test_profile_switch_and_paths(self):
        with patch.object(self.ui,"launch") as launch:
            self.ui.viewer.click()
            self.assertIn("bw120",launch.call_args.args[1])
            self.ui.mod.setText("outside.zip")
            self.ui.slot.setText("Script_19.sav")
            self.ui.profile.setCurrentIndex(1)
            self.assertFalse(self.ui.slot.text())
            self.assertFalse(self.ui.mod.text())
            self.ui.mod.setText("Munte albastru.zip")
            self.ui.viewer.click()
            self.assertEqual(launch.call_args.args[0],"sdk.landscape")
            args = launch.call_args.args[1]
            self.assertEqual(args[args.index("--profile")+1],"ci")
            self.assertEqual(args[args.index("--mod")+1],"Munte albastru.zip")
            self.ui.editor.click()
            self.assertEqual(launch.call_args.args[:2],("sdk",["editor"]))
            self.ui.tabs.setCurrentIndex(1)
            self.ui.slot.setText("Script_19.sav")
            self.ui.check.click()
            self.assertEqual(launch.call_args.args[1][:3],["check","ci","Script_19.sav"])
            with patch.object(QFileDialog,"getSaveFileName",return_value=("Copie nouă.zip","")):
                self.ui.backup.click()
                self.assertEqual(launch.call_args.args[1][-2:],["-o","Copie nouă.zip"])
            self.ui.tabs.setCurrentIndex(0)
            self.assertEqual(self.ui.profile.currentData(),"ci")

    def test_gesture_viewer_is_a_separate_bw_action(self):
        self.ui.tabs.setCurrentIndex(3)
        self.ui.player.setEditText("Ana")
        self.ui.world.setText(str(self.root / "Land 1"))
        self.ui.play_mod.setText("teren.zip")
        with patch.object(self.ui,"launch") as launch, \
                patch("sdk.play_free_hand.preview_directory",return_value=self.root), \
                patch.object(QFileDialog,"getExistingDirectory",side_effect=["",str(self.root/"Data")]) as choose:
            self.ui.hand_view.click()
            launch.assert_not_called()
            self.ui.hand_view.click()
            launch.assert_called_once_with("sdk.play_free_hand",["--preview",str(self.root/"Data")])
            (self.root/"cursor.bwhand").write_bytes(b"synthetic")
            self.ui.hand_view.click()
            launch.assert_called_with("sdk.play_free_hand",["--preview"])
            self.assertEqual(choose.call_count,2)
            self.assertEqual(self.ui.world.text(),str(self.root/"Land 1"))
            self.assertEqual(self.ui.play_mod.text(),"teren.zip")
            self.assertEqual(self.ui.player.currentText(),"Ana")
            self.ui.profile.setCurrentIndex(1)
            self.assertFalse(self.ui.hand_view.isEnabled())
            self.ui.hand_view.click()
            self.assertEqual(launch.call_count,2)
            self.ui.profile.setCurrentIndex(0)
            self.assertTrue(self.ui.hand_view.isEnabled())

    def test_ci_world_selector_only_shows_explicit_clocked_alternatives(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        self.ui.tabs.setCurrentIndex(3)
        first,other,missing=[self.root/x for x in ("Simplă","Cu fundație","Incompletă")]
        for folder in (first,other,missing):
            folder.mkdir()
            for name in ("ci.display.ms","ci.opening.tsv","ci.strength.tsv","ci.chl","ci.txt",
                         "ci.edt","ci.bwmesh","ci.lnd","20.sav"):
                (folder/name).touch()
        (other/"ci.foundation").touch()
        (missing/"ci.chl").unlink()
        self.ui.world.setText(str(first))
        self.ui.set_ci_worlds([first,other,missing,first])
        menu=self.ui.ci_versions
        self.assertEqual(menu.count(),2)
        self.assertFalse(menu.isVisible())
        self.ui.profile.setCurrentIndex(1)
        self.assertTrue(menu.isVisible())
        self.assertEqual(menu.currentText(),"CI · Fără fundație")
        self.ui.player.setEditText("Ioana")
        self.ui.play_mod.setText("teren.zip")
        QTest.keyClick(menu,Qt.Key_End)
        self.assertEqual(menu.currentText(),"CI · Cu fundație")
        self.assertEqual(self.ui.world.text(),str(other))
        self.assertEqual(self.ui.play_mod.text(),"teren.zip")
        self.assertEqual(self.ui.player.currentText(),"Ioana")
        self.ui.world.setText(str(missing))
        self.assertEqual(menu.currentIndex(),-1)
        QTest.keyClick(menu,Qt.Key_Home)
        self.assertEqual(self.ui.world.text(),str(first))
        self.ui.profile.setCurrentIndex(0)
        self.assertFalse(menu.isVisible())
        self.ui.select_ci_world(1)
        self.assertEqual(self.ui.world.text(),str(first))

    def test_whole_profile_actions_are_distinct_from_slot_actions(self):
        self.ui.tabs.setCurrentIndex(2)
        with patch.object(self.ui,"launch") as launch:
            with patch.object(QFileDialog,"getExistingDirectory",return_value="Copie test"):
                self.ui.choose_profile()
            self.ui.tree_check.click()
            self.assertEqual(launch.call_args.args[0],"sdk.profile")
            self.assertEqual(launch.call_args.args[1][:3],["check","bw120","Copie test"])
            with patch.object(QFileDialog,"getSaveFileName",return_value=("Nou.bwprofile","")):
                self.ui.tree_backup.click()
            self.assertEqual(launch.call_args.args[1][-2:],["-o","Nou.bwprofile"])
            self.ui.tree.setText("Nou.bwprofile")
            with patch.object(QFileDialog,"getSaveFileName",return_value=("Recuperat","")):
                self.ui.tree_restore.click()
            self.assertEqual(launch.call_args.args[1][:3],["restore","bw120","Nou.bwprofile"])
            self.ui.profile.setCurrentIndex(1)
            self.assertFalse(self.ui.tree.text())
            self.ui.tabs.setCurrentIndex(0)
            self.assertEqual(self.ui.profile.currentData(),"ci")

    def test_cancel_does_not_launch_and_errors_return_control(self):
        self.ui.tabs.setCurrentIndex(1)
        with patch.object(self.ui,"launch") as launch:
            self.ui.check.click()
            launch.assert_not_called()
            self.ui.slot.setText("Script_20.sav")
            with patch.object(QFileDialog,"getSaveFileName",return_value=("","")):
                self.ui.backup.click()
            launch.assert_not_called()
            with patch.object(QFileDialog,"getOpenFileName",return_value=("Arhivă.zip","")), \
                    patch.object(QFileDialog,"getSaveFileName",return_value=("Nou","")):
                self.ui.restore.click()
            self.assertEqual(launch.call_args.args[1][:3],["restore","bw120","Arhivă.zip"])
            self.assertEqual(launch.call_args.args[1][-2:],["-o","Nou"])
        self.ui.check.click()
        self.assertTrue(self.ui.process.waitForFinished(7000))
        self.app.processEvents()
        self.assertTrue(self.ui.check.isEnabled())
        self.assertIn("Eroare",self.ui.status.toPlainText())
