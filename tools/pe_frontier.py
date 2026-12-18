"""Trace additional runs after proven returns, aligned calls and split instructions."""
import argparse
from bisect import bisect_left
from collections import Counter
import json
from hashlib import sha256
from pathlib import Path
import sys

from iced_x86 import FlowControl as Flow

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.pe_regions import inputs, padding, recover, independent, check_regions
from tools.pe_plan import DIGESTS, require
from tools.pe_results import read_private
from tools.pe_sweep import discover, lines


def follow(graph,plan,gaps):
    """Continue at proven boundaries. Keep adjacent-call hypotheses separate."""
    lo,raw = graph.lo,graph.code
    starts = sorted(plan)
    out, tags, remaining = {}, {}, []
    def visit(a,z):
        return graph.visit(a,min(a+65536,z),False,plan)

    def store(body,kind):
        require(not out or body.start>=out[next(reversed(out))].end,"overlapping frontier")
        out[body.start],tags[body.start] = body,kind

    def add(a,z):
        if a<z:
            label = "filler-pattern" if padding(raw[a-lo:z-lo]) else "unclassified"
            remaining.append((a,z,label))

    for i,(first,z,kind) in enumerate(gaps):
        p = max(first,out[next(reversed(out))].end) if out else first
        mark = p
        while p<z and kind!="filler-pattern":
            if raw[p-lo] in (144,204):
                p += 1
                continue
            if p%16:
                op = graph.at(p)
                if op.flow_control in (Flow.CALL,Flow.INDIRECT_CALL) and op.next_ip%16==0:
                    p = op.next_ip
                    continue
                break
            try:
                body = visit(p,z)
                label = "return" if body.returns else "mapped-tail"
            except ValueError:
                # A non-boundary inside a multi-byte instruction can split an
                # entire sequence. Require a second gap directly after that row.
                j = bisect_left(starts,z)
                if (i+1>=len(gaps) or j>=len(starts) or starts[j]!=z or
                        plan[z][0]!=gaps[i+1][0] or z%16==0):
                    break
                try:
                    body = visit(p,gaps[i+1][1])
                except ValueError:
                    break
                if body.end<=plan[z][0] or z in body.sizes or not body.returns:
                    break
                label = "crossing"
            add(mark,p)
            store(body,label)
            p = mark = body.end
        add(mark,z)
    return out,tags,remaining


def run(profile,image,folder,output,check=None):
    owners,_ = recover(profile,image,folder)
    *_,gaps = discover(profile,image,folder,owners)
    graph,plan = inputs(profile,image,folder)
    bodies,tags,rest = follow(graph,plan,gaps)
    rows = lines(bodies)
    if check is None:
        for t in bodies.values():
            independent(graph.code[t.start-graph.lo:t.end-graph.lo],t)
        with output.open("xb") as file:
            file.write(rows)
        with output.with_suffix(output.suffix+".unclassified").open("x") as file:
            for a,z,why in rest:
                file.write(f"{a:08x}\t{z:08x}\t{why}\n")
    else:
        require(read_private(output,8<<20)==rows,"stale plan")
    print(json.dumps(dict(profile=profile,proposals=Counter(tags.values()),
        instructions=sum(len(t.sizes) for t in bodies.values()),
        review=check_regions(bodies,check) if check is not None else None,
        additional_bytes_outside_map=sum(z-a for a,z,_ in gaps)-sum(z-a for a,z,_ in rest),
        remaining=sum(z-a for a,z,_ in rest),
        filler_pattern=sum(z-a for a,z,why in rest if why=="filler-pattern"),
        plan_sha256=sha256(rows).hexdigest(),source_reconstructed=False)))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=DIGESTS)
    for k in ("image","folder","output"):
        parser.add_argument(k,type=Path)
    parser.add_argument("--check",type=Path)
    run(**vars(parser.parse_args()))
