"""Synthetic private-world preparation. No installed game or user profile is read."""
from contextlib import redirect_stdout
import errno
from importlib.util import find_spec
from io import StringIO
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from sdk import landscape, packages, play, slots, terrain
from tools.check_viewer import fixture


class PrepareWorld(unittest.TestCase):
    def test_selecting_bw_camera_only_adds_the_clock_marker(self):
        base = self.root / "manual"
        play.prepare(self.archive, self.inputs, base)
        play.prepare(self.archive, self.inputs, self.dest, bw_camera=True)
        self.assertEqual((self.dest/"bw120.camera").read_bytes(), b"frame-us-v1\n")
        self.assertFalse((base/"bw120.camera").exists())
        self.assertEqual({p.name:p.read_bytes() for p in base.iterdir()},
                         {p.name:p.read_bytes() for p in self.dest.iterdir() if p.name != "bw120.camera"})

    def test_display_duration_and_user_audio_stay_private(self):
        (self.inputs/"ci.display.ms").write_bytes(b"1750\n")
        (self.inputs/"ci.opening.tsv").write_bytes(b"lab\n")
        samples = b"\0\0" * 256
        data = struct.pack("<4sI8sIHHIIHH4sI", b"RIFF", len(samples)+36, b"WAVEfmt ", 16, 1, 1,
                           22050, 44100, 2, 16, b"data", len(samples)) + samples
        audio = self.inputs/"audio"
        (audio/"speech").mkdir(parents=True)
        for name in (*play.LOCAL_AUDIO, "unknown.wav"):
            (audio/name).write_bytes(data)
        (self.inputs/"ci.info.dat").write_bytes(b"do not copy")
        with self.assertRaises(ValueError):
            play.prepare(self.archive,self.inputs,self.dest,ci_timing=True,ci_display=True)
        play.prepare(self.archive,self.inputs,self.dest,ci_display=True)
        self.assertEqual((self.dest/"ci.display.ms").read_bytes(), b"1750\n")
        self.assertFalse((self.dest/"ci.info.dat").exists())
        self.assertFalse((self.dest/"ci.transition.tsv").exists())
        self.assertFalse((self.dest/"audio/unknown.wav").exists())
        for name in play.LOCAL_AUDIO:
            self.assertEqual((self.dest/"audio"/name).read_bytes(),data)

    def test_reimport_preserves_old_voice_and_accepts_optional_second_voice(self):
        speech = self.inputs / "audio/speech"
        speech.mkdir(parents=True)
        old = self.root / "Old"
        mod = self.root / "Layer"
        packages.create_terrain(mod, "org.test.voice", {"x160_z320": 23},
                                author="test", license="LicenseRef-Unassigned", profile="bw120")

        def pcm(value):
            samples = struct.pack("<h", value) * 256
            return struct.pack("<4sI8sIHHIIHH4sI", b"RIFF", len(samples)+36, b"WAVEfmt ", 16, 1, 1,
                               22050, 44100, 2, 16, b"data", len(samples)) + samples

        (speech / "7-57.wav").write_bytes(pcm(11))
        old_world = play.prepare(self.archive, self.inputs, self.root / "Old world")
        play.prepare(self.archive, old_world, old, mods=[mod])
        self.assertEqual((old / "audio/speech/7-57.wav").read_bytes(), pcm(11))
        self.assertFalse((old / "audio/speech/7-58.wav").exists())
        (speech / "7-58.wav").write_bytes(pcm(22))
        new_world = play.prepare(self.archive, self.inputs, self.root / "New world")
        play.prepare(self.archive, new_world, self.dest, mods=[mod])
        self.assertEqual((self.dest / "audio/speech/7-58.wav").read_bytes(), pcm(22))
        for path in old.rglob("*"):
            if path.is_file():
                self.assertEqual(path.read_bytes(), (self.dest / path.relative_to(old)).read_bytes())

    def test_optional_voices_are_explicit_for_raw_inputs_and_preserved_on_reimport(self):
        speech = self.inputs / "audio/speech"
        speech.mkdir(parents=True)
        for cue in (57, 58, 59, 60):
            pcm = struct.pack("<4sI8sIHHIIHH4sIh", b"RIFF", 38, b"WAVEfmt ", 16, 1, 1,
                              22050, 44100, 2, 16, b"data", 2, cue)
            (speech / f"7-{cue}.wav").write_bytes(pcm)
        original = play.prepare(self.archive, self.inputs, self.root / "Old", bw_camera=True)
        extra = Path("audio/speech/7-60.wav")
        fourth = Path("audio/speech/7-59.wav")
        self.assertFalse((original / extra).exists())
        self.assertFalse((original / fourth).exists())
        with self.assertRaisesRegex(ValueError, "requires --speech-4414"):
            play.prepare(self.archive, self.inputs, self.dest, bw_camera=True, speech_4413=True)
        with self.assertRaisesRegex(ValueError, "--bw-camera"):
            play.prepare(self.archive, self.inputs, self.dest, speech_4414=True)
        with redirect_stdout(StringIO()):
            play.main([str(self.archive), str(self.inputs), str(self.dest), "--bw-camera", "--speech-4414"])
        def files(root):
            return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        self.assertEqual(files(self.dest), files(original) | {extra: (self.inputs / extra).read_bytes()})
        full = self.root / "Four voices"
        with redirect_stdout(StringIO()):
            play.main([str(self.archive), str(self.inputs), str(full), "--bw-camera", "--speech-4414", "--speech-4413"])
        self.assertEqual(files(full), files(self.dest) | {fourth: (self.inputs / fourth).read_bytes()})
        mod = self.root / "Mod"
        packages.create_terrain(mod, "org.test.voice", {"x160_z320": 23}, author="Test", license="Test")
        for i, world in enumerate((original, self.dest, full)):
            edited = play.prepare(self.archive, world, self.root / f"Edited {i}", mods=[mod], bw_camera=True)
            self.assertEqual(files(edited / "audio"), files(world / "audio"))
        (full / extra).unlink()
        with self.assertRaisesRegex(ValueError, "4413 requires speech 4414"):
            play.prepare(self.archive, full, self.root / "Broken", mods=[mod], bw_camera=True)
        self.assertFalse((self.root / "Broken").exists())

    def test_later_lines_require_order_and_survive_terrain_import(self):
        speech = self.inputs / "audio/speech"
        speech.mkdir(parents=True)
        order = [57,58,60,59,63,61,62,64,65,66,67,68]
        texts = [4414,4413,4417,4415,4416,4418,4419,4420,4421,4422]
        for cue in order:
            pcm = struct.pack("<4sI8sIHHIIHH4sIh", b"RIFF", 38, b"WAVEfmt ", 16, 1, 1,
                              22050, 44100, 2, 16, b"data", 2, cue)
            (speech/f"7-{cue}.wav").write_bytes(pcm)
        with self.assertRaisesRegex(ValueError, "4415 requires --speech-4417"):
            play.prepare(self.archive, self.inputs, self.dest, bw_camera=True,
                         speech_4414=True, speech_4413=True, speech_4415=True)
        for n in (4,5,7,12):
            root = self.root / str(n)
            with redirect_stdout(StringIO()):
                play.main([str(self.archive), str(self.inputs), str(root), "--bw-camera",
                           *[f"--speech-{t}" for t in texts[:n-2]]])
            expected = {f"7-{i}.wav" for i in order[:n]}
            self.assertEqual({p.name for p in (root/"audio/speech").glob("*")}, expected)
        mod = self.root / "Mod"
        packages.create_terrain(mod, "org.test.voice", {"x160_z320": 23}, author="Test", license="Test")
        play.prepare(self.archive, root, self.dest, mods=[mod], bw_camera=True)
        for p in speech.iterdir():
            self.assertEqual((self.dest/"audio/speech"/p.name).read_bytes(), p.read_bytes())
        (root/"audio/speech/7-63.wav").unlink()
        with self.assertRaisesRegex(ValueError, "4415 requires speech 4417"):
            play.prepare(self.archive, root, self.root/"Gap", bw_camera=True)
        self.assertFalse((self.root/"Gap").exists())

    def test_extra_voice_rejects_missing_or_incompatible_pcm_before_publication(self):
        speech = self.inputs / "audio/speech"
        speech.mkdir(parents=True)
        def pcm(hz):
            return struct.pack("<4sI8sIHHIIHH4sIh", b"RIFF", 38, b"WAVEfmt ", 16, 1, 1,
                               hz, hz * 2, 2, 16, b"data", 2, 1)
        for cue in (57, 58, 60):
            (speech / f"7-{cue}.wav").write_bytes(pcm(22050))
        for sample in (None, pcm(44100)):
            if sample:
                (speech / "7-59.wav").write_bytes(sample)
            with self.assertRaisesRegex(ValueError, "4413 requires 7-59"):
                play.prepare(self.archive, self.inputs, self.dest, bw_camera=True, speech_4414=True, speech_4413=True)
            self.assertFalse(self.dest.exists())

    def test_speech_4414_rejects_missing_or_incompatible_dialogue_before_publication(self):
        speech = self.inputs / "audio/speech"
        speech.mkdir(parents=True)
        for rates in ((0, 22050, 22050), (22050, 0, 22050), (22050, 22050, 0), (22050, 22050, 44100)):
            for cue, rate in zip((57, 58, 60), rates, strict=True):
                path = speech / f"7-{cue}.wav"
                if rate:
                    path.write_bytes(struct.pack("<4sI8sIHHIIHH4sIh", b"RIFF", 38, b"WAVEfmt ", 16, 1, 1,
                                                 rate, rate * 2, 2, 16, b"data", 2, cue))
                else:
                    path.unlink(missing_ok=True)
            with self.subTest(rates=rates), self.assertRaisesRegex(ValueError, "4414"):
                play.prepare(self.archive, self.inputs, self.dest, bw_camera=True, speech_4414=True)
            self.assertFalse(self.dest.exists())

    def test_camera_dialogue_pair_is_checked_before_publication(self):
        speech = self.inputs / "audio/speech"
        speech.mkdir(parents=True)
        def voice(rate):
            return struct.pack("<4sI8sIHHIIHH4sIh", b"RIFF", 38, b"WAVEfmt ", 16, 1, 1,
                               rate, 2 * rate, 2, 16, b"data", 2, 1)
        (speech / "7-58.wav").write_bytes(voice(22050))
        for first in (None, 44100):
            if first:
                (speech / "7-57.wav").write_bytes(voice(first))
            with self.assertRaisesRegex(ValueError, "both 7-57 and 7-58"):
                play.prepare(self.archive, self.inputs, self.dest, bw_camera=True)
            self.assertFalse(self.dest.exists())
        (speech / "7-57.wav").write_bytes(voice(22050))
        play.prepare(self.archive, self.inputs, self.dest, bw_camera=True)
        self.assertEqual((self.dest / "audio/speech/7-58.wav").read_bytes(), voice(22050))

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Probă ședință ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.inputs = self.root / "Fișiere de test"
        self.inputs.mkdir()
        self.lab = {name: name.encode() for name in
                    ("bw120.edt", "bw120.txt", "land1begin.exc", "ci.edt", "ci.txt", "20.sav")}
        for name, data in self.lab.items():
            (self.inputs / name).write_bytes(data)
        (self.inputs / "ignored.txt").write_bytes(b"private")
        self.dest = self.root / "Lume nouă"
        self.archive = self.root / "Referințe 01.zip"
        self.members = {
            "BW120/Challenge.chl": struct.pack("<4sI", b"LHVM", 7),
            "CreatureIsle/Challenge.chl": struct.pack("<4sI", b"LHVM", 8),
            "BW120/Land1.lnd": fixture(10),
            "CreatureIsle/Isle01.lnd": fixture(15),
            "../ignored": b"never extracted",
        }
        self.write_archive()
        # Keep SDK checks usable without the optional Pillow decoder. Terrain
        # geometry, package resolution and both ZIP readers still run normally.
        if find_spec("PIL") is None:
            atlas = patch.object(landscape, "atlas", return_value=(0, 0, b""))
            atlas.start()
            self.addCleanup(atlas.stop)

    def write_archive(self):
        with zipfile.ZipFile(self.archive, "w", compression=8) as archive:
            for name, data in self.members.items():
                archive.writestr(name, data)

    def test_command_changes_selected_ground_and_matching_mesh_only(self):
        before = self.archive.read_bytes()
        mod = self.root / "Înălțime"
        packages.create_terrain(mod, "org.test.height", {"x160_z320": 50},
                                author="test", license="LicenseRef-Unassigned")
        packed = self.root / "Mod test.zip"
        packages.pack(mod, packed)
        args = [self.archive, self.inputs, self.dest, "--profile", "ci", "--mod", packed]
        with redirect_stdout(StringIO()):
            play.main(list(map(str, args)))
        expected = dict(self.lab)
        for key, base, member in (("ci", "CreatureIsle", "Isle01"), ("bw120", "BW120", "Land1")):
            expected[key + ".chl"] = self.members[base + "/Challenge.chl"]
            ground = bytearray(self.members[base + "/" + member + ".lnd"])
            if key == "ci":
                ground[-2520 + 4] = 50
            expected[key + ".lnd"] = bytes(ground)
            expected[key + ".bwmesh"] = landscape.prepare(self.archive, key, [mod] if key == "ci" else [])
        self.assertNotEqual(expected["ci.bwmesh"], landscape.prepare(self.archive, "ci"))
        self.assertEqual({p.name: p.read_bytes() for p in self.dest.iterdir()}, expected)
        self.assertEqual(self.archive.read_bytes(), before)
        self.assertFalse((self.root / "ignored").exists())
        self.assertEqual({p.name: p.read_bytes() for p in self.inputs.iterdir()},
                         self.lab | {"ignored.txt": b"private"})
        if os.name == "posix":
            for path in (self.dest, *self.dest.iterdir()):
                self.assertEqual(path.stat().st_mode & 0o077, 0)

    def test_only_the_owned_sample_changes_at_a_block_seam(self):
        source = bytearray(fixture(10))
        source.extend(source[-2520:])
        struct.pack_into("<I", source, 0, 3)
        source[4 + 2 * 32 + 2] = 2
        struct.pack_into("<IffII", source, len(source) - 2520 + 2312, 2, 320., 320., 2, 2)
        # A stale duplicate at the right edge of block 1 must stay untouched.
        source[-5040 + 16 * 17 * 8 + 4] = 200
        self.members["BW120/Land1.lnd"] = source
        self.write_archive()
        mod = self.root / "Nivel"
        packages.create_terrain(mod, "org.test.seam", {"x320_z320": 45},
                                author="test", license="LicenseRef-Unassigned")
        play.prepare(self.archive, self.inputs, self.dest, mods=[mod])
        target = (self.dest / "bw120.lnd").read_bytes()
        self.assertEqual(terrain.decode(target).cells[320, 320].altitude, 45)
        expected = source.copy()
        expected[-2520 + 4] = 45
        self.assertEqual(target, expected)
        self.assertEqual((self.dest / "bw120.bwmesh").read_bytes(),
                         landscape.prepare(self.archive, "bw120", [mod]))

    def test_one_resolution_controls_ground_and_display_and_can_be_disabled(self):
        opts = dict(author="test", license="LicenseRef-Unassigned")
        mod, remove = self.root / "Layer", self.root / "Remove"
        packages.create_terrain(mod, "org.test.layer", {"x160_z320": 30}, **opts)
        packages.create_terrain(remove, "org.test.remove", {"x160_z320": 0}, patch="org.test.layer", **opts)
        manifest = packages.validate(remove)
        manifest["changes"] = [{"op": "disable", "id": "sample.terrain"}]
        (remove / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        with patch.object(packages, "resolve", wraps=packages.resolve) as resolve:
            play.prepare(self.archive, self.inputs, self.dest, mods=[mod, remove])
            self.assertEqual(resolve.call_count, 1)
        self.assertEqual((self.dest / "bw120.lnd").read_bytes(), self.members["BW120/Land1.lnd"])
        self.assertEqual((self.dest / "bw120.bwmesh").read_bytes(), landscape.prepare(self.archive, "bw120"))

    def test_bw_beacon_uses_final_dry_cells_including_masks_and_grid_edges(self):
        options = dict(author="Ana", license="LicenseRef-Test", profile="bw120")
        for i, (height, flags, key, fields) in enumerate((
                (4, 0, "x160_z320", {}), (10, 0, "x160_z320", {"x160_z320": 4}),
                (10, 0x10, "x160_z320", {"x160_z320": 100}), (10, 0, "x320_z320", {}))):
            ground = bytearray(fixture(height))
            ground[-2520 + 6] = flags
            self.members["BW120/Land1.lnd"] = ground
            self.write_archive()
            mod = self.root / str(i)
            packages.create_terrain(mod, "org.test.invalid", fields, beacon=key, **options)
            with self.assertRaisesRegex(ValueError, "dry grid point"):
                play.prepare(self.archive, self.inputs, self.dest, mods=[mod])
            self.assertFalse(self.dest.exists())
        self.members["BW120/Land1.lnd"] = fixture(4)
        self.write_archive()
        raised = self.root / "dry"
        packages.create_terrain(raised, "org.test.dry", {"x160_z320": 5}, beacon="x160_z320", **options)
        play.prepare(self.archive, self.inputs, self.dest, mods=[raised])
        self.assertEqual((self.dest / "bw120.beacon").read_bytes(), b"BW-BEACON-1\t160\t320\n")
        self.assertFalse((self.dest / "bw120.objective").exists())

    def test_beacon_is_one_atomic_coordinate_with_one_resolution(self):
        mods = []
        for name, point in (("base", "x160_z320"), ("left", "x170_z330"), ("right", "x180_z340")):
            path = self.root / name
            packages.create_terrain(path, "org.test." + name, {}, profile="bw120", beacon=point,
                                    author="Ana", license="LicenseRef-Test",
                                    patch="org.test.base" if mods else None)
            mods.append(path)
        key = "sample.beacon.coord"
        with self.assertRaisesRegex(ValueError, key):
            play.prepare(self.archive, self.inputs, self.dest, mods=mods)
        with patch.object(packages, "resolve", wraps=packages.resolve) as resolve:
            play.prepare(self.archive, self.inputs, self.dest, mods=mods, choices={key: "org.test.right"})
            resolve.assert_called_once()
        self.assertEqual((self.dest / "bw120.beacon").read_bytes(), b"BW-BEACON-1\t180\t340\n")
        self.assertEqual((self.dest / "bw120.lnd").read_bytes(), self.members["BW120/Land1.lnd"])
        clean = play.prepare(self.archive, self.dest, self.root / "clean")
        self.assertFalse((clean / "bw120.beacon").exists())

    def test_beacon_refuses_bad_keys_duplicates_ci_and_incompatible_consumers(self):
        mod = self.root / "marker"
        opts = dict(author="Ana", license="LicenseRef-Test")
        for coord in (True, 1, [], {}, "", "x0160_z320", "x160_z325", "x5120_z320", "x160_z320\n"):
            with self.subTest(coord=coord), self.assertRaises(packages.PackageError):
                packages.create_terrain(mod, "org.test.marker", {}, profile="bw120", beacon=coord, **opts)
        for profile in (None, "ci"):
            with self.assertRaisesRegex(packages.PackageError, "bw120"):
                packages.create_terrain(mod, "org.test.marker", {}, profile=profile, beacon="x160_z320", **opts)
        packages.create_terrain(mod, "org.test.marker", {}, profile="bw120", beacon="x160_z320", **opts)
        second = self.root / "second"
        packages.create_terrain(second, "org.test.second", {}, profile="bw120", beacon="x170_z320", **opts)
        with self.assertRaisesRegex(ValueError, "one add provider"):
            landscape.resolve_session("bw120", [mod, second])
        with self.assertRaisesRegex(ValueError, "unsupported profile"):
            play.prepare(self.archive, self.inputs, self.dest, profile="ci", mods=[mod])
        with self.assertRaisesRegex(ValueError, "terrain"):
            landscape.prepare(self.archive, "bw120", [mod])
        with self.assertRaisesRegex(ValueError, "terrain"):
            landscape.resolve_layer("bw120", [mod], session=True)
        counter = Path(__file__).resolve().parents[1] / "sdk/fixtures/base"
        with self.assertRaisesRegex(ValueError, "sample.beacon"):
            packages.export_runtime([counter, mod], "bw120", self.dest)
        self.assertFalse(self.dest.exists())

    def test_only_native_bw_can_consume_a_collection_rule(self):
        mod = self.root / "Layer"
        options = dict(author="Ana", license="LicenseRef-Test")
        for profile in (None, "ci"):
            with self.assertRaisesRegex(packages.PackageError, "bw120"):
                packages.create_terrain(mod, "org.test.goal", {"x160_z320": 23}, profile=profile, collect=1, **options)
        packages.create_terrain(mod, "org.test.goal", {"x160_z320": 23}, profile="bw120", collect=1, **options)
        with self.assertRaisesRegex(ValueError, "unsupported profile"):
            play.prepare(self.archive, self.inputs, self.dest, profile="ci", mods=[mod])
        with self.assertRaisesRegex(ValueError, "terrain"):
            landscape.prepare(self.archive, "bw120", [mod])
        counter = Path(__file__).resolve().parents[1] / "sdk/fixtures/base"
        with self.assertRaisesRegex(ValueError, "sample.objective"):
            packages.export_runtime([counter, mod], "bw120", self.dest)
        self.assertFalse(self.dest.exists())
        world = play.prepare(self.archive, self.inputs, self.dest, mods=[mod])
        self.assertEqual((world / "bw120.objective").read_bytes(), b"BW-GOAL-1\tcollect\t1\n")
        clean = play.prepare(self.archive, world, self.root / "Base")
        self.assertFalse((clean / "bw120.objective").exists())
        disable = self.root / "Disable"
        packages.create_terrain(disable, "org.test.off", {"x160_z320": 23}, patch="org.test.goal",
                                profile="bw120", **options)
        manifest = packages.validate(disable)
        manifest["changes"] = [{"op": "disable", "id": "sample.objective"}]
        (disable / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        off = play.prepare(self.archive, world, self.root / "Off", mods=[mod, disable])
        self.assertFalse((off / "bw120.objective").exists())
        self.assertEqual((off / "bw120.lnd").read_bytes(), (world / "bw120.lnd").read_bytes())

    def test_resolve_objective_and_height_together_only_once(self):
        mods = []
        for name, count in (("base", 1), ("one", 2), ("two", 3)):
            path = self.root / name
            packages.create_terrain(path, "org.test." + name, {"x160_z320": count * 30}, profile="bw120",
                                    author="Ana", license="LicenseRef-Test", collect=count,
                                    patch="org.test.base" if mods else None)
            mods.append(path)
        choices = {"sample.terrain.x160_z320": "org.test.one"}
        for winner in (None, "org.test.missing"):
            if winner:
                choices["sample.objective.collect"] = winner
            with self.assertRaisesRegex(ValueError, "sample.objective.collect"):
                play.prepare(self.archive, self.inputs, self.dest, mods=mods, choices=choices)
            self.assertFalse(self.dest.exists())
        choices["sample.objective.collect"] = "org.test.two"
        with patch.object(packages, "resolve", wraps=packages.resolve) as resolve:
            play.prepare(self.archive, self.inputs, self.dest, mods=mods, choices=choices)
            resolve.assert_called_once()
        self.assertEqual((self.dest / "bw120.objective").read_bytes(), b"BW-GOAL-1\tcollect\t3\n")
        ground = (self.dest / "bw120.lnd").read_bytes()
        self.assertEqual(terrain.decode(ground).cells[160, 320].altitude, 60)
        self.assertEqual((self.dest / "bw120.bwmesh").read_bytes(), landscape.from_ground(ground, "bw120"))

    def test_collection_fields_and_explicit_disable_are_strict(self):
        mod = self.root / "Layer"
        options = dict(author="Ana", license="LicenseRef-Test", profile="bw120")
        invalid = (False, True, None, 2.0, -1, 4, "2", [], {})
        for count in invalid:
            with self.subTest(count=count), self.assertRaises(packages.PackageError):
                packages.create_terrain(mod, "org.test.goal", {"x160_z320": 23}, collect=count, **options)
        packages.create_terrain(mod, "org.test.goal", {"x160_z320": 23}, collect=0, **options)
        data = packages.validate(mod)
        self.assertEqual([x["id"] for x in data["changes"]], ["sample.terrain"])
        entry = {"id": "sample.objective", "op": "add"}
        data["changes"].append(entry)
        for fields in [{}, {"collect": 1, "other": 2}, *({"collect": c} for c in (0, *invalid))]:
            entry["fields"] = fields
            (mod / "manifest.json").write_text(json.dumps(data), encoding="utf-8")
            with self.subTest(fields=fields), self.assertRaises(packages.PackageError):
                packages.validate(mod)

    def test_reject_terrain_gap_and_non_terrain_package_without_publication(self):
        invalid = self.root / "Missing"
        packages.create_terrain(invalid, "org.test.outside", {"x320_z320": 70},
                                author="test", license="LicenseRef-Unassigned")
        for mod in (invalid, Path(__file__).resolve().parents[1] / "sdk/fixtures/base"):
            with self.assertRaisesRegex(ValueError, "terrain"):
                play.prepare(self.archive, self.inputs, self.dest, mods=[mod])
            self.assertFalse(self.dest.exists())

    def test_conflict_requires_an_explicit_provider_for_both_surfaces(self):
        paths = []
        flags = [self.archive, self.inputs, self.dest]
        for name, value in (("base", 10), ("high", 65), ("low", 25)):
            path = self.root / name
            packages.create_terrain(path, "org.test." + name, {"x160_z320": value},
                                    author="test", license="LicenseRef-Unassigned",
                                    patch="org.test.base" if paths else None)
            flags.extend(("--mod", path))
            paths.append(path)
        with self.assertRaisesRegex(ValueError, "conflict"):
            play.prepare(self.archive, self.inputs, self.dest, mods=paths)
        self.assertFalse(self.dest.exists())
        key = "sample.terrain.x160_z320"
        with redirect_stdout(StringIO()):
            play.main([*map(str, flags), "--choose", key + "=org.test.high"])
        self.assertEqual(terrain.decode((self.dest / "bw120.lnd").read_bytes()).cells[160, 320].altitude, 65)
        self.assertEqual((self.dest / "bw120.bwmesh").read_bytes(),
                         landscape.prepare(self.archive, "bw120", paths, {key: "org.test.high"}))

    def test_copy_validates_all_blocks_and_does_not_edit_its_buffer(self):
        source = bytearray(fixture(10))
        before = bytes(source)
        changed = terrain.with_altitudes(source, {(160, 320): 0, (170, 330): 255})
        self.assertNotEqual(before, changed)
        self.assertEqual(source, before)
        for invalid in ({(160.0, 320): 20}, {(160, 320): False}, {(160, 320): 256}):
            with self.assertRaises(ValueError):
                terrain.with_altitudes(source, invalid)
        source[4] = 1  # Other directory entry aliases the already edited block.
        with self.assertRaisesRegex(ValueError, "directory"):
            terrain.with_altitudes(source, {(160, 320): 25})
        self.assertEqual(source[-2520 + 4], 10)

    def test_foundation_is_explicit_then_survives_reimport(self):
        from tests.test_ci_foundation import model
        folder = self.root / "Data"
        folder.mkdir()
        pack, header = model()
        (folder / "AllMeshes.g3d").write_bytes(pack)
        (folder / "AllMeshes.h").write_bytes(header)
        name = "ci.foundation"
        (self.inputs / name).write_bytes(b"ignore raw inputs")
        plain = play.prepare(self.archive, self.inputs, self.root / "plain")
        self.assertFalse((plain / name).exists())
        first = play.prepare(self.archive, self.inputs, self.root / "first", ci_foundation=folder)
        copied = play.prepare(self.archive, first, self.root / "second")
        row = (first / name).read_bytes()
        self.assertEqual(len(row), 32)
        self.assertEqual((copied / name).read_bytes(), row)
        (first / name).write_bytes(row[:24] + bytes(8))
        with self.assertRaises(ValueError):
            play.prepare(self.archive, first, self.dest)
        self.assertFalse(self.dest.exists())

    def test_movie_and_music_require_their_preceding_cues(self):
        for flag, message in (("bw_intro", "speech through"), ("bw_intro_music", "prepared intro video"),
                              ("bw_intro_effect", "prepared intro video"), ("bw_intro_sounds", "post-movie trail")):
            with self.assertRaisesRegex(ValueError, message):
                play.prepare(self.archive, self.inputs, self.dest, bw_camera=True,
                             **{flag: self.root / "not-accessed"})
            self.assertFalse(self.dest.exists())

    def test_optional_ci_strength_kept_only_with_display_and_opening(self):
        table = self.inputs / "ci.strength.tsv"
        (self.inputs / "ci.display.ms").write_bytes(b"2000\n")
        # The importer checks the row shape. Only the VM validates the clock.
        table.write_bytes(b"14\t1\t2\t3\n")
        plain = play.prepare(self.archive, self.inputs, self.root / "plain")
        self.assertFalse((plain / table.name).exists())
        with self.assertRaisesRegex(ValueError, "opening draws"):
            play.prepare(self.archive, self.inputs, self.dest, ci_display=True)
        (self.inputs / "ci.opening.tsv").write_bytes(b"0\t1\n1\t5\n2\t7\n3\t12\n")
        good = table.read_bytes()
        for malformed in (good[:-1], good + b"\n", b"14\t01\t2\t3\n", b"14\t1\t4294967296\t3\n"):
            table.write_bytes(malformed)
            with self.assertRaisesRegex(ValueError, "strength calibration"):
                play.prepare(self.archive, self.inputs, self.dest, ci_display=True)
            self.assertFalse(self.dest.exists())
        table.write_bytes(good)
        world = play.prepare(self.archive, self.inputs, self.dest, ci_display=True)
        self.assertEqual((world / table.name).read_bytes(), good)

    def test_ci_timing_requires_explicit_opt_in_and_complete_pair(self):
        first = self.inputs / "ci.opening.tsv"
        second = self.inputs / "ci.transition.tsv"
        first.write_bytes(b"0\t1\n1\t5\n2\t7\n3\t12\n")
        play.prepare(self.archive, self.inputs, self.dest)
        self.assertFalse((self.dest / first.name).exists())
        measured = self.root / "Măsurat"
        with self.assertRaises(FileNotFoundError):
            play.prepare(self.archive, self.inputs, measured, ci_timing=True)
        self.assertFalse(measured.exists())
        second.write_bytes(b"0\t2000\n8\t0\n9\t100\n")
        with redirect_stdout(StringIO()):
            play.main([str(self.archive), str(self.inputs), str(measured), "--ci-timing"])
        for table in (first, second):
            self.assertEqual((measured / table.name).read_bytes(), table.read_bytes())

    def test_failure_after_first_profile_removes_private_stage(self):
        before = set(self.root.iterdir())
        self.members["CreatureIsle/Challenge.chl"] = self.members["BW120/Challenge.chl"]
        self.write_archive()
        with self.assertRaisesRegex(ValueError, "CHL 8"):
            play.prepare(self.archive, self.inputs, self.dest)
        self.assertEqual(set(self.root.iterdir()), before)
        (self.inputs / "20.sav").unlink()
        with self.assertRaises(FileNotFoundError):
            play.prepare(self.archive, self.inputs, self.dest)
        self.assertEqual(set(self.root.iterdir()), before)

    def test_existing_or_concurrently_created_directory_is_never_replaced(self):
        publish = slots.publish_directory

        def race(stage, dest):
            self.assertFalse(dest.exists())
            dest.mkdir()
            publish(stage, dest)

        with patch.object(slots, "publish_directory", race), self.assertRaises(FileExistsError):
            play.prepare(self.archive, self.inputs, self.dest)
        self.assertEqual(list(self.dest.iterdir()), [])
        (self.dest / "keep").write_bytes(b"progress")
        with self.assertRaises(FileExistsError):
            play.prepare(self.archive, self.inputs, self.dest)
        self.assertEqual((self.dest / "keep").read_bytes(), b"progress")

    def test_destination_inside_inputs_or_package_refused_before_staging(self):
        mod = self.root / "mod"
        mod.mkdir()
        for source in (self.inputs, mod):
            with self.assertRaisesRegex(ValueError, "outside"):
                play.prepare(self.archive, self.inputs, source / "world", mods=[mod])
            self.assertFalse((source / "world").exists())

    def test_out_of_space_on_last_mesh_keeps_inputs_and_discards_stage(self):
        before = set(self.root.iterdir())
        write = play.session._write

        def limited_write(path, data, *, new):
            if path.name == "ci.bwmesh":
                raise OSError(errno.ENOSPC, "disk full")
            write(path, data, new=new)

        with patch.object(play.session, "_write", limited_write), self.assertRaises(OSError) as exc:
            play.prepare(self.archive, self.inputs, self.dest)
        self.assertEqual(exc.exception.errno, errno.ENOSPC)
        self.assertEqual(set(self.root.iterdir()), before)
        self.assertEqual((self.inputs / "20.sav").read_bytes(), self.lab["20.sav"])
