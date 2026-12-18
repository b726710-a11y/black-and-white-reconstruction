"""Trace separated code islands and test a candidate byte-copy interpretation privately."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sqlite3
import struct
import sys
from iced_x86 import (FlowControl as Flow, Register as R, RegisterExt, OpAccess,
                      OpKind, Mnemonic as M, InstructionInfoFactory)
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.pe_regions import inputs, Body, independent
from tools.pe_results import read_private, check_pass
from tools.pe_plan import DIGESTS, require


def pieces(sizes):
    out = []
    for p,n in sorted(sizes.items()):
        require(n>0 and (not out or p>=out[-1][1]),"overlap in instruction map")
        if out and p==out[-1][1]:
            out[-1] = (out[-1][0],p+n)
        else:
            out.append((p,p+n))
    return out


def edges(op,targets):
    flow = op.flow_control
    if flow==Flow.RETURN:
        return ()
    if flow==Flow.INDIRECT_BRANCH:
        return targets[op.ip]
    if flow==Flow.CONDITIONAL_BRANCH:
        return op.next_ip,op.near_branch_target
    if flow==Flow.UNCONDITIONAL_BRANCH:
        return (op.near_branch_target,)
    require(flow==Flow.NEXT,"unsupported transfer")
    return (op.next_ip,)


def masks(ops,start,targets):
    """Bitwise upper bound for EDX, including partial-register aliases.

    Join by union. An unknown write invalidates a prior bound. A register AND
    cannot set a zero bit. No assumption is made about the caller's registers.
    """
    top = 0xffffffff
    info = InstructionInfoFactory()
    states = {start:top}
    todo = [start]
    while todo:
        p = todo.pop()
        op = ops[p]
        bits = states[p]
        writes = [r for r in info.info(op).used_registers()
                  if r.access not in (OpAccess.READ,OpAccess.COND_READ) and
                  RegisterExt.full_register32(r.register)==R.EDX]
        if writes:
            if op.op0_register==R.EDX and op.mnemonic==M.AND:
                if op.op1_kind in (OpKind.IMMEDIATE32,OpKind.IMMEDIATE8TO32):
                    bits &= op.immediate(1)
            elif op.op0_register==R.EDX and op.mnemonic==M.MOV and op.op1_kind==OpKind.IMMEDIATE32:
                bits = op.immediate(1)
            else:
                bits = top
        for dest in edges(op,targets):
            require(dest in ops,"absent branch target")
            merged = bits|states.get(dest,0)
            if states.get(dest)!=merged:
                states[dest] = merged
                todo.append(dest)
    return states


def trace(g,start,four):
    """Keep the other indirect edges explicit hypotheses in this family."""
    todo,ops,targets,tables,domains = [start],{},{},{},{}
    limit = min(max(four)+128,g.lo+len(g.code))
    require(g.lo<=start<min(four)<max(four)<limit<=start+2048,"invalid function limits")
    while todo:
        p = todo.pop()
        if p in ops:
            continue
        require(start<=p<limit,"jump beyond studied routine")
        op = g.at(p)
        require(not op.is_invalid and op.next_ip<=limit,"invalid instruction")
        ops[p] = op
        if op.flow_control==Flow.INDIRECT_BRANCH:
            x = op.memory_displacement
            require(not op.memory_base and op.memory_index_scale==4 and op.len==7 and
                    op.memory_index in (R.EAX,R.ECX,R.EDX),"unknown indexed branch")
            if x in four:
                indices = range(4)
            elif x-16 in four and op.memory_index==R.ECX:
                indices = range(-4,0)
            elif op.memory_index==R.EAX:
                indices = range(1,4)
            elif op.memory_index==R.ECX:
                previous = g.code[p-g.lo-2:p-g.lo]
                indices = range(-7,1) if previous==b"\xf7\xd9" else range(8)
            else:
                raise ValueError("unrecognized table")
            base = x+4*min(indices)
            require(start<=base<base+4*len(indices)<=limit,"table outside routine")
            values = struct.unpack_from(f"<{len(indices)}I",g.code,base-g.lo)
            require(len(set(values))==len(indices),"ambiguous table targets")
            tables[base] = 4*len(indices)
            targets[p] = values
            domains[p] = indices
        todo.extend(edges(op,targets))
    blocks = pieces({p:op.len for p,op in ops.items()})
    require(sum(tables.values())==120 and len(tables)==6 and len(targets)==16,
            "changed table layout")
    for a,z in blocks:
        sizes = {p:op.len for p,op in ops.items() if a<=p<z}
        independent(g.code[a-g.lo:z-g.lo],Body(a,z,sizes,0,[],set()))
    require(not set(ops).intersection(tables),"table at instruction")
    pieces({**tables,**{p:op.len for p,op in ops.items()}})
    possible = masks(ops,start,targets)
    indexed = [p for p in targets if ops[p].memory_index==R.EDX]
    require(indexed and all(possible[p]<=3 for p in indexed),"possible jump outside four slots")
    return ops,targets,tables,blocks,indexed,domains


def row(start,targets,blocks):
    parts = ["parts:"+",".join(f"{p:08x}-{q:08x}" for p,q in blocks)]
    for p,values in sorted(targets.items()):
        parts.append(f"{p:08x}:"+",".join(f"{v:08x}" for v in values))
    return f"{start:08x}\t{blocks[-1][1]:08x}\tregion\t"+"|".join(parts)+"\n"


def roots(db,g):
    grouped = {}
    for pc, in db.execute("""SELECT DISTINCT pc FROM exit_slot
            WHERE pc NOT IN (SELECT pc FROM exit_slot WHERE slot=-1) ORDER BY pc"""):
        addr = g.at(pc).memory_displacement
        k = addr-g.lo
        off = g.code.rfind(bytes.fromhex("55 8b ec 57 56"),max(0,k-1200),k)
        require(off>=0,"missing candidate prologue")
        grouped.setdefault(g.lo+off,{})[pc] = addr
    require(len(grouped)==2,"unknown number of copy candidates")
    return grouped

def observe(g,start,ops,targets,tables,blocks):
    """Only these checked, call-free, pinned bodies. Synthetic data, no PE loader."""
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_PROT_READ, UC_PROT_WRITE, UC_PROT_EXEC, UC_HOOK_CODE
    from unicorn import x86_const as x86
    from tools.pe_selections import REGISTERS
    allowed = {M.PUSH,M.MOV,M.ADD,M.AND,M.CMP,M.JB,M.JBE,M.TEST,M.JNE,M.SHR,M.MOVSD,
               M.JMP,M.SUB,M.LEA,M.LEAVE,M.RET,M.POP,M.NEG,M.STD,M.CLD,M.DEC,M.INC}
    require(all(op.mnemonic in allowed for op in ops.values()),"unexpected instruction family")
    vm = Uc(UC_ARCH_X86,UC_MODE_32)
    base = start&~4095
    vm.mem_map(base,((blocks[-1][1]+4095)&~4095)-base,UC_PROT_READ|UC_PROT_EXEC)
    for p,z in blocks:
        vm.mem_write(p,g.code[p-g.lo:z-g.lo])
    for p,n in tables.items():
        vm.mem_write(p,g.code[p-g.lo:p-g.lo+n])
    data,sp,stop = 0x21000000,0x31000800,0x41000000
    vm.mem_map(data,4096,UC_PROT_READ|UC_PROT_WRITE)
    vm.mem_map(sp-2048,4096,UC_PROT_READ|UC_PROT_WRITE)
    seen = set()
    invalid = []
    def transfer(vm,p,size,unused):
        op = ops[p]
        index = vm.reg_read(REGISTERS[op.memory_index-R.EAX])
        ptr = (op.memory_displacement+index*4)&0xffffffff
        if not any(k<=ptr<k+n for k,n in tables.items()):
            invalid.append(p)
            vm.emu_stop()
            return
        dest = int.from_bytes(vm.mem_read(ptr,4),"little")
        if dest not in targets[p]:
            invalid.append(p)
            vm.emu_stop()
        seen.add((p,dest))

    for p in targets:
        vm.hook_add(UC_HOOK_CODE,transfer,begin=p,end=p)
    total = 0
    for length in (*range(41),63,64,65,129):
        for align in range(4):
            for delta in (-160,-8,-3,-2,-1,0,1,2,3,8,160):
                src = 512+align
                dest = src+delta
                value = bytes((i*37+(i>>8)+length)&255 for i in range(1024))
                expected = value[:dest]+value[src:src+length]+value[dest+length:]
                vm.mem_write(data,value)
                vm.mem_write(sp,struct.pack("<4I",stop,data+dest,data+src,length))
                for i,reg in enumerate(REGISTERS):
                    vm.reg_write(reg,(i+1)*0x1010101)
                vm.reg_write(x86.UC_X86_REG_EFLAGS,2)
                vm.reg_write(x86.UC_X86_REG_ESP,sp)
                vm.emu_start(start,stop,count=300)
                require(not invalid and vm.reg_read(x86.UC_X86_REG_EIP)==stop and
                        vm.reg_read(x86.UC_X86_REG_ESP)==sp+4 and
                        not vm.reg_read(x86.UC_X86_REG_EFLAGS)&0x400 and
                        vm.reg_read(x86.UC_X86_REG_EAX)==data+dest,"unexpected copy exit")
                require(vm.mem_read(data,1024)==expected,"synthetic memory mismatch")
                total += 1
    return total,seen


def run(profile,image,folder,database,output,check=None):
    from tools.pe_bounds import prove
    g,_ = inputs(profile,image,folder)
    db = sqlite3.connect(database.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    try:
        db.execute("PRAGMA trusted_schema = OFF")
        require(json.loads(db.execute("SELECT report FROM meta").fetchone()[0])["profile"]==profile,
                "wrong profile")
        grouped = roots(db,g)
    finally:
        db.close()
    listing,inventory = "",{}
    results = Counter()
    for start,members in sorted(grouped.items()):
        ops,targets,tables,blocks,indexed,domains = trace(g,start,set(members.values()))
        require(members.keys()<=set(indexed),"entry omits a reported site")
        listing += row(start,targets,blocks)
        size = sum(z-p for p,z in blocks)
        inventory[f"{start:08x}"] = size
        n,seen = observe(g,start,ops,targets,tables,blocks)
        unseen = {(pc,i) for pc,values in targets.items()
                  for i,addr in enumerate(values) if (pc,addr) not in seen}
        blocked = prove(ops,start,targets,domains,unseen)
        results["excluded_from_entry"] += len(blocked)
        results.update(dict(checks=n,edges_seen=len(seen),edges=sum(map(len,targets.values())),
                           sites_seen=len({p for p,_ in seen}),sites=len(targets),
                           bodies=1,blocks=len(blocks),instructions=len(ops),decoded=size,
                           bounded_sites=len(indexed),reported_sites=len(members)))
    if check is not None:
        require(read_private(output,65536)==listing.encode(),"changed code islands")
        for key,(state,n) in check_pass(check,set(inventory)).items():
            require(n==inventory[key] and state in ("review","emitted"),"incomplete island coverage")
            results[state] += 1
    else:
        with output.open("x") as file:
            file.write(listing)
    print(json.dumps(dict(profile=profile,**results,scope="only paths from checked entries",
                          full_equivalence=False)))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=DIGESTS)
    for key in ("image","folder","database","output"):
        parser.add_argument(key,type=Path)
    parser.add_argument("--check",type=Path)
    run(**vars(parser.parse_args()))
