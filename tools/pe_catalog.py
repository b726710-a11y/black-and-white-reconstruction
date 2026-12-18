"""Private, read-only after creation. Study hypotheses, never build from pseudocode."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
import os

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.pe_plan import DIGESTS, require, verified
from tools.pe_results import audit, read_private
from tools.pe_initializers import compose, render
from tools.pe_results import lower_pair


def schema(db):
    db.executescript("""
    CREATE TABLE meta(report TEXT NOT NULL);
    CREATE TABLE item(layer TEXT, start INTEGER, stop INTEGER, decoded INTEGER, state TEXT,
                      label TEXT, issues TEXT, digest TEXT, text BLOB, PRIMARY KEY(layer,start));
    CREATE TABLE mapped(start INTEGER PRIMARY KEY, stop INTEGER, kind TEXT, label TEXT,
                        flow TEXT, reached INTEGER, imported TEXT);
    CREATE TABLE dispute(start INTEGER PRIMARY KEY, reason TEXT, alternative INTEGER);
    CREATE TABLE intervals(start INTEGER PRIMARY KEY, stop INTEGER, kind TEXT);
    CREATE TABLE code_span(owner INTEGER, start INTEGER, stop INTEGER, PRIMARY KEY(owner,start));
    CREATE TABLE dispatch(layer TEXT, start INTEGER, jump INTEGER, site INTEGER,
                          slot INTEGER, destination INTEGER, PRIMARY KEY(layer,jump,slot));
    CREATE INDEX per_address ON item(start);
    """)


def flags(text):
    tags = {"dispatch":b"Could not recover","globals":b"overlap smaller symbols",
            "halt":b"halt_baddata","unreachable":b"unreachable block",
            "register":b"unaff_", "stack":b"in_stack_", "warning":b"WARNING"}
    return ",".join(k for k,v in tags.items() if v in text)


def validate(text,state,issues,digest):
    require(state in ("emitted","review","effects") and b"{" in text and
            flags(text)==issues and (state!="emitted" or not issues) and
            sha256(text).hexdigest()==digest,"changed artifact or warning")


def store(db,layer,a,z,decoded,state,label,text,digest=None):
    digest = digest or sha256(text).hexdigest()
    issues = flags(text)
    validate(text,state,issues,digest)
    require(a<z and decoded>0,"invalid item interval")
    db.execute("INSERT INTO item VALUES(?,?,?,?,?,?,?,?,?)",
               (layer,a,z,decoded,state,label,issues,digest,text))


def verify_payloads(db):
    count = 0
    for row in db.execute("SELECT text,state,issues,digest FROM item"):
        validate(*row)
        count += 1
    return count


def partition(code,lo,mapped,extras):
    """Measure assignment outside the old map once, preserving that map's precedence."""
    from tools.pe_regions import padding
    tags = ["unclassified","mapped","conflict"]
    mask = bytearray(len(code))
    for a,z,why in extras:
        require(lo<=a<z<=lo+len(code),"candidate outside section")
        if why not in tags:
            tags.append(why)
        tag = tags.index(why)
        for i in range(a-lo,z-lo):
            mask[i] = tag if mask[i] in (0,tag) else 2
    for a,z in mapped:
        require(lo<=a<z<=lo+len(code),"old range outside section")
        mask[a-lo:z-lo] = b"\1"*(z-a)
    import re
    result = []
    for m in re.finditer(rb"(.)\1*",mask,re.S):
        a,z = m.span()
        why = tags[mask[a]]
        if not mask[a] and padding(code[a:z]):
            why = "filler-pattern"
        result.append((a+lo,z+lo,why))
    require(sum(z-a for a,z,_ in result)==len(code),"text accounting mismatch")
    return result


def ingest(db,folder,layer,spans):
    count = 0
    for line in read_private(folder/"index.tsv",32<<20).decode().splitlines():
        key,state,n,digest,note = line.split("\t",4)
        if state not in ("emitted","review"):
            continue
        a = int(key,16)
        require(key==f"{a:08x}" and a in spans and (not note or state=="review"),
                "unexpected key or missing review")
        z,label = spans[a]
        text = read_private(folder/key[:5]/(key+".c"),8<<20)
        store(db,layer,a,z,int(n),state,label,text,digest)
        count += 1
    return count

