"""Public UI workflow without a game, external processes or real user files."""
from copy import deepcopy
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtTest import QTest
from .editor import Editor, W, Qt
from . import package, model, terrain
from .test_core import grid_bytes


class Editing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = W.QApplication.instance() or W.QApplication([])
        cls.grid = terrain.parse(grid_bytes())

    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.ui = ui = Editor(lambda k: self.grid, self.root, integrated=True)
        ui.show()
        self.assertTrue(ui.open_project())
        self.app.processEvents()
        self.addCleanup(ui.hide)

    def test_shortcuts_use_the_number_still_in_focus(self):
        ui = self.ui
        path,archive = self.root/"map.json",self.root/"map.zip"
        people = ui.fields["people"]
        def enter(n):
            people.setFocus()
            people.selectAll()
            QTest.keyClicks(people,str(n))
        with patch.object(W.QFileDialog,"getSaveFileName",side_effect=[(str(path),""),(str(archive),"")]):
            enter(7)
            QTest.keyClick(people,Qt.Key_S,Qt.ControlModifier)
            self.assertEqual(package.read(path).items[0].options["people"],7)
            enter(11)
            QTest.keyClick(people,Qt.Key_E,Qt.ControlModifier)
            self.assertEqual(package.read(archive).items[0].options["people"],11)
        with patch("mods.editor.subprocess.Popen") as start:
            enter(8)
            QTest.keyClick(people,Qt.Key_F5)
            self.assertEqual(package.read(Path(start.call_args.args[0][-1])).items[0].options["people"],8)
        ui.undo.click()
        self.assertEqual(people.value(),11)

    def test_external_change_preserves_both_drafts(self):
        ui = self.ui
        original,copy = self.root/"original.json",self.root/"copy.json"
        package.write(original,package.encode(ui.project))
        self.assertTrue(ui.open_project(original))
        changed = deepcopy(ui.project)
        changed.title = "Modificat de coleg"
        package.write(original,package.encode(changed),replace=True)
        ui.title.setText("Modificat local")
        self.assertFalse(ui.save())
        self.assertIn("Ctrl+Shift+S",ui.message.text())
        self.assertNotEqual(ui.project,ui.saved)
        with patch.object(W.QFileDialog,"getSaveFileName",return_value=(str(copy),"")):
            self.assertTrue(ui.save(True))
        self.assertEqual(package.read(original),changed)
        self.assertEqual(package.read(copy).title,"Modificat local")
        ui.title.setText("A doua editare")
        self.assertTrue(ui.save())
        self.assertEqual(package.read(copy).title,"A doua editare")

    def test_change_installation_after_failed_start_and_during_edit(self):
        land = self.root/"Data/Landscape/Multi_Player"
        land.mkdir(parents=True)
        (land/"MPM_2P_1.lnd").write_bytes(grid_bytes())
        def missing(name):
            raise FileNotFoundError("missing")
        ui = Editor(missing, self.root, integrated=False)
        self.addCleanup(ui.hide)
        ui.show()
        self.app.processEvents()
        self.assertFalse(ui.open_project())
        with patch.object(W.QFileDialog,"getExistingDirectory",
                          side_effect=[str(self.root),str(self.root/"missing"),str(land.parent)]):
            QTest.keyClick(ui,Qt.Key_L,Qt.ControlModifier)
            self.assertTrue(ui.export_button.isEnabled())
            self.assertFalse(ui.play_button.isVisible())
            ui.fields["people"].setValue(8)
            edited = deepcopy(ui.project)
            before = ui.grid
            ui.change_folder()
            self.assertIs(ui.grid,before)
            self.assertEqual(ui.project,edited)
            ui.change_folder()
            self.assertIsNot(ui.grid,before)
            self.assertEqual(ui.project,edited)
            ui.undo.click()
            self.assertEqual(ui.project,ui.saved)

    def test_move_place_undo(self):
        ui = self.ui
        c = ui.canvas
        original = deepcopy(ui.project)
        ui.tools["forest"].click()
        QTest.mouseClick(c,Qt.LeftButton,pos=c.screen(930,930).toPoint())
        self.assertEqual(original,ui.project)
        self.assertIn("apă",ui.message.text())
        pos = c.screen(830,820).toPoint()
        QTest.mouseClick(c,Qt.LeftButton,pos=pos)
        self.assertEqual(ui.project.items[-1], model.piece("forest",830,820))
        self.assertEqual(c.tool,"")
        end = c.screen(690,770).toPoint()
        QTest.mousePress(c,Qt.LeftButton,pos=pos)
        QTest.mouseMove(c,end)
        QTest.mouseRelease(c,Qt.LeftButton,pos=end)
        self.assertEqual(ui.project.items[-1],model.piece("forest",690,770))
        ui.undo.click()
        self.assertEqual(ui.project.items[-1],model.piece("forest",830,820))
        ui.redo.click()
        ui.fields["trees"].setValue(30)
        self.assertEqual(ui.project.items[-1].options["trees"],30)
        ui.delete.click()
        self.assertEqual(original,ui.project)

    def test_edit_export_reopen(self):
        ui = self.ui
        ui.title.setText("Satul mic")
        ui.rename()
        ui.fields["people"].setValue(8)
        ui.fields["tribe"].setCurrentText("GREEK")
        project, archive = self.root/"map.json", self.root/"map.zip"
        with patch.object(W.QFileDialog, "getSaveFileName",side_effect=[(str(project),""),(str(archive),"")]):
            ui.save_button.click()
            ui.export_button.click()
        self.assertEqual(package.read(project),ui.project)
        self.assertEqual(package.read(archive),ui.project)
        with patch.object(W.QFileDialog, "getOpenFileName",return_value=(str(archive),"")):
            ui.browse()
        self.assertIsNone(ui.path)
        self.assertEqual(ui.fields["people"].value(),8)
        self.assertEqual(ui.fields["tribe"].currentText(),"GREEK")
        self.assertEqual(ui.title.text(),"Satul mic")
        ui.tools["village"].click()
        QTest.keyClick(ui,Qt.Key_Escape)
        self.assertEqual(ui.canvas.tool,"")
        ui.canvas.zoom(2)
        self.assertEqual(ui.scale.text(),"200%")
        ui.scale.click()
        self.assertEqual(ui.canvas.factor,1.)

    def test_draft_save_cancel_and_failed_open(self):
        ui = self.ui
        ui.delete.click()
        self.assertFalse(ui.play_button.isEnabled() or ui.export_button.isEnabled())
        self.assertTrue(ui.save_button.isEnabled())
        previous = deepcopy(ui.project)
        with patch.object(W.QMessageBox,"question",return_value=W.QMessageBox.Cancel):
            self.assertFalse(ui.close())
        self.assertFalse(ui.open_project(self.root/"missing.json"))
        self.assertEqual(ui.project,previous)
        ui.undo.click()
        self.assertTrue(ui.export_button.isEnabled())
        ui.title.setText('bad"')
        ui.rename()
        self.assertFalse(ui.save_button.isEnabled() or ui.play_button.isEnabled())

    def test_preview_uses_snapshot(self):
        ui = self.ui
        with patch("mods.editor.subprocess.Popen") as start:
            QTest.keyClick(ui,Qt.Key_F5)
            start.assert_called_once()
            cmd = start.call_args.args[0]
            self.assertEqual(cmd[-4:-1],["bw120","--desktop","--scenario"])
            self.assertEqual(package.read(Path(cmd[-1])),ui.project)
            ui.integrated = False
            ui.play()
            start.assert_called_once()

    def test_examples_are_templates(self):
        ui = self.ui
        folder = self.root/"examples"
        folder.mkdir()
        src = folder/"map.json"
        raw = package.encode(ui.project)
        package.write(src,raw)
        with patch("mods.editor.EXAMPLES",folder):
            ui.example(src.name)
            self.assertIsNone(ui.path)
            ui.title.setText("O altă hartă")
            with patch.object(W.QFileDialog,"getSaveFileName",return_value=(str(src),"")):
                self.assertFalse(ui.save())
            self.assertEqual(src.read_bytes(),raw)
            new = self.root/"fresh.json"
            with patch.object(W.QFileDialog,"getSaveFileName",return_value=(str(new),"")):
                self.assertTrue(ui.save())
            self.assertEqual(package.read(new).title,"O altă hartă")
