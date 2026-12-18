"""Small independent checks of the site control and its external arguments."""
from pathlib import Path
import struct
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.ci_site_retry_probe import host,program,reads
from tools.property_probe import bits


class RetryControlTest(unittest.TestCase):
    def test_control_holds_only_the_wide_variant(self):
        for number in (664,665):
            raw,count=program(link="second",home=581,worker=588,observer=number)
            self.assertEqual(count,698 if number==664 else 694)
            first=raw.index(b"watch\0")+6+4
            ops=[row[:4] for row in struct.iter_unpack("<5I",raw[first:first+20*count])]
            self.assertEqual(ops.count((5,1,0,29)),2 if number==664 else 0)
            self.assertEqual(ops.count((5,1,0,61)),2)
            self.assertEqual(ops.count((17,1,2,0)),2)
            self.assertEqual(ops.count((21,1,2,0)),3)
            self.assertEqual(ops[-1],(0,0,0,0))
        self.assertEqual(reads(0)[2],("PUSH",bits(.3),2))
        self.assertEqual(reads(2)[2],("PUSH",bits(.3)+216,2))
        self.assertEqual(reads(1)[3:],reads(0)[3:])

    def test_three_polls_change_only_the_two_counter_comparisons(self):
        raw,n=program(link="second",home=581,worker=588,observer=664)
        other,m=program(link="second",home=581,worker=588,observer=671)
        le=struct.pack("<4I",17,1,2,0)
        self.assertEqual((m,n,raw.count(le)),(698,698,2))
        self.assertEqual(other,raw.replace(le,struct.pack("<4I",16,1,2,0)))
        self.assertNotEqual(other,raw)

    def test_interleaved_history_needs_the_same_words_and_single_reference(self):
        values=list(range(10,17))
        external=list(zip((6,7,20,21,22,23,24),values))
        reference=list(zip(range(6,13),values))
        event=dict(updates=30,host_reference_pairs=[(17,10)])
        save=dict(ticks=30,state_roundtrip=True,program_prefix_matched=True,highest_task=5,
                  tasks=0,pending_global_floats=7,host_stack_history=[8,1],pending_float_words=values)
        host(save,event,external,reference)
        later=dict(event,host_reference_pairs=[(19,10)])
        host(save,later,external,reference,True)
        with self.assertRaises(ValueError):
            host(save,event,external,reference,True)
        with self.assertRaises(ValueError):
            host(save,later,external,reference)
        for changes in (dict(tasks=1),dict(highest_task=4),dict(host_stack_history=[9,2]),
                        dict(pending_float_words=values[::-1]),dict(pending_global_floats=6)):
            with self.assertRaises(ValueError):
                host(dict(save,**changes),event,external,reference)
        for pairs in ([],[(18,10)],[(17,9)],[(17,10)]*2):
            with self.assertRaises(ValueError):
                host(save,dict(event,host_reference_pairs=pairs),external,reference)
        with self.assertRaises(ValueError):
            host(save,event,reference,external)


if __name__=="__main__":
    unittest.main()
