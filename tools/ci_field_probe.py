"""CI position-bound influence handles, checked against external exit slots."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.property_probe import bits


CASES={417:((634.25,32.25,734.125),20.,1),
       418:((634.25,32.25,734.125),70.,1),
       419:((645.75,41.,743.5),70.,2)}


def program(number):
    point,radius,delay=CASES[number]
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    for _ in range(delay):
        emit(25,1,0,2)
    emit(2,2)
    emit(2,7,bits(1.))
    emit(32,7,0,2)
    emit(3,1)
    for value in point:
        emit(2,2,bits(value))
        emit(23,3)
    emit(2,2,bits(radius))
    emit(2,1)
    emit(2,1,1)
    emit(5,0,58)
    emit(33,2,0,2)
    for turn in (0,1):
        if turn:
            emit(25,1,0,2)
        for service in (249,213,214,20):
            emit(2,7,bits(1.),2)
            emit(5,0,service)
            if service==20:
                for _ in range(3):
                    emit(3,3)
            else:
                emit(3,1)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    data=b"LHVM"+words(8,1)+b"result\0"+words(len(code))+b"".join(code)
    data+=words(1,1,1)+b"Measure\0probe.txt\0"+words(1,1,0,0,0,1,0)
    data+=words(0)+bytes(4096)+words(2,2,0)+b"Null variable\0"+words(2,0)+b"result\0"
    return data,len(code)


def check_record(world,state):
    import struct
    from tools.start_events import require
    (field,x,z,offset),=state["field_origins"]
    (handle,_,_,_,radius,mode),=state["position_bindings"]
    cell=struct.pack("<II",x,z)
    require(world.count(cell)==1 and field==handle and mode==1,"missing or ambiguous CI field")
    at=world.index(cell)
    require(at>=21 and int.from_bytes(world[at-21:at-17],"little") and
            world[at-17:at-9]==words(73,0) and world[at-4:at]==words(0x40000000),
            "different field record")
    require(world[at+8:at+34]==struct.pack("<IBBIIIII",offset,0,6,0,2,radius,1,0),
            "different field height, radius or options")


def verify(engine,level,camera,terrain,observed):
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import stack_events
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames,require
    from tools.world_probe import run
    results=[]
    for number,(point,radius,delay) in CASES.items():
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        require(raw==(folder/"marker.chl").read_bytes(),"different authored input")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],f"different exit state {number}")
        require(stack_events(state)==frames and set(frames)=={delay+1,delay+2} and
                state["position_bindings"]==[[1,*map(bits,point),bits(radius),1]],
                f"different operations, timing or binding {number}")
        check_record(checked_slot(folder,"first","ci",player="_T_e_s_t"),state)
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,
                closed_fields=len(results),influence_effect_verified=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
