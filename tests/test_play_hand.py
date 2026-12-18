"""Synthetic rigid vertices, pixels and local transforms for two standalone animations."""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import io
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from sdk import play_hand as hand


def transform(i, frame=0):
    return 1, 0, 0, 0, 1, 0, 0, 0, (-1 if i == 0 else 1), i/16, frame/64, .5


def model():
    data = bytearray(138866)
    struct.pack_into("<4s4I", data, 0, b"L3D0", 0x222316, 7790, 1, 76)
    struct.pack_into("<7I", data, 52, 0xffffffff, 1, 7786, 0, 0xffffffff, 6950, 80)
    struct.pack_into("<5I", data, 80, 0xe0000801, 1, 1420, 22, 100)
    for i, p in enumerate(hand.PARENTS):
        first = next((j for j, parent in enumerate(hand.PARENTS) if parent == i), -1)
        sibling = next((j for j, parent in enumerate(hand.PARENTS) if j > i and parent == p), -1)
        struct.pack_into("<3i12f", data, 100+60*i, p, first, sibling, *transform(i))
    struct.pack_into("<IIBB2xI", data, 1420, 1424, 4, 0, 4, 42)
    struct.pack_into("<8I", data, 1440, 137, 1472, 169, 5856, 20, 6870, 0, 6870)
    for i in range(137):
        struct.pack_into("<8f", data, 1472+32*i, i*.25, i%3, 2, .25, .5, 0, 1, 0)
    for i in range(169):
        struct.pack_into("<3H", data, 5856+6*i, i%137, (i+1)%137, (i+2)%137)
    for i in range(20):
        struct.pack_into("<2H", data, 6870+4*i, 7 if i < 19 else 4, i+1)
    struct.pack_into("<I", data, 6950, 836)
    struct.pack_into("<IIH", data, 7786, 7790, 42, 0x71af)
    return bytes(data)


def animation(label, ms, count, loop):
    data = bytearray(84+1076*count)
    struct.pack_into("<32sI5f7I", data, 0, label, ms, 0, 0, 0, 0, 0, count, 1,
                     len(data), 1, 0, 84, 0x416 | (loop << 8))
    for k in range(count):
        at = 84 + 4*count + k*1072
        struct.pack_into("<I", data, 84+4*k, at)
        struct.pack_into("<4I", data, at, at+4, at+8, 22, at+16)
        for i in range(22):
            struct.pack_into("<12f", data, at+16+i*48, *transform(i, k))
    return bytes(data)


class HandImport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = {
            "hand_intro.l3d": model(),
            "hand_intro2.anm": animation(b"Hand_Pick_Up_Swimmer", 766, 8, 0),
            "hand_intro.anm": animation(b"Hand_Put_Down_Swimmer", 3066, 30, 1),
        }
        cls.out = hand.pack(*cls.files.values())

    def test_artificial_hand(self):
        out = self.out
        self.assertEqual(len(out), 309384)
        self.assertEqual(struct.unpack_from("<8s6I", out), (b"BWHND1\r\n", 137, 169, 22, 256, 2, 4))
        self.assertEqual(struct.unpack_from("<22i", out, 32), hand.PARENTS)
        self.assertEqual(struct.unpack_from("<8fI", out, 120+7*36), (1.75,1,2,.25,.5,0,1,0,2))
        self.assertEqual(struct.unpack_from("<4I", out, 5052-4), (20, 0, 1, 2))
        self.assertEqual(out[7080:7084], bytes((17,170,255,119)))
        self.assertEqual(struct.unpack_from("<4I", out, 269224), (2,766,8,0))
        self.assertEqual(struct.unpack_from("<12f", out, 269240), transform(0))
        self.assertEqual(struct.unpack_from("<12f", out, 277688-48), transform(21,7))
        self.assertEqual(struct.unpack_from("<4I", out, 277688), (1,3066,30,1))
        self.assertEqual(struct.unpack_from("<12f", out, len(out)-48), transform(21,29))
        with self.assertRaises(ValueError):
            hand.validate(out)

    def test_invalid_layout(self):
        raw, pick, put = self.files.values()
        for offset, fmt, value in ((8,"I",0), (104,"i",2), (1424,"I",2), (1432,"I",0),
                                   (1472,"f",float("nan")), (5856,"H",137), (6870,"H",0),
                                   (6876,"H",1), (6946,"H",3), (7786,"I",7791)):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                bad = bytearray(raw)
                struct.pack_into("<"+fmt, bad, offset, value)
                hand.pack(bad, pick, put)
        for offset, fmt, value in ((0,"I",0), (32,"I",765), (80,"I",0x516), (84,"I",808),
                                   (124,"I",16), (164,"f",1), (168,"f",float("inf")),
                                   (172,"f",513)):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                bad = bytearray(pick)
                struct.pack_into("<"+fmt, bad, offset, value)
                hand.pack(raw, bad, put)
        for args in ((raw[:-1],pick,put), (raw,put,pick), (raw,pick,put[:-1])):
            with self.assertRaises(ValueError):
                hand.pack(*args)

    def test_local_import_and_reuse(self):
        with tempfile.TemporaryDirectory(prefix="Mână ") as tmp, \
                patch.object(hand, "DIGEST", sha256(self.out).hexdigest()), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            folder = Path(tmp).resolve()
            source = folder / "Data" / "Misc"
            source.mkdir(parents=True)
            for name, data in self.files.items():
                (source / name).write_bytes(data)
            dest = folder / hand.FILE
            hand.main([str(source), str(dest)])
            self.assertEqual(hand.validate(dest.read_bytes()), self.out)
            self.assertEqual({p.name:p.read_bytes() for p in source.iterdir()}, self.files)
            for bad in (self.out[:-1], self.out[:7080]+b"x"+self.out[7081:]):
                with self.assertRaises(ValueError):
                    hand.validate(bad)
            dest.write_bytes(b"keep")
            for invalid in (dest, source / hand.FILE):
                with self.assertRaises(SystemExit):
                    hand.main([str(source), str(invalid)])
            self.assertEqual(dest.read_bytes(), b"keep")
            self.assertFalse((source / hand.FILE).exists())
            if hasattr(Path, "symlink_to"):
                name = source / hand.MODEL
                original = name.rename(folder / name.name)
                try:
                    name.symlink_to(original)
                except (NotImplementedError, OSError):
                    return
                with self.assertRaises(ValueError):
                    hand.read(source)
