"""Tiny, authored x86 fixtures for the optional offline PE audit."""
from pathlib import Path
import struct
import unittest

from tools.pe_results import initializer
from tools.pe_initializers import compose,render
from tools.pe_machine import emulate,check_pair


def pair():
    wrapper=bytes.fromhex("e90b000000")
    code=bytes.fromhex("5657 be00001000 bf04001000 b903000000 f3a5 33c0 ab 5f5e c3")
    return wrapper,code


class Effects(unittest.TestCase):
    def test_byte_comparison_includes_overlapping_forward_copy(self):
        wrapper,code=pair()
        cpp,lo,hi,_=render(compose(initializer(code)))
        data=bytes(range(20))
        self.assertEqual(emulate(0x401000,wrapper,0x401010,code,lo,data,True),data[:4]*4+bytes(4))
        result=check_pair(0x401000,wrapper,0x401010,code,cpp,lo,hi)
        self.assertEqual(result["matching_runs"],10)
        with self.assertRaisesRegex(ValueError,"emulation differs"):
            check_pair(0x401000,wrapper,0x401010,code,cpp.replace("{4,0,4,0}","{4,1,4,0}"),lo,hi)

    def test_wrong_entry_and_access_outside_span(self):
        wrapper,code=pair()
        for start,body,data in ((wrapper[:-1],code,bytes(20)),(wrapper,code[:-1],bytes(20)),
                                (wrapper,code,bytes(19)),(wrapper,code.replace(b"\xc3",b"\xcc"),bytes(20))):
            with self.assertRaises(ValueError):
                emulate(0x401000,start,0x401010,body,0x100000,data,True)

