"""Generated CHL 8 object placements and read-only recovery of their positions."""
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
from tools.check_level import level_bytes
from tools.check_world import editor,landscape,world
from tools.placement_probe import samples,program,coordinate_file
from tools.property_probe import bits
from tools.start_events import require
from tools.world_probe import run


def check(engine,root):
    level=root/"nivel cu spații.txt"
    camera=root/"camera.edt"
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
        require(actual==stop and not state["world_loaded"],f"expected {stop}, observed {actual}")
        cases.append(state)
        return state

    def inspect(image,data,error=None,profile="ci"):
        save.write_bytes(header+image)
        before=[p.read_bytes() for p in (level,save,ground)]
        proc=subprocess.run([engine,"inspect-placements",profile,level,ground,save],input=data,
                            timeout=6,capture_output=True)
        require(before==[p.read_bytes() for p in (level,save,ground)],"inspection changed an input")
        if error:
            require(proc.returncode==2 and not proc.stdout and error.encode() in proc.stderr,
                    f"expected {error}, observed {proc.stderr[:112]!r}")
            cases.append(error)
            return
        require(proc.returncode==0,f"inspection failed {proc.stderr[:80]!r}")
        result=json.loads(proc.stdout)
        require(result["profile"]=="ci" and not result["world_loaded"] and not result["executed"],
                "unexpected execution")
        cases.append(result)
        return result["placement_positions"]

    def record(cell,identity):
        position=words(*cell,0)
        return position+bytes((1,128))+words(0x7b7)+position+words(identity)

    def f32(value):
        return struct.unpack("<f",struct.pack("<f",value))[0]
    def fixed(value):
        return int(f32(f32(value)*f32(65536/10)))

    for v in range(5):
        points=samples(v)
        raw,n=program(v)
        state=execute(raw)
        cells=[[fixed(x),fixed(z)] for x,y,z in points]
        positions=[[bits(x*10/65536),0,bits(z*10/65536)] for x,z in cells]
        readings=positions*2 if not v else [] if v==3 else positions
        changes=[[i,i+1] for i in range(len(points))]+[[len(points),0]]
        require(state["placement_changes"]==changes and state["placement_cells"]==cells and
                state["placement_positions"]==positions and
                state["x_words"]==[p[0] for p in readings] and
                state["position_words"]==[w for p in readings for w in p] and
                state.get("valid_reads",[])==[1]*len(readings) and
                state["instructions"]==n+{0:1,2:3}.get(v,0),"creation, release, position or tick")
        rows=[record(cell,30+i) for i,cell in enumerate(cells)]
        data=coordinate_file(cells)
        image=b"".join(rows[::-1])
        require(inspect(image,data)==positions,"read order followed file position")
    require(inspect(image,data.replace(b"\n",b"\r\n").rstrip())==positions,"CRLF or final newline")
    first=rows[0]
    rest=b"".join(rows[1:])
    for image,error in [
        (rest,"placement_missing"),(rest+first[:-1],"placement_record"),
        (rest+first*2,"placement_identity"),(rest+first[:30]+words(31),"placement_identity"),
        (rest+first[:30]+words(0),"placement_identity"),
        (rest+first[:12]+bytes([3])+first[13:],"placement_record"),
        (rest+first[:13]+bytes([129])+first[14:],"placement_record"),
        (rest+first[:14]+words(0x7b8)+first[18:],"placement_record"),
        (rest+first[:8]+words(bits(2.))+first[12:],"placement_record"),
        (rest+first[:26]+words(bits(1.))+first[30:],"placement_record")]:
        inspect(image,data,error)
    inspect(first+rest,data,"placement_version","bw120")
    for blob,error in [
        (b"","placement_stream"),(b"\n","placement_x"),(b"1,2","placement_x"),
        (b"-1\t2","placement_x"),(b"1\t2\0","placement_z"),(b"1\t2\t3","placement_z"),
        (b"1\t2\n1\t2","placement_duplicate"),(b"1\t26843547","placement_cell"),
        (b"1"*33,"placement_line"),(data+b"1\t2","placement_count")]:
        inspect(first+rest,blob,error)

    # Tile (0,0) has a nonzero height and a split diagonal in the generated terrain.
    special=[(2.5,0.,2.5),(7.5,128.,7.5)]
    state=execute(program(1,special)[0])
    positions=[[bits(x),bits(12.5*f32(.67)),bits(x)] if x<5 else
               [bits(x),bits(20.*f32(.67)),bits(x)] for x,y,z in special]
    cells=state["placement_cells"]
    image=record(cells[1],1)+record(cells[0],2)
    require(inspect(image,coordinate_file(cells))==positions==state["placement_positions"],
            "terrain interpolation mismatch")
    execute(program(1,special+special)[0],"placement_duplicate")
    execute(program(3,samples(1)+special[:1])[0],"local_target")
    for coords in [(-1.,0.,5.),(4097.,0.,5.),(5.,0.,4097.),(5.,-1.,5.),(5.,171.,5.)]:
        execute(program(1,[coords])[0],"placement_bounds")
    for a,b in [
        ((2,1,1,8),(2,1,1,9)),((2,1,1,7),(2,1,1,6)),
        ((5,1,0,24),(5,1,0,23)),((2,1,2,0,3),(2,1,2,bits(1.),3)),
        ((33,2,2,0),(33,1,2,0))]:
        modified=raw.replace(words(*a),words(*b),1)
        require(modified!=raw,"absent synthetic instruction")
        execute(modified,"reference_index")
    return dict(profile="ci",probes=len(cases),sha256=sha256(json.dumps(
        cases,sort_keys=True,separators=(",",":")).encode()).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",type=Path)
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(check(parser.parse_args().engine.resolve(),Path(work))))
