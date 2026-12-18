"""Trace address calculations for indirect branches in closed, verified PE copies.

Equal load paths establish where a pointer was read. Contents can change between
loads. No vtable, method name or concrete runtime target is inferred.
"""
import argparse
from collections import Counter, defaultdict, deque
import json
from pathlib import Path
import sqlite3
import sys

from iced_x86 import (FlowControl as Flow, InstructionInfoFactory, Mnemonic as M,
                      OpAccess, OpKind, Register as R, RegisterExt)

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.pe_regions import inputs
from tools.pe_switches import additional
from tools.pe_plan import DIGESTS, require

REGS = range(R.EAX,R.EDI+1)
NAMES = ("eax","ecx","edx","ebx","esp","ebp","esi","edi")
UNKNOWN = ("unknown",)
MIXED = ("ambiguous",)


def join(left,right):
    if left==right:
        return left
    if UNKNOWN in (left,right):
        return UNKNOWN
    return MIXED


def transfer(op,state,info):
    after = state.copy()
    # No assumption of an intact calling convention across a foreign call.
    if op.flow_control in (Flow.CALL,Flow.INDIRECT_CALL):
        return {r:(UNKNOWN,frozenset([op.ip])) for r in REGS}
    for reg in info.info(op).used_registers():
        full = RegisterExt.full_register32(reg.register)
        if full in REGS and reg.access not in (OpAccess.READ,OpAccess.COND_READ):
            after[full] = (UNKNOWN,frozenset([op.ip]))
    if op.mnemonic==M.MOV and op.op0_register in REGS:
        r = op.op0_register
        if op.op1_register in REGS:
            after[r] = (state[op.op1_register][0],frozenset([op.ip]))
        elif (op.op1_kind==OpKind.MEMORY and op.memory_base in REGS and
              op.memory_index==R.NONE and op.memory_segment in (R.DS,R.SS)):
            origin = state[op.memory_base][0]
            if origin not in (UNKNOWN,MIXED):
                origin = origin+(op.memory_displacement,) if len(origin)<=8 else UNKNOWN
            after[r] = (origin,frozenset([op.ip]))
    return after


def trace(g,start,end,pc):
    require(g.lo<=start<=pc<end<=g.lo+len(g.code) and end-start<=65536,"invalid site scope")
    jump = g.at(pc)
    require(jump.flow_control==Flow.INDIRECT_BRANCH and jump.memory_base in REGS
            and jump.memory_index==R.NONE and jump.next_ip<=end,"wrong site operand")
    info = InstructionInfoFactory()
    states = {start:{r:((NAMES[r-R.EAX],),frozenset()) for r in REGS}}
    work = deque([start])
    missing = set()
    seen = {}
    visits = 0
    while work:
        visits += 1
        require(visits<=100000,"flow analysis budget")
        p = work.popleft()
        op = g.at(p)
        if op.is_invalid or op.next_ip>end:
            missing.add(p)
            continue
        seen[p] = op.len
        if p==pc:
            continue
        state = transfer(op,states[p],info)
        flow = op.flow_control
        dests = []
        if flow in (Flow.NEXT,Flow.CONDITIONAL_BRANCH,Flow.CALL,Flow.INDIRECT_CALL):
            dests.append(op.next_ip)
        if flow in (Flow.CONDITIONAL_BRANCH,Flow.UNCONDITIONAL_BRANCH):
            dests.append(op.near_branch_target)
        if flow==Flow.INDIRECT_BRANCH and p in g.jumps:
            dests.extend(g.jumps[p].targets)
        if not dests and flow!=Flow.RETURN:
            missing.add(p)
        for q in dests:
            if not start<=q<end:
                missing.add(p)
                continue
            if q in states:
                prior = states[q]
                merged = {r:(join(prior[r][0],state[r][0]),prior[r][1]|state[r][1]) for r in REGS}
                if merged==prior:
                    continue
                states[q] = merged
            else:
                states[q] = state
            work.append(q)
    result = dict(entry=start,site=pc,offset=jump.memory_displacement,
                  incomplete_edges=len(missing),target_known=False)
    if pc not in seen:
        return dict(**result,kind="unreached")
    order = sorted(seen)
    if any(p+seen[p]>q for p,q in zip(order,order[1:])):
        return dict(**result,kind="overlap")
    origin,writes = states[pc][jump.memory_base]
    result["writes"] = sorted(writes)
    if origin in (UNKNOWN,MIXED):
        return dict(**result,kind=origin[0])
    return dict(**result,kind="memory" if len(origin)>1 else "input",
                base=origin[0],fields=list(origin[1:]))


