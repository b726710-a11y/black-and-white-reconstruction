"""CHL 8 repeated building searches across short task yields."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import autorun,words
from tools.property_probe import bits,snapshot
from tools.radius_probe import isolated
from tools.world_probe import run
from tools.start_events import parse_frames,require
from tools.bookmark_probe import checked_slot


def program(points,alternate,hold=False):
    require(len(points)>=2,"need distinct declarations")
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    queries=0
    for turn,order in enumerate(((0,1,0),(1,0,1),(0,1))):
        emit(25,1,0,2)
        for index in order:
            x,z=points[index]
            delta=(turn-1)*.5 if alternate else 0.
            emit(2,1,2)
            emit(2,1,5000)
            for value in (x+delta,1.+delta,z-delta):
                emit(2,2,bits(value))
                emit(23,3)
            emit(2,6)
            emit(5,0,23)
            if hold and queries<2:
                emit(3,2,queries+1,2)
            else:
                emit(5,0,249)
                emit(3,1)
            queries+=1
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    if hold:
        names=(b"first\0",b"second\0")
        data=b"LHVM"+words(8,2)+b"".join(names)+words(len(code))+b"".join(code)
        data+=words(1,1,1)+b"Entry0\0probe.txt\0"+words(1,2,0,0,0,1,0)
        data+=words(0)+bytes(4096)+words(3,2,0)+b"Null variable\0"
        return data+b"".join(words(2,0)+n for n in names),len(code)
    return autorun(8,b"".join(code)),len(code)

def verify(engine,level,camera,terrain,observed):
    points=isolated(level)
    results=[]
    for number in range(180,184):
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(points,number%2,number>=182)
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],"different exit state")
        handles=[(t,op[1]) for t,row in frames.items() for op in row if op[0]=="PUSH" and op[2]==4]
        native=[(call[0],stacks[2][-1][1]) for call,stacks in
                zip(state["sys_attempts"],state["sys_stacks"],strict=True) if call[4]==23]
        expected=[1,2,1,2,1,2,1,2] if number>=182 else [1,2,3,3,4,5,5,6]
        require([v for t,v in handles]==expected and handles==native,"different script handles")
        require([op[1] for row in frames.values() for op in row if op[0]=="PUSH" and op[2]==6]
                ==state["valid_reads"]==[1]*(6 if number>=182 else 8),"different validity")
        results.append(len(handles))
    return dict(profile="ci",handles_compared=results)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
