"""Verify branch selection only. No case code is mapped or executed."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
import tempfile

from iced_x86 import Decoder, Mnemonic as M, OpKind, Register as R
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_PROT_READ, UC_PROT_WRITE, UC_PROT_EXEC
from unicorn import x86_const as x86

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.pe_plan import DIGESTS, require
from tools.pe_regions import inputs
from tools.pe_switches import additional

REGISTERS = [x86.UC_X86_REG_EAX,x86.UC_X86_REG_ECX,x86.UC_X86_REG_EDX,x86.UC_X86_REG_EBX,
             x86.UC_X86_REG_ESP,x86.UC_X86_REG_EBP,x86.UC_X86_REG_ESI,x86.UC_X86_REG_EDI]


def simulate(graph,t):
    require(graph.jumps.get(t.jump)==t,"unverified jump")
    # Use the exact guard bytes and the original table. The synthetic registers
    # and scratch pages model no game state. No system or library calls exist.
    end = t.jump+7
    require(graph.lo<=t.guard<t.jump<end<=t.default<t.table<t.end<=graph.lo+len(graph.code)
            and t.end-t.guard<=1<<18,"invalid table bounds")
    raw = graph.code[t.guard-graph.lo:end-graph.lo]
    ops = list(Decoder(32,raw,ip=t.guard))
    require(ops[0].mnemonic==M.CMP and ops[-1].mnemonic==M.JMP and ops[-1].ip==t.jump
            and all(op.mnemonic in (M.MOV,M.LEA,M.JA,M.PUSH,M.XOR,M.MOVZX) for op in ops[1:-1])
            and sum(op.mnemonic==M.JA for op in ops)==1,"unchecked instruction sequence")
    key = ops[0].op0_register-R.EAX
    require(0<=key<8 and key!=4,"invalid comparison register")
    vm = Uc(UC_ARCH_X86,UC_MODE_32)
    base = t.guard&~4095
    vm.mem_map(base,((t.end+4095)&~4095)-base,UC_PROT_READ|UC_PROT_EXEC)
    vm.mem_write(t.guard,raw)
    vm.mem_write(t.table,graph.code[t.table-graph.lo:t.end-graph.lo])
    # End translation at each destination. Zeroes beyond a case can otherwise
    # make a decoder read across a page boundary before the instruction limit.
    for dest in set(t.targets):
        require(end<=dest<t.table,"invalid destination")
        vm.mem_write(dest,b"\xcc")
    scratch = 0x30000000
    vm.mem_map(scratch,0x100000,UC_PROT_READ|UC_PROT_WRITE)
    pages = set()
    for op in ops[1:-1]:
        if op.mnemonic==M.JA:
            break
        if (op.op0_kind==OpKind.MEMORY or op.op1_kind==OpKind.MEMORY) and not op.memory_base:
            page = op.memory_displacement&~4095
            require(0x100000<=page<0x10000000 and not op.memory_index,"unexpected scratch address")
            if page not in pages:
                vm.mem_map(page,4096,UC_PROT_READ|UC_PROT_WRITE)
                pages.add(page)
    result = []
    count = len(t.indices or t.targets)
    for selector in (*range(count+1),0xffffffff):
        for i,reg in enumerate(REGISTERS):
            vm.reg_write(reg,selector if i==key else scratch+4096*i+2048)
        vm.reg_write(x86.UC_X86_REG_EFLAGS,2)
        # One compare, its data movement, one JA and at most one indexed jump.
        # The host command also has a fixed timeout covering every comparison.
        vm.emu_start(t.guard,t.default,count=len(ops))
        result.append(vm.reg_read(x86.UC_X86_REG_EIP))
    return result


def generate(tables):
    out = ["#include <cstdint>","#include <cstdio>","using U = std::uint32_t;"]
    for t in tables:
        values = [t.targets[k] for k in t.indices] if t.indices else t.targets
        body = ",".join(f"{p}u" for p in values)
        out.append(f"U select_{t.jump:x}(U key) {{\n  static constexpr U dest[] = {{{body}}};\n"
                   f"  return key < {len(values)}u ? dest[key] : {t.default}u;\n}}")
    out.append("int main(){")
    for t in tables:
        out.append(f"  for(U i=0; i<{len(t.indices or t.targets)+2}u; ++i) {{"
                   f" U v=select_{t.jump:x}(i?i-1:~0u); if(std::fwrite(&v,4,1,stdout)!=1) return 1; }}")
    return "\n".join(out)+"\n}\n"


def compare(graph,tables,cpp):
    with tempfile.TemporaryDirectory() as work:
        source,binary = Path(work)/"cases.cpp",Path(work)/"cases"
        source.write_text(cpp)
        subprocess.run(["g++","-std=c++20","-O0",source,"-o",binary],capture_output=True,
                       check=True,timeout=22)
        compiled = subprocess.run([binary],capture_output=True,check=True,timeout=3).stdout
    expected = []
    for t in tables:
        result = simulate(graph,t)
        expected.extend(result[-1:]+result[:-1])
    require(compiled==struct.pack(f"<{len(expected)}I",*expected),"compiled dispatch differs")
    return dict(sites=len(tables),matches=len(expected),valid_cases=len(expected)-2*len(tables),
                cpp_sha256=sha256(cpp.encode()).hexdigest(),output_sha256=sha256(compiled).hexdigest(),
                case_bodies_executed=False,source_reconstructed=False)


def run(profile,image,folder,database,output):
    graph,_ = inputs(profile,image,folder)
    graph.jumps.update((d.jump,d) for d in additional(graph.code,graph.lo))
    db = sqlite3.connect(database.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    db.execute("PRAGMA trusted_schema = OFF")
    tables = []
    try:
        require(json.loads(db.execute("SELECT report FROM meta").fetchone()[0])["profile"]==profile,
                "catalog edition mismatch")
        for p, in db.execute("SELECT DISTINCT jump FROM dispatch ORDER BY jump"):
            t = graph.jumps[p]
            values = [t.targets[k] for k in t.indices] if t.indices else t.targets
            rows = db.execute("SELECT DISTINCT slot,destination FROM dispatch WHERE jump=? ORDER BY slot",(p,))
            require(list(rows)==list(enumerate((t.default,*values),-1)),"changed catalog table")
            tables.append(t)
    finally:
        db.close()
    require(tables,"no tables")
    cpp = generate(tables)
    stats = compare(graph,tables,cpp)
    with output.open("x") as dest:
        dest.write(cpp)
    print(json.dumps(dict(profile=profile,**stats)))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=DIGESTS)
    for k in ("image","folder","database","output"):
        parser.add_argument(k,type=Path)
    run(**vars(parser.parse_args()))
