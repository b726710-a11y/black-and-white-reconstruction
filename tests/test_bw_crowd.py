"""Artificial participants and readbacks. No game files or native host are required."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from sdk.profile import WORLDS
from sdk.terrain import decode
from tools import bw_crowd_probe as crowd
from tools.check_viewer import fixture
from tools.property_probe import bits


TOWN=(200.,0.,360.)
MARK=(225.,19.,375.)


def events(attach,rows,cells):
    out=[]
    def pop(*seq):
        out.extend(("POP",x) for x in seq)
    def push(x,kind):
        out.append(("PUSH",x,kind))
    def hold(i):
        push(i,4)
        if i:
            pop(i)
    def at(i,point):
        pop(i)
        for word in point:
            push(word,3)
    pop(0,bits(50),bits(360),0,bits(200),5000,9)
    hold(1)
    pop(bits(375),bits(19),bits(225),0,1)
    hold(2)
    at(2,map(bits,MARK))
    pop(bits(375),bits(19),bits(225))
    hold(3)
    pop(0,bits(10),bits(5),3)
    for i,(_,role,*point) in enumerate(rows,4):
        pop(1,1,5000,4)
        hold(i)
        pop(i)
        push(1,6)
        at(i,point)
        pop(i)
        push(role,1)
        pop(i,16)
        push(bits(20+i),2)
        if attach and i<16:
            at(2,map(bits,MARK))
            for delta in (-4,2):
                pop(bits(8),bits(-8))
                push(bits(delta),2)
            pop(bits(377),bits(19),bits(221),i)
            pop(0,3,i)
            push(3,4)
            at(i,crowd.ground(cells,221,377,placed=True))
    pop(3)
    push(bits(12 if attach else 0),2)
    pop(1)
    push(bits(44),2)
    member=15 if attach else 0
    for args,i in [((0,1,5000,4),4),((0,3,5000,4),member),((1,3,5000,4),0),((1,1,0,4),0)]:
        pop(*args)
        hold(i)
    for i in (4,member,0,0):
        pop(i)
        push(int(bool(i)),6)
    return out


class StartingGroup(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.world=self.root/"example"
        self.world.mkdir()
        self.observed=self.root/"observed"
        self.observed.mkdir()
        self.level=self.world/"bw120.txt"
        self.land=self.world/"bw120.lnd"
        content=[f'LOAD_LANDSCAPE("{WORLDS["bw120"][1]}")',
                 'CREATE_TOWN(0, "200,360", "FREE", 7, "NORSE")']
        for i in range(44):
            role="FORESTER" if i%2 else "HOUSEWIFE"
            content.append(f'CREATE_VILLAGER_POS("200,340", "{180+i},360", "NORSE_{role}", {7 if i<19 else 21})')
        self.level.write_bytes(("\n".join(content)+"\n").encode())
        self.land.write_bytes(fixture(12))
        self.cells=decode(self.land.read_bytes()).cells
        self.rows=crowd.residents(self.level,TOWN,self.cells)
        self.actions=[events(attach,self.rows,self.cells) for attach in (False,True)]

    def test_orders_and_control_counts(self):
        self.assertEqual([x[0] for x in self.rows],[*range(43,31,-1),44])
        with patch.object(crowd,"parameters",return_value=(TOWN,MARK)):
            for label,size,count in ((660,283,369),(661,548,693)):
                source,total=crowd.program("bw120",index=label,script=None)
                at=crowd.table_offset(source)
                self.assertEqual(struct.unpack_from("<I",source,at-4),(count,))
                self.assertEqual(total,count+1)
                self.assertEqual(len(self.actions[label-660]),size)
            for profile,label in (("ci",660),("bw120",662)):
                with self.assertRaises(ValueError):
                    crowd.program(profile,index=label,script=None)

    def test_complete_order_required(self):
        for label,valid in enumerate(self.actions,660):
            def inspect(seq):
                return crowd.inspect(label,seq,TOWN,MARK,self.rows,self.cells)
            self.assertEqual([r[2] for r in inspect(valid)],list(range(24,37)))
            for broken in (valid[:-1],valid+valid[-1:],valid[:29]+valid[30:]):
                with self.assertRaises(ValueError):
                    inspect(broken)
            for i,event in enumerate(valid):
                test=valid.copy()
                test[i]=(event[0],event[1]^1,*event[2:])
                with self.subTest(control=label,offset=i),self.assertRaises(ValueError):
                    inspect(test)

    def test_reject_invalid_declaration_and_missing_exit(self):
        data=self.level.read_bytes()
        for bad in (data.replace(b"NORSE_",b"ELSE_",1),data.replace(b"223,360",b"221,360"),
                    data.replace(b'"200,360"',b'"201,360"'),data[:-20]):
            self.level.write_bytes(bad)
            with self.assertRaises(ValueError):
                crowd.residents(self.level,TOWN,self.cells)
        folder=self.observed/"sync660/bw120"
        folder.mkdir(parents=True)
        with patch.object(crowd,"parameters",return_value=(TOWN,MARK)):
            source,_=crowd.program("bw120",index=660,script=None)
            (folder/"marker.chl").write_bytes(source)
            (folder/"first.sav").write_bytes(b"synthetic")
            (folder/"first.sha256").write_bytes(b"0"*64)
            with self.assertRaisesRegex(ValueError,"snapshot changed"):
                crowd.recording(None,self.observed,None,660)

    def test_pair_only_publishes_to_new_file(self):
        dest=self.root/"local.tsv"
        args=["unused",str(self.world),str(self.observed),"--output",str(dest)]
        broken=self.actions[1].copy()
        broken[45]=("PUSH",bits(28),2)
        with patch.object(crowd,"parameters",return_value=(TOWN,MARK)), redirect_stdout(StringIO()):
            with patch.object(crowd,"recording",side_effect=[self.actions[0],broken]):
                with self.assertRaisesRegex(ValueError,"different town order"):
                    crowd.main(args)
            self.assertFalse(dest.exists())
            with patch.object(crowd,"recording",side_effect=self.actions*2):
                crowd.main(args)
                original=dest.read_bytes()
                self.assertEqual(len(original.splitlines()),13)
                self.assertEqual(original.splitlines()[0].split(b"\t")[:3],[b"43",b"49",b"24"])
                with self.assertRaises(FileExistsError):
                    crowd.main(args)
                self.assertEqual(dest.read_bytes(),original)
