"""Follow the remaining indexed sites reported by the original passes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import struct
import sys

from iced_x86 import FlowControl as Flow, Register as R
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_PROT_READ, UC_PROT_EXEC
from unicorn import x86_const as x86
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.pe_regions import inputs, independent, check_regions
from tools.pe_plan import DIGESTS, require
from tools.pe_sweep import lines
from tools.pe_switches import additional
from tools.pe_results import read_private
from tools.pe_selections import REGISTERS, compare, generate


def exits(g,pc):
    """Four observed slots. No inference about unobserved values of the register."""
    op = g.at(pc)
    table = op.memory_displacement
    require(op.flow_control==Flow.INDIRECT_BRANCH and not op.memory_base and
            op.memory_index_scale==4 and R.EAX<=op.memory_index<=R.EDI and
            op.len==7 and g.code[pc-g.lo:pc-g.lo+2]==b"\xff\x24" and
            pc+7<=table<pc+4096 and table+16<=g.lo+len(g.code),"not a local jump")
    t = struct.unpack_from("<4I",g.code,table-g.lo)
    require(t[0]==table+16 and t[-1]<table+256 and t[-1]<g.lo+len(g.code) and
            all(a<b for a,b in zip(t,t[1:])),"nonconsecutive landing groups")
    result = []
    vm = Uc(UC_ARCH_X86,UC_MODE_32)
    base = pc&~4095
    vm.mem_map(base,((t[-1]+4096)&~4095)-base,UC_PROT_READ|UC_PROT_EXEC)
    vm.mem_write(pc,g.code[pc-g.lo:pc-g.lo+7])
    vm.mem_write(table,g.code[table-g.lo:table-g.lo+16])
    for dest in t:
        vm.mem_write(dest,b"\xcc")
    for i,dest in enumerate(t):
        limit = t[i+1] if i<3 else min(dest+128,g.lo+len(g.code))
        body = g.visit(dest,limit,False)
        require(body.returns==1 and all(g.at(p).flow_control in (Flow.RETURN,Flow.NEXT)
                                       for p in body.sizes),"nonlocal exit")
        vm.reg_write(REGISTERS[op.memory_index-R.EAX],i)
        vm.emu_start(pc,dest,count=1,timeout=200000)
        require(vm.reg_read(x86.UC_X86_REG_EIP)==dest,"unexpected case")
        result.append(body)
    return result


def analyze(db,g):
    g.jumps.update((d.jump,d) for d in additional(g.code,g.lo))
    bodies,linked,guarded = {},{},[]
    rows = db.execute("SELECT pc FROM site WHERE category='indexed' ORDER BY pc")
    for pc, in rows:
        if pc in g.jumps:
            guarded.append(g.jumps[pc])
        else:
            group = exits(g,pc)
            linked[pc] = [body.start for body in group]
            for body in group:
                bodies[body.start] = body
    require(bodies and guarded,"unexpected warning inventory")
    return bodies,linked,guarded


def run(profile,image,folder,database,output,check=None):
    g,_ = inputs(profile,image,folder)
    db = sqlite3.connect(database.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    try:
        db.execute("PRAGMA trusted_schema = OFF")
        require(json.loads(db.execute("SELECT report FROM meta").fetchone()[0])["profile"]==profile,
                "catalog edition mismatch")
        bodies,linked,guards = analyze(db,g)
    finally:
        db.close()
    cpp = generate(guards)
    report = compare(g,guards,cpp)
    data = lines(bodies)
    if check is None:
        for t in bodies.values():
            independent(g.code[t.start-g.lo:t.end-g.lo],t)
        with output.open("xb") as file:
            file.write(data)
        with output.with_suffix(output.suffix+".cpp").open("x") as file:
            file.write(cpp)
    else:
        require(read_private(output,1<<20)==data and
                read_private(output.with_suffix(output.suffix+".cpp"),1<<20)==cpp.encode(),
                "changed exits")
    print(json.dumps(dict(profile=profile,guarded=report,partial_sites=len(linked),
        partial_selections=4*len(linked),short_bodies=len(bodies),
        plan_sha256=sha256(data).hexdigest(),
        review=check_regions(bodies,check) if check else None)))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=DIGESTS)
    for k in ("image","folder","database","output"):
        parser.add_argument(k,type=Path)
    parser.add_argument("--check",type=Path)
    run(**vars(parser.parse_args()))
