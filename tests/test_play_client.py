"""Temporary, synthetic folders only. No display, Godot or personal saves needed."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from sdk import play_client
from tools.check_play_client import vector_bytes


class CrossPlatformPoints(unittest.TestCase):
    def test_float32_exactness_across_json_writers(self):
        self.assertEqual(vector_bytes([1234.12500000001, 0, 7]), vector_bytes([1234.12499999999, 0, 7]))
        self.assertNotEqual(vector_bytes([1, 0, 7]), vector_bytes([1 + 2**-23, 0, 7]))
        self.assertNotEqual(vector_bytes([1, -0.0, 7]), vector_bytes([1, 0.0, 7]))
        for bad in ([0, 1], [1, 2, float("nan")], [3, float("inf"), 1]):
            with self.assertRaises(ValueError):
                vector_bytes(bad)


class Client(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Insulă ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.world = self.root / "copie"
        self.world.mkdir()
        self.client = self.root / "client"
        self.client.touch()
        self.saves = self.root / "private" / "saves"

    def test_prepared_world_and_separate_save_dir(self):
        for profile in ("bw120", "ci"):
            (self.world / (profile + ".bwmesh")).touch()
        with patch("subprocess.call", return_value=0) as call:
            self.assertEqual(play_client.run(self.client, self.world, self.saves, "ci"), 0)
            call.assert_called_once_with([self.client, "--", "--play", self.world, self.saves, "ci"], cwd=self.root)
            self.assertTrue(self.saves.is_dir())
            with self.assertRaises(ValueError):
                play_client.run(self.client, self.world, self.world / "saves", "ci")
            self.assertFalse((self.world / "saves").exists())

    def test_player_locations_are_distinct_and_portable(self):
        with patch.object(play_client, "data_home", return_value=self.root):
            slot = play_client.player_slot
            self.assertEqual(slot(""), self.root / "saves")
            self.assertEqual(slot("Măr"), slot(" Ma\u0306r "))
            self.assertNotEqual(slot("Măr"), slot("măr"))
            self.assertEqual(play_client.players(), [])
            for name in ("Măr", "măr", "CON", "Mia 2"):
                slot(name).mkdir(parents=True)
            (self.root / "players/p-ff").mkdir()
            (self.root / "players/p-2e2e").mkdir()
            self.assertCountEqual(play_client.players(), ["Măr", "măr", "CON", "Mia 2"])
            for bad in ("..", "a/" , "a\\", "a"*25, "a\tb"):
                with self.assertRaises(ValueError):
                    slot(bad)

    def test_mod_in_prepared_world_preserves_timing_and_materials(self):
        for name in ("bw120.bwmesh", "ci.bwmesh", "bw120.camera", "bw120.near.png", "ci.near.png", *play_client.play.CI_TIMING):
            (self.world / name).touch()
        with patch.object(play_client.play, "prepare", return_value=self.world) as prepare, patch("subprocess.call"):
            play_client.run(self.client, self.world, self.saves, "ci", reference="ref", mod="layer")
            self.assertEqual(prepare.call_args.kwargs, {"profile":"ci", "mods":("layer",), "ci_timing":True,
                                                       "near":True, "ci_display":False, "bw_camera":True})

    def test_temp_world_preserves_save_and_refuses_missing_import(self):
        with self.assertRaises(ValueError):
            play_client.run(self.client, self.world, self.saves, "bw120")
        def imported(reference, source, world, **kwargs):
            self.assertEqual(kwargs, {"mods": ("x",), "ci_timing": True, "profile": "bw120",
                                      "near": False, "ci_display":False, "bw_camera": False})
            self.assertEqual(source, self.world)
            world.mkdir()
            return world
        def start(command, cwd):
            self.assertTrue(command[3].is_dir())
            (command[4]/"created").touch()
            return 3
        with patch.object(play_client.play, "prepare", side_effect=imported), patch("subprocess.call", side_effect=start):
            self.assertEqual(play_client.run(self.client, self.world, self.saves, "bw120",
                                             reference="test.zip", mod="x", timing=True), 3)
        self.assertTrue((self.saves/"created").is_file())
        self.assertEqual(list(self.saves.parent.iterdir()), [self.saves])

    @unittest.skipUnless(importlib.util.find_spec("PySide6"), "PySide6 is optional")
    def test_center_selects_the_right_game_and_clears_the_mod(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from sdk.center import Center
        app = QApplication.instance() or QApplication([])
        window = Center(self.root / "test.zip")
        self.addCleanup(window.close)
        window.tabs.setCurrentIndex(3)
        window.world.setText(str(self.world))
        window.play_mod.setText("test.zip")
        window.profile.setCurrentIndex(1)
        self.assertFalse(window.play_mod.text())
        window.near.setChecked(True)
        with patch.object(window, "launch") as launch:
            window.play_button.click()
            launch.assert_called_once_with("sdk.play_client", [str(self.world), "--profile", "ci",
                                           "--archive", str(self.root / "test.zip"), "--near"])
            window.player.setEditText("Măr")
            window.play_button.click()
            self.assertEqual(launch.call_args.args[1][3:5], ["--player", "Măr"])
            window.player.setEditText("../")
            window.play_button.click()
            self.assertEqual(launch.call_count, 2)
            window.tabs.setCurrentIndex(0)
            window.viewer.click()
            self.assertEqual(launch.call_args.args[0], "sdk.landscape")
        app.processEvents()

    @unittest.skipUnless(importlib.util.find_spec("PySide6"), "PySide6 is optional")
    def test_exact_player_after_mod_and_base_round_trips(self):
        import struct
        import sys
        import zipfile
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QProcess, Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication, QFileDialog
        from sdk import landscape, packages, play, terrain
        from sdk.center import Center
        from tools.check_viewer import fixture

        home = patch.dict(os.environ, HOME=str(self.root), LOCALAPPDATA=str(self.root))
        home.start()
        self.addCleanup(home.stop)
        if not importlib.util.find_spec("PIL"):
            atlas = patch.object(landscape, "atlas", return_value=(0, 0, b""))
            atlas.start()
            self.addCleanup(atlas.stop)
        archive = self.root / "Two islands.zip"
        raw = self.root / "Inputs"
        raw.mkdir()
        with zipfile.ZipFile(archive, "x") as source:
            for version, path in landscape.SOURCES.values():
                source.writestr(path, fixture(10))
                source.writestr(path.split("/")[0] + "/Challenge.chl", struct.pack("<4sI", b"LHVM", version))
        for name in play.INPUTS:
            (raw / name).write_bytes(name.encode())
        (raw / "ci.display.ms").write_bytes(b"1750\n")
        (raw / "ci.opening.tsv").write_bytes(b"lab\n")
        (raw / "ci.strength.tsv").write_bytes(b"14\t1\t2\t3\n")
        (raw / "audio/speech").mkdir(parents=True)
        for cue in (57, 58):
            (raw / f"audio/speech/7-{cue}.wav").write_bytes(
                struct.pack("<4sI8sIHHIIHH4sIh", b"RIFF", 38, b"WAVEfmt ", 16, 1, 1,
                            22050, 44100, 2, 16, b"data", 2, cue))
        base = play.prepare(archive, raw, self.root / "Prepared", bw_camera=True, ci_display=True)
        # Stop just before the rendering process. All CLI arguments, player paths
        # and input files are produced by the real Center and session launcher.
        client = self.root / ("Windows/session.exe" if os.name == "nt" else "Linux/session.x86_64")
        client.parent.mkdir()
        client.touch()
        existing = play_client.player_slot("Ana")
        existing.mkdir(parents=True)
        (existing / "progress").write_bytes(b"keep")
        app = QApplication.instance() or QApplication([])
        ui = Center(archive)
        self.addCleanup(ui.close)
        ui.world.setText(str(base))
        ui.tabs.setCurrentIndex(3)
        ui.show()
        QTest.qWait(20)

        def launch(expected_player, edited):
            with patch.object(ui, "launch") as start:
                QTest.mouseClick(ui.play_button, Qt.LeftButton)
            module, args = start.call_args.args

            def inspect(command, cwd):
                target, _, _, world, saves, chosen = command
                self.assertEqual((target, saves, chosen), (client, play_client.player_slot(expected_player), profile))
                self.assertEqual(world == base, not edited)
                for name in ("bw120.camera", "ci.display.ms", "ci.opening.tsv", "ci.strength.tsv",
                             "audio/speech/7-57.wav", "audio/speech/7-58.wav"):
                    self.assertEqual((world / name).read_bytes(), (base / name).read_bytes())
                for key in landscape.SOURCES:
                    value = terrain.decode((world / f"{key}.lnd").read_bytes()).cells[160, 320].altitude
                    self.assertEqual(value, 73 if edited and key == profile else 10)
                return 0

            with patch.object(sys, "argv", [module, *args]), patch.object(play_client, "__file__", str(
                    self.root / "sdk/play_client.py")), patch("subprocess.call", side_effect=inspect) as process:
                self.assertEqual(play_client.main(), 0)
                process.assert_called_once()
            ui.module = module
            ui.finished(0, QProcess.ExitStatus.NormalExit)
            self.assertEqual(ui.player.currentText(), expected_player)
            self.assertEqual(ui.player.currentIndex(), ui.player.findText(expected_player))

        for profile in ("bw120", "ci"):
            ui.profile.setCurrentIndex(ui.profile.findData(profile))
            layer, package = self.root / profile, self.root / (profile + ".zip")
            packages.create_terrain(layer, "org.test." + profile, {"x160_z320": 73},
                                    author="Test", license="LicenseRef-Test", profile=profile)
            packages.pack(layer, package)
            with patch.object(QFileDialog, "getOpenFileName", return_value=(str(package), "")):
                ui.play_choose.click()
                ui.player.setFocus()
                ui.player.lineEdit().selectAll()
                QTest.keyClicks(ui.player, "An")
                self.assertIsNone(app.activePopupWidget())
                launch("An", True)
                ui.play_mod.clear()
                launch("An", False)
                ui.play_choose.click()
                launch("An", True)
        ui.player.setCurrentIndex(ui.player.findText("Ana"))
        launch("Ana", True)
        ui.player.setEditText("-Ana")
        launch("-Ana", True)
        ui.player.setEditText(" Ma\u0306r ")
        launch("Măr", True)
        self.assertEqual((existing / "progress").read_bytes(), b"keep")
        self.assertFalse(play_client.player_slot().exists())
        app.processEvents()
