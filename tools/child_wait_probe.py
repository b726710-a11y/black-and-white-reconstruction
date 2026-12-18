"""CHL 8 short child waits with and without a forward conditional."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.bookmark_probe import checked_slot
from tools.flower_probe import scene
from tools.start_events import parse_frames,require
from tools.property_probe import snapshot
from tools.property_probe import bits
def program(*,local_slots=2,siblings=1,request=False,conditional=False):
    require(not conditional or request,"missing query")
    require(local_slots in (0,2) and 1<=siblings<=5,"invalid test shape")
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
        local=b"one\0two\0" if track==2 and local_slots else b""
        table.extend(f"Test{track}\0test.txt\0".encode()+words(1,0,2 if local else 0)+
                     local+words(start,0,track))
        emit(22,1)
        if track==1:
            emit(25,1,0,2)
            signal(1)
            emit(24,1,2,2)
            emit(24,1,3,2)
        elif track==2:
            signal(2)
            emit(25,1,0,2)
            if request:
                emit(2,2,bits(1.));emit(5,0,190)
                emit(5,0,249)
                if conditional:
                    emit(11,1)
                    branch=len(code)
                    emit(1,1,0,2)
                else:
                    emit(3,1)
                for v in (614.25,18.75,745.5):
                    emit(2,2,bits(v));emit(23,3)
                emit(5,0,243)
                if conditional:
                    emit(20,1,len(code)+1,2)
                    code[branch]=words(1,2,1,len(code),branch+1)
            wait=len(code)
            emit(2,2,bits(.3))
            emit(21,2)
            emit(1,1,wait)
            signal(5)
        else:
            signal(3)
            for i in range(siblings):
                emit(25,1,0,2)
                signal(4+i)
        close(start)
        emit(0,0,0,0)
    data=b"LHVM"+words(8,0,len(code))+b"".join(code)
    data+=words(1,1,3)+table
    data+=words(0,0)+bytes(4096)+words(1,2,0)+b"slot\0"
    return data,len(code)

def verify(engine,level,camera,terrain,observed):
    # Compare one independent closed process per shape. The delayed and
    # non-delayed siblings publish different counts, both in task order.
    result=[]
    cases=((168,2,1,True,False),(169,2,1,False,False),(171,2,5,False,False),
           (173,2,5,True,True),(174,0,1,True,True),(175,0,1,False,False),
           (176,2,1,True,True),(177,0,5,True,True),
           (178,2,2,True,True),(179,2,3,True,True))
    for number,slots,length,request,branch in cases:
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(local_slots=slots,siblings=length,request=request,conditional=branch)
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=scene(engine,raw,level,camera,terrain)
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==3 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],f"case {number} different exit state")
        signals=[(t,op[1]) for t,row in frames.items() for op in row if op[0]=="PUSH" and op[2]==2]
        require(len(signals)==4+length and [v for t,v in signals]==state["x_words"] and
                [t for t,v in signals]==[t for t,task in state["x_dispatch"]],f"case {number} different signal order")
        wake=[t for t,task in state["x_dispatch"] if task==2]
        require(len(wake)==2 and wake[0]==2,"different task dispatch")
        result.append(dict(wake=wake[1],instructions=state["instructions"]))
    return dict(profile="ci",cases=result)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