def conflicts(db,layer,a,z):
    if layer=="islands":
        return list(db.execute("""SELECT h.start,h.stop FROM intervals h JOIN code_span c
            ON c.start<h.stop AND c.stop>h.start WHERE h.kind='conflict' AND c.owner=?""",(a,)))
    return list(db.execute("""SELECT start,stop FROM intervals
                WHERE kind='conflict' AND start<? AND stop>?""",(z,a)))


def populate(db,profile,image,folder,runs,triaged,with_exits,with_paths):
    from tools.pe_regions import inputs, recover, check_regions
    from tools.pe_imports import slots, forward
    from tools.pe_sweep import discover, lines
    from tools.pe_frontier import follow
    from tools.pe_switches import trials
    from tools.pe_triage import triage
    from tools.pe_forwards import classify, index_sites
    from tools.pe_exits import analyze
    with_exits = with_exits or with_paths
    original = profile,image,folder
    report = audit(*original)
    raw = verified(image,12<<20,DIGESTS[profile][0])
    imports = slots(raw)
    graph,plan = inputs(*original)
    owners,links = recover(*original)
    extra,kinds,flow,_,gaps = discover(*original,owners)
    chain,tags,rest = follow(graph,plan,gaps)
    guards = trials(graph,plan,rest,owners|extra|chain)
    report["imports"] = len(imports)
    report["imports_forwarded"] = 0
    for a,(z,k,name) in plan.items():
        dest = forward(graph.code[a-graph.lo:a-graph.lo+6],imports) if z-a>=6 else None
        report["imports_forwarded"] += int(bool(dest))
        db.execute("INSERT INTO mapped VALUES(?,?,?,?,?,?,?)",(a,z,k,name,*flow[a],dest))
    for a,(kind,b) in links.items():
        db.execute("INSERT INTO dispute VALUES(?,?,?)",(a,kind,b))
    # Historical labels are hypotheses. Use the same keys as the verified passes.
    spans = {a:(z,name) for a,(z,_,name) in plan.items()}
    old = sum(ingest(db,folder/run,"original",spans) for run in
              ("analysis","second","normalized","extended"))
    require(old==report["pseudocode"],"incorrect original count")
    missing = set(plan)-{a for a, in db.execute("SELECT start FROM item")}-set(links)
    require(len(missing)==2 and all(plan[a][2].startswith("_$E_") for a in missing),
            "unaccounted original rows")
    ops = lower_pair(raw,{k:(k,plan[k][0]) for k in missing},missing)
    cpp = render(compose(ops[1:]))[0].encode()
    machine = json.loads(read_private(runs/f"machine-{profile}.json",16384))
    require(machine["profile"]==profile and machine["matching_runs"]==10 and
            machine["compiled_source_sha256"]==sha256(cpp).hexdigest(),"different effects study")
    for a in sorted(missing):
        z = plan[a][0]
        store(db,"effects",a,z,z-a,"effects",spans[a][1],cpp)
    report["layers"] = {}
    ranges = []
    def add_layer(layer,filename,bodies,labels):
        require(read_private(runs/f"{profile}.{filename}",8<<20)==lines(bodies),"stale plan")
        directory = runs/f"{profile}.{layer}"
        review = check_regions(bodies,directory)
        ranges.extend((t.start,t.end,"candidate") for t in bodies.values())
        mapping = {a:(t.end,labels.get(a,layer)) for a,t in bodies.items()}
        count = ingest(db,directory,layer,mapping)
        require(count==len(bodies),"incomplete candidate catalog")
        report["layers"][layer] = dict(total=count,review=review,
                                        instructions=sum(len(t.sizes) for t in bodies.values()))
        for body in bodies.values():
            for d in body.tables:
                targets = [d.targets[n] for n in d.indices] if d.indices else d.targets
                for i,dest in enumerate((d.default,*targets),-1):
                    db.execute("INSERT INTO dispatch VALUES(?,?,?,?,?,?)",
                               (layer,body.start,d.jump,d.table,i,dest))
                ranges.append((d.table,d.end,"table"))
    add_layer("owners","regions",owners,{})
    add_layer("extra","sweep",extra,kinds)
    add_layer("chain","frontier",chain,tags)
    add_layer("guards","switches",guards,{})
    report["transfers"] = classify(db,graph,imports)
    report["sites"] = index_sites(db,graph,imports)
    # Table ranges need evidence from a complete local body. Other pattern
    # matches remain unclassified in the final totals.
    pieces = partition(graph.code,graph.lo,[(a,z) for a,(z,_,_) in plan.items()],ranges)
    db.executemany("INSERT INTO intervals VALUES(?,?,?)",pieces)
    if triaged or with_exits:
        splits,reasons,counts = triage(db,graph,plan,raw)
        add_layer("splits","triage",splits,{})
        report["halt_evidence"] = dict(counts)
        for a,(why,p,z) in sorted(reasons.items()):
            db.execute("INSERT INTO dispute VALUES(?,?,?)",(a,why,p))
            if why=="record-array":
                ranges.append((a,z,why))
            elif why=="dispatch-data":
                ranges.append((a,z,"table"))
        if with_exits:
            short,linked,bounded = analyze(db,graph)
            add_layer("returns","exits",short,{})
            db.execute("""CREATE TABLE exit_slot(pc INTEGER, slot INTEGER, destination INTEGER,
                        PRIMARY KEY(pc,slot))""")
            for pc,targets in linked.items():
                addr = graph.at(pc).memory_displacement
                ranges.append((addr,addr+16,"table"))
                db.executemany("INSERT INTO exit_slot VALUES(?,?,?)",
                               [(pc,i,p) for i,p in enumerate(targets)])
            for t in bounded:
                # Keep these separately observed guards apart from whole-body results.
                ranges.append((t.table,t.end,"table"))
                values = [t.targets[k] for k in t.indices] if t.indices else t.targets
                db.executemany("INSERT INTO exit_slot VALUES(?,?,?)",
                               [(t.jump,i,p) for i,p in enumerate((t.default,*values),-1)])
            report["indexed_sites"] = dict(guarded=len(bounded),four_observed=len(linked))
        if with_paths:
            from tools.pe_paths import roots, trace, row
            from tools.pe_results import check_pass
            listing,spans,sizes = "",{},{}
            instructions = 0
            for entry,members in sorted(roots(db,graph).items()):
                ops,targets,tables,blocks,indexed,_ = trace(graph,entry,set(members.values()))
                require(members.keys()<=set(indexed),"uncovered preceding warning")
                listing += row(entry,targets,blocks)
                spans[entry] = (blocks[-1][1],"discontinuous")
                sizes[f"{entry:08x}"] = sum(z-a for a,z in blocks)
                instructions += len(ops)
                db.executemany("INSERT INTO code_span VALUES(?,?,?)",
                               [(entry,a,z) for a,z in blocks])
                ranges.extend((a,z,"candidate") for a,z in blocks)
                ranges.extend((a,a+n,"table") for a,n in tables.items())
            require(read_private(runs/f"{profile}.paths",65536)==listing.encode(),
                    "inconsistent discontinuous plan")
            directory = runs/f"{profile}.islands"
            index = check_pass(directory,set(sizes))
            require(all(n==sizes[k] and state in ("review","emitted")
                        for k,(state,n) in index.items()),"incomplete coverage")
            report["layers"]["islands"] = dict(total=ingest(db,directory,"islands",spans),
                review=sum(state=="review" for state,_ in index.values()),instructions=instructions)
        pieces = partition(graph.code,graph.lo,[(a,z) for a,(z,_,_) in plan.items()],ranges)
        db.execute("DELETE FROM intervals")
        db.executemany("INSERT INTO intervals VALUES(?,?,?)",pieces)
    report["text"] = dict(db.execute("SELECT kind, SUM(stop-start) FROM intervals GROUP BY kind"))
    contenders = db.execute("""SELECT DISTINCT i.layer,i.start,i.stop FROM intervals h JOIN item i
        ON i.start<h.stop AND i.stop>h.start WHERE h.kind='conflict'
        AND i.layer NOT IN ('original','effects')""")
    report["contested_outputs"] = sum(bool(conflicts(db,*x)) for x in contenders)
    require(sum(report["text"].values())-report["text"]["mapped"]==report["outside_intervals"],
            "unaccounted bytes outside map")
    report["original_review_causes"] = dict(Counter(
        issue for row, in db.execute("SELECT issues FROM item WHERE layer='original' AND state='review'")
        for issue in (row or "pass-note").split(",")))
    report["imports_with_dispatch_warning"] = db.execute("""
        SELECT COUNT(*) FROM mapped JOIN item USING(start) WHERE imported IS NOT NULL
        AND layer='original' AND issues LIKE '%dispatch%'""").fetchone()[0]
    report["total_payloads"] = old+len(missing)+sum(x["total"] for x in report["layers"].values())
    db.execute("INSERT INTO meta VALUES(?)",(json.dumps(report,sort_keys=True),))
    return report


