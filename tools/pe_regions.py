"""Recheck contested entry points against complete local control flow, offline."""
import argparse
from bisect import bisect_right
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

from iced_x86 import Decoder, FlowControl as Flow

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.pe_plan import DIGESTS, intervals, require, text_range, verified
from tools.pe_evidence import dispatches, evidence
from tools.pe_results import read_private, check_pass


@dataclass
class Body:
    start: int
    end: int
    sizes: dict
    returns: int
    tables: list
    calls: set

    def row(self):
        edges = [f"{block.jump:08x}:"+",".join(f"{p:08x}" for p in sorted(set(block.targets)))
                 for block in self.tables]
        return f"{self.start:08x}\t{self.end:08x}\tregion\t" + "|".join(["body"]+edges) + "\n"


def padding(buf):
    return re.fullmatch(rb"(?:\x90|\xcc|\x8b\xff)*",buf) is not None


class Graph:
    def __init__(self,code,lo):
        self.code, self.lo = code, lo
        self.decoder = Decoder(32,code,ip=lo)
        self.jumps = {d.jump:d for d in dispatches(code,lo)}

    def at(self,p):
        self.decoder.position = p-self.lo
        self.decoder.ip = p
        return self.decoder.decode()

    def visit(self,start,limit,check_tail=True,exits=()):
        """One bounded routine. Calls fall through. Never guess unresolved jumps."""
        require(self.lo<=start<limit<=self.lo+len(self.code) and limit-start<=65536,
                "invalid range")
        todo, sizes, tables, calls = [start], {}, [], set()
        returns = tails = 0
        while todo:
            p = todo.pop()
            if p in sizes:
                continue
            require(start<=p<limit,"edge outside range")
            op = self.at(p)
            require(not op.is_invalid and op.next_ip<=limit,"invalid or truncated instruction")
            sizes[p] = op.len
            flow = op.flow_control
            if flow==Flow.RETURN:
                returns += 1
                continue
            if flow==Flow.INDIRECT_BRANCH:
                require(p in self.jumps,"unknown indirect jump")
                block = self.jumps[p]
                tables.append(block)
                todo.extend(block.targets)
                continue
            if flow in (Flow.CONDITIONAL_BRANCH,Flow.UNCONDITIONAL_BRANCH):
                if (flow==Flow.UNCONDITIONAL_BRANCH and op.near_branch_target in exits
                        and not start<=op.near_branch_target<limit):
                    tails += 1
                    continue
                todo.append(op.near_branch_target)
                if flow==Flow.UNCONDITIONAL_BRANCH:
                    continue
            elif flow==Flow.CALL:
                calls.add(op.near_branch_target)
            else:
                require(flow in (Flow.NEXT,Flow.INDIRECT_CALL),"unsupported flow")
            todo.append(op.next_ip)
        require(returns+tails>0,"no return")
        end = start
        for p in sorted(sizes):
            require(p==end,"overlap or hole in decoded bytes")
            end += sizes[p]
        if check_tail:
            require(padding(self.code[end-self.lo:limit-self.lo]),"unexplained tail bytes")
        for block in tables:
            require(block.table>=end and block.guard in sizes and block.default in sizes,
                    "unverified switch bounds")
            p = block.guard
            guards = []
            while p<block.jump:
                require(p in sizes,"missing guard instruction")
                op = self.at(p)
                if op.flow_control==Flow.CONDITIONAL_BRANCH:
                    guards.append(op.near_branch_target)
                p += sizes[p]
            require(p==block.jump and guards==[block.default],"unverified switch guard")
            for other in tables:
                require(not any(block.guard<q<=block.jump for q in other.targets),
                        "case bypasses switch guard")
            for q in sizes:
                op = self.at(q)
                if op.flow_control in (Flow.CONDITIONAL_BRANCH,Flow.UNCONDITIONAL_BRANCH):
                    require(not block.guard<op.near_branch_target<=block.jump,
                            "branch bypasses switch guard")
        return Body(start,end,sizes,returns,tables,calls)


def objdump_sizes(raw,start):
    with tempfile.TemporaryDirectory() as work:
        path = Path(work)/"interval.bin"
        path.write_bytes(raw)
        out = subprocess.run(["objdump","-D","-z","-b","binary","-m","i386","-w",path],
                             check=True,capture_output=True,timeout=4)
    sizes = {}
    for line in out.stdout.splitlines():
        m = re.match(rb"^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} )+)\s*\t(.+)$",line)
        if m:
            require(b"(bad)" not in m[3] and b".byte" not in m[3],"unrecognized instruction")
            sizes[start+int(m[1],16)] = len(m[2].split())
    return sizes


def independent(raw,body):
    """Second decoder must agree at every instruction boundary."""
    require(len(raw)==body.end-body.start,"wrong verification length")
    sizes = objdump_sizes(raw,body.start)
    for p,n in list(sizes.items()):
        if n==body.sizes.get(p):
            continue
        # GNU objdump groups WAIT prefixes with FNINIT as FINIT. Re-disassemble
        # every byte of this specific prefix sequence and FNINIT separately.
        offset = p-body.start
        data = raw[offset:offset+n]
        if re.fullmatch(rb"\x9b{1,2}\xdb\xe3",data):
            del sizes[p]
            for i in range(n-2):
                sizes.update(objdump_sizes(data[i:i+1],p+i))
            sizes.update(objdump_sizes(data[-2:],p+n-2))
    require(sizes==body.sizes,"decoder disagreement")


