"""A triangle with a synthetic bone chain and generated pixels. No installation needed."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import struct
import tempfile
import unittest
import zipfile

from sdk import packages, play, play_residents as models
from tools.check_viewer import fixture


def triangle(subtype):
    vertices, faces, groups = 1472, 1568, 1574
    extra = groups + 8
    skin = extra + 836
    end = skin + 4
    raw = bytearray(end + 4 + 2 * 256**2)
    struct.pack_into("<4s4I", raw, 0, b"L3D0", 0x222116, end, 1, 76)
    struct.pack_into("<7I", raw, 52, 0xffffffff, 1, skin, 0, 0xffffffff, extra, 80)
    struct.pack_into("<5I", raw, 80, 0xe0000801, 1, 1420, 22, 100)
    for i in range(22):
        axes = (0, 1, 0, -1, 0, 0, 0, 0, 1) if i == 0 else (1, 0, 0, 0, 1, 0, 0, 0, 1)
        offset = (0, 0, .5) if i == 0 else (int(i == 1), 0, 0)
        struct.pack_into("<3i12f", raw, 100 + 60*i, i-1, i+1 if i < 21 else -1, -1, *axes, *offset)
    material = (2, 0, 4) if subtype == 52 else (9, 200, 5)
    struct.pack_into("<IIBB2xI", raw, 1420, 1424, *material, 123)
    struct.pack_into("<8I", raw, 1440, 3, vertices, 1, faces, 2, groups, 0, groups)
    for i, point in enumerate(((0, 0, 0), (0, 0, 0), (0, 1, 0))):
        struct.pack_into("<8f", raw, vertices + 32*i, *point, .25, .75, 0, 0, 1)
    struct.pack_into("<3H4HI", raw, faces, 0, 1, 2, 1, 0, 2, 1, 836)
    struct.pack_into("<IIH", raw, skin, end, 123, 0xa123)
    struct.pack_into("<H", raw, len(raw)-2, 0x4abc)
    return bytes(raw)


def files(folder):
    return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


class ResidentImport(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Săteni ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.intro = self.root / "Intro"
        self.intro.mkdir()
        for role, name in models.FILES.items():
            (self.intro / name).write_bytes(triangle(role))
        self.dest = self.root / "residents"

    def test_cli_writes_only_three_local_rigs_in_rest_pose(self):
        (self.intro / "ignored.l3d").write_bytes(b"other")
        before = files(self.intro)
        with redirect_stdout(io.StringIO()):
            models.main([str(self.intro), str(self.dest)])
        self.assertEqual(files(self.intro), before)
        self.assertEqual(set(files(self.dest)), {Path(f"{i}.bwrig") for i in (49, 52, 53)})
        for role in (49, 52, 53):
            raw = (self.dest / f"{role}.bwrig").read_bytes()
            material = (2, 0) if role == 52 else (9, 200)
            self.assertEqual(struct.unpack_from("<8s6I", raw), (b"BWRIG1\r\n", role, 3, 1, 22, *material))
            self.assertEqual(struct.unpack_from("<i", raw, 32), (-1,))
            at = 32 + 52*22
            for i, xyz in enumerate(((0, 0, -.5), (0, 1, -.5), (-1, 1, -.5))):
                self.assertEqual(struct.unpack_from("<8fI", raw, at + i*36),
                                 (*xyz, .25, .75, 0, 0, -1, int(i > 0)))
            self.assertEqual(struct.unpack_from("<3I", raw, at + 108), (0, 1, 2))
            self.assertEqual(raw[at+120:at+124], bytes((17, 34, 51, 170)))
            self.assertEqual(raw[-4:], bytes((170, 187, 204, 68)))
        with self.assertRaises(FileExistsError):
            models.import_residents(self.intro, self.dest)

    def test_refuses_bad_source_without_publishing_a_partial_directory(self):
        with self.assertRaises(ValueError):
            models.import_residents(self.intro, self.intro / "output")
        path = self.intro / "nors_boy.l3d"
        path.write_bytes(b"L3D0")
        with self.assertRaises(ValueError):
            models.import_residents(self.intro, self.dest)
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.root.glob(".residents-*")))
        path.unlink()
        try:
            path.symlink_to(self.intro / "nors_man.l3d")
        except OSError:
            self.skipTest("symlinks unavailable")
        with self.assertRaisesRegex(ValueError, "indirect"):
            models.import_residents(self.intro, self.dest)
        self.assertFalse(self.dest.exists())

    def test_invalid_layout_bones_groups_indices_and_skin(self):
        src = triangle(49)
        for offset, fmt, value in ((8, "I", 0xffffffff), (76, "I", 0), (100, "i", 1), (104, "i", -1),
                                   (168, "i", 1), (112, "f", float("nan")), (1424, "I", 2),
                                   (1432, "I", 124), (1444, "I", 0), (1448, "I", 0xffffffff),
                                   (1464, "I", 1), (1472, "f", float("inf")), (1568, "H", 3),
                                   (1574, "H", 0), (1576, "H", 22), (1580, "H", 0), (1582, "I", 8)):
            raw = bytearray(src)
            struct.pack_into("<" + fmt, raw, offset, value)
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                models.convert(raw, 49)
        for raw in (src[:-1], src + b"\0"):
            with self.assertRaises(ValueError):
                models.convert(raw, 49)

    def test_explicit_world_import_and_terrain_reimport(self):
        inputs = self.root / "inputs"
        inputs.mkdir()
        for name in play.INPUTS:
            (inputs / name).write_bytes(name.encode())
        archive = self.root / "fixture.zip"
        with zipfile.ZipFile(archive, "x") as z:
            for name, land, version in (("BW120", "Land1", 7), ("CreatureIsle", "Isle01", 8)):
                z.writestr(f"{name}/Challenge.chl", struct.pack("<4sI", b"LHVM", version))
                z.writestr(f"{name}/{land}.lnd", fixture(10))
        ordinary = play.prepare(archive, inputs, self.root / "ordinary")
        world = self.root / "world"
        with redirect_stdout(io.StringIO()):
            play.main([str(archive), str(inputs), str(world), "--bw-residents", str(self.intro)])
        self.assertFalse((ordinary / "residents").exists())
        self.assertEqual(files(ordinary), {p: d for p, d in files(world).items() if p.parent == Path(".")})
        mod = self.root / "mod"
        packages.create_terrain(mod, "org.test.land", {"x160_z320": 23}, author="Test", license="Test")
        edited = play.prepare(archive, world, self.root / "edited", mods=[mod])
        self.assertNotEqual((edited / "bw120.lnd").read_bytes(), (world / "bw120.lnd").read_bytes())
        self.assertEqual(files(edited / "residents"), files(world / "residents"))
        path = world / "residents/52.bwrig"
        original = path.read_bytes()
        for at, value in ((8, 53), (12, 0xffffffff), (32, 0), (32+52*22+32, 22), (32+52*22+108, 3)):
            altered = bytearray(original)
            struct.pack_into("<I", altered, at, value)
            path.write_bytes(altered)
            with self.subTest(offset=at), self.assertRaises(ValueError):
                play.prepare(archive, world, self.dest, mods=[mod])
            self.assertFalse(self.dest.exists())
