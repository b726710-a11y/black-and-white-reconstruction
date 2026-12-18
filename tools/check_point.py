"""Offline generated tests for CI subtype binding, point lookup and saved flags."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools import point_probe
from tools.check_level import level_bytes
from tools.check_world import editor,landscape,world
from tools.property_probe import bits
from tools.start_events import require
from tools.world_probe import run


def check(engine,root):
    level=root/"nivel cu spații.txt"
    camera=root/"camera.edt"
    ground=root/"teren.lnd"
    table=root/"tipuri fără joc.tsv"
    save=root/"lume de probă.sav"
    camera.write_bytes(editor("ci"))
    ground.write_bytes(landscape())
    cases=[]
    header=world("ci")
    base=b"\r\n".join(level_bytes("ci").splitlines()[:3])+b"\r\n"
    sites=[(2500.+40*(i%8),2450.+40*(i//8)) for i in range(32)]
    original=b"90\tTest Ring\r\n89\tTest Hub\r\n"
    table.write_bytes(original)

    def layout(entries=sites):
        prefix='CREATE_NEW_FEATURE("560,600", "Test Hub", 0, 1000, 0)\r\n'
        prefix+='CREATE_NEW_FEATURE("559,605", "Other", 0, 500, 0)\r\n'
        rows=[f'CREATE_NEW_FEATURE("{x},{z}", "Test Ring", 0, 700, 0)\r\n' for x,z in entries]
        level.write_bytes(base+(prefix+"".join(rows)).encode("ascii"))

    def execute(raw,stop=None,bound=True,auto=False):
        args=["--identify",save] if auto else [table] if bound else []
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,ground,*args,
                  "--session=0000,dialogue,empty-player,no-import,waits",status=3 if stop else 0)
        actual=state["stop"]["reason"] if state["stop"] else None
        require(actual==stop and not state["world_loaded"],f"expected {stop}, observed {actual}")
        cases.append(state)
        return state

    def hub(enable=0,switch=0):
        return (words(switch<<24)+record((560.,600.),0x803,100,enable)+bytes(76-34)+
                words(0xa0000000 | switch<<24))

    def inspect(raw,cause=None,profile="ci",hub_row=None,auto=False):
        save.write_bytes(header+(hub() if hub_row is None else hub_row)+raw)
        before=[p.read_bytes() for p in (table,level,save)]
        proc=subprocess.run([engine,"inspect-features",profile,level,"--identify" if auto else table,save],
                            timeout=6,capture_output=True)
        require(before==[p.read_bytes() for p in (table,level,save)],"inspection changed an input")
        if cause:
            require(proc.returncode==2 and not proc.stdout and cause.encode() in proc.stderr,
                    f"expected {cause}, observed {proc.stderr[:112]!r}")
            cases.append(cause)
        else:
            require(proc.returncode==0,"inspection failed")
            row=json.loads(proc.stdout)
            require(not row["world_loaded"] and not row["executed"],"unexpected execution")
            cases.append(row)
            return row["feature_records"]

    def record(point,tag,ref,enable,height=1.25,other=None):
        x,z=point
        position=words(int(x/10*65536),int(z/10*65536))
        return (position+words(bits(height))+bytes([3,128+64*enable])+words(tag)+
                position+words(bits(height if other is None else other),ref))

    layout()
    points=point_probe.samples(level,table)
    for variant in range(4):
        raw,n=point_probe.program(points,variant)
        state=execute(raw)
        rows=list(range(3,35))
        if variant==0:
            require(state["instructions"]==n+4 and state["valid_reads"]==[1]*32+[0,0] and
                    state["point_rows"]==rows+[0,0] and not state["point_changes"],
                    "incorrect match or missing result")
            execute(raw.replace(words(bits(200.)),words(bits(2400.))),"unverified_feature_extent")
            continue
        if variant!=1:
            rows.reverse()
        writes=[[row,64 if variant==3 else (i&1)<<6] for i,row in enumerate(rows)]
        require(state["instructions"]==n+(0 if variant==1 else 3) and state["point_rows"]==rows and
                state["point_changes"]==[[i,i+1] for i in range(32)]+[[32,0]] and
                state["point_settings"]==writes and state["x_words"]==[bits(sites[r-3][0]) for r in rows],
                "order, handle release, bit or X word mismatch")
        masks=dict(writes)
        records=[record(p,0x802,i+1,masks[i+3]>>6) for i,p in enumerate(sites)]
        expected=[[90,*r] for r in sorted(writes)]
        require(inspect(b"".join(records[::-1]))==[[89,1,0,0]]+expected,"record order changed identity")
    first=records[0]
    rest=b"".join(records[1:])
    for image,error in [
        (rest,"local_coordinates"),(first+first+rest,"local_identity"),
        (rest+first[:-1],"local_record"),(first[:30]+words(2)+rest,"local_identity"),
        (first[:14]+words(0x803)+first[18:]+rest,"local_record"),
        (first[:26]+words(bits(2.))+first[30:]+rest,"local_record"),
        (first[:13]+bytes([0])+first[14:]+rest,"local_record")]:
        inspect(image,error)
    inspect(first+rest,"static_version","bw120")
    inspect(first+rest,"radius_pair",hub_row=words(8<<24)+hub()[4:])
    inspect(first+rest,"radius_pair",hub_row=hub()[:-4]+words(8<<24))
    inspect(first+rest,"radius_pair",hub_row=hub(switch=4))
    inspect(first+rest,"local_coordinates",hub_row=b"")
    inspect(b"","radius_span",hub_row=hub()[:-1])
    for blob,error in [
        (b"","type_stream"),(b"9"*2049,"type_bytes"),(b"90\tTAG\0","type_stream"),
        (b"90 Test Ring","type_line"),(b"09\tTest Ring","type_code"),
        (b"90\t../file","type_label"),(b"90\t absent","type_label"),
        (b"90\tUnknown","type_missing"),(original+b"90\tTest Hub","type_duplicate"),
        (b"90\tTEST HUB\n89\ttest hub","type_duplicate")]:
        table.write_bytes(blob)
        inspect(first+rest,error)
    table.write_bytes(original)
    execute(raw,"feature_types_required",False)
    layout(sites+[(120.,400.)])
    inspect(first+rest,"type_count")
    layout(sites[1:]+sites[-1:])
    execute(raw,"ambiguous_feature")
    layout(sites[1:]+[(sites[-1][0]+2.,sites[-1][1])])
    execute(raw,"unverified_feature_extent")
    layout(sites[:-1])
    execute(raw,"point_missing")
    layout()
    def change(original,after,reason):
        modified=raw.replace(words(*original),words(*after),1)
        require(modified!=raw,"missing synthetic operand")
        execute(modified,reason)
    change((5,1,0,291),(5,1,0,162),"point_setting")
    change((29,1,1,0),(2,1,3,0),"reference_index")
    change((2,1,1,90),(2,1,1,89),"reference_index")
    change((2,1,2,0,3),(2,1,2,bits(1.),3),"reference_index")
    change((2,1,7,bits(55.),26),(2,1,7,bits(56.),26),"point_alias")
    change((2,1,2,bits(sites[-1][0])),(2,1,2,bits(sites[-2][0])),"point_repeated")
    for variant in range(4,8):
        raw,n=point_probe.program(points,variant)
        state=execute(raw)
        enable=int(variant>=6)
        switch=0 if variant&1 else 8
        require(state["instructions"]==n and state["point_rows"]==[1] and
                state["radius_changes"]==[[0,1],[1,0]] and state["radius_switches"]==[[1,switch]] and
                state["point_settings"]==[[1,enable<<6]] and state["x_words"]==[bits(560.)],
                "radius position, paired switch or primary flag")
        require(inspect(first+rest,hub_row=hub(enable,switch))==[[89,1,enable<<6,switch]]+expected,
                "wrong saved radius record")
    execute(raw,"feature_types_required",False)
    change((2,1,2,bits(557.)),(2,1,2,bits(556.)),"radius_unverified")
    change((2,1,2,bits(3.)),(2,1,2,bits(4.)),"radius_scope")
    change((2,1,2,bits(15.)),(2,1,2,bits(16.)),"reference_index")
    change((5,1,0,291),(5,1,0,418),"radius_sequence")
    change((5,1,0,418),(5,1,0,291),"point_setting")
    level.write_bytes(level.read_bytes().replace(b"Other",b"Test Hub"))
    inspect(first+rest,"type_count")
    layout()
    inspect(first+rest,"type_inventory",auto=True)
    entries=[(1350.+i*35,1600.+10*i) for i in range(10)]
    labels=["Test Peg" if i==4 else "Test Post" for i in range(10)]
    table.write_bytes(original+b"43\tTest Peg\n44\ttest post\n")
    level.write_bytes(level.read_bytes()+b"".join(
        f'CREATE_NEW_FEATURE("{x},{z}", "{name}", 0, 1000, 0)\r\n'.encode("ascii")
        for (x,z),name in zip(entries,labels)))
    points=point_probe.samples(level,table)
    def poles(height,second=0.):
        return b"".join(record(pos,0x831 if i==4 else 0x830,200+i,0,height,second)
                        for i,pos in enumerate(entries))
    for variant in range(8,12):
        raw,n=point_probe.program(points,variant)
        state=execute(raw)
        height={10:-2.,11:-8.}.get(variant,0.)
        delta=bits(height)
        order=point_probe.index_order(variant)
        rows=[p[0] for p in point_probe.queries(points,variant)]
        handles=[order.index(i)+1 for i in range(10)]
        slots=[rows[h-1] for h in handles]
        vertical=[[row,delta] for row in slots]
        require(state["point_rows"]==rows and state["instructions"]==n+(223 if height else 2) and
                state["array_changes"]==[[0,i+1] for i in range(10)]+[[h,0] for h in handles] and
                state["offset_reads"]==([[r,0] for r in slots] if height else [])+vertical and
                state["offset_writes"]==(vertical if height else []) and
                state["x_words"]==[bits(entries[row-35][0]) for row in slots] and
                state.get("loop_updates",0)==(10 if height else 0),"array dispatch or slot identity")
        image=first+rest+poles(height)
        result=[[89,1,0,0]]+expected+[[43 if i==4 else 44,35+i,0,delta] for i in range(10)]
        require(inspect(image)==inspect(image,auto=True)==result,"type identification failed")
        require(execute(raw,auto=True)==state,"saved data leaked into fresh initialization")
    for a,b in [(-8.,-8.),(0.,2.),(7.,0.)]:
        inspect(first+rest+poles(a,b),"array_offset",auto=True)
    inspect(first+rest+poles(-8.)*2,"type_candidates",auto=True)
    execute(raw.replace(b"LHVMA\0",b"other\0",1),"reference_index")
    execute(raw,"feature_types_required",False)
    for d in (-0.,-1.,2.5,10.,11.):
        change((2,1,2,bits(2.),3),(2,1,2,bits(d),3),"reference_index")
    change((2,1,2,bits(2.),3),(2,1,2,bits(5.),3),"local_target")
    change((2,1,7,bits(65.)),(2,1,7,bits(66.)),"reference_index")
    change((34,2,7,0),(34,1,7,0),"array_loop")
    change((2,1,2,bits(8.),168),(2,1,2,bits(9.),168),"array_loop")
    change((5,1,2,19),(5,1,2,18),"array_loop")
    good=level.read_bytes()
    level.write_bytes(good.replace(b'"Test Post"',b'"Other Post"',1))
    inspect(image,"type_ambiguous",auto=True)
    level.write_bytes(good.replace(b'"Test Peg", 0, 1000, 0',b'"Test Peg", 0, 1000, 7'))
    inspect(image,"type_offset")
    return dict(profile="ci",probes=len(cases),sha256=sha256(json.dumps(
        cases,sort_keys=True,separators=(",",":")).encode()).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",type=Path)
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(check(parser.parse_args().engine.resolve(),Path(work))))
