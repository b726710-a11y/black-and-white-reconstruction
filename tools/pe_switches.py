"""Check computed branches with an intervening register move, store or push."""
import sys
from pathlib import Path
import re
import struct
from iced_x86 import (Decoder, InstructionInfoFactory, Mnemonic as M, OpAccess, OpKind,
                      Register as R, RegisterExt, MemorySize)
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.pe_evidence import Dispatch


def additional(code,lo):
    info = InstructionInfoFactory()
    read = (OpAccess.READ,OpAccess.COND_READ)
    for m in re.finditer(rb"\xff\x24[\x85\x8d\x95\x9d\xad\xb5\xbd](....)",code,re.S):
        jump = lo+m.start()
        table = int.from_bytes(m[1],"little")
        if not lo+m.end()<table<lo+len(code):
            continue
        selected = R.EAX+(code[m.start()+2]-0x85)//8
        matches = []
        for off in range(max(0,m.start()-48),m.start()-2):
            if code[off] not in (0x83,0x81,0x3d):
                continue
            ops = list(Decoder(32,code[off:m.start()],ip=lo+off))
            cmp = ops[0]
            key = cmp.op0_register
            if (cmp.mnemonic!=M.CMP or not R.EAX<=key<=R.EDI or key==R.ESP or
                    cmp.op1_kind not in (OpKind.IMMEDIATE8TO32,OpKind.IMMEDIATE32)):
                continue
            cases = cmp.immediate(1)+1
            if not 1<=cases<=256:
                continue
            guard = next((i for i,op in enumerate(ops) if op.mnemonic==M.JA),None)
            if guard is None:
                continue
            default = ops[guard].near_branch_target
            if not lo+m.end()<=default<table:
                continue
            # A partial write aliases the whole 32-bit operand. No arithmetic,
            # implicit condition code changes or unrecognized flow can intervene.
            if any(op.mnemonic not in (M.PUSH,M.MOV,M.LEA) or op.rflags_modified or
                   any(reg.access not in read and RegisterExt.full_register32(reg.register)==key
                       for reg in info.info(op).used_registers()) for op in ops[1:guard]):
                continue
            tail = ops[guard+1:]
            indices = b""
            slots = cases
            if not tail:
                if key!=selected:
                    continue
            else:
                op = tail[-1]
                if (op.op1_kind!=OpKind.MEMORY or op.memory_base!=key or op.memory_index!=R.NONE
                        or op.memory_segment!=R.DS or op.memory_displ_size!=4):
                    continue
                if len(tail)==2:
                    clear = tail[0]
                    if (clear.mnemonic!=M.XOR or clear.op0_register!=selected or
                            clear.op1_register!=selected or selected==key or selected>R.EBX or
                            op.mnemonic!=M.MOV or op.op0_register!=R.AL+selected-R.EAX):
                        continue
                elif (len(tail)!=1 or op.mnemonic!=M.MOVZX or op.op0_register!=selected or
                      op.memory_size!=MemorySize.UINT8):
                    continue
                mapping = op.memory_displacement
                if not table<mapping<=lo+len(code)-cases or (mapping-table)%4:
                    continue
                slots = (mapping-table)//4
                indices = code[mapping-lo:mapping-lo+cases]
                if slots>cases or set(indices)!=set(range(slots)):
                    continue
            if table+4*slots>lo+len(code):
                continue
            targets = struct.unpack_from(f"<{slots}I",code,table-lo)
            if all(lo+m.end()<=p<table for p in targets):
                matches.append(Dispatch(lo+off,jump,table,default,targets,indices))
        if len(matches)==1:
            yield matches[0]

def trials(graph,plan,gaps,reserved):
    """Run only on candidates with a checked contiguous body and proven local edges."""
    from bisect import bisect_right
    starts = sorted(plan)
    graph.jumps.update((d.jump,d) for d in additional(graph.code,graph.lo))
    ranges = set()
    for jump in graph.jumps:
        i = bisect_right(starts,jump)
        if i:
            z = starts[i] if i<len(starts) else graph.lo+len(graph.code)
            ranges.add((starts[i-1],z))
    for a,z,why in gaps:
        if why=="unclassified" and z-a>12:
            while a<z and graph.code[a-graph.lo] in (144,204):
                a += 1
            if a<z and a%16==0:
                ranges.add((a,z))
    used = bytearray(len(graph.code))
    def mark(b):
        used[b.start-graph.lo:b.end-graph.lo] = b"\1"*(b.end-b.start)
    for b in reserved.values():
        mark(b)
    bodies = {}
    for a,z in sorted(ranges):
        try:
            t = graph.visit(a,z,False,plan)
        except ValueError:
            continue
        if not t.tables or any(used[a-graph.lo:t.end-graph.lo]):
            continue
        mark(t)
        bodies[a] = t
    return bodies


if __name__=="__main__":
    import argparse
    import json
    from hashlib import sha256
    from tools.pe_regions import inputs,recover,independent,check_regions
    from tools.pe_sweep import lines,discover
    from tools.pe_frontier import follow
    from tools.pe_plan import DIGESTS,require
    from tools.pe_results import read_private
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=DIGESTS)
    for k in ("image","folder","output"):
        parser.add_argument(k,type=Path)
    parser.add_argument("--check",type=Path)
    args = parser.parse_args()
    original = args.profile,args.image,args.folder
    graph,plan = inputs(*original)
    owners,_ = recover(*original)
    extra,_,_,_,gaps = discover(*original,owners)
    chain,_,rest = follow(graph,plan,gaps)
    bodies = trials(graph,plan,rest,owners|extra|chain)
    rows = lines(bodies)
    if args.check is None:
        for t in bodies.values():
            independent(graph.code[t.start-graph.lo:t.end-graph.lo],t)
        with args.output.open("xb") as file:
            file.write(rows)
    else:
        require(read_private(args.output,8<<20)==rows,"stale switches")
    print(json.dumps(dict(profile=args.profile,bodies=len(bodies),unmapped=len(bodies.keys()-plan.keys()),
        confirmed_jumps=sum(len(t.tables) for t in bodies.values()),
        cases=sum(len(s.indices or s.targets) for t in bodies.values() for s in t.tables),
        review=check_regions(bodies,args.check) if args.check else None,
        plan_sha256=sha256(rows).hexdigest(),source_reconstructed=False)))