class Boundaries(unittest.TestCase):
    def test_wait_prefixes_and_fninit_get_separate_decoder_checks(self):
        from tools.pe_regions import Graph,independent
        raw=bytes.fromhex("9b9bdbe3c3")
        body=Graph(raw,0).visit(0,len(raw))
        independent(raw,body)
        with self.assertRaises(ValueError):
            independent(raw.replace(b"\x9b",b"\x91",1).replace(b"\xdb",b"\x90"),body)

    def test_return_and_diamond(self):
        from tools.pe_regions import Graph, independent
        raw=bytes.fromhex("85c0 7403 40 eb01 48 c3 8bff 90")
        body=Graph(raw,256).visit(256,256+len(raw))
        self.assertEqual((body.end,len(body.sizes),body.returns),(265,6,1))
        independent(raw[:9],body)
        with self.assertRaises(ValueError):
            independent(b"\x90"*9,body)

    def test_refuse_escape_overlap_hole_stall_and_unknown_jump(self):
        from tools.pe_regions import Graph
        for raw in ("eb04c3","7401b001c3","eb0140c3","ebfe","ffe0","c340c3","40","0f"):
            with self.subTest(case=raw),self.assertRaises(ValueError):
                Graph(bytes.fromhex(raw),0).visit(0,len(raw)//2)

    def test_every_switch_arm_and_default_are_decoded(self):
        from tools.pe_regions import Graph
        prefix=bytes.fromhex("83f801 770b ff2485 11000000 40c3 48c3 c3")
        body=Graph(prefix+struct.pack("<II",12,14),0).visit(0,17)
        self.assertEqual((body.returns,body.tables[0].targets),(3,(12,14)))
        with self.assertRaises(ValueError):
            Graph(prefix+struct.pack("<II",12,13),0).visit(0,17)

class Extras(unittest.TestCase):
    def test_expanded_and_additional_code_do_not_overlap(self):
        from tools.pe_regions import Graph
        from tools.pe_sweep import sweep
        code=bytes.fromhex("85c0 7401 40 c3 9090 9090909090909090 31c0c3 90 c3")
        plan={0:(3,"declared","a"),20:(21,"declared","b")}
        new, kinds, *_ = sweep(Graph(code,0),plan,{})
        self.assertEqual([(i,x.end,kinds[i]) for i,x in new.items()],[(0,6,"extension"),(16,19,"gap")])
        new, kinds, *_ = sweep(Graph(code,0),plan,{0:Graph(code,0).visit(0,6)})
        self.assertEqual(list(new),[16])

    def test_unreachable_data_and_indirect_edges_are_not_certified(self):
        from tools.pe_regions import Graph
        from tools.pe_sweep import sweep
        data=bytes.fromhex("c3 90 40 c3 90 90 90 90 ffe0 90 c3 90 90 90 90 e800000000")
        found,*_=sweep(Graph(data,0),{0:(1,"declared","a")},{})
        self.assertFalse(found)

class Continuations(unittest.TestCase):
    def test_follow_past_mid_instruction_label_without_changing_map(self):
        from tools.pe_regions import Graph
        from tools.pe_frontier import follow
        raw=bytes.fromhex("b801000000 c3")+b"\x90"*10+bytes.fromhex("8bc1 c3")
        plan={2:(5,"declared","n")}
        out,tags,other=follow(Graph(raw,0),plan,[(0,2,"unclassified"),(5,19,"unclassified")])
        self.assertEqual([(a,out[a].end) for a in out],[(0,6),(16,19)])
        self.assertEqual(tags[0],"crossing")
        self.assertEqual(list(plan),[2])
        self.assertEqual(other,[(6,16,"filler-pattern")])

    def test_mapped_external_jump_but_never_unknown_target(self):
        from tools.pe_regions import Graph
        g=Graph(bytes.fromhex("e900010000"),0)
        self.assertEqual(g.visit(0,5,False,{261}).returns,0)
        with self.assertRaises(ValueError):
            g.visit(0,5,False,{268})

class Switches(unittest.TestCase):
    def test_only_transparent_scheduling_before_guard(self):
        from tools.pe_switches import additional
        for insert,ok in (("89742410",True),("57",True),("8bc1",False),("40",False),
                          ("b009",False),("31db",False)):
            raw=bytes.fromhex("83f801 "+insert+" 770b ff2485 20000000 40c3 48c3 c3")
            targets=len(raw)-5
            table=struct.pack("<II",targets,targets+2)
            matches=list(additional(raw.ljust(32,b"\x90")+table,0))
            self.assertEqual(len(matches),int(ok),insert)

    def test_indexed_byte_requires_zero_high_bits(self):
        from tools.pe_switches import additional
        for clear,ok in (("33c9",True),("33d2",False)):
            raw=bytes.fromhex("83fb02 7713 "+clear+" 8a8b38000000 ff248d30000000 40c3 48c3 c3")
            targets=len(raw)-5
            table=struct.pack("<II",targets,targets+2)+bytes([1,0,1])
            matches=list(additional(raw.ljust(48,b"\x90")+table,0))
            self.assertEqual(len(matches),int(ok))

class Catalog(unittest.TestCase):
    def test_conflicting_code_and_table_are_visible_in_both_orders(self):
        from tools.pe_catalog import partition
        props=[(0,7,"candidate"),(1,5,"table"),(2,4,"candidate")]
        for items in (props,props[::-1]):
            self.assertEqual(partition(bytes(7),0,[],items),
                 [(0,1,"candidate"),(1,5,"conflict"),(5,7,"candidate")])

    def test_hash_and_review_cannot_be_omitted(self):
        from tools.pe_catalog import flags,store,verify_payloads,schema
        import sqlite3
        with sqlite3.connect(":memory:") as db:
            schema(db)
            code=b"void f() { /* WARNING: Could not recover jumptable */ }"
            self.assertIn("dispatch",flags(code))
            with self.assertRaises(ValueError):
                store(db,"original",1,5,4,"emitted","",code)
            store(db,"original",1,5,4,"review","",code)
            self.assertEqual(verify_payloads(db),1)
            db.execute("UPDATE item SET state='emitted'")
            with self.assertRaises(ValueError):
                verify_payloads(db)
            db.execute("UPDATE item SET state='review', text=x'00'")
            with self.assertRaises(ValueError):
                verify_payloads(db)

    def test_coverage_never_counts_unknown_bytes_as_returned_code(self):
        from tools.pe_catalog import partition
        self.assertEqual(partition(b"\x90\x90\x40\xc3\x90",0,[(2,4)],[]),
                         [(0,2,"filler-pattern"),(2,4,"mapped"),(4,5,"filler-pattern")])
        self.assertEqual(partition(b"\x40\xc3\xb0\x01",0,[],[(0,2,"candidate")]),
                         [(0,2,"candidate"),(2,4,"unclassified")])

class ConflictingStarts(unittest.TestCase):
    def test_external_record_count_and_offsets_must_agree(self):
        from tools.pe_triage import records
        raw=struct.pack("<6I",24,16,2,8,2,0x401000)
        body=struct.pack("<8I",0,0,1,0,0,4,2,0)
        self.assertEqual(records(raw,body,0x401000,0x401000),0x401020)
        self.assertIsNone(records(raw,body[:-1],0x401000,0x401000))
        self.assertIsNone(records(raw,body[:16]*2,0x401000,0x401000))
        self.assertIsNone(records(raw*2,body,0x401000,0x401000))

    def test_table_requires_reference_and_all_targets(self):
        from tools.pe_triage import lookup
        raw=bytes.fromhex("83e00303c8 ff2485 0c100000")+bytes(4)
        raw+=struct.pack("<3I",4124,4126,4127)+bytes.fromhex("90 c3 c3 c3")
        self.assertEqual(lookup(raw,4096,4112,4124),4101)
        self.assertIsNone(lookup(b"\x90"+raw[1:],4096,4112,4124))
        self.assertIsNone(lookup(raw[:-1],4096,4112,4124))

class Forwarding(unittest.TestCase):
    def test_strict_templates_and_two_unrelated_receiver_tables(self):
        from tools.pe_forwards import describe,exercise
        for seq,field,slot in [("8b01ff20",None,0),("8b49088b01ff6014",8,20),
                               ("8b89000100008b01ffa000010000",256,256)]:
            code=bytes.fromhex(seq)
            desc=describe(code,{})
            self.assertEqual((desc.field,desc.offset),(field,slot))
            self.assertEqual(exercise(code,desc),2)
        code=bytes.fromhex("ff2510006000")
        desc=describe(code,{0x600010:"test.dll!read"})
        self.assertEqual(desc.kind,"import")
        self.assertEqual(exercise(code,desc),2)

    def test_refuse_arbitrary_code_offsets_and_unknown_import(self):
        from tools.pe_forwards import describe
        for seq in ("8b01ff60ff","8b01ff6002","8b01ff20c3","8b01ff10","8b01ff208b01",
                    "8b01ffa0fcffffff","ff2510006000","8b01ffe0"):
            self.assertIsNone(describe(bytes.fromhex(seq),{}),seq)

class Selections(unittest.TestCase):
    def test_compare_compiler_and_real_branch_instructions(self):
        from tools.pe_regions import Graph
        from tools.pe_selections import simulate, generate, compare
        from tools.pe_switches import additional
        pc=0x400000
        raw=bytes.fromhex("83f801 57 770b ff2485 20004000 40c3 48c3 c3")
        raw=raw.ljust(32,b"\x90")+struct.pack("<II",pc+13,pc+15)
        graph=Graph(raw,pc)
        t,=additional(raw,pc)
        graph.jumps[t.jump]=t
        self.assertEqual(simulate(graph,t),[pc+13,pc+15,pc+17,pc+17])
        cpp=generate([t])
        self.assertEqual(compare(graph,[t],cpp)["matches"],4)
        with self.assertRaisesRegex(ValueError,"differs"):
            compare(graph,[t],cpp.replace(str(pc+13)+"u",str(pc+14)+"u"))

    def test_non_table_bytes_are_never_part_of_the_guest_program(self):
        from tools.pe_regions import Graph
        from tools.pe_selections import simulate
        pc=0x400000
        raw=bytes.fromhex("83f801 770b ff2485 20004000 40c3 48c3 c3")
        raw=raw.ljust(32,b"\x90")+struct.pack("<II",pc+12,pc+14)
        graph=Graph(raw,pc)
        t,=graph.jumps.values()
        with self.assertRaises(ValueError):
            simulate(graph,t._replace(guard=pc+1))
        with self.assertRaises(ValueError):
            simulate(graph,t._replace(table=pc+1))

class ShortReturns(unittest.TestCase):
    def test_four_distinct_reachable_returns_and_no_fifth_assumption(self):
        from tools.pe_exits import exits
        from tools.pe_regions import Graph
        pc=0x400000
        raw=bytes.fromhex("ff24850800400090")+struct.pack("<4I",*(pc+24+2*i for i in range(4)))
        raw+=bytes.fromhex("40c3")*4
        self.assertEqual(len(exits(Graph(raw,pc),pc)),4)
        with self.assertRaises(ValueError):
            exits(Graph(raw[:-1],pc),pc)
        with self.assertRaises(ValueError):
            exits(Graph(raw[:8]+raw[12:16]+raw[12:],pc),pc)

class ReadOnly(unittest.TestCase):
    def test_search_is_literal_and_payload_damage_is_reported(self):
        import sqlite3
        import tempfile
        from tools.pe_catalog import inspect,schema,store
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"temporary.sqlite"
            with sqlite3.connect(path) as db:
                schema(db)
                db.execute("INSERT INTO meta VALUES(?)",('{"profile":"fixture","total_payloads":1}',))
                db.execute("CREATE TABLE transfer(start INTEGER,kind TEXT,field_offset INTEGER,slot INTEGER,runs INTEGER)")
                store(db,"fixture",1024,1028,4,"review","My_label",b"{/* WARNING */}")
            db.close()
            before=path.read_bytes()
            self.assertEqual(inspect(path,query="MY_")["matches"][0]["address"],"00000400")
            self.assertEqual(inspect(path,query="%")["matches"],[])
            self.assertEqual(inspect(path,1024)["items"][0]["state"],"review")
            self.assertEqual(inspect(path)["total_payloads"],1)
            self.assertEqual(path.read_bytes(),before)
            with sqlite3.connect(path) as db:
                db.execute("UPDATE item SET text=x'00'")
            db.close()
            with self.assertRaises(ValueError):
                inspect(path)

class EntryProof(unittest.TestCase):
    def test_tables_between_code_spans_do_not_make_both_owners_contested(self):
        import sqlite3
        from tools.pe_catalog import schema,conflicts
        with sqlite3.connect(":memory:") as db:
            schema(db)
            db.execute("INSERT INTO intervals VALUES(8,12,'conflict')")
            db.executemany("INSERT INTO code_span VALUES(?,?,?)",[(1,1,8),(1,12,16)])
            self.assertEqual(conflicts(db,"islands",1,16),[])
            self.assertEqual(conflicts(db,"extra",8,16),[(8,12)])

    def test_mask_must_dominate_every_path(self):
        from tools.pe_paths import masks
        from iced_x86 import Decoder
        for seq,expected in (("85c0 7501 90 83e203",3),("85c0 7503 83e203",0xffffffff),
                             ("83e203 b601",0xffffffff),("ba03000000 23d1",3)):
            code=bytes.fromhex(seq+" ff249580000000")
            ops={op.ip:op for op in Decoder(32,code,ip=0)}
            states=masks(ops,0,{len(code)-7:()})
            self.assertEqual(states[len(code)-7],expected)

    def test_non_contiguous_runs_keep_single_byte_holes(self):
        from tools.pe_paths import pieces
        self.assertEqual(pieces({16:3,12:3,21:1,19:2}),[(12,15),(16,22)])
        with self.assertRaises(ValueError):
            pieces({2:3,4:2})

class Symbolic(unittest.TestCase):
    def test_strict_overlap_excludes_only_short_lengths(self):
        from tools.pe_bounds import prove
        from iced_x86 import Decoder
        # eax = ecx + esi, require edi>esi, edi<eax, ecx<4
        raw=bytes.fromhex("8bc1 03c6 3bfe 7604 3bf8 7201 c3 83f904 7201 c3 ff248d00010000")
        ops={op.ip:op for op in Decoder(32,raw,ip=0)}
        jump=len(raw)-7
        targets={jump:(12,12,12,12)}
        indices={jump:range(4)}
        blocked=prove(ops,0,targets,indices,{(jump,0),(jump,1)})
        self.assertEqual(len(blocked),2)
        with self.assertRaisesRegex(ValueError,"feasible"):
            prove(ops,0,targets,indices,{(jump,2)})
        with self.assertRaisesRegex(ValueError,"outside"):
            prove(ops,0,{jump:(12,12,12)},{jump:range(3)},set())

class References(unittest.TestCase):
    def test_decoy_immediate_and_real_short_conditional_branch(self):
        from tools.pe_entries import incoming
        from tools.pe_regions import Graph
        # The immediate contains e8 + 5. The conditional jump goes to offset 11.
        raw=bytes.fromhex("b8e8050000 00c0 7502 c3 40 c3")
        result=incoming(Graph(raw,0x400000),[(0x400000,0x40000a)],[(0x40000a,0x40000a,0x40000c)])
        self.assertIn((0x400007,0x40000b,"interior"),result)
        self.assertIn((0x400001,0x40000b,"embedded"),result)
        annotated=incoming(Graph(raw,0x400000),[(0x400000,0x40000a)],
                           [(0x40000a,0x40000a,0x40000c)],{0x400007})
        self.assertIn((0x400007,0x40000b,"local_table_boundary"),annotated)

class ReceiverOrigins(unittest.TestCase):
    def follow(self,raw):
        from tools.pe_regions import Graph
        from tools.pe_receivers import trace
        code=bytes.fromhex(raw)
        return trace(Graph(code,4096),4096,4096+len(code),4096+len(code)-3)

    def test_equal_and_different_field_sources_at_join(self):
        same=self.follow("85d2 7405 8b4108 eb03 8b4108 ff6010")
        self.assertEqual((same["kind"],same["base"],same["fields"],same["offset"]),
                         ("memory","ecx",[8],16))
        self.assertEqual(len(same["writes"]),2)
        different=self.follow("85d2 7405 8b4108 eb03 8b410c ff6010")
        self.assertEqual(different["kind"],"ambiguous")

    def test_partial_register_call_and_indirect_base_are_distinct(self):
        self.assertEqual(self.follow("8b01 b400 ff6010")["kind"],"unknown")
        self.assertEqual(self.follow("8b01 e800000000 ff6010")["kind"],"unknown")
        seq=self.follow("8b4904 8bd1 8b02 ff6010")
        self.assertEqual((seq["base"],seq["fields"]),("ecx",[4,0]))
        self.assertEqual(self.follow("8b01 eb03 8b4104 ff6010")["fields"],[0])
        self.assertEqual(self.follow("ebfe ff6010")["kind"],"unreached")

    def test_loop_is_finite_and_derived_addresses_are_never_concrete(self):
        item=self.follow("8b01 85d2 75fc ff6010")
        self.assertEqual((item["kind"],item["fields"]),("memory",[0]))
        self.assertFalse(item["target_known"])
        self.assertNotEqual(self.follow("8b00 85d2 75fa ff6010")["kind"],"memory")

    def test_external_owner_requires_a_chain_of_direct_jumps(self):
        from tools.pe_regions import Graph
        from tools.pe_receivers import from_owner
        plan={0:(2,),2:(7,)}
        for prefix in ("eb00","ebfe","7400","eb01"):
            graph=Graph(bytes.fromhex(prefix+" 8b01 ff6010"),0)
            if prefix=="eb00":
                result=from_owner(graph,plan,0,4)
                self.assertEqual((result["owner"],result["entry"],result["fields"]),(0,2,[0]))
            else:
                with self.assertRaises(ValueError):
                    from_owner(graph,plan,0,4)

    def test_isolated_final_jump_rejects_an_indirect_call(self):
        from tools.pe_receivers import check_operand
        from tools.pe_regions import Graph
        self.assertEqual(check_operand(Graph(bytes.fromhex("ff6110"),256),256),2)
        for raw in ("ff5110","ff6103","ffe1","ffa1fcffffff"):
            with self.assertRaises(ValueError):
                check_operand(Graph(bytes.fromhex(raw),256),256)
