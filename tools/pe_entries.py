"""Look for static, direct entries into the studied code intervals on pinned images."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sqlite3
import struct
import sys
from iced_x86 import FlowControl as Flow

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.pe_regions import inputs
from tools.pe_switches import additional
from tools.pe_plan import DIGESTS, require, verified


def attribution(g,ranges,pc):
    """Use only instructions reached from a nominated start within its own bounds."""
    status = set()
    for a,z in ranges:
        if not a<=pc<z:
            continue
        seen,todo = set(),[a]
        while todo:
            p = todo.pop()
            if p in seen or not a<=p<z:
                continue
            seen.add(p)
            op = g.at(p)
            if op.is_invalid or op.next_ip>z:
                continue
            if p<=pc<op.next_ip:
                status.add("boundary" if pc==p else "embedded")
            fc = op.flow_control
            if fc in (Flow.CONDITIONAL_BRANCH,Flow.UNCONDITIONAL_BRANCH):
                todo.append(op.near_branch_target)
            if fc==Flow.INDIRECT_BRANCH and p in g.jumps:
                todo.extend(g.jumps[p].targets)
            if fc in (Flow.NEXT,Flow.CALL,Flow.INDIRECT_CALL,Flow.CONDITIONAL_BRANCH):
                todo.append(op.next_ip)
    return "boundary" if "boundary" in status else "embedded" if status else "unresolved"


def incoming(g,ranges,blocks,local_tables=None):
    inside = {p:a for a,x,z in blocks for p in range(x,z)}
    owners = set(inside.values())
    result = []
    # PE32 near/short transfers. The instruction must also be reachable. We do
    # not infer a runtime destination for indirect calls or encoded pointers.
    candidates = rb"(?=[\xe8\xe9\xeb\x70-\x7f\xe0-\xe3]|\x0f[\x80-\x8f])"
    for m in re.finditer(candidates,g.code):
        pc = g.lo+m.start()
        op = g.at(pc)
        if op.is_invalid or op.flow_control not in (Flow.CALL,Flow.UNCONDITIONAL_BRANCH,
                                                     Flow.CONDITIONAL_BRANCH):
            continue
        dest = op.near_branch_target
        if dest not in inside or inside.get(pc)==inside[dest]:
            continue
        label = attribution(g,ranges,pc)
        if local_tables and pc in local_tables:
            label = "local_table_"+label
        elif label=="boundary":
            label = "root" if dest in owners else "interior"
        elif label=="unresolved":
            label = "root_unresolved" if dest in owners else "interior_unresolved"
        result.append((pc,dest,label))
    return result


def study(profile,image,folder,database):
    from tools.pe_paths import roots, trace
    g,plan = inputs(profile,image,folder)
    g.jumps.update((d.jump,d) for d in additional(g.code,g.lo))
    raw = verified(image,12<<20,DIGESTS[profile][0])
    offset = raw.find(g.code)
    require(offset>=0 and raw.find(g.code,offset+1)<0,"ambiguous text region")
    db = sqlite3.connect(database.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    try:
        db.execute("PRAGMA trusted_schema = OFF")
        require(json.loads(db.execute("SELECT report FROM meta").fetchone()[0])["profile"]==profile,
                "catalog edition mismatch")
        blocks = list(db.execute("SELECT owner,start,stop FROM code_span"))
        require(len(blocks)==42,"missing code spans")
        local_tables = set()
        for a,members in roots(db,g).items():
            _,_,tables,spans,_,_ = trace(g,a,set(members.values()))
            require(sorted(spans)==sorted((x,z) for owner,x,z in blocks if owner==a),
                    "inconsistent entry evidence")
            local_tables.update(p for x,n in tables.items() for p in range(x,x+n))
        ranges = [(a,z) for a,(z,_,_) in plan.items()]
        ranges.extend(db.execute("SELECT start,stop FROM item WHERE layer NOT IN ('original','islands')"))
    finally:
        db.close()
    branches = incoming(g,ranges,blocks,local_tables)
    inside = {p:a for a,x,z in blocks for p in range(x,z)}
    limits = {a:max(z for owner,_,z in blocks if a==owner) for a,_,_ in blocks}
    words = Counter()
    for i,(value,) in enumerate(struct.iter_unpack("<I",raw[:len(raw)&~3])):
        if value not in inside or value in limits:
            continue
        p = g.lo+i*4-offset
        if inside[value]<=p<limits[inside[value]]:
            words["local"] += 1
        elif (g.lo<=p<g.lo+len(g.code) and attribution(g,ranges,p)=="boundary"
              and g.at(p).flow_control in (Flow.CALL,Flow.UNCONDITIONAL_BRANCH)
              and g.at(p).len==5):
            words["instruction_bytes"] += 1
        else:
            words["unknown"] += 1
    return dict(profile=profile,branch_candidates=Counter(k for _,_,k in branches),
                interior_address_words=words,indirect_entries_excluded=False)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=DIGESTS)
    for k in ("image","folder","database"):
        parser.add_argument(k,type=Path)
    print(json.dumps(study(**vars(parser.parse_args()))))
