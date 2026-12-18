"""Compare task order and exact wake turns for nested CHL 8 timers."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.bookmark_probe import checked_slot
from tools.flower_probe import scene
from tools.property_probe import snapshot
from tools.start_events import parse_frames,require
from sdk.markers import words
from tools.property_probe import bits


def program(variant,seconds=5.):
    code=[]
    table=bytearray()
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def signal(n):
        emit(2,1,25)
        emit(2,1,1)
        emit(2,1,0)
        for v in (510.+n,0.,512.):
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,24)
        emit(5,2,18)
        emit(3,2)
    def close(at):
        emit(25,1)
        emit(20,1,len(code)+2,2)
        code[at]=words(22,1,1,len(code),at+1)
        emit(27,1)
    for track in range(1,4):
        start=len(code)
        local=b"one\0two\0" if track==2 else b""
        table.extend(f"Test{track}\0test.txt\0".encode()+words(1,0,2 if local else 0)+
                     local+words(start,0,track))
        emit(22,1)
        if track==1:
            for i in range(variant+1):
                emit(25,1,0,2)
            signal(1)
            emit(24,1,2,2)
            emit(24,1,3,2)
        elif track==2:
            signal(2)
            emit(25,1,0,2)
            inner=len(code)
            emit(22,1)
            emit(2,2,bits(seconds))
            emit(21,2)
            emit(1,1,inner+1)
            close(inner)
            signal(5)
        else:
            signal(3)
            emit(25,1,0,2)
            signal(4)
        close(start)
        emit(0,0,0,0)
    data=b"LHVM"+words(8,0,len(code))+b"".join(code)
    data+=words(1,1,3)+table
    data+=words(0,0)+bytes(4096)+words(1,2,0)+b"slot\0"
    return data,len(code)


def verify(engine,level,camera,terrain,observed):
    results=[]
    for i,delay in enumerate((0,4)):
        raw,_=program(delay)
        folder=observed/("sync"+str(146+i))/"ci"
        require(raw==(folder/"marker.chl").read_bytes(),"different author program")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=scene(engine,raw,level,camera,terrain)
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==3 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],"different exit state")
        signals=[(t,op[1]) for t,row in frames.items() for op in row if op[0]=="PUSH" and op[2]==2]
        require(len(signals)==5 and [v for t,v in signals]==state["x_words"] and
                [t for t,v in signals]==[t for t,task in state["x_dispatch"]] and
                [task for t,task in state["x_dispatch"]]==[1,2,3,3,2],"different signal order")
        results.append(dict(start=signals[1][0],wake=signals[-1][0],instructions=state["instructions"]))
    return dict(profile="ci",cases=results)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
