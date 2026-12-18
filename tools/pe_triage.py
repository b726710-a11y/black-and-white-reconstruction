"""Recheck Ghidra halt markers and non-aligned starts. Never suppress the original."""
import argparse
from bisect import bisect_right
from collections import Counter
import json
from pathlib import Path
import re
import sqlite3
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.pe_regions import inputs, independent, check_regions
from tools.pe_plan import DIGESTS, require, verified
from tools.pe_sweep import lines
from tools.pe_switches import additional
from tools.pe_results import read_private


def records(raw,code,lo,a):
    """Check a unique external descriptor and its complete ordered record array."""
    ref = struct.pack("<I",a)
    i = raw.find(ref)
    if i<20 or raw.find(ref,i+1)>=0:
        return None
    size,stride,flags,total,n = struct.unpack_from("<5I",raw,i-20)
    if size!=24 or stride!=16 or flags not in (1,2) or not 1<=n<=256:
        return None
    if not lo<=a<a+stride*n<=lo+len(code):
        return None
    offsets = [struct.unpack_from("<I",code,a-lo+j*stride+4)[0] for j in range(n)]
    if offsets[0]==0 and offsets==sorted(set(offsets)) and offsets[-1]<total:
        return a+stride*n
    return None


def lookup(code,lo,a,z):
    """Evidence for a scaled-index branch, not proof of every possible index."""
    if z-a not in (12,32) or not lo<=a<z<=lo+len(code):
        return None
    t = struct.unpack_from("<%dI"%((z-a)//4),code,a-lo)
    if t[0]!=z or t[-1]>=min(z+512,lo+len(code)) or any(x>=y for x,y in zip(t,t[1:])):
        return None
    # Some routines dispatch using indices 1..3 or 0..-7.
    if len(t)==3:
        pattern = rb"\x83\xe0\x03[\x03\x2b]\xc8\xff\x24\x85"
        base = a-4
    else:
        pattern = rb"\xf7\xd9\xff\x24\x8d"
        base = z-4
    matches = list(re.finditer(pattern+re.escape(struct.pack("<I",base)),
                               code[max(0,a-lo-512):a-lo]))
    if len(matches)==1:
        return max(lo,a-512)+matches[0].end()-7
    return None


def triage(db,graph,plan,raw):
    starts = sorted(plan)
    lo,code = graph.lo,graph.code
    graph.jumps.update((d.jump,d) for d in additional(code,lo))
    proposals, reasons = {}, {}
    points = set()
    for x,y in db.execute("SELECT start,stop FROM intervals WHERE kind='unclassified' AND stop-start>15"):
        while x<y and code[x-lo] in (144,204):
            x += 1
        if x<y and x%16==0:
            points.add(x)
    for p in sorted(points):
        i = bisect_right(starts,p)
        if i==len(starts) or starts[i]%16==0:
            continue
        z = min(lo+len(code),p+16384,starts[i+8] if i+8<len(starts) else lo+len(code))
        try:
            t = graph.visit(p,z,False,plan)
        except ValueError:
            continue
        if not t.returns or (proposals and p<proposals[next(reversed(proposals))].end):
            continue
        for a in starts[i:i+8]:
            if a<t.end and a not in t.sizes:
                proposals[p] = t
                reasons[a] = ("inside-instruction",p,t.end)
    halted = dict(db.execute("""SELECT start,stop FROM item
                             WHERE layer='original' AND issues LIKE '%halt%'"""))
    for a,z in halted.items():
        end = records(raw,code,lo,a)
        if plan[a][1]=="inferred" and z-a>=4:
            # An inferred end can cover the first case as well as the table.
            first = struct.unpack_from("<I",code,a-lo)[0]
            if a<first<z:
                z = first
        jump = lookup(code,lo,a,z)
        if end:
            reasons[a] = ("record-array",a,end)
        elif jump is not None:
            reasons[a] = ("dispatch-data",jump,z)
    return proposals,reasons,Counter(reasons.get(a,("unexplained",))[0] for a in halted)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=DIGESTS)
    for k in ("image","folder","database","output"):
        parser.add_argument(k,type=Path)
    parser.add_argument("--check",type=Path)
    args = parser.parse_args()
    graph,plan = inputs(args.profile,args.image,args.folder)
    raw = verified(args.image,12<<20,DIGESTS[args.profile][0])
    db = sqlite3.connect(args.database.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    try:
        db.execute("PRAGMA trusted_schema = OFF")
        report = json.loads(db.execute("SELECT report FROM meta").fetchone()[0])
        require(report["profile"]==args.profile and "splits" not in report["layers"],
                "need the initial catalog of this profile")
        proposals,reasons,counts = triage(db,graph,plan,raw)
    finally:
        db.close()
    data = lines(proposals)
    if args.check is None:
        for t in proposals.values():
            independent(graph.code[t.start-graph.lo:t.end-graph.lo],t)
        with args.output.open("xb") as file:
            file.write(data)
    else:
        require(read_private(args.output,8<<20)==data,"changed split plan")
    print(json.dumps(dict(profile=args.profile,bodies=len(proposals),halt_evidence=counts,
        evidence=Counter(x[0] for x in reasons.values()),
        review=check_regions(proposals,args.check) if args.check else None)))
