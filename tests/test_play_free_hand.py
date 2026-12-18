"""Generated low-poly rig, sparse keys and an independently checked cursor pack."""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from sdk import play_free_hand as hand


def model():
    data = bytearray(138158)
    struct.pack_into("<4s4I", data, 0, b"L3D0", 0x22316, 7082, 1, 76)
    struct.pack_into("<7I", data, 52, 0xffffffff, 1, 7078, 0, 0xffffffff, 0xffffffff, 80)
    struct.pack_into("<5I", data, 80, 0xe0000801, 1, 1420, 22, 100)
    for i, parent in enumerate(hand.PARENTS):
        first = next((j for j, p in enumerate(hand.PARENTS) if p == i), -1)
        sibling = next((j for j, p in enumerate(hand.PARENTS) if j > i and p == parent), -1)
        struct.pack_into("<3i12f", data, 100+60*i, parent, first, sibling,
                         1, 0, 0, 0, 1, 0, 0, 0, -1 if i == 0 else 1, 0, .5, i)
    struct.pack_into("<IIBB2xI", data, 1420, 1424, 4, 0, 4, 77)
    struct.pack_into("<8I", data, 1440, 141, 1472, 169, 5984, 20, 6998, 0, 6998)
    for i in range(141):
        struct.pack_into("<8f", data, 1472+32*i, i, i%3, i%5, .25, .75, 0, 1, 0)
    for i in range(169):
        struct.pack_into("<3H", data, 5984+6*i, i%141, (i+1)%141, (i+2)%141)
    for i in range(20):
        struct.pack_into("<2H", data, 6998+4*i, 7 if i < 19 else 8, i+2)
    struct.pack_into("<IIH", data, 7078, 7082, 77, 0xabc4)
    return bytes(data)


def motions():
    # Match the directory extents using deterministic synthetic channels.
    widths = (44, 13, 16, 11, 15, 22, 14, 13, 16, 11, 13, 16, 15,
              16, 16, 17, 17, 16, 17, 17, 14, 21, 13, 16, 22, 19)
    data = bytearray(21636)
    struct.pack_into("<3I32s32s32s", data, 0, 0, 5, 6, b"hand_boned_base2",
                     b"hand_boned_evil2", b"hand_boned_good2")
    cursor = 516
    for (slot, (ms, count, loop)), width in zip(hand.CLIPS.items(), widths, strict=True):
        struct.pack_into("<I", data, 236 + 4*slot, cursor)
        p = 22 if slot == 0 else 1
        a = width - p
        struct.pack_into("<2I5f4I", data, cursor, ms, loop, 0, 0, 0, 0, 0, count, 22, a, p)
        cursor += 44
        struct.pack_into(f"<{width}I", data, cursor, *range(a), *range(22-p,22))
        cursor += width*4
        for frame in range(count):
            for j in range(width):
                struct.pack_into("<3f", data, cursor, slot/32, frame/8, j/32)
                cursor += 12
    assert cursor == 20964
    struct.pack_into("<I", data, 512, cursor)
    struct.pack_into("<276xI276xI112x", data, cursor, 21244, 21524)
    return struct.pack("<8s32sI", b"LiOnHeAd", b"Hand", len(data)) + data


def specification():
    sections = {0:"standard", 24:"reward", 33:"punish", 42:"camera", 57:"individual", 60:"special_hold"}
    labels = {0:"Cwiggle", 1:"Lwiggle_lr", 2:"Lwiggle_fb", 12:"Ccan_pickup", 24:"Cstroke",
              42:"Cgrip", 45:"Crotate", 48:"Cpitch", 51:"Czoom"}
    lines = ["5"]
    for i in range(69):
        if i in sections:
            lines.append("=" + sections[i])
        prefix = "L" if i in hand.CLIPS and not hand.CLIPS[i][2] else "C"
        lines.append(labels.get(i, prefix + "motion" + str(i)))
    return ("\r\n".join(lines) + "\r\nE").encode("ascii")


