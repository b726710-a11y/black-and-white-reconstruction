"""Compare ordered per-resident detail requests to the BW 1.20 stack interface."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.check_scene_host import properties
from tools.property_probe import snapshot
from tools.resident_probe import program
from tools.resident_resume_probe import inspect
from tools.start_events import parse_frames,require
from tools.world_probe import run

CASES=(((3,1),(1,0),(2,0)),((3,0),(1,1),(2,1)),
       ((2,0),(1,1),(3,1),(1,0),(2,1),(3,0)),((1,1),(3,1),(3,0),(2,0)))


def execute(engine,level,camera,terrain,i):
    alternate,delayed=i==2,i==3
    raw,_=program("bw120",alternate,detail=CASES[i],delayed=delayed)
    state=run(engine,"bw120",raw,"probe-scene","auto",level,camera,terrain,"--session=0000,dialogue,trace")
    subtypes=[53,49,52] if delayed else [49,53,52]
    rows=[[2+delayed,key,subtypes[key-1],on] for key,on in CASES[i]]
    require(state["detail_commands"]==rows and state["resident_detail"]==
            [[key,flag] for key,flag in sorted(dict(CASES[i]).items())],"wrong command order or final detail")
    actual=[]
    for call,row in zip(state["sys_attempts"],state["sys_stacks"],strict=True):
        if call[-1]==290:
            status,before,after=row
            require(status=="returned" and not after and [kind for kind,_ in before]==[6,4],
                    "unexpected detail signature")
            actual.append((call[0],before[1][1],before[0][1]))
    require(actual==[(t,key,on) for t,key,_,on in rows],"different task or operand order")
    return raw,state


def verify(engine,level,camera,terrain,observed):
    instructions=[]
    records=[]
    for i,calls in enumerate(CASES):
        folder=observed/f"sync{188+i}"/"bw120"
        raw,state=execute(engine,level,camera,terrain,i)
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"bw120")
        world=checked_slot(folder,"first","bw120",player="_T_e_s_t")
        save=snapshot("bw120",folder,engine,raw,"first")
        require(save["ticks"]==event["updates"] and not save["tasks"] and save["state_roundtrip"] and
                save["program_prefix_matched"] and save["instructions"]==state["instructions"],
                "different program, tasks or instructions")
        tick=3 if i==3 else 2
        expected=[("POP",x) for pair in calls for x in pair]
        require(frames[tick][-len(expected):]==expected and list(frames)==[tick,tick+1],
                "different original request, update or stack order")
        remaining=frames[tick][:-len(expected)]
        properties([],i==2,{tick:remaining,tick+1:frames[tick+1]},state,delayed=i==3)
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"residents.sav"
            path.write_bytes(world)
            records.append(inspect(engine,level,path))
        instructions.append(save["instructions"])
    require(records[0]==records[1],"measured fields changed with inverted detail")
    return dict(profile="bw120",instructions=instructions,detail_requests=sum(map(len,CASES)),
                original_rendering_verified=False,detail_persistence_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
