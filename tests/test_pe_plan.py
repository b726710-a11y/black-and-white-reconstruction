"""Generated PE fixtures. Never require either commercial installation."""
from hashlib import sha256
from pathlib import Path
import struct
import tempfile
import unittest
import shutil
import sys

from tools.pe_plan import intervals, text_range, verified
from tools.pe_results import initializer, check_pass, lower_pair


def image(disk=32, memory=64):
    body = bytearray(256+32)
    body[:2] = b"MZ"
    struct.pack_into("<I", body, 60, 64)
    struct.pack_into("<4sHH12xH", body, 64, b"PE\0\0", 0x14c, 1, 96)
    struct.pack_into("<H26xI", body, 88, 0x10b, 0x400000)
    struct.pack_into("<8sIIII", body, 184, b".text", memory, 4096, disk, 256)
    return body


class PrivatePlan(unittest.TestCase):
    def test_adjacent_switches_keep_the_checked_register(self):
        from tools.pe_evidence import tables
        image=bytearray(192)
        for i in range(3):
            entry=16*i
            image[entry:entry+16]=(bytes([0x83,0xf8+i,1,15,135])+struct.pack("<i",60-entry)+
                    bytes([255,36,0x85+8*i])+struct.pack("<I",4096+128+8*i))
            struct.pack_into("<II",image,128+8*i,4096+72,4096+84)
        self.assertEqual(list(tables(image,4096)),[(4224,2,2),(4232,2,2),(4240,2,2)])
        image[1]+=1
        image[16+11]+=8
        image[32+2]=255
        self.assertEqual(list(tables(image,4096)),[])

    def test_table_hypotheses(self):
        from tools.pe_evidence import tables
        # A data-looking run by itself is insufficient. Verify the signed
        # branch target, the indexed jump, bounds and each destination.
        start=4096
        raw=bytearray(160)
        struct.pack_into("<II",raw,88,start+32,start+36)
        self.assertEqual(list(tables(raw,start)),[])
        raw[4:16]=bytes.fromhex("83 f8 01 77 17 ff 24 85")+struct.pack("<I",start+88)
        self.assertEqual(list(tables(raw,start)),[(start+88,2,2)])
        raw[7]=116
        self.assertEqual(list(tables(raw,start)),[])
        raw[7]=119
        struct.pack_into("<I",raw,92,start+88)
        self.assertEqual(list(tables(raw,start)),[])
        raw[:32]=bytes(32)
        raw[:24]=(bytes.fromhex("83 f8 02 0f 87 17 00 00 00 33 d2 8a 90")+
                  struct.pack("<I",start+96)+bytes.fromhex("ff 24 95")+struct.pack("<I",start+88))
        struct.pack_into("<I",raw,92,start+36)
        raw[96:99]=bytes((0,1,1))
        self.assertEqual(list(tables(raw,start)),[(start+88,2,3)])
        raw[96]=2
        self.assertEqual(list(tables(raw,start)),[])

    @unittest.skipUnless(sys.platform=="linux" and shutil.which("g++"),"Linux C++ comparison")
    def test_native_transform(self):
        from tools.pe_initializers import compose,render,verify_cpp
        ops=initializer(bytes.fromhex("be00001000 bf04001000 b903000000 f3a5 33c0 ab c3"))
        code,lo,hi,runs=render(compose(ops))
        self.assertEqual((hi-lo,runs),(20,4))
        self.assertEqual(len(verify_cpp(code,ops,lo,hi)),64)
        with self.assertRaises(ValueError):
            verify_cpp(code.replace("{4,0,4,0}","{4,1,4,0}"),ops,lo,hi)

    def test_composed_effects(self):
        from tools.pe_initializers import compose,render
        # A forward copy with overlap must read its own earlier stores.
        ops=initializer(bytes.fromhex("be00001000 bf04001000 b903000000 f3a5 c3"))
        changes=compose(ops)
        self.assertEqual(changes,{0x100004+i:0x100000+i%4 for i in range(12)})
        self.assertIn("std::span",render(changes)[0])
        partial=initializer(bytes.fromhex("b8aabbccdd 66a100001000 a304001000 c3"))
        self.assertEqual(list(compose(partial).values()),[0x100000,0x100001,204,221])
        for raw in ("a300001000 c3","bf00001000 b9ffffffff f3ab c3",
                    "be00001000 b900000100 f3a5 c3","b801000000 a3feffffff c3"):
            with self.assertRaises(ValueError):
                compose(initializer(bytes.fromhex(raw)))

    def test_padding_and_truncation(self):
        self.assertEqual(text_range(image()), (0x401000, 0x401020))
        self.assertEqual(text_range(image(memory=22)), (0x401000, 0x401016))
        for bad in (image()[:-1], image(memory=0), image(33), image()[:95]):
            with self.assertRaises(ValueError):
                text_range(bad)

    def test_intervals(self):
        rows = "a = .text:0x00001000; // type:function size:0x80\nb = .text:0x00001020; // type:function\n"
        self.assertEqual(list(intervals(rows,4096,4160)), [(4096,4128,"clipped","a"),
                                                           (4128,4160,"inferred","b")])
        with self.assertRaises(ValueError):
            list(intervals(rows*2,4096,4160))

    def test_initializer(self):
        body = image()
        code = bytes.fromhex("53 33c0 b903000000 f3ab 66a5 5b c3")
        body[256:261] = b"\xe9\x0b\0\0\0"
        body[272:272+len(code)] = code
        plan = {"a":(0x401000,0x401005),"b":(0x401010,0x401010+len(code))}
        lines = lower_pair(body,plan,set(plan))
        self.assertEqual(len(lines),8)
        self.assertIn("while ecx",lines[4][1])
        self.assertIn("esi += 2",lines[5][1])
        body[257] += 1
        with self.assertRaises(ValueError):
            lower_pair(body,plan,set(plan))
        for bad in (code[:-1], code+b"\x90", b"\x53\xc3", b"\x33\xca\xc3",
                    b"\xeb\x00\xc3", b"\x8b\x00\xc3", b"\xb8\0"):
            with self.assertRaises(ValueError):
                initializer(bad)

    def test_pass_requires_complete_unique_and_unchanged_files(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            key = "00401000"
            code = folder/key[:5]/(key+".c")
            code.parent.mkdir()
            code.write_bytes(b"void sample() {}")
            digest = sha256(code.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):
                verified(code,256,"0"*64)
            end, index = folder/"finished", folder/"index.tsv"
            line = f"{key}\treview\t2\t{digest}\t\n"
            end.write_text("0")
            index.write_text(line)
            with self.assertRaises(ValueError):
                check_pass(folder,{key})
            end.write_text("1")
            self.assertEqual(check_pass(folder,{key})[key],("review",2))
            index.write_text(line*2)
            with self.assertRaises(ValueError):
                check_pass(folder,{key})
            index.write_text(line)
            code.write_bytes(b"{changed}")
            with self.assertRaises(ValueError):
                check_pass(folder,{key})
            code.write_bytes(b"{halt_baddata();}")
            updated=sha256(code.read_bytes()).hexdigest()
            index.write_text(f"{key}\temitted\t2\t{updated}\t\n")
            with self.assertRaisesRegex(ValueError,"missing review"):
                check_pass(folder,{key})

class ImportStudy(unittest.TestCase):
    def fixture(self,short=False):
        data=bytearray(1024)
        data[:184]=image()[:184]
        struct.pack_into("<H",data,84,224)
        struct.pack_into("<8sIIII",data,312,b".text",512,4096,512,512)
        struct.pack_into("<I",data,180,16)
        struct.pack_into("<II",data,192,4096,20 if short else 40)
        struct.pack_into("<IIIII",data,512,0 if short else 4208,0,0,4160,4192)
        data[576:584]=b"old.dll\0"
        for off in (608,624):
            struct.pack_into("<II",data,off,4224,0x80000007)
        data[642:646]=b"Foo\0"
        return data

    def test_import_by_name_and_ordinal_with_both_terminators(self):
        from tools.pe_imports import slots,forward
        for short in (False,True):
            table=slots(self.fixture(short))
            self.assertEqual(table,{0x401060:"old.dll!Foo",0x401064:"old.dll!#7"})
            self.assertEqual(forward(bytes.fromhex("ff2560104000"),table),"old.dll!Foo")
            for bad in ("ff1560104000","ff2561104000","ff25601040"):
                self.assertIsNone(forward(bytes.fromhex(bad),table))

    def test_reject_unknown_addresses_and_ambiguous_ordinals(self):
        from tools.pe_imports import slots
        for off,val in ((528,0),(528,4608),(532,12),(624,0xffff0123),(624,4606),(192,4608)):
            data=self.fixture()
            struct.pack_into("<I",data,off,val)
            with self.subTest(off=off,value=val),self.assertRaises(ValueError):
                slots(data)
