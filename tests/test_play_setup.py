"""Synthetic installation, standalone CI seed, archive and optional display imports."""
from hashlib import sha256
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from sdk import play, play_audio, play_residents, play_setup as setup
from tests.test_ci_foundation import model
from tests.test_play_audio import generated
from tests.test_play_clips import human_triangle, sample
from tests.test_play_residents import files
from tests.test_profile import world
from tests.test_widescreen_info import block
from tools.check_viewer import fixture


def sources(root):
    install = root / "Copie instalată"
    inputs = root / "Intrări"
    inputs.mkdir()
    seed = inputs / "20.sav"
    seed.write_bytes(world("ci"))
    for name, relative in setup.LEVELS.items():
        file = install / relative
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(name.encode())
        (inputs / name).write_bytes(file.read_bytes())
    reference = root / "Referințe.zip"
    with zipfile.ZipFile(reference, "x") as archive:
        for member, relative in setup.REFERENCE.items():
            path = install / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            version = 7 if member.startswith("BW120/") else 8
            path.write_bytes(struct.pack("<4sI", b"LHVM", version) if member.endswith(".chl") else fixture(10))
            archive.writestr(member, path.read_bytes())
    return install, inputs, seed, reference


class FirstWorld(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Pregătire ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.install, self.inputs, self.seed, self.reference = sources(self.root)
        self.dest = self.root / "Lume"
        self.decoder = self.root / "decoder"
        self.decoder.touch()

    def create(self, **kwargs):
        return setup.create(self.dest, install=self.install, seed=self.seed, **kwargs)

    def test_independent_inputs_and_direct_installation_match_standard_import(self):
        before = files(self.root)
        expected = play.prepare(self.reference, self.inputs, self.root / "Standard")
        self.assertEqual(self.create(), self.dest)
        self.assertEqual(files(expected), files(self.dest))
        copied = setup.create(self.root / "Copii", inputs=self.inputs, reference=self.reference)
        self.assertEqual(files(copied), files(expected))
        for name, raw in before.items():
            self.assertEqual((self.root / name).read_bytes(), raw)
        for relative in setup.REFERENCE.values():
            (self.install / relative).unlink()
        mixed = setup.create(self.root / "Mixt", install=self.install, seed=self.seed, reference=self.reference)
        self.assertEqual(files(mixed), files(expected))
        self.assertFalse(any(self.root.glob(".setup-*")))

    def test_clock_and_foundation_are_explicit_and_never_fill_missing_draws(self):
        info = self.install / "CreatureIsle/Scripts/info.dat"
        info.write_bytes(block())
        directory = self.install / "CreatureIsle/Data"
        for name, raw in zip(("AllMeshes.g3d", "AllMeshes.h"), model(), strict=True):
            (directory / name).write_bytes(raw)
        self.create(clock="display", foundation=True)
        self.assertEqual((self.dest / "ci.display.ms").read_bytes(), b"1750\n")
        self.assertEqual((self.dest / "ci.foundation").read_bytes()[:8], b"CIFOUND1")
        self.assertFalse(any(self.dest.glob("*.tsv")))
        with self.assertRaises(ValueError):
            setup.create(self.root / "Missing", inputs=self.inputs, reference=self.reference, clock="tables")
        self.assertFalse((self.root / "Missing").exists())
        for name in play.CI_TIMING:
            (self.inputs / name).write_bytes(b"synthetic " + name.encode())
        dest = setup.create(self.root / "Tables", inputs=self.inputs, reference=self.reference,
                            clock="tables", calibration=self.inputs)
        for name in play.CI_TIMING:
            self.assertEqual((dest / name).read_bytes(), (self.inputs / name).read_bytes())

    def test_local_dialogue_clips_film_and_music_routing(self):
        for role, name in play_residents.FILES.items():
            path = self.install / "Data/Misc/Intro" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(human_triangle(role))
        (self.install / "Data/AllAnims.anm").write_bytes(sample()[0])
        audio = self.install / "Audio"
        hashes = {}
        for name, raw in ((play_audio.SCRIPT, generated()), (play_audio.VILLAGERS, generated(True, later=True))):
            path = audio / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            hashes[name] = sha256(raw).hexdigest()

        def decode(command, *, input, **options):
            self.assertEqual(command[0], self.decoder)
            return subprocess.CompletedProcess(command, 0, bytes(len(input)//417 * 1152 * 2))

        def film(source, dest, *, ffmpeg):
            self.assertEqual((source, ffmpeg), (self.install / "Data/INTRO.bik", self.decoder))
            dest.write_bytes(b"synthetic output")

        options = dict(bw_camera=True, sound=12, film=True, ffmpeg=self.decoder)
        with patch.dict(play_audio.BANK_HASHES, hashes), patch.object(subprocess, "run", side_effect=decode), \
                patch.object(play.play_intro, "import_intro", side_effect=film):
            with patch.object(play.play_intro_music, "intro_music", return_value=b"unverified") as music:
                with self.assertRaisesRegex(ValueError, "unverified BW intro music"):
                    self.create(music=True, **options)
                music.assert_called_once_with(audio, ffmpeg=self.decoder)
                self.assertFalse(self.dest.exists())
            self.create(models="clips", **options)
        self.assertEqual(len(list((self.dest / "audio/speech").glob("*.wav"))), 12)
        self.assertTrue((self.dest / "bw120.camera").is_file())
        self.assertEqual((self.dest / "intro.ogv").read_bytes(), b"synthetic output")
        self.assertEqual(len(files(self.dest / "residents")), 4)
        self.assertFalse(any(self.root.glob(".setup-*")))

    def test_incomplete_sources_invalid_options_and_destinations(self):
        with self.assertRaises(ValueError):
            setup.create(self.install / "Inside", install=self.install, seed=self.seed)
        with self.assertRaises(FileExistsError):
            setup.create(self.inputs, install=self.install, seed=self.seed)
        with patch.object(subprocess, "run") as process:
            for args in ({"sound": 13}, {"sound": 2}, {"music": True}, {"film": True, "sound": 8},
                         {"sound": 9, "ffmpeg": self.decoder}, {"clock": "tables"}, {"hand": True},
                         {"hand": 1}, {"hand": True, "film": True, "bw_camera": True, "sound": 12},
                         {"sound": 2, "ffmpeg": self.install / "Scripts/Land1.txt"}):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    self.create(**args)
            process.assert_not_called()
        self.seed.write_bytes(self.seed.read_bytes().replace(b"Isle01", b"Land01"))
        with self.assertRaisesRegex(ValueError, "Isle 01"):
            self.create()
        self.assertFalse(self.dest.exists())
        self.assertFalse(any(self.root.glob(".setup-*")))

    def test_indirect_source_rejected_and_destination_never_replaced(self):
        file = self.install / "Data/camera.edt"
        file.unlink()
        try:
            file.symlink_to(self.inputs / "bw120.edt")
        except OSError:
            self.skipTest("symlinks unavailable")
        with self.assertRaises(ValueError):
            self.create()
        self.assertFalse(self.dest.exists())
        file.unlink()
        file.write_bytes(b"private")
        self.create()
        before = files(self.dest)
        with self.assertRaises(FileExistsError):
            self.create()
        self.assertEqual(before, files(self.dest))
