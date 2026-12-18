"""Synthetic LND material, noise and border cases for the private play importer."""
from contextlib import redirect_stdout
from hashlib import sha256
from importlib.util import find_spec
from io import BytesIO, StringIO
from pathlib import Path
import struct
import tempfile
import unittest
import zipfile

from sdk import play, play_surface, terrain
from tools.check_viewer import fixture


START = 1052 + 16 + 65664
TABLES = START + 2520
PIXELS = TABLES + 2 * 3076
NOISE = PIXELS + 2 * 131074


def ground():
    raw = bytearray(fixture(10))
    struct.pack_into("<5I", raw, 1028, 2, 2, 2520, 131074, 3076)
    for cell in range(17 * 17):
        raw[START + cell * 8 + 4] = 40
    for country in (0, 1):
        raw += bytes(4) + struct.pack("<III", country, country, 255) * 256
    for texel in (0x7C00, 0x001F):
        raw += bytes(2) + struct.pack("<H", texel) * 65536
    return raw + bytes(65536) + bytes([128]) * 65536


def pair(x):
    source = ground()
    block = source[START:TABLES]
    struct.pack_into("<IffII", block, 2312, 2, 160. * x, 320., x, 2)
    struct.pack_into("<I", source, 0, 3)
    source[4 + x * 32 + 2] = 2
    return source[:TABLES] + block + source[TABLES:]


def image(raw):
    from PIL import Image
    with Image.open(BytesIO(play_surface.bake(raw))) as result:
        return result.copy()


@unittest.skipUnless(find_spec("numpy") and find_spec("PIL"), "optional near surface dependencies")
class NearSurface(unittest.TestCase):
    def test_texture_order_stride_and_shading(self):
        raw = ground()
        # A stored row moves along X. The pixel at (3, 5) reads row 6,
        # column 10, including the two-byte material type prefix.
        index = 6 * 256 + 10
        struct.pack_into("<H", raw, PIXELS + 2 + index * 2, 0x03E0)
        raw[NOISE + 65536 + index] = 64
        rendered = image(raw)
        self.assertEqual(rendered.mode, "RGBA")
        self.assertEqual(rendered.size, (128, 128))
        self.assertEqual(rendered.getpixel((3, 5)), (0, 119, 0, 255))
        self.assertEqual(rendered.getpixel((5, 3)), (255, 0, 0, 255))

    def test_noise_uses_unsigned_saturation_and_both_materials(self):
        raw = ground()
        # Weighted level is floor(40 * 255 / 256) = 39 before noise.
        raw[NOISE] = 2
        raw[NOISE + 2] = 255
        raw[NOISE + 4] = 3
        struct.pack_into("<III", raw, TABLES + 4 + 12 * 41, 0, 1, 128)
        struct.pack_into("<III", raw, TABLES + 4 + 12 * 42, 0, 1, 64)
        struct.pack_into("<III", raw, TABLES + 4 + 12 * 255, 1, 1, 255)
        rendered = image(raw)
        self.assertEqual(rendered.getpixel((0, 0)), (119, 0, 119, 255))
        self.assertEqual(rendered.getpixel((0, 1)), (0, 0, 255, 255))
        self.assertEqual(rendered.getpixel((0, 2)), (51, 0, 187, 255))
        self.assertEqual(rendered.getpixel((1, 0)), (255, 0, 0, 255))

    def test_country_ties_and_submerged_flag(self):
        import numpy as np
        weights = play_surface._weights(np)
        self.assertTrue((weights.sum(axis=0) == 255).all())
        self.assertEqual(weights[:, 4, 4].tolist(), [63, 63, 63, 66])
        self.assertEqual(weights[:, 0, 3].tolist(), [170, 85, 0, 0])
        raw = ground()
        raw[START + 17 * 8 + 6] = 1  # Corner +X wins the final three units on a four-way tie.
        raw[START + 2 * 8 + 7] = 2
        rendered = image(raw)
        self.assertEqual(rendered.getpixel((4, 4)), (187, 0, 51, 255))
        self.assertEqual(rendered.getpixel((4, 0)), (119, 0, 119, 255))
        self.assertEqual(rendered.getpixel((8, 0)), (0, 0, 255, 255))
        self.assertEqual(rendered.getpixel((0, 16)), (0, 0, 0, 0))

    def test_shore_uses_signed_noise(self):
        raw = ground()
        for i in range(17 * 17):
            raw[START + i * 8 + 4] = 3
        raw[NOISE + 2] = 128
        rendered = image(raw)
        self.assertEqual(rendered.getpixel((0, 0))[3], 170)
        self.assertEqual(rendered.getpixel((0, 1))[3], 0)

    def test_layer_seam_follows_owner_and_sparse_gap_is_transparent(self):
        raw = pair(2)
        for level in range(50, 256):
            struct.pack_into("<III", raw, TABLES + 2520 + 4 + 12 * level, 1, 1, 255)
        edited = terrain.with_altitudes(raw, {(320, 320): 80})
        self.assertEqual(image(raw).getpixel((126, 0)), (255, 0, 0, 255))
        shifted = image(edited)
        for pixel in ((126, 0), (128, 0)):
            self.assertEqual(shifted.getpixel(pixel), (0, 0, 255, 255))
        self.assertEqual(edited[START + 16 * 17 * 8 + 4], 40)
        gap = image(pair(3))
        self.assertEqual(gap.size, (384, 128))
        self.assertEqual(gap.getpixel((200, 1)), (0, 0, 0, 0))
        self.assertEqual(gap.getpixel((300, 1)), (255, 0, 0, 255))

    def test_bad_pages_tables_or_sample_indices_fail(self):
        for pos, value in ((1028, 129), (1032, 17), (1040, 100), (1044, 120), (1152, 0),
                           (TABLES + 4, 2), (TABLES + 8, 2), (TABLES + 12, 256), (START + 6, 2)):
            raw = ground()
            struct.pack_into("<I", raw, pos, value)
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                play_surface.bake(raw)
        with self.assertRaises(ValueError):
            play_surface.bake(ground()[:-1])

    def test_optional_cli_keeps_distant_mesh_and_binds_the_three_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source, archive = root / "data", root / "test.zip"
            source.mkdir()
            for name in play.INPUTS:
                (source / name).write_bytes(b"synthetic")
            with zipfile.ZipFile(archive, "x") as output:
                for version, prefix, level in ((7, "BW120", "Land1"), (8, "CreatureIsle", "Isle01")):
                    output.writestr(prefix + "/Challenge.chl", struct.pack("<4sI", b"LHVM", version))
                    output.writestr(prefix + "/" + level + ".lnd", ground())
            distant = play.prepare(archive, source, root / "distant")
            detailed = root / "detailed"
            with redirect_stdout(StringIO()):
                play.main([str(archive), str(source), str(detailed), "--near"])
            for path in distant.iterdir():
                self.assertEqual(path.read_bytes(), (detailed / path.name).read_bytes())
            for edition in ("bw120", "ci"):
                data = b"".join((detailed / (edition + suffix)).read_bytes()
                                for suffix in (".lnd", ".bwmesh", ".near.png"))
                self.assertEqual((detailed / (edition + ".near.sha256")).read_bytes(),
                                 sha256(data).hexdigest().encode() + b"\n")
                self.assertFalse((distant / (edition + ".near.png")).exists())
