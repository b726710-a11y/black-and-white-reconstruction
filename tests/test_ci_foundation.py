"""Small original geometry for the packed CI building box reader."""
from pathlib import Path
import struct
import tempfile
import unittest

from sdk.markers import words
from sdk.play_foundation import convert,main,validate


def model():
    data=bytearray(88)
    data[:20]=b"L3D0"+words(0x92b000,0,3,76)
    for i,flags in enumerate((0xe0000810,0x2800,0xe0000800)):
        at=len(data)
        struct.pack_into("<I",data,76+i*4,at)
        data+=words(flags,1,at+20,0,0xffffffff,at+24)
        vertices=at+72
        triangles=vertices+3*32
        data+=bytes(16)+words(3,vertices,1,triangles,0,triangles+6,0,triangles+6)
        for x,z in (((-9,1),(3,-1),(0,0)),((-1,-7),(1,4),(0,1)),((-3,0),(7,8),(2,-2)))[i]:
            data+=struct.pack("<3f20x",x,1.,z)
        data+=struct.pack("<3H",0,1,2)
    for offset in (8,72):
        struct.pack_into("<I",data,offset,len(data))
    group=b"MKJC"+words(2,16,20)+bytes(4)+data
    return b"LiOnHeAd"+b"MESHES".ljust(32,b"\0")+words(len(group))+group,b" MSH_B_AZTC_WONDER = 1,\n"


class FoundationTest(unittest.TestCase):
    def test_bounds_cover_every_layer_and_import_is_exclusive(self):
        pack,header=model()
        row=convert(pack,header)
        self.assertEqual(struct.unpack("<8sII4f",validate(row)),(b"CIFOUND1",2,42,-1.,.5,8.,7.5))
        with tempfile.TemporaryDirectory() as work:
            folder=Path(work)
            (folder/"AllMeshes.g3d").write_bytes(pack)
            (folder/"AllMeshes.h").write_bytes(header)
            dest=folder/"ci.foundation"
            main([str(folder),str(dest)])
            self.assertEqual(dest.read_bytes(),row)

    def test_reject_malformed_or_ambiguous_mesh(self):
        pack,header=model()
        for candidate,labels in ((pack[:-1],header),(pack,header*2),(pack,header.replace(b"1",b"2")),
                                 (pack+pack[8:],header),(pack[:52]+words(19)+pack[56:],header)):
            with self.assertRaises(ValueError):
                convert(candidate,labels)
        for at,value in ((64,b"X"),(64+20,b"X"),(64+76,words(0xffffffff)),
                         (64+88+12,words(1)),(64+160,struct.pack("<f",float("nan")))):
            with self.assertRaises(ValueError):
                convert(pack[:at]+value+pack[at+len(value):],header)
        row=convert(pack,header)
        for candidate in (row[:-1],row+b"0",row[:8]+words(1)+row[12:],row[:24]+bytes(8)):
            with self.assertRaises(ValueError):
                validate(candidate)
