"""CHL 8 marker positions after signed offsets and indirect local array writes."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.bookmark_probe import checked_slot
from tools.flower_probe import scene
from tools.property_probe import snapshot
from tools.request_probe import program as request
from tools.stage_probe import BASE,PERMUTED
from tools.start_events import parse_frames,parse_host_frames,require
from sdk.markers import words
from tools.property_probe import bits


def program(variant,*,array=False):
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def vector(v,swap):
        for value in v:
            emit(2,2,bits(abs(value)))
            if value<0:
                emit(7,2)
            emit(23,3)
        if swap:
            emit(2,3)
            emit(29,1)
    def read(slot):
        emit(2,7,bits(float(slot)),2)
        emit(5,0,20)
    emit(22,1)
    emit(25,1,0,2)
    if array:
        def begin(i,slot):
            emit(2,2,bits(float(i)))
            emit(2,7,bits(float(slot)))
            emit(32,7,0,2)
            emit(3,1)
            emit(2,1,1)
            emit(2,1,0)
        def end():
            emit(5,0,24)
            emit(33,2,0,2)
        begin(0,1)
        vector((555.75,19.5,783.25),False)
        end()
        for i in ((2,4,0,3,1) if variant else range(5)):
            begin(i,2)
            if i in (0,1):
                read(1)
            else:
                vector((610.+i,24.+i,770.+i*2),False)
            end()
        for order in (range(5),reversed(range(5))):
            for i in order:
                read(2+i)
                for _ in range(3):
                    emit(3,3)
            emit(25,1,0,2)
    else:
        for i,point in enumerate(((634.25,24.5,734.125),(-36.75,4.125),(8.5,-1.25,2.25))):
            emit(2,2)
            emit(2,7,bits(float(i+1)))
            emit(32,7,0,2)
            emit(3,1)
            emit(2,1,1)
            emit(2,1,0)
            if i:
                read(i)
            vector(point,i==1)
            if i:
                emit(6 if variant else 4,3)
            emit(5,0,24)
            emit(33,2,0,2)
            read(i+1)
            for _ in range(3):
                emit(3,3)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    if array:
        data=b"LHVM"+words(8,1)+b"anchor\0"+words(len(code))+b"".join(code)
        data+=words(1,1,1)+b"Measure\0probe.txt\0"+words(1,1,6)
        data+=b"items\0"+b"LHVMA\0"*4+b"tail\0"+words(0,0,1,0)
        data+=words(0)+bytes(4096)+words(2,2,0)+b"Null variable\0"+words(2,0)+b"anchor\0"
    else:
        names=(b"first\0",b"second\0",b"third\0")
        data=b"LHVM"+words(8,3)+b''.join(names)+words(len(code))+b"".join(code)
        data+=words(1,1,1)+b"Measure\0probe.txt\0"+words(1,3,0,0,0,1,0)
        data+=words(0)+bytes(4096)+words(4,2,0)+b"Null variable\0"
        for name in names:
            data+=words(2,0)+name
    return data,len(code)


def refresh():
    return request("ci",assign=True,late=True,setting=True,stage=13,actions=PERMUTED,
                   properties=BASE,plain_key=True,release=True,hints=True,rebind=True,ticks=5)


def verify(engine,level,camera,terrain,observed):
    results=[]
    for run in (156,157,160,161):
        folder=observed/f"sync{run}"/"ci"
        raw,_=program(run%2,array=run>=160)
        require(raw==(folder/"marker.chl").read_bytes(),"different author program")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=scene(engine,raw,level,camera,terrain)
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],"different exit state")
        pushes=[op for row in frames.values() for op in row if op[0]=="PUSH"]
        require([v for _,v,t in pushes if t==3]==state["position_words"],"different position")
        require([v for _,v,t in pushes if t==4]==list(range(1,1+state["markers_created"])),
                "unexpected handle order")
        results.append(dict(instructions=state["instructions"],positions=len(state["position_words"])//3))
    folder=observed/"sync162"/"ci"
    raw,_=refresh()
    require(raw==(folder/"marker.chl").read_bytes(),"different refresh control")
    with (folder/"first.log").open("rb") as stream:
        event,frames,external=parse_host_frames(stream)
    save=snapshot("ci",folder,engine,raw,"first")
    checked_slot(folder,"first","ci",player="_T_e_s_t")
    state=scene(engine,raw,level,camera,terrain)
    replies=[op[1] for row in frames.values() for op in row if op[0]=="PUSH" and op[2]==4]
    require(save["ticks"]==event["updates"] and not save["tasks"] and
            save["state_roundtrip"] and save["program_prefix_matched"] and
            len(external)==save["pending_global_floats"] and save["instructions"]==state["instructions"] and
            replies==[0,0,1]+state["fallback_lookups"] and state["object_globals"]==[[1,1]],
            "assigned object changed on refresh")
    return dict(profile="ci",cases=results,refresh=state["instructions"],full_world=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