class CursorImport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = model()
        cls.motions = motions()
        cls.spec = specification()
        cls.out = hand.pack(cls.model, cls.motions, cls.spec)

    def test_artificial_hand(self):
        out = self.out
        self.assertEqual(len(out), 318040)
        self.assertEqual(struct.unpack_from("<8s6I", out), (b"BWCRS1\r\n", 141, 169, 22, 256, 26, 4))
        self.assertEqual(struct.unpack_from("<22i", out, 32), hand.PARENTS)
        self.assertEqual(struct.unpack_from("<i", out, 40), (0,))
        self.assertEqual(struct.unpack_from("<3f", out, 1176-12), (0,.5,21))
        self.assertEqual(struct.unpack_from("<8fI", out, 1176+36*7), (7,1,2,.25,.75,0,1,0,3))
        self.assertEqual(struct.unpack_from("<3I", out, 6252), (0,1,2))
        self.assertEqual(out[8280:8284], bytes((187,204,68,170)))
        pos = 270424
        slots = []
        while pos < len(out):
            slot, ms, count, loop, angles, positions = struct.unpack_from("<6I", out, pos)
            slots.append(slot)
            self.assertEqual((ms,count,loop), hand.CLIPS[slot])
            pos += 24
            if slot == 0:
                self.assertEqual((angles,positions), (0x3fffff, 0x3fffff))
            if slot == 1:
                self.assertEqual((angles,positions), (0xfff, 1<<21))
                self.assertEqual(struct.unpack_from("<6f", out, pos+2*528+24),
                                 (1/32,.25,1/32,0,0,0))
                self.assertEqual(struct.unpack_from("<6f", out, pos+2*528+21*24),
                                 (0,0,0,1/32,.25,12/32))
            pos += count * 528
        self.assertEqual(slots, list(hand.CLIPS))
        self.assertEqual(pos, len(out))
        with self.assertRaises(ValueError):
            hand.validate(out)

    def test_invalid_layout(self):
        for at, fmt, value in ((8,"I",0), (100+60*2,"i",1), (112,"f",2), (1432,"I",7),
                               (1472,"f",float("nan")), (5984,"H",141), (6998,"H",0),
                               (7004,"H",2), (7078,"I",0)):
            with self.subTest(model=at), self.assertRaises(ValueError):
                bad = bytearray(self.model)
                struct.pack_into("<"+fmt, bad, at, value)
                hand.pack(bad, self.motions, self.spec)
        for at, fmt, value in ((8,"I",0), (48,"I",4), (56,"I",0), (280,"I",520), (284,"I",516),
                               (296,"I",2), (556,"I",20965), (560,"I",267), (564,"I",0),
                               (568,"f",float("nan")), (588,"I",0xffffffff), (596,"I",23),
                               (604,"I",22), (608,"I",0), (780,"f",7), (1044,"f",float("inf")),
                               (21316,"I",1)):
            with self.subTest(motion=at), self.assertRaises(ValueError):
                bad = bytearray(self.motions)
                struct.pack_into("<"+fmt, bad, at, value)
                hand.pack(self.model, bad, self.spec)
        for spec in (b"", self.spec[:-1], self.spec.replace(b"Cwiggle", b"Cother"),
                     self.spec.replace(b"=camera", b"=motion"), b"\xff"):
            with self.assertRaises(ValueError):
                hand.pack(self.model, self.motions, spec)
        for model, motions in ((self.model[:-1], self.motions), (self.model, self.motions[:-1])):
            with self.assertRaises(ValueError):
                hand.pack(model, motions, self.spec)

    def test_private_cli_and_reimport(self):
        with tempfile.TemporaryDirectory(prefix="Mână ") as tmp, \
                patch.object(hand, "DIGEST", sha256(self.out).hexdigest()), \
                redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            root = Path(tmp).resolve()
            source = root / "Data"
            files = {"CreatureMesh/"+hand.MODEL: self.model, "CTR/"+hand.MOTIONS:self.motions,
                     hand.SPEC: self.spec}
            for member, data in files.items():
                target = source / member
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            intro = root / "intro.bwhand"
            intro.write_bytes(b"untouched")
            dest = root / hand.FILE
            hand.main([str(source), str(dest)])
            self.assertEqual(hand.validate(dest.read_bytes()), self.out)
            self.assertEqual(intro.read_bytes(), b"untouched")
            self.assertEqual({str(p.relative_to(source).as_posix()):p.read_bytes()
                              for p in source.rglob("*") if p.is_file()}, files)
            for bad in (self.out[:-1], self.out[:8280]+b"x"+self.out[8281:]):
                with self.assertRaises(ValueError):
                    hand.validate(bad)
            for name in (source / "bad", intro, dest):
                with self.assertRaises(SystemExit):
                    hand.main([str(source), str(name)])
            self.assertEqual(intro.read_bytes(), b"untouched")
            self.assertFalse((source / "bad").exists())
            saved = root / "elsewhere"
            (source / "CTR").rename(saved)
            try:
                (source / "CTR").symlink_to(saved, target_is_directory=True)
            except OSError:
                return
            with self.assertRaises(ValueError):
                hand.read(source)

    def test_private_preview_survives_restart_and_preserves_a_bad_copy(self):
        with tempfile.TemporaryDirectory(prefix="Gesturi ") as tmp, \
                patch.object(hand, "DIGEST", sha256(self.out).hexdigest()):
            home = Path(tmp).resolve()
            source = home / "Data"
            source.mkdir()
            with patch.object(hand, "data_home", return_value=home/"Nativ"), \
                    patch.object(hand, "read", return_value=self.out) as read:
                with self.assertRaises((OSError,ValueError)):
                    hand.prepare_preview()
                with self.assertRaises(ValueError):
                    hand.prepare_preview(home)
                read.assert_not_called()
                first = hand.prepare_preview(source)
                self.assertEqual(first, hand.preview_directory())
                read.assert_called_once_with(source)
                pack = first / hand.FILE
                self.assertEqual(pack.read_bytes(), self.out)
                source.rmdir()
                self.assertEqual(hand.prepare_preview(), first)
                read.assert_called_once_with(source)
                broken = self.out[:-1]
                pack.write_bytes(broken)
                with self.assertRaises(ValueError):
                    hand.prepare_preview()
                source.mkdir()
                with self.assertRaises(FileExistsError):
                    hand.prepare_preview(source)
                self.assertEqual(pack.read_bytes(), broken)
                self.assertFalse((home/"Nativ/saves").exists())

    def test_synthetic_manifest_and_section_corruption(self):
        # A separate manifest checks the binary layout, including the padding
        # of absent channels. No labels or paths are stored in the packed file.
        sections = ((0,32), (32,120), (120,1176), (1176,6252), (6252,8280),
                    (8280,270424), (270424,318040))
        manifest = (
            "42a4d568c6a196fd66d929a95a6bc5b53c61341ac0ca333915160d72d456ca42",
            "ae3ff751a1f5c2574eed82f88f3666c1addfc92324696030748917602076bf0c",
            "04dd2253b9d33900b268407dbbeaa284722b608490923f89e716d5a8976dff38",
            "74eaae3c3bd7482dff4251500941db36d5cd68740fa32ac783541b158a116583",
            "80a1e9bf677692f6d9d40e2d59ba5fac4f8e1c523bde2c087b1f6aadb0e08936",
            "a51e9465860c25618b28e1a1c350441738bed7ec4a59369490af1ce8e9d3b3e3",
            "b7e8b8d74d29f6951c5706f9e052b4bc45915a3d1513fa65df80faf5a6de17cf",
        )
        self.assertEqual(tuple(sha256(self.out[a:b]).hexdigest() for a,b in sections), manifest)
        with patch.object(hand, "DIGEST", sha256(self.out).hexdigest()):
            self.assertEqual(hand.validate(self.out), self.out)
            for i, (start, _) in enumerate(sections):
                bad = bytearray(self.out)
                bad[start] ^= 1
                observed = tuple(sha256(bad[lo:hi]).hexdigest() for lo,hi in sections)
                self.assertEqual([j for j in range(len(sections)) if observed[j] != manifest[j]], [i])
                with self.assertRaises(ValueError):
                    hand.validate(bytes(bad))
