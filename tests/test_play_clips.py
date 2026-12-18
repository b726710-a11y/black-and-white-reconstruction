"""Artificial frame tables without original poses, models or game files."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import struct
import tempfile
import unittest
import zipfile

from sdk import packages, play, play_clips as clips, play_residents as models
from tests.test_play_residents import files, triangle
from tools.check_viewer import fixture


def sample():
    original = bytearray(b"LiOnHeAd")
    table = bytearray(struct.pack("<4sI", b"MKJC", 441))
    heads = bytearray()
    where = {}
    manifest = {c[0]: c[1:] for c in clips.CLIPS}
    for code in range(441):
        frames = bytearray()
        header = bytes(84)
        if code in manifest:
            name, ms, n, loop = manifest[code]
            frames.extend(bytes(4*n))
            for j in range(n):
                p = len(frames) + 84
                struct.pack_into("<I", frames, 4*j, p)
                frames.extend(struct.pack("<4I", p+4, p+8, 22, p+16))
                for i in range(22):
                    sign = -1 if i in (0, 15) else 1
                    frames.extend(struct.pack("<12f", 1,0,0, 0,1,0, 0,0,sign, 0,j/256,i/256))
            dx = 1.0 if code in (267, 379, 383, 384, 407, 427) else 0.0
            header = struct.pack("<32sI5f7I", b"M_P_"+name, ms, dx/ms, dx, dx, 0, 0,
                                 n, 1, len(frames)+84, 1, 0, 84, 0x516 if loop else 0x416)
        original.extend(struct.pack("<32sI", f"Julien{code}".encode(), len(frames)))
        where[code] = len(original)
        original.extend(frames)
        table.extend(struct.pack("<II", 8+441*8+len(heads), len(frames)+84))
        heads.extend(header)
    original.extend(struct.pack("<32sI", b"Body", len(table)+len(heads)))
    where["index"] = len(original)
    original.extend(table)
    where["heads"] = len(original)
    original.extend(heads)
    return original, where


class IntroClips(unittest.TestCase):
    def test_artificial_keys(self):
        original, where = sample()
        at = where[207] + 4*16 + 16
        struct.pack_into("<f", original, at+44, .75)
        out = clips.convert(bytes(original))
        self.assertEqual(len(out), 1150620)
        self.assertEqual(struct.unpack_from("<8sII4If", out),
                         (b"BWANM1\r\n", 31, 22, 207, 1666, 16, 1, 0.0))
        self.assertEqual(struct.unpack_from("<4f", out, 36+32), (1,0,0,-.75))
        self.assertEqual(struct.unpack_from("<f", out, 36+48+44), (1/256,))
        self.assertEqual(struct.unpack_from("<f", out, 36+15*48+32), (-1,))
        self.assertEqual(struct.unpack_from("<3f", out, len(out)-12), (0,24/256,21/256))
        self.assertEqual(original[at+44:at+48], struct.pack("<f", .75))

    def test_listener_distance_residue(self):
        source, where = sample()
        still = clips.convert(source)
        for code, dz in ((334, 2**-26), (335, 2**-26), (334, .0001)):
            candidate = source.copy()
            struct.pack_into("<5f", candidate, where["heads"] + code*84 + 36,
                             dz/2866, dz, 0, 0, dz)
            if code == 334 and dz == 2**-26:
                self.assertEqual(clips.convert(candidate), still)
            else:
                with self.assertRaises(ValueError):
                    clips.convert(candidate)

    def test_speaker_and_listener_keys_and_earlier_packs(self):
        source, _ = sample()
        current = clips.convert(source)
        earlier = bytearray(struct.pack("<8sII", b"BWANM1\r\n", 12, 22))
        fifteen = bytearray(struct.pack("<8sII", b"BWANM1\r\n", 15, 22))
        seventeen = bytearray(struct.pack("<8sII", b"BWANM1\r\n", 17, 22))
        seventeen.extend(current[16:518852])
        speaker = []
        listeners = []
        at = 16
        while at < len(seventeen):
            code, ms, count, loop, distance = struct.unpack_from("<4If", current, at)
            end = at + 20 + count*22*48
            self.assertEqual(struct.unpack_from("<f", current, end-8), ((count-1)/256,))
            if code in (229, 390, 418):
                speaker.append((code, ms, count, loop, distance))
            if code in (334, 335):
                listeners.append((code, ms, count, loop, distance))
            else:
                fifteen.extend(current[at:end])
                if code not in (229, 390, 418):
                    earlier.extend(current[at:end])
            at = end
        self.assertEqual(speaker, [(229,4266,42,1,0), (390,1000,10,1,0), (418,5600,56,1,0)])
        self.assertEqual(listeners, [(334,2866,28,1,0), (335,2866,28,1,0)])
        self.assertEqual(len(earlier), 345568)
        self.assertEqual(len(fifteen), 459676)
        self.assertEqual(at, len(seventeen))
        for valid, data in ((12, earlier), (15, fifteen), (17, seventeen), (31, current)):
            self.assertEqual(clips.validate(bytes(data)), data)
            for n in (12, 15, 17, 31):
                if n != valid:
                    wrong = bytearray(data)
                    struct.pack_into("<I", wrong, 8, n)
                    with self.assertRaises(ValueError):
                        clips.validate(wrong)

    def test_following_gestures(self):
        source, where = sample()
        current = clips.convert(source)
        at = 518852
        poses = []
        while at < len(current):
            code, ms, count, loop, distance = struct.unpack_from("<4If", current, at)
            self.assertEqual(distance, float(code == 267))
            poses.append((code, ms, count, loop))
            at += 20 + count*22*48
            self.assertEqual(struct.unpack_from("<f", current, at-8), ((count-1)/256,))
        self.assertEqual(poses, [
            (204,6666,66,1), (267,4000,40,1), (272,6000,60,1), (273,4600,46,1),
            (279,3466,35,0), (307,4866,49,0), (311,4000,40,1), (323,1266,12,1),
            (340,3333,33,1), (343,3633,36,1), (397,4266,42,1), (398,7333,73,1),
            (399,4166,41,1), (413,2500,25,1)])
        self.assertEqual(at, len(current))
        for code, field in ((267, 40), (307, 80), (397, 0), (399, 32), (413, 56)):
            bad = source.copy()
            start = where["heads"] + 84*code
            if code == 267:
                struct.pack_into("<5f", bad, start + 36, 0, 0, 0, 0, 0)
            else:
                bad[start + field] ^= 1
            with self.subTest(code=code), self.assertRaises(ValueError):
                clips.convert(bad)

    def test_bad_pack(self):
        data, offsets = sample()
        for bad in (b"", data[:-1], data+b"x"):
            with self.assertRaises(ValueError):
                clips.convert(bad)
        clip = offsets["heads"] + 207*84
        frame = offsets[207] + 4*16
        for off in (0, 8, 40, offsets["index"], offsets["index"]+8+8*207,
                    clip, clip+32, clip+36, clip+56, clip+60, clip+76, clip+80,
                    offsets[207], frame, frame+4, frame+8, frame+12, frame+16):
            with self.subTest(offset=off), self.assertRaises(ValueError):
                bad = data.copy()
                struct.pack_into("<I", bad, off, 0xffffffff)
                clips.convert(bad)

    def test_reject_invalid_prepared_poses(self):
        data = bytearray(clips.convert(sample()[0]))
        for bad in (data[:-1], data+b"x"):
            with self.assertRaises(ValueError):
                clips.validate(bad)
        for off, value in ((0, 0), (16, 0), (32, .25), (36, float("nan")),
                           (36+44, 4), (36+48+36, .5), (36+15*48+32, 1)):
            with self.subTest(offset=off), self.assertRaises(ValueError):
                bad = data.copy()
                struct.pack_into("<f", bad, off, value)
                clips.validate(bad)


def human_triangle(role):
    data = bytearray(triangle(role))
    for i, parent in enumerate(clips.PARENTS):
        children = [j for j, p in enumerate(clips.PARENTS) if p == i]
        sibling = next((j for j, p in enumerate(clips.PARENTS) if j > i and p == parent), -1)
        struct.pack_into("<3i", data, 100+i*60, parent, children[0] if children else -1, sibling)
    return data


class ImportClips(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Pași ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.intro = self.root / "Intro"
        self.intro.mkdir()
        for role, name in models.FILES.items():
            (self.intro / name).write_bytes(human_triangle(role))
        self.pack = self.root / "AllAnims.anm"
        self.pack.write_bytes(sample()[0])
        self.dest = self.root / "world"

    def world_inputs(self):
        inputs = self.root / "inputs"
        inputs.mkdir()
        for name in play.INPUTS:
            (inputs / name).write_bytes(name.encode())
        archive = self.root / "fixture.zip"
        with zipfile.ZipFile(archive, "x") as z:
            for name, land, version in (("BW120", "Land1", 7), ("CreatureIsle", "Isle01", 8)):
                z.writestr(f"{name}/Challenge.chl", struct.pack("<4sI", b"LHVM", version))
                z.writestr(f"{name}/{land}.lnd", fixture(10))
        return inputs, archive

    def test_explicit_import_and_terrain_reimport(self):
        inputs, archive = self.world_inputs()
        before = files(self.root)
        with redirect_stdout(io.StringIO()):
            models.main([str(self.intro), str(self.root / "only"), "--bw-clips", str(self.pack)])
            play.main([str(archive), str(inputs), str(self.dest), "--bw-residents", str(self.intro),
                       "--bw-clips", str(self.pack)])
        expected = files(self.root / "only")
        self.assertEqual(expected[Path("intro.bwanm")], clips.convert(self.pack.read_bytes()))
        self.assertEqual(len(expected), 4)
        self.assertEqual(files(self.dest / "residents"), expected)
        plain = play.prepare(archive, inputs, self.root / "plain", bw_residents=self.intro)
        self.assertEqual(files(plain), {k:v for k,v in files(self.dest).items() if k.name != clips.FILE})
        added = play.prepare(archive, plain, self.root / "added", bw_clips=self.pack)
        self.assertEqual(files(added), files(self.dest))
        mod = self.root / "mod"
        packages.create_terrain(mod, "org.test.land", {"x160_z320": 23}, author="Test", license="Test")
        edited = play.prepare(archive, self.dest, self.root / "edited", mods=[mod])
        self.assertNotEqual((edited / "bw120.lnd").read_bytes(), (self.dest / "bw120.lnd").read_bytes())
        self.assertEqual(files(edited / "residents"), expected)
        self.assertTrue(all((self.root / p).read_bytes() == v for p,v in before.items()))
        (self.dest / "residents" / clips.FILE).write_bytes(b"short")
        broken = self.root / "broken"
        with self.assertRaises(ValueError):
            play.prepare(archive, self.dest, broken, mods=[mod])
        self.assertFalse(broken.exists())

    def test_reject_orphan_incompatible_and_truncated(self):
        inputs, archive = self.world_inputs()
        with self.assertRaisesRegex(ValueError, "requires --bw-residents"):
            play.prepare(archive, inputs, self.dest, bw_clips=self.pack)
        (self.intro / models.FILES[52]).write_bytes(triangle(52))
        with self.assertRaisesRegex(ValueError, "rig hierarchy"):
            models.import_residents(self.intro, self.dest, bw_clips=self.pack)
        self.pack.write_bytes(b"LiOnHeAd")
        with self.assertRaises(ValueError):
            models.import_residents(self.intro, self.dest, bw_clips=self.pack)
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.root.glob(".residents-*")))
        self.assertFalse(list(self.root.glob(".play-*")))

    def test_reject_linked_source_or_prepared_clips(self):
        link = self.root / "link.anm"
        try:
            link.symlink_to(self.pack)
        except OSError:
            self.skipTest("symlinks unavailable")
        with self.assertRaises(ValueError):
            models.import_residents(self.intro, self.dest, bw_clips=link)
        models.import_residents(self.intro, self.dest)
        (self.dest / clips.FILE).symlink_to(self.pack)
        with self.assertRaises(ValueError):
            models.carry(self.dest, self.root / "copy")
        self.assertFalse((self.root / "copy").exists())