def create(target,profile,image,folder,runs,triaged,with_exits,with_paths):
    repo = Path(__file__).resolve().parents[1]
    require(not target.resolve().is_relative_to(repo) and target.parent.stat().st_mode&0o077==0,
            "use a private directory outside the repository")
    os.umask(0o077)
    temp = target.with_name(target.name+".partial")
    require(not target.exists(),"output exists")
    temp.touch(mode=0o600,exist_ok=False)
    try:
        db = sqlite3.connect(temp)
        try:
            schema(db)
            with db:
                report = populate(db,profile,image,folder,runs,triaged,with_exits,with_paths)
                require(verify_payloads(db)==report["total_payloads"],"incorrect payload count")
        finally:
            db.close()
        os.link(temp,target)
    finally:
        temp.unlink()
    return report


def inspect(path,address=None,query=None):
    db = sqlite3.connect(path.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    try:
        db.execute("PRAGMA trusted_schema = OFF")
        db.execute("PRAGMA query_only = ON")
        report = json.loads(db.execute("SELECT report FROM meta").fetchone()[0])
        if query is not None:
            require(1<=len(query)<=256,"give a short search string")
            rows = db.execute("""SELECT start,layer,label,state,issues FROM item
                WHERE instr(lower(label),lower(?)) OR instr(issues,lower(?))
                ORDER BY start,layer LIMIT 51""",(query,query))
            found = [dict(address=f"{a:08x}",layer=l,label=s,state=v,issues=w)
                     for a,l,s,v,w in rows]
            return dict(profile=report["profile"],matches=found[:50],more=len(found)>50)
        if address is None:
            require(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)],"damaged database")
            require(verify_payloads(db)==report["total_payloads"],"changed payload count")
            return report
        rows = list(db.execute("""SELECT layer,start,stop,state,label,text,issues,digest FROM item
            WHERE start<=? AND stop>? ORDER BY layer,start""",(address,address)))
        link = db.execute("SELECT reason,alternative FROM dispute WHERE start=?",(address,)).fetchone()
        if link and link[0] in ("instruction","table","inside-instruction"):
            rows.extend(db.execute("""SELECT layer,start,stop,state,label,text,issues,digest FROM item
                 WHERE layer IN ('owners','splits') AND start=? AND stop<=?""",(link[1],address)))
        result = []
        for layer,a,z,state,label,text,issues,digest in rows:
            if layer=="islands" and not db.execute("""SELECT 1 FROM code_span
                  WHERE owner=? AND start<=? AND stop>?""",(a,address,address)).fetchone():
                continue
            validate(text,state,issues,digest)
            result.append(dict(layer=layer,start=hex(a),stop=hex(z),state=state,label=label,
                               issues=issues,conflicting_intervals=conflicts(db,layer,a,z),sha256=digest,
                               payload=text.decode()))
        require(result,"no item for this address")
        transfer = db.execute("SELECT kind,field_offset,slot,runs FROM transfer WHERE start=?",
                              (address,)).fetchone()
        return dict(profile=report["profile"],dispute=link,transfer=transfer,items=result)
    finally:
        db.close()


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    opts = parser.add_subparsers(dest="action",required=True)
    make = opts.add_parser("create")
    make.add_argument("profile",choices=DIGESTS)
    make.add_argument("--triaged",action="store_true")
    make.add_argument("--with-exits",action="store_true")
    make.add_argument("--with-paths",action="store_true")
    for k in ("image","folder","runs","database"):
        make.add_argument(k,type=Path)
    read = opts.add_parser("verify")
    read.add_argument("database",type=Path)
    show = opts.add_parser("show")
    show.add_argument("database",type=Path)
    show.add_argument("address",type=lambda s:int(s,16))
    find = opts.add_parser("find")
    find.add_argument("database",type=Path)
    find.add_argument("query")
    args = parser.parse_args()
    if args.action=="create":
        create(args.database,args.profile,args.image,args.folder,args.runs,args.triaged,
               args.with_exits,args.with_paths)
    print(json.dumps(inspect(args.database,getattr(args,"address",None),
                             getattr(args,"query",None)),indent=2))