def from_owner(g,plan,entry,pc):
    a = entry
    visited = set()
    while not a<=pc<plan[a][0]:
        require(a not in visited and len(visited)<8,"cyclic or excessive entry forwarding")
        visited.add(a)
        op = g.at(a)
        require(op.flow_control==Flow.UNCONDITIONAL_BRANCH and op.next_ip<=plan[a][0]
                and op.near_branch_target in plan,"unproved external branch owner")
        a = op.near_branch_target
    return dict(trace(g,a,plan[a][0],pc),owner=entry)


def check_operand(g,pc):
    """Test only the final load and transfer. Never map destination code."""
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_PROT_READ, UC_PROT_EXEC
    from unicorn import x86_const
    from tools.pe_selections import REGISTERS
    op = g.at(pc)
    code = g.code[pc-g.lo:op.next_ip-g.lo]
    displacement = op.memory_displacement
    require(op.flow_control==Flow.INDIRECT_BRANCH and op.memory_base in REGS
            and op.memory_base!=R.ESP and op.memory_index==R.NONE and op.memory_segment==R.DS
            and op.len in (2,3,6) and code[0]==255 and code[1]&56==32
            and displacement<4096 and displacement%4==0,"unmodeled branch operand")
    for i in range(2):
        table,dest = 0x30000000+i*8192,0x51000000+i*4096
        vm = Uc(UC_ARCH_X86,UC_MODE_32)
        vm.mem_map(65536,4096,UC_PROT_READ|UC_PROT_EXEC)
        vm.mem_map(table,4096,UC_PROT_READ)
        vm.mem_write(65536,code)
        vm.mem_write(table+displacement,dest.to_bytes(4,"little"))
        vm.reg_write(REGISTERS[op.memory_base-R.EAX],table)
        vm.reg_write(x86_const.UC_X86_REG_ESP,0x70000000)
        vm.emu_start(65536,dest,count=1,timeout=200000)
        require(vm.reg_read(x86_const.UC_X86_REG_EIP)==dest and
                vm.reg_read(x86_const.UC_X86_REG_ESP)==0x70000000,"operand mismatch")
    return 2


def study(profile,image,folder,database,output=None):
    g,plan = inputs(profile,image,folder)
    g.jumps.update((d.jump,d) for d in additional(g.code,g.lo))
    db = sqlite3.connect(database.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    by_site = defaultdict(list)
    try:
        db.execute("PRAGMA trusted_schema = OFF")
        report = json.loads(db.execute("SELECT report FROM meta").fetchone()[0])
        require(report["profile"]==profile and report["image_sha256"]==DIGESTS[profile][0],
                "catalog image mismatch")
        for pc,start in db.execute("""SELECT pc,start FROM site JOIN site_owner USING(pc)
                LEFT JOIN transfer USING(start) WHERE category='object-or-memory'
                AND kind IS NULL ORDER BY pc,start"""):
            require(start in plan,"unknown entry")
            by_site[pc].append(from_owner(g,plan,start,pc))
    finally:
        db.close()
    require(len(by_site)==report["sites"]["outside_short_transfers"]["object-or-memory"],
            "incomplete site inventory")
    counts = Counter()
    checked = 0
    for pc,items in by_site.items():
        checked += check_operand(g,pc)
        sources = {(x["kind"],x.get("base"),tuple(x.get("fields",()))) for x in items}
        counts[items[0]["kind"] if len(sources)==1 else "owner-disagreement"] += 1
    if output is not None:
        require(not output.resolve().is_relative_to(Path(__file__).resolve().parents[1])
                and output.parent.stat().st_mode&0o077==0,"need a private output directory")
        with output.open("x") as stream:
            json.dump(dict(profile=profile,sites=by_site),stream,sort_keys=True)
    return dict(profile=profile,sites=len(by_site),origins=counts,synthetic_transfers=checked,
                incomplete_flow=sum(any(t["incomplete_edges"] for t in items)
                                    for items in by_site.values()),
                runtime_addresses_verified=0)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=DIGESTS)
    for k in ("image","folder","database"):
        parser.add_argument(k,type=Path)
    parser.add_argument("--output",type=Path)
    print(json.dumps(study(**vars(parser.parse_args()))))
