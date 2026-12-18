"""Synthetic CHL 8 reference replacement and paired world record checks."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools import local_probe,house_probe
from tools.check_level import level_bytes
from tools.check_world import editor,landscape,world
from tools.property_probe import bits
from tools.start_events import require
from tools.world_probe import run


def check(engine,root):
    level=root/"poziții locale.txt"
    camera=root/"test.edt"
    ground=root/"test.lnd"
    save=root/"lume separată.sav"
    camera.write_bytes(editor("ci"))
    ground.write_bytes(landscape())
    cases=[]
    header=world("ci")
    base=b"\r\n".join(level_bytes("ci").splitlines()[:3])+b"\r\n"
    points=[(800.+i*30,830.) for i in range(5)]
    houses=[(910.+i*30,740.) for i in range(25)]
    def layout(features=points,buildings=houses,scale=1000):
        rows=[f'CREATE_ANIMATED_STATIC("{x},{z}", "Sample", 0, {scale})' for x,z in features]
        rows.extend(f'CREATE_ABODE(7, "{x},{z}", "TEST", 0, 1000, 0, 0)' for x,z in buildings)
        level.write_bytes(base+"".join(row+"\r\n" for row in rows).encode("ascii"))

    def execute(raw,stop=None):
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,ground,
                  "--session=0000,dialogue,empty-player,no-import,waits",status=3 if stop else 0)
        require((state["stop"]["reason"] if state["stop"] else None)==stop and
                state["completed"]==(stop is None) and not state["world_loaded"],"unexpected local stop")
        cases.append(state)
        return state

    def inspect(raw,cause=None,houses=False,profile="ci"):
        save.write_bytes(header+raw)
        action="inspect-abodes" if houses else "inspect-animated"
        proc=subprocess.run([engine,action,profile,level,save],timeout=6,capture_output=True)
        require(save.read_bytes()==header+raw,"world modified")
        if cause:
            require(proc.returncode==2 and not proc.stdout and cause.encode() in proc.stderr,
                    f"expected {cause}, observed {proc.stderr[:112]!r}")
            cases.append(cause)
        else:
            require(proc.returncode==0,"inspection failed")
            row=json.loads(proc.stdout)
            require(not row["world_loaded"] and not row["executed"],"unexpected execution")
            cases.append(row)
            return row["abode_records" if houses else "animated_records"]

    def record(point,tag,ref,enable,height=1.):
        x,z=point
        position=words(int(x/10*65536),int(z/10*65536))
        return (position+words(bits(1.))+bytes([3,128+64*enable])+words(tag)+
                position+words(bits(height),ref))

    layout()
    lifetime={0:[1,2,3,4,5,1,1],1:[1,2,3,4,5,6],5:[1,1,2,1,2,3,4],
              6:[1,2,3,4,5,6,7],7:[1,2,3,2,3,2,3],
              8:[1,2,3,4,2,4,5],9:[1,2,3,1,3,4,5],
              10:[1,2,3,4,1,4,5],11:[1,2,1,2,1,2,3]}
    for variant in range(12):
        data,n=local_probe.program(points,variant,slot=55 if variant==4 else 1)
        state=execute(data)
        order=[i for i,*_ in local_probe.queries(points,variant)]
        trace=[0]+lifetime.get(variant,[1,2,3,4,5])+[0]
        require(state["instructions"]==n+{1:5,5:4,6:6,7:3,8:1,9:2,10:1,11:2}.get(variant,0) and
                state["x_words"]==[bits(points[i][0]) for i in order] and
                state["valid_reads"]==[1]*len(order) and
                state["local_rows"]==[i+1 for i in order] and
                state["local_changes"]==[list(pair) for pair in zip(trace,trace[1:])],
                "wrong identity, order, readback or release")
        writes=[[i+1,((variant^i)&1)<<6] for i in order] if variant in (2,3,4) else []
        require(state["animated_settings"]==writes,"wrong feature changes")
    for variant in (0,1):
        data,n=house_probe.program(houses,variant)
        state=execute(data)
        expected=[[i+1,((variant^(i//3))&1)<<6] for i in range(len(houses))]
        require(state["instructions"]==n+6+variant and state["abode_settings"]==expected and
                state["valid_reads"]==[1]*len(houses) and state["x_words"]==[bits(x) for x,z in houses],
                "wrong building results")
        records=[record(p,0x982,100+i,expected[i][1]>>6,1.5) for i,p in enumerate(houses)]
        require(inspect(b"".join(records[::-1]),houses=True)==[[2,*row] for row in expected],
                "wrong building records")
    inspect(records[0]+b"".join(records),"local_identity",True)
    inspect(b"".join(records[1:]),"local_coordinates",True)
    inspect(record(houses[0],0x7f7,100,1)+b"".join(records[1:]),"local_record",True)
    execute(data.replace(words(5,1,0,291),words(5,1,0,161),1),"abode_setting")
    again=house_probe.program(houses[:7]+houses[:1],0)[0]
    execute(again,"abode_setting")
    first=record(points[0],0x7f7,1,1)
    other=record(points[0],0x7bd,44,0)
    rest=b"".join(record(p,0x7f8,2+i,0) for i,p in enumerate(points[1:]))
    for raw in (other+first+rest,rest+first+other):
        require(inspect(raw)==[[3,i+1,64 if not i else 0] for i in range(5)],"wrong animated record")
    for blob,error in [
        (other,"local_coordinates"),(first+first,"local_identity"),
        (record(points[0],0x7f9,2,1),"local_identity"),
        (record(points[0],0x7f7,0,0),"local_identity"),
        (record(points[0],0x7f7,1,1,1.1),"local_record"),
        (first[:14]+words(0x982)+first[18:],"local_record"),
        (first[:13]+bytes([0])+first[14:],"local_record"),
        (first[:8]+words(0x7fc00000)+first[12:],"local_record"),
        (first[:-2],"local_record")]:
        inspect(rest+blob,error)
    inspect(first+rest,"static_version",profile="bw120")
    data=local_probe.program(points,2)[0]
    def change(raw,original,after,reason):
        modified=raw.replace(words(*original),words(*after),1)
        require(modified!=raw,"missing synthetic operand")
        execute(modified,reason)
    for old,new in [
        ((2,1,2,0,3),(2,1,2,bits(1.),3)),
        ((2,1,2,0,3),(2,1,2,0x80000000,3)),
        ((2,1,1,3),(2,1,1,2)),
        ((2,1,1,5000),(2,1,1,90)),
        ((2,1,6,0),(2,1,6,1)),
        ((2,1,2,bits(10.)),(2,1,2,bits(11.))),
        ((33,2,2,0),(33,1,2,0))]:
        change(data,old,new,"reference_index")
    change(data,(5,1,0,291),(5,1,0,161),"animated_setting")
    change(data,(5,1,0,249),(3,2,2,1),"local_alias")
    change(data,(2,1,2,bits(800.)),(2,1,2,bits(801.75)),"animated_candidate")
    change(data,(2,1,2,bits(800.)),(2,1,2,bits(750.)),"animated_missing")
    change(data,(2,1,2,0,11),(2,1,2,bits(7.),11),"animated_scope")
    change(data,(2,1,2,bits(830.),35),(2,1,2,bits(800.),35),"animated_setting")
    layout(points+[(801.,830.)])
    execute(data,"animated_candidate")
    layout(scale=-1000)
    execute(data,"animated_candidate")
    inspect(first+rest,"animated_scale")
    layout(points+[(1100.,840.)])
    inspect(first+rest,"local_rows")
    layout(buildings=houses+[(1920.,810.)])
    inspect(b"".join(records),"local_rows",True)
    return dict(profile="ci",probes=len(cases),sha256=sha256(json.dumps(
        cases,sort_keys=True,separators=(",",":")).encode()).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",type=Path)
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(check(parser.parse_args().engine.resolve(),Path(work))))
