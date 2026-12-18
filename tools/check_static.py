"""Synthetic expansion static settings and independent world-record checks."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools import static_probe
from tools.check_level import level_bytes
from tools.check_world import editor,landscape,world
from tools.property_probe import bits
from tools.start_events import require
from tools.world_probe import run


def record(point,index,flags):
    kind,x,z=point
    pos=words(int(x/10*65536),int(z/10*65536),bits(2.5))
    return pos+bytes((3,flags))+words(0x79c if kind==34 else 0x7a0)+pos+words(index)


def check(engine,root):
    level=root/"nivel static cu spații.txt"
    camera=root/"privire.edt"
    ground=root/"teren.lnd"
    save=root/"lume copiată.sav"
    camera.write_bytes(editor("ci"))
    ground.write_bytes(landscape())
    cases=[]
    def layout(count):
        declarations=[f'CREATE_MOBILE_STATIC("{850+50*i},910", {34 if i%2 else 30}, 0, 0, 0, 0, 1)\r\n'
                      for i in range(count)]
        level.write_bytes(level_bytes("ci")+"".join(declarations).encode())
        return static_probe.samples(level) if count<=12 else None

    def execute(raw,stop=None):
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,ground,
                  "--session=0000,dialogue,empty-player,no-import,waits",status=3 if stop else 0)
        require((state["stop"]["reason"] if state["stop"] else None)==stop and
                state["completed"]==(stop is None) and not state["world_loaded"],"unexpected static stop")
        cases.append(state)
        return state

    def inspect(raw,cause=None,profile="ci"):
        save.write_bytes(raw)
        proc=subprocess.run([engine,"inspect-static",profile,level,save],
                            timeout=6,capture_output=True)
        require(save.read_bytes()==raw,"world modified")
        if cause:
            require(proc.returncode==2 and not proc.stdout and cause.encode() in proc.stderr,
                    f"expected {cause}, observed {proc.stderr[:112]!r}")
            cases.append(cause)
        else:
            require(proc.returncode==0,"inspection failed")
            row=json.loads(proc.stdout)
            require(not row["world_loaded"] and not row["executed"],"unexpected execution")
            cases.append(row)
            return row["static_records"]

    points=layout(12)
    header=world("ci")
    for mask in (0,1,7):
        data,n=static_probe.program(points,mask)
        state=execute(data)
        expected=static_probe.expected(level,points,mask)
        require(state["static_settings"]==expected and len(state["static_commands"])==36 and
                state["instructions"]==n+2 and state["x_words"]==[bits(x) for _,x,_ in points],
                "different static commands or target order")
        entries=[record(p,i+1,0x82|row[2]|(i%2)) for i,(p,row) in enumerate(zip(points,expected))]
        for table in (entries,entries[::-1]):
            require(inspect(header+b"".join(table))==sorted(expected),"wrong record order")
    first=entries[0]
    rest=b"".join(entries[1:])
    for image,cause in [
            (rest,"static_coordinates"),(first+first+rest,"static_coordinates"),
            (rest+first[:-1],"static_coordinates"),(first[:13]+b"\0"+first[14:]+rest,"static_record"),
            (first[:12]+b"\1"+first[13:]+rest,"static_record"),
            (first[:14]+words(0x7a0)+first[18:]+rest,"static_record"),
            (first[:26]+words(bits(5.))+first[30:]+rest,"static_record"),
            (first[:30]+words(2)+rest,"static_record")]:
        inspect(header+image,cause)
    inspect(header+first+rest,"static_version","bw120")
    inspect(world("bw120")+first+rest,"world_header")
    target=words(5,1,0,291)
    stopped=execute(data.replace(target,words(5,1,0,161),1),"static_sequence")
    require("static_settings" not in stopped and len(stopped["stack"])==2,"failed write consumed")
    execute(data.replace(words(5,1,0,161),target,1),"static_sequence")
    execute(data.replace(words(5,1,0,162),target,1),"static_sequence")
    where=data.index(target)+20
    for replacement in (words(25,2,1,0),words(5,1,0,193)):
        state=execute(data[:where]+replacement+data[where+16:],"static_sequence")
        require(not state["static_settings"] and len(state["static_commands"])==1,"partial mask")
    where+=20
    execute(data[:where]+words(2,2,7,bits(2.))+data[where+16:],"static_sequence")
    # Same declaration returned through a different temporary handle.
    execute(static_probe.program([points[0],points[0]],0)[0],"static_repeat")
    execute(static_probe.program([(34,2.,2.)],0)[0],"static_argument")
    layout(13)
    inspect(header+b"".join(entries)+record((30,1450,910),13,0x82),"static_budget")
    level.write_bytes(level_bytes("ci"))
    inspect(header,"static_candidates")
    return dict(profile="ci",probes=len(cases),sha256=sha256(json.dumps(
        cases,sort_keys=True,separators=(",",":")).encode()).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",type=Path)
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(check(parser.parse_args().engine.resolve(),Path(work))))
