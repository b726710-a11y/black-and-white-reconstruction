"""Build a disjoint supplemental plan. Earlier results and input labels stay intact."""
import argparse
from collections import Counter
import json
from hashlib import sha256
from pathlib import Path
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.pe_regions import inputs, padding, recover, independent, check_pass
from tools.pe_plan import DIGESTS, require, verified
from tools.pe_results import read_private


def sweep(graph,plan,owners,pointers=()):
    lo,raw = graph.lo,graph.code
    hi = lo+len(raw)
    starts = sorted(plan)
    added, kinds, records = {},{},{}
    coverage = bytearray(len(raw))
    claimed = bytearray(len(raw))
    for a,(end,_,_) in plan.items():
        coverage[a-lo:end-lo] = b"\1"*(end-a)
    def mark(a,z,tag):
        require(lo<=a<z<=hi,"range outside text")
        claimed[a-lo:z-lo] = bytes([tag])*(z-a)
    def clear(a,z):
        return not any(claimed[a-lo:z-lo])
    for body in owners.values():
        mark(body.start,body.end,1)
    for t in graph.jumps.values():
        require(clear(t.table,t.end),"overlapping dispatch")
        mark(t.table,t.end,2)

    def include(body,kind):
        a,end = body.start,body.end
        require(clear(a,end),"conflicting candidate ranges")
        added[a], kinds[a] = body,kind
        mark(a,end,3 if kind=="extension" else 4)

    gaps = []
    calls = set()
    for a,z in zip(starts,starts[1:]+[hi]):
        q = plan[a][0]
        if q<z:
            gaps.append((q,z))
        try:
            body = graph.visit(a,z,False)
        except ValueError as ex:
            records[a] = (str(ex),0)
            continue
        end = body.end
        calls.update(body.calls)
        state = ("exact" if end==q else "overrun" if end>q else
                 "padding" if padding(raw[end-lo:q-lo]) else "dispatch" if body.tables else "other tail")
        records[a] = (state,end)
        if end>q and clear(a,end):
            include(body,"extension")
    # Proposals start after the previous range, recognized padding or a known
    # table. Never slide one byte through an undecoded region until it looks valid.
    for p,z in gaps:
        while p<z:
            if claimed[p-lo] or raw[p-lo] in (144,204):
                p += 1
                continue
            if p%16 and p not in calls and p not in pointers:
                break
            try:
                body = graph.visit(p,z,False)
            except ValueError:
                break
            if not clear(p,body.end):
                break
            include(body,"gap")
            p = body.end

    counts = Counter()
    for tag in range(5):
        counts[tag] = sum(v==tag and coverage[i]==0 for i,v in enumerate(claimed))
    # Preserve all the unknown spans, including filler. Do not infer their role.
    other = []
    i = 0
    while i<len(raw):
        if coverage[i] or claimed[i]:
            i += 1
            continue
        j = i+1
        while j<len(raw) and not (coverage[j] or claimed[j]):
            j += 1
        other.append((lo+i,lo+j,"filler-pattern" if padding(raw[i:j]) else "unclassified"))
        i=j
    require(counts[0]==sum(b-a for a,b,_ in other) and
            sum(counts.values())==coverage.count(0),"inconsistent text partition")
    return added,kinds,records,counts,other


def discover(profile,image,folder,owners):
    graph,plan = inputs(profile,image,folder)
    raw = verified(image,12<<20,DIGESTS[profile][0])
    pointers = {p for p, in struct.iter_unpack("<I",raw[:len(raw)&~3])
                if graph.lo<=p<graph.lo+len(graph.code)}
    return sweep(graph,plan,owners,pointers)


def lines(bodies):
    return "".join(bodies[k].row() for k in sorted(bodies)).encode()


def run(profile,image,folder,output,check=None):
    owners,_ = recover(profile,image,folder)
    bodies,kinds,states,counts,other = discover(profile,image,folder,owners)
    plan = lines(bodies)
    if check is None:
        graph,_ = inputs(profile,image,folder)
        for t in bodies.values():
            independent(graph.code[t.start-graph.lo:t.end-graph.lo],t)
        with output.open("xb") as file:
            file.write(plan)
        with output.with_suffix(output.suffix+".unclassified").open("x") as file:
            for a,z,why in other:
                file.write(f"{a:08x}\t{z:08x}\t{why}\n")
    else:
        require(read_private(output,8<<20)==plan,"stale plan")
    results = Counter()
    if check is not None:
        for key,(status,n) in check_pass(check,{f"{p:08x}" for p in bodies}).items():
            b = bodies[int(key,16)]
            require(status not in ("emitted","review") or n==b.end-b.start,
                    "incomplete region")
            results[status]+=1
    print(json.dumps(dict(profile=profile,proposals=Counter(kinds.values()),
        instructions=sum(len(t.sizes) for t in bodies.values()),results=results,
        bounded_flow=Counter(x for x,_ in states.values()),
        outside_intervals=dict(zip(("remaining","owners","tables","extensions","gap_bodies"),
                                    (counts[k] for k in range(5)))),
        filler_pattern=sum(z-a for a,z,why in other if why=="filler-pattern"),
        plan_sha256=sha256(plan).hexdigest(),source_reconstructed=False)))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=DIGESTS)
    for k in ("image","folder","output"):
        parser.add_argument(k,type=Path)
    parser.add_argument("--check",type=Path)
    run(**vars(parser.parse_args()))