def inputs(profile,image,folder):
    raw = verified(image,12<<20,DIGESTS[profile][0])
    lo,hi = text_range(raw)
    symbols = verified(folder/"symbols.txt",32<<20,DIGESTS[profile][1]).decode()
    pe = struct.unpack_from("<I",raw,60)[0]
    start = pe+24+struct.unpack_from("<H",raw,pe+20)[0]
    sec = next(p for p in range(start,start+40*struct.unpack_from("<H",raw,pe+6)[0],40)
               if raw[p:p+8].rstrip(b"\0")==b".text")
    off = struct.unpack_from("<I",raw,sec+20)[0]
    return Graph(raw[off:off+hi-lo],lo), {a:(b,k,s) for a,b,k,s in intervals(symbols,lo,hi)}

def recover(profile,image,folder):
    evidence(profile,image,folder)
    graph,plan = inputs(profile,image,folder)
    starts = sorted(plan)
    candidates = {int(r[:8],16):int(r[9:17],16) for r in
                  read_private(folder/"candidate.tsv",8192).decode().splitlines()}
    result = {}
    for run,name in (("normalized","remaining"),("extended","extended")):
        selected = {r[:8] for r in read_private(folder/(name+".tsv"),8192).decode().splitlines()}
        result.update(check_pass(folder/run,selected))
    disputed = {int(k,16) for k,(state,_) in result.items()
                if state=="failed" and not plan[int(k,16)][2].startswith("_$E_")}
    bodies, links = {}, {}
    def add(a,z):
        body = graph.visit(a,z)
        independent(graph.code[a-graph.lo:body.end-graph.lo],body)
        require(all(body.end<=b.start or b.end<=a for b in bodies.values()),"overlapping owners")
        bodies[a] = body
        return body

    tables = sorted(graph.jumps.values(),key=lambda d:d.table)
    for p in sorted(disputed):
        end = plan[p][0]
        matches = [i for i,t in enumerate(tables) if t.table<=p<t.end]
        if not matches:
            choices = [a for a,z in candidates.items() if a<p<z==end]
            require(len(choices)==1,"ambiguous alternate entry")
            a, = choices
            body = add(a,end)
            require(p not in body.sizes and p<body.end,"not inside an instruction")
            links[p] = ("instruction",a)
            i = bisect_right(starts,a)
            # A very short prefix can also have been split off the previous body.
            if i>=2 and plan[starts[i-1]][0]==a and plan[starts[i-2]][0]==starts[i-1] and \
                    starts[i-1]-starts[i-2]<5:
                prev = add(starts[i-2],a)
                require(starts[i-1]<prev.end,"missing continuation")
            continue
        i = j = matches[0]
        while i and tables[i-1].end==tables[i].table:
            i -= 1
        while j+1<len(tables) and tables[j].end==tables[j+1].table:
            j += 1
        group = tables[i:j+1]
        guard = min(t.guard for t in group)
        a = starts[bisect_right(starts,guard)-1]
        if plan[a][0]<=guard:
            graph.visit(a,plan[a][0])
            a = plan[a][0]
        body = add(a,group[0].table)
        require(set(group)==set(body.tables),"missing switch edges")
        links[p] = ("table",a)
        # Entirely follow the branches before deciding on the next entry.
        at = group[-1].end
        require(at<=end,"dispatch extends past disputed range")
        while at<end:
            if graph.code[at-graph.lo] in (144,204):
                at += 1
                continue
            require(at in candidates,"unattributed bytes after table")
            at = add(at,graph.visit(at,end,False).end).end
        if end in plan:
            add(end,starts[bisect_right(starts,end)])
    require(len(bodies)==(1 if profile=="bw120" else 8) and links.keys()==disputed,
            "changed recovery inventory")
    return bodies,links


def check_regions(bodies,folder):
    index = check_pass(folder,{f"{p:08x}" for p in bodies})
    for key,(status,size) in index.items():
        b = bodies[int(key,16)]
        require(status in ("emitted","review") and size==b.end-b.start,
                "incomplete region decompilation")
    return sum(s=="review" for s,_ in index.values())


def report(profile,image,folder,dest,check=None):
    bodies,links = recover(profile,image,folder)
    plan = "".join(bodies[a].row() for a in sorted(bodies)).encode()
    if check is None:
        with dest.open("xb") as file:
            file.write(plan)
    else:
        require(read_private(dest,1<<20)==plan,"stale region plan")
    print(json.dumps(dict(profile=profile, disputed=len(links), regions=len(bodies),
        instructions=sum(len(b.sizes) for b in bodies.values()),
        bytes=sum(b.end-b.start for b in bodies.values()),
        tables=sum(len(b.tables) for b in bodies.values()),
        slots=sum(len(t.targets) for b in bodies.values() for t in b.tables),
        cases=sum(len(t.indices or t.targets) for b in bodies.values() for t in b.tables),
        review=check_regions(bodies,check) if check is not None else None,
        plan_sha256=sha256(plan).hexdigest(),changed_symbols=0,source_reconstructed=False)))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=DIGESTS)
    parser.add_argument("image",type=Path)
    parser.add_argument("folder",type=Path)
    parser.add_argument("dest",type=Path)
    parser.add_argument("--check",type=Path)
    report(**vars(parser.parse_args()))
