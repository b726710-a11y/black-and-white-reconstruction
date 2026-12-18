"""Mutation checks for 8/7 records and signed local marker offsets."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.ci_offset_loop_probe import bits,cells,expectation,horizontal,identities,program


class OffsetRecordsTest(unittest.TestCase):
    def test_two_cells_mask_and_persistent_ids(self):
        points=[(200*i,500*i) for i in range(1,5)]
        def row(index,mask=128):
            pair=words(*points[index])
            return (words(254)+bytes(13)+pair+words(0)+bytes([1,mask])+words(0x7b7)+pair+
                    words(0,index+9,bits(1.),bits(1.),0,0))
        data=b"".join(row(i) for i in range(4))
        self.assertEqual(identities(data,points,128),[9,10,11,12])
        self.assertEqual(identities(b"".join(row(i,240) for i in range(4)),points,240),[9,10,11,12])
        for bad in (data+row(2),data[:-1],data.replace(words(10,bits(1.)),words(9,bits(1.))),
                    data.replace(words(0x7b7),words(0x783)),data.replace(words(254),words(253))):
            with self.assertRaises(ValueError):
                identities(bad,points,128)
        with self.assertRaises(ValueError):
            identities(data,points,240)

    def test_four_placements_signed_deltas_and_readback(self):
        self.assertEqual(len(set(cells())),4)
        self.assertEqual(horizontal(-8.5),-horizontal(8.5))
        self.assertGreater(horizontal(-8.5),-8.5)
        for setting in (False,True):
            _,n=program(670 if setting else 669)
            self.assertEqual(n,428 if setting else 356)
            frames=expectation([[0,0,0]]*4,setting)
            self.assertEqual(sum(map(len,frames.values())),223 if setting else 199)
            self.assertEqual(frames[3][6:8],[("POP",5),("POP",3)])
            self.assertEqual(frames[3][15],("PUSH",bits(horizontal(-8.5)),3))
            self.assertEqual(frames[6][-6:],[("POP",v) for v in (2,9,4,6,8,10)])
        with self.assertRaises(ValueError):
            program(668)


if __name__=="__main__":
    unittest.main()
