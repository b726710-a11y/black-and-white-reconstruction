"""Generated orchard recipe and interface checks on a private, offscreen surface."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"]="offscreen"
from .editor import Editor, W, C, SAMPLES, encode, load, write
from PySide6.QtTest import QTest


class Challenges(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=W.QApplication.instance() or W.QApplication([])

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.ui=Editor(self.root)
        self.ui.show()
        self.app.processEvents()
        self.addCleanup(self.ui.hide)

    def test_shortcuts_finish_pending_values(self):
        ui=self.ui
        tank=ui.controls[0]
        def enter(n):
            tank.setFocus()
            tank.selectAll()
            QTest.keyClicks(tank,str(n))
        out=self.root/"edit.livada"
        with patch.object(W.QFileDialog,"getSaveFileName",return_value=(str(out),"")):
            enter(7)
            QTest.keyClick(tank,C.Qt.Key_S,C.Qt.ControlModifier)
            self.assertEqual(load(out)[0],7)
        with patch.object(C.QProcess,"startDetached",return_value=(True,1)) as start:
            ui.controls[4].setValue(8)
            self.assertFalse(ui.play_btn.isEnabled())
            enter(9)
            QTest.keyClick(tank,C.Qt.Key_F5)
            self.assertEqual(load(Path(start.call_args.args[1][-1]))[0],9)
            enter(4)
            QTest.keyClick(tank,C.Qt.Key_F5)
            start.assert_called_once()

    def test_examples(self):
        recipes=Path(__file__).parent.parent/"examples/insula"
        self.assertEqual({load(p) for p in recipes.glob("*.livada")},set(SAMPLES.values()))
        for i,values in enumerate(SAMPLES.values()):
            self.ui.sample(i)
            self.assertEqual(self.ui.values(),values)
            self.assertTrue(self.ui.play_btn.isEnabled())

    def test_untrusted(self):
        path=self.root/"other.livada"
        for raw in [b"",b"LIVADA1 1 4 5 6 1 1\n",b"LIVADA1 2 2 2 2 3 2\n",b"LIVADA1 4 4 4 4 1 1\n../file",
                    b"X"*1000,b"LIVADA1 02 2 2 2 1 1\n"]:
            path.write_bytes(raw)
            with self.assertRaises(ValueError):
                load(path)
        with self.assertRaises(ValueError):
            encode((True,4,5,6,1,1))
        alias=self.root/"alias.livada"
        alias.symlink_to(path)
        with self.assertRaises(ValueError):
            write(alias,b"unexpected",True)
        with self.assertRaises(ValueError):
            load(alias)

    def test_options_and_snapshot(self):
        ui=self.ui
        ui.controls[4].setValue(12)
        self.assertFalse(ui.play_btn.isEnabled() or ui.save_btn.isEnabled())
        ui.controls[0].setValue(13)
        self.assertTrue(ui.play_btn.isEnabled())
        with patch.object(C.QProcess,"startDetached",return_value=(True,1)) as start:
            ui.play_btn.click()
            start.assert_called_once()
            flag,file=start.call_args.args[1]
            self.assertEqual(flag,"--livada")
            self.assertEqual(load(Path(file)),ui.values())
        with patch.object(W.QMessageBox,"question",return_value=W.QMessageBox.Cancel):
            self.assertFalse(ui.close())
            ui.sample(0)
            self.assertEqual(ui.values()[0],13)

    def test_save_reload(self):
        path=self.root/"nou.livada"
        ui=self.ui
        ui.controls[1].setValue(3)
        with patch.object(W.QFileDialog,"getSaveFileName",return_value=(str(path.with_suffix("")),"")):
            ui.save_btn.click()
        self.assertEqual(load(path),ui.values())
        ui.sample(1)
        with patch.object(W.QFileDialog,"getOpenFileName",return_value=(str(path),"")):
            ui.open_btn.click()
        self.assertEqual(ui.values()[1],3)
        self.assertEqual(ui.values(),ui.saved)
        self.assertTrue(ui.close())
