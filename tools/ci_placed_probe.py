"""Independent CHL 8 local type 8 / subtype 7 controls for CI."""
import argparse
import json
import subprocess
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.bookmark_probe import checked_slot
from tools.ci_prefix_probe import stack_events
from tools.placement_probe import coordinate_file
from tools.property_probe import bits,snapshot
from tools.start_events import parse_frames,require
from tools.world_probe import run


CASES={
    315: (((536.75,22.5,798.25),(690.75,26.5,745.25)),1,1),
    316: (((777.5,4.,740.),(740.5,90.,771.5)),7,3),
    317: (((550.25,28.,768.5),(500.,13.,660.)),4,4),
}


def literal():
    from tools.placement_probe import program as create
    return create(2,entries=[p for points,_,_ in CASES.values() for p in points])


def program(number,*,object_type=(8,7),switches=(),global_targets=False):
    if number==318:
        return literal()
    points,delay,repeats=CASES[number]
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def read(slot,service):
        emit(2,7,bits(float(slot)),2)
        emit(5,0,service)
    def inspect(slot):
        for service in (213,214,249):
            read(slot,service)
            emit(3,1)
        read(slot,20)
        for _ in range(3):
            emit(3,3)
    emit(22,1)
    for _ in range(delay):
        emit(25,1,0,2)
    for slot in (1,2,4,3):
        emit(2,2)
        emit(2,7,bits(float(slot)))
        emit(32,7,0,2)
        emit(3,1)
        emit(2,1,1 if slot<=2 else object_type[0])
        emit(2,1,0 if slot<=2 else object_type[1])
        if slot<=2:
            for v in points[slot-1]:
                emit(2,2,bits(v))
                emit(23,3)
        else:
            read(slot-2,20)
        emit(5,0,24)
        emit(33,2,0,2)
        if slot>2:
            if switches and switches[slot-3] is not None:
                emit(2,6,switches[slot-3])
                read(slot,291)
            inspect(slot)
    for _ in range(repeats):
        emit(25,1,0,2)
        inspect(3)
        inspect(4)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    names=[b"start\0",b"end\0",b"a\0",b"b\0"]
    count=4 if global_targets else 2
    raw=b"LHVM"+words(8,count)+b"".join(names[:count])+words(len(code))+b"".join(code)
    raw+=words(1,1,1)+b"Measure\0probe.txt\0"+words(1,count,4-count)+b"".join(names[count:])+words(0,0,1,0)
    raw+=words(0)+bytes(4096)+words(count+1,2,0)+b"Null variable\0"
    raw+=b"".join(words(2,0)+name for name in names[:count])
    return raw,len(code)


def verify(engine,level,camera,terrain,observed):
    results=[]
    positions={}
    for number in (*CASES,318):
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        world=checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],f"different exit state {number}")
        require(stack_events(state)==frames,f"different operands, return, reference or turn {number}")
        cells=state["placement_cells"]
        if number in CASES:
            require(state["placement_changes"]==[[0,3],[0,4],[4,0],[3,0]] and
                    state["valid_reads"]==[1]*(2+2*CASES[number][2]),"local lifetime mismatch")
            require(len(cells)==2,"missing local placement")
            for key,point in zip(cells,state["placement_positions"],strict=True):
                positions[tuple(key)]=point
        else:
            require(len(cells)==len(positions)==6 and
                    [positions[tuple(key)] for key in cells]==state["placement_positions"],
                    "literal and marker placements differ")
        path=folder/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20/20.sav"
        saved=subprocess.run([engine,"inspect-placements","ci",level,terrain,path],
                             input=coordinate_file(cells),timeout=8,stdout=subprocess.PIPE,check=True)
        with path.open("rb") as stream:
            require(stream.read(len(world)+1)==world,"world input changed")
        require(json.loads(saved.stdout)==dict(profile="ci",executed=False,world_loaded=False,
                placement_positions=state["placement_positions"]),"different saved placement")
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,
                paired_positions=len(positions),saved_records=2*len(positions),full_world=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
