"""Tag 105 placement and saved identity checks on generated files."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.placement105_probe import program,samples
from tools.check_level import level_bytes
from tools.check_world import editor,landscape,world
from tools.placement_probe import coordinate_file
from tools.property_probe import bits
from tools.start_events import require
from tools.world_probe import run


def record(cell,identity,index=0,extended=False):
    pos=words(*cell,0)
    prefix=words(105)+bytes(13)
    main=pos+bytes((1,0))+words(0xa38)+pos+words(identity)
    fields=words(int(extended))+(words(6,20) if extended else b"")+words(50,0,0xff00+index)
    return prefix+main+bytes(154-len(main))+fields+bytes(683-170)+pos


def check(engine,root):
    level=root/"nivel cu spații.txt"
    camera=root/"privire.edt"
    ground=root/"teren.lnd"
    save=root/"lume de probă.sav"
    level.write_bytes(level_bytes("ci"))
    camera.write_bytes(editor("ci"))
    ground.write_bytes(landscape())
    cases=[]
    header=world("ci")
    def execute(raw,stop=None):
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,ground,
                  "--session=0000,dialogue,empty-player,no-import,waits",status=3 if stop else 0)
        actual=state["stop"]["reason"] if state["stop"] else None
        require(actual==stop and not state["clock_advanced"],f"expected {stop}, observed {actual}")
        cases.append(state)
        return state
    def inspect(image,cells,error=None,options=("--layout=105",)):
        save.write_bytes(header+image)
        result=subprocess.run([engine,"inspect-placements","ci",level,ground,save,*options],
                              input=coordinate_file(cells),timeout=7,capture_output=True)
        require(save.read_bytes()==header+image,"world changed")
        if error:
            require(result.returncode==2 and not result.stdout and error.encode() in result.stderr,
                    f"expected {error}, received {result.stderr[:160]!r}")
            cases.append(error)
            return
        require(result.returncode==0 and not result.stderr,"saved positions rejected")
        state=json.loads(result.stdout)
        require(not state["executed"] and not state["world_loaded"] and
                state["record_tag"]==105 and "class" not in state,"wrong layout")
        cases.append(state)
        return state
    def fixed(value):
        def f32(x):
            return struct.unpack("<f",struct.pack("<f",x))[0]
        return int(f32(f32(value)*f32(65536/10)))
    for kind,variant in ((12,0),(12,2),(47,0),(47,1),(47,2),(47,3)):
        raw,n=program(variant,kind=kind)
        state=execute(raw)
        cells=[[fixed(x),fixed(z)] for x,_,z in samples(variant)]
        points=[[bits(x*10/65536),0,bits(z*10/65536)] for x,z in cells]
        reads=points*2 if not variant else [] if variant==3 else points
        require(state["placement105_classes"]==[kind]*len(cells) and
                state["placement105_cells"]==cells and state["placement105_positions"]==points and
                state["position_words"]==sum(reads,[]) and state.get("valid_reads",[])==[1]*len(reads)
                and state["instructions"]==n+(1,0,2,0)[variant],"wrong position, update or validity")
        ids=list(range(91,91+len(points)))
        image=b"".join(record(c,i,j,kind==12 and variant==2) for j,(c,i) in enumerate(zip(cells,ids)))
        result=inspect(image,cells[::-1])
        require(result["saved_ids"]==ids[::-1] and result["placement_positions"]==points[::-1]
                and result["record_indices"]==list(reversed(range(len(points)))),
                "record order leaked into result")
    a,b=cells[:2]
    first=record(a,91)
    for offset in (0,700,707,708):
        damaged=bytearray(first)
        damaged[offset]^=1
        inspect(damaged,[a],"placement_third_copy")
    inspect(first[:-1],[a],"placement_third_copy")
    for offset in (25,29,30,31,43):
        damaged=bytearray(first)
        damaged[offset]^=1
        inspect(damaged,[a],"placement_record")
    inspect(first,[a],"placement_record",())
    inspect(first,[b],"placement_missing")
    inspect(first+record(a,92,1),[a],"placement_identity")
    inspect(record(a,0),[a],"placement_identity")
    inspect(first+record(b,91,1),[a,b],"placement_identity")
    inspect(first+record(b,92),[a,b],"placement_index")
    inspect(record(a,91,5),[a],"placement_index")
    inspect(first[:171]+words(2)+first[175:],[a],"placement_extra_pairs")
    extended=record(a,91,0,True)
    inspect(extended[:175]+words(5)+extended[179:],[a],"placement_third_copy")
    inspect(extended[:-1],[a],"placement_third_copy")
    inspect(image,cells+[[1,2]],"placement_count")
    execute(program(3,samples(1)+[(800.,0.,730.)])[0],"placement105_count")
    execute(program(3,samples(1)[:1]*2)[0],"placement_duplicate")
    for point in [(1.,-1.,2.),(1.,129.,2.),(4097.,1.,2.),(1.,1.,-2.)]:
        execute(program(3,[point])[0],"placement_bounds")
    execute(raw.replace(words(2,1,1,12),words(2,1,1,13),1),"unsupported_object")
    execute(raw.replace(words(3,1,2,0),words(3,1,1,0),1),"placement105_result")
    return dict(profile="ci",probes=len(cases),sha256=sha256(json.dumps(
        cases,sort_keys=True,separators=(",",":")).encode()).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",type=Path)
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(check(parser.parse_args().engine.resolve(),Path(work))))
