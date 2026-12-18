"""Operate the native tab and terrain dialog on two generated one-block islands."""
from importlib.util import find_spec
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from sdk import landscape, packages, play, play_client, terrain
from tools.check_viewer import fixture

if find_spec("PySide6"):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QPoint, QTimer, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QFileDialog
    from sdk.center import Center
    from sdk.play_editor import TerrainEditor


@unittest.skipUnless(find_spec("PySide6"), "PySide6 is optional")
class TerrainFlow(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix="Probă teren ")
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        environment = patch.dict(os.environ, HOME=str(self.root), LOCALAPPDATA=str(self.root))
        environment.start()
        self.addCleanup(environment.stop)
        self.reference = self.root / "Test local.zip"
        self.ground = {"bw120": fixture(10), "ci": fixture(20)}
        with zipfile.ZipFile(self.reference, "x") as archive:
            for profile, (version, member) in landscape.SOURCES.items():
                archive.writestr(member, self.ground[profile])
                archive.writestr(member.split("/")[0] + "/Challenge.chl", struct.pack("<4sI", b"LHVM", version))
        raw = self.root / "Intrări"
        raw.mkdir()
        for name in play.INPUTS:
            (raw / name).write_bytes(name.encode())
        if not find_spec("PIL"):
            atlas = patch.object(landscape, "atlas", return_value=(0, 0, b""))
            atlas.start()
            self.addCleanup(atlas.stop)
        self.base = play.prepare(self.reference, raw, self.root / "Lume")
        self.app = QApplication.instance() or QApplication([])
        self.ui = Center(self.reference)
        self.addCleanup(self.ui.close)
        self.ui.world.setText(str(self.base))
        self.ui.show()
        QTest.qWait(20)
        QTest.keyClick(self.ui, Qt.Key_4, Qt.ControlModifier)
        self.assertEqual(self.ui.tabs.currentIndex(), 3)

    def edit(self, operation):
        """Use the actual modal dialog. Propagate assertion failures out of its event loop."""
        failures = []
        seen = []

        def drive():
            QTest.qWait(10)
            window = self.app.activeModalWidget()
            try:
                self.assertIsInstance(window, TerrainEditor)
                seen.append(window.profile)
                operation(window)
            except Exception as error:
                failures.append(error)
            finally:
                if window and window.isVisible():
                    window.reject()

        QTimer.singleShot(0, drive)
        QTest.mouseClick(self.ui.play_edit, Qt.LeftButton)
        if failures:
            raise failures[0]
        self.assertEqual(seen, [self.ui.profile.currentData()])
        self.assertIsNone(self.app.activeModalWidget())
        self.assertTrue(self.ui.isVisible() and self.ui.play_button.isEnabled())
        self.assertEqual(self.ui.tabs.currentIndex(), 3)

    def launch(self, profile, expected, collect=0, beacon=None):
        """Only replace the renderer. Inspect the exact transient world at the process boundary."""
        with patch.object(self.ui, "launch") as start:
            QTest.mouseClick(self.ui.play_button, Qt.LeftButton)
            module, args = start.call_args.args
        self.assertEqual(module, "sdk.play_client")
        self.assertEqual(args[args.index("--profile")+1], profile)
        active = bool(expected) or beacon is not None
        self.assertEqual("--mod" in args, active)
        mod = args[args.index("--mod")+1] if active else None

        def inspect(command, cwd):
            _, _, mode, world, saves, edition = command
            self.assertEqual((mode, edition, saves), ("--play", profile, self.root / "saves"))
            self.assertEqual(world == self.base, not active)
            marker = world / "bw120.beacon"
            if beacon is None:
                self.assertFalse(marker.exists())
            else:
                self.assertEqual(marker.read_bytes(), f"BW-BEACON-1\t{beacon[0]}\t{beacon[1]}\n".encode("ascii"))
            goal = world / "bw120.objective"
            if collect:
                self.assertEqual(goal.read_bytes(), f"BW-GOAL-1\tcollect\t{collect}\n".encode("ascii"))
            else:
                self.assertFalse(goal.exists())
            for key, raw in self.ground.items():
                changes = expected if key == profile else {}
                self.assertEqual((world / (key+".lnd")).read_bytes(), terrain.with_altitudes(raw, changes))
                self.assertEqual((world / (key+".bwmesh")).read_bytes(), landscape.from_ground(raw, key, changes))
            return 0

        with patch.object(play_client.subprocess, "call", side_effect=inspect) as client:
            play_client.run(Path(__file__), args[0], self.root / "saves", profile,
                            reference=args[args.index("--archive")+1], mod=mod)
            client.assert_called_once()

    def test_map_export_reopen_disable_and_profile_isolation(self):
        before = self.reference.read_bytes()
        for profile in ("bw120", "ci"):
            self.ui.profile.setCurrentIndex(self.ui.profile.findData(profile))
            self.ui.mod.setText("separate viewer selection")
            target = self.root / f"Insulă {profile}.zip"
            expected = {(x, z): 72 for x in (180, 190) for z in (370, 380)}

            def create(dialog):
                self.assertFalse(dialog.export.isEnabled())
                self.assertEqual(dialog.collect is None, profile == "ci")
                self.assertEqual(dialog.place_beacon is None, profile == "ci")
                panel = dialog.map
                side = min(panel.width(), panel.height())
                click = QPoint(round((panel.width()-side)/2 + side*2.5/16),
                               round((panel.height()-side)/2 + side*5.5/16))
                QTest.mouseClick(panel, Qt.LeftButton, pos=click)
                self.assertEqual(dialog.point, (180, 370))
                self.assertEqual(dialog.height_value.value(), 12 if profile == "bw120" else 22)
                dialog.height_value.setFocus()
                dialog.height_value.selectAll()
                QTest.keyClicks(dialog.height_value, "72")
                self.assertTrue(dialog.apply.isEnabled())
                QTest.mouseClick(dialog.apply, Qt.LeftButton)
                QTest.keyClick(dialog.area, Qt.Key_Down)
                original = panel.grab().toImage()
                QTest.mouseClick(dialog.apply, Qt.LeftButton)
                self.assertEqual(dialog.edits, expected)
                self.assertNotEqual(panel.grab().toImage(), original)
                with patch.object(QFileDialog, "getSaveFileName", return_value=(str(target.with_suffix("")), "")):
                    QTest.mouseClick(dialog.export, Qt.LeftButton)
                self.assertFalse(dialog.isVisible(), dialog.message.text())

            self.edit(create)
            self.assertEqual(self.ui.play_mod.text(), str(target))
            self.assertEqual(self.ui.mod.text(), "separate viewer selection")
            self.assertEqual(packages.validate(target)["profiles"], [profile])
            with zipfile.ZipFile(target) as exported:
                self.assertEqual(exported.namelist(), ["manifest.json"])
            self.launch(profile, expected)
            self.ui.play_mod.selectAll()
            QTest.keyClick(self.ui.play_mod, Qt.Key_Delete)
            self.launch(profile, {})

            def reopen(dialog):
                self.assertEqual(dialog.edits, expected)
                QTest.keyClick(dialog, Qt.Key_Escape)

            with patch.object(QFileDialog, "getOpenFileName", return_value=(str(target), "")):
                QTest.mouseClick(self.ui.play_choose, Qt.LeftButton)
                self.edit(reopen)
                self.assertEqual(self.ui.play_mod.text(), str(target))
                other = "ci" if profile == "bw120" else "bw120"
                self.ui.profile.setCurrentIndex(self.ui.profile.findData(other))
                self.assertFalse(self.ui.play_mod.text())
                QTest.mouseClick(self.ui.play_choose, Qt.LeftButton)
                self.assertFalse(self.ui.play_mod.text())
                self.assertIn("altei ediții", self.ui.status.toPlainText())
                with self.assertRaisesRegex(ValueError, "unsupported profile"):
                    landscape.altitudes(other, [target])
        self.assertEqual(self.reference.read_bytes(), before)

    def test_bw_beacon_only_move_flood_remove_and_match_cli_archive(self):
        from sdk.__main__ import main
        original, moved, removed = (self.root / (name + ".zip") for name in ("only", "moved", "removed"))

        def export(dialog, target):
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(target), "")):
                dialog.export.click()
            self.assertFalse(dialog.isVisible(), dialog.message.text())

        def matching_cli(target, coord, edits):
            layer = target.with_suffix("")
            args = ["sdk", "create-terrain", "--profile", "bw120", "--id", "local.bw120.teren",
                    "--author", "Autor local", "--license", "LicenseRef-Unassigned", "--collect", "2",
                    "--beacon", coord, "-o", str(layer)]
            for (x, z), height in reversed(list(edits.items())):
                args.extend(["--set", f"x{x}_z{z}={height}"])
            with patch("sys.argv", args), patch("sys.stdout"):
                self.assertEqual(main(), 0)
            packed = layer.with_suffix(".cli.zip")
            packages.pack(layer, packed)
            self.assertEqual(packed.read_bytes(), target.read_bytes())

        def create(dialog):
            panel = dialog.map
            rect, scale = panel.frame()
            pixel = QPoint(round(rect.left() + 2.5 * scale), round(rect.top() + 5.5 * scale))
            QTest.mouseClick(panel, Qt.LeftButton, pos=pixel)
            dialog.collect.setValue(2)
            self.assertFalse(dialog.export.isEnabled())
            QTest.mouseClick(dialog.place_beacon, Qt.LeftButton)
            self.assertEqual(dialog.beacon, (180, 370))
            self.assertEqual(dialog.edits, {})
            self.assertIn("X 180", dialog.beacon_status.text())
            self.assertIn("Z 370", dialog.beacon_status.text())
            image = panel.grab().toImage()
            self.assertEqual(image.pixelColor(pixel * image.devicePixelRatio()).name(), "#ff60b4")
            export(dialog, original)

        self.edit(create)
        self.launch("bw120", {}, collect=2, beacon=(180, 370))
        matching_cli(original, "x180_z370", {})
        self.ui.play_mod.clear()
        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(original), "")):
            self.ui.play_choose.click()

        def move(dialog):
            self.assertEqual(dialog.point, dialog.beacon)
            self.assertEqual(dialog.beacon, (180, 370))
            dialog.height_value.setValue(4)
            dialog.apply.click()
            self.assertFalse(dialog.export.isEnabled())
            dialog.move_to(190, 380)
            self.assertTrue(dialog.place_beacon.isEnabled())
            dialog.place_beacon.click()
            self.assertEqual(dialog.beacon, (190, 380))
            dialog.move_to(180, 370)
            self.assertFalse(dialog.place_beacon.isEnabled())
            dialog.restore.click()
            dialog.move_to(190, 380)
            dialog.area.setCurrentIndex(1)
            dialog.height_value.setValue(44)
            dialog.apply.click()
            export(dialog, moved)

        self.edit(move)
        heights = {(x, z): 44 for x in (190, 200) for z in (380, 390)}
        self.launch("bw120", heights, collect=2, beacon=(190, 380))
        matching_cli(moved, "x190_z380", heights)

        def remove(dialog):
            self.assertEqual(dialog.beacon, (190, 380))
            dialog.remove_beacon.click()
            self.assertIsNone(dialog.map.beacon)
            self.assertFalse(dialog.remove_beacon.isEnabled())
            export(dialog, removed)

        self.edit(remove)
        self.launch("bw120", heights, collect=2)
        self.ui.play_mod.clear()
        self.launch("bw120", {})

    def test_bw_objective_round_trip_then_remove_only_the_rule(self):
        original, copy, plain = (self.root / (name + ".zip") for name in ("goal", "copy", "plain"))

        def export(dialog, target):
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(target), "")):
                QTest.mouseClick(dialog.export, Qt.LeftButton)
            self.assertFalse(dialog.isVisible(), dialog.message.text())

        def create(dialog):
            dialog.move_to(160, 320)
            dialog.height_value.setValue(42)
            dialog.apply.click()
            self.assertEqual((dialog.collect.minimum(), dialog.collect.maximum(), dialog.collect.value()), (0, 3, 0))
            QTest.keyClick(dialog.collect, Qt.Key_Up)
            QTest.keyClick(dialog.collect, Qt.Key_Up)
            export(dialog, original)

        self.edit(create)
        self.launch("bw120", {(160, 320): 42}, collect=2)
        self.ui.play_mod.clear()
        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(original), "")):
            self.ui.play_choose.click()
        self.assertEqual(self.ui.play_mod.text(), str(original))

        def reopen(dialog):
            self.assertEqual(dialog.collect.value(), 2)
            export(dialog, copy)

        self.edit(reopen)
        self.assertEqual(original.read_bytes(), copy.read_bytes())

        def disable(dialog):
            dialog.collect.setValue(0)
            export(dialog, plain)

        self.edit(disable)
        self.assertEqual(landscape.altitudes("bw120", [plain]), {(160, 320): 42})
        self.launch("bw120", {(160, 320): 42})
        self.ui.profile.setCurrentIndex(self.ui.profile.findData("ci"))
        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(original), "")):
            self.ui.play_choose.click()
        self.assertFalse(self.ui.play_mod.text())
        self.assertIn("altei ediții", self.ui.status.toPlainText())

    def test_bw_reopening_preserves_explicit_unchanged_height(self):
        target = self.root / "unchanged.zip"
        layer = self.root / "original"
        packages.create_terrain(layer, "org.test.goal", {"x160_z320": 10}, author="Ana",
                                license="LicenseRef-Test", profile="bw120", collect=3)
        self.ui.play_mod.setText(str(layer))

        def export(dialog):
            self.assertEqual(dialog.collect.value(), 3)
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(target), "")):
                dialog.export.click()

        self.edit(export)
        self.assertEqual(packages.validate(target), packages.validate(layer))

    def test_legacy_copy_can_be_edited_without_overwriting_or_relicensing(self):
        source = self.root / "Mod vechi.zip"
        target = self.root / "Mod nou.zip"
        packages.create_terrain(self.root / "base", "org.test.terrain", {"x160_z320": 23},
                                author="Ana", license="LicenseRef-Test")
        packages.duplicate(self.root / "base", self.root / "v2", version="2.1.0", state_version=9)
        packages.pack(self.root / "v2", source)
        before = source.read_bytes()
        manifest = packages.validate(source)
        self.assertEqual(manifest["profiles"], ["bw120", "ci"])
        self.ui.play_mod.setText(str(source))

        def change(dialog):
            QTest.mouseClick(dialog.restore, Qt.LeftButton)
            self.assertFalse(dialog.export.isEnabled())
            dialog.x.setValue(161)
            self.assertFalse(dialog.height_value.isEnabled())
            self.assertFalse(dialog.apply.isEnabled())
            dialog.x.setValue(310)
            dialog.area.setCurrentIndex(1)
            self.assertFalse(dialog.apply.isEnabled())  # Positive X would leave the owned grid.
            dialog.area.setCurrentIndex(0)
            dialog.height_value.setValue(0)
            QTest.mouseClick(dialog.apply, Qt.LeftButton)
            dialog.height_value.setValue(255)
            self.assertFalse(dialog.export.isEnabled())  # Unapplied value.
            QTest.mouseClick(dialog.apply, Qt.LeftButton)
            for path in ("", str(source), str(self.reference), str(target)):
                with patch.object(QFileDialog, "getSaveFileName", return_value=(path, "")):
                    QTest.mouseClick(dialog.export, Qt.LeftButton)
                self.assertEqual(dialog.isVisible(), path != str(target))

        self.edit(change)
        self.assertEqual(source.read_bytes(), before)
        self.assertEqual(self.ui.play_mod.text(), str(target))
        manifest["profiles"] = ["bw120"]
        manifest["changes"][0]["fields"] = {"x310_z320": 255}
        self.assertEqual(packages.validate(target), manifest)

    def test_refuse_gap_mismatched_edition_nonterrain_and_invalid_archive(self):
        for name, profile, point in (("gap", "bw120", "x320_z320"), ("ci", "ci", "x160_z320")):
            packages.create_terrain(self.root / name, "org.test."+name, {point: 43},
                                    author="Ana", license="LicenseRef-Test", profile=profile)
        packages.create(self.root / "counter", "org.test.counter", author="Ana", license="LicenseRef-Test")
        with patch.object(TerrainEditor, "exec", return_value=0) as opened:
            for name in ("gap", "ci", "counter", ""):
                if not name:
                    self.reference.write_bytes(b"bad")
                selected = str(self.root / name) if name else ""
                self.ui.play_mod.setText(selected)
                self.ui.play_edit.click()
                self.assertIn("Verifică arhiva", self.ui.status.toPlainText())
                self.assertEqual(self.ui.play_mod.text(), selected)
            opened.assert_not_called()

    def test_external_reedit_warns_before_exporting_the_open_copy(self):
        from PySide6.QtWidgets import QMessageBox
        source = self.root / "shared.zip"
        target = self.root / "my-copy.zip"

        def version(name, author, fields):
            folder = self.root / name
            packages.create_terrain(folder, "org.test.copy", fields, author=author,
                                    license="LicenseRef-Test", profile="bw120")
            archive = self.root / (name + ".zip")
            packages.pack(folder, archive)
            archive.replace(source)

        version("first", " Ana ", {"x160_z320": 23})
        self.ui.play_mod.setText(str(source))

        def edit(dialog):
            dialog.move_to(170, 330)
            dialog.height_value.setValue(60)
            dialog.apply.click()
            version("second", "Ana & Ion", {"x160_z320": 23, "x180_z350": 34})
            changed = source.read_bytes()
            for accept in (False, True):
                seen = []

                def answer():
                    box = self.app.activeModalWidget()
                    if isinstance(box, QMessageBox):
                        seen.append(box.defaultButton().text())
                        if accept:
                            for button in box.buttons():
                                if button.text() == "Exportă copia deschisă":
                                    button.click()
                                    return
                        box.reject()

                QTimer.singleShot(0, answer)
                with patch.object(QFileDialog, "getSaveFileName", return_value=(str(target), "")):
                    dialog.export.click()
                self.assertEqual(seen, ["Revino la editor"])
                self.assertEqual(dialog.isVisible(), not accept)
                self.assertEqual(target.exists(), accept)
                self.assertEqual(source.read_bytes(), changed)

        self.edit(edit)
        self.assertEqual(self.ui.play_mod.text(), str(target))
        self.assertEqual(packages.validate(source)["author"], "Ana & Ion")
        self.assertEqual(packages.validate(target)["author"], " Ana ")
        self.assertEqual(packages.validate(target)["license"], "LicenseRef-Test")
        self.assertEqual(landscape.altitudes("bw120", [target]), {(160, 320): 23, (170, 330): 60})
