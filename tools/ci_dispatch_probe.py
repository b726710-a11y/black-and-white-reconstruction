"""Independent CHL 8 cross-task argument, release and flag controls."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.property_probe import bits


CASES={444:(12,False,0),445:(12,True,1),446:(8,True,1),447:(8,True,2)}


def program(number, *, child_body=None, extra_yield=False):
    subtype,wait,delay=CASES[number]
    code=[]
    table=bytearray()
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def ref(slot):
        emit(2,7,bits(float(slot)),2)
    def create(kind,sub,point,slot):
        emit(2,1,kind)
        emit(2,1,sub)
        for v in point:
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,24)
        emit(3,2,slot,2)
    def position(slot):
        ref(slot)
        emit(5,0,20)
        for _ in range(3):
            emit(3,3)
    for task in range(1,4):
        start=len(code)
        count=0 if task==1 else 3
        table+=f"Transfer{task}\0probe.txt\0".encode()+words(1,1,count)
        table+=b"".join(f"o{i}\0".encode() for i in range(count))
        table+=words(start,3 if task==3 else 0,task)
        emit(22,1)
        if task==1:
            emit(25,1,0,2)
            emit(24,1,2,2)
        elif task==2:
            create(1,0,(738.25,8.,766.5),3)
            create(1,0,(640.5,23.,724.25),4)
            if subtype==12:
                create(47,12,(634.25,32.25,734.125),2)
                emit(25,1,0,2)
            else:
                emit(2,2)
                emit(2,7,bits(2.))
                emit(32,7,0,2)
                emit(3,1)
                emit(2,1,47)
                emit(2,1,8)
                ref(3)
                emit(5,0,20)
                emit(5,0,24)
                emit(33,2,0,2)
            ref(2)
            emit(2,1,5033 if subtype==12 else 7008)
            emit(5,0,336)
            if subtype==8:
                emit(25,1,0,2)
                emit(25,1,0,2)
            for slot in ((2,4,3) if number==447 else (2,3,4)):
                ref(slot)
            emit(24,1,3,2)
            if wait:
                poll=len(code)
                ref(1)
                emit(2,2,bits(1.))
                emit(14,2)
                emit(1,1,poll)
            position(3)
        else:
            for slot in (2,3,4):
                emit(3,2,slot,2)
            ref(2)
            emit(5,0,214)
            emit(3,1)
            position(3)
            for _ in range(delay+int(extra_yield)):
                emit(25,1,0,2)
            if child_body is not None:
                child_body(code,emit,ref)
            position(4)
            if wait:
                emit(2,2,bits(1.))
                emit(3,2,1,2)
        emit(25,1)
        emit(20,1,len(code)+2,2)
        code[start]=words(22,1,1,len(code),start+1)
        emit(27,1)
        emit(0,0,0,0)
    data=b"LHVM"+words(8,1)+b"ready\0"+words(len(code))+b"".join(code)+words(1,1,3)+table
    data+=words(0,0)+bytes(4096)+words(2,2,0)+b"Null variable\0"+words(2,0)+b"ready\0"
    return data,len(code)


def verify(engine,level,camera,terrain,observed):
    import tempfile
    from tools.ci_calls_probe import replay
    from tools.ci_names_probe import placed_name
    from tools.placement105_probe import inspect
    from tools.start_events import require
    results=[]
    for number,(subtype,wait,delay) in CASES.items():
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        state,world,frames=replay(engine,level,camera,terrain,folder,number,raw,(2,3),synchronous=0)
        releases=[(tick,old) for _,tick,old,new in state["sys_references"] if old and not new]
        first=3 if subtype==12 else 4
        end=first+delay
        parent=end+int(wait)
        order=(3,2,1) if number==447 else (3,1,2)
        require(releases==[(end,i) for i in order]+[(parent,i) for i in (3,1,2)],
                f"changed release order {number}")
        child=[(tick,service) for tick,task,_,_,service in state["sys_attempts"] if task==3]
        require(child==[(first,214),(first,20),(end,20)] and
                (state["sys_attempts"][-1][1]==2)==wait,"changed parent or child order")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            saved=inspect(engine,level,terrain,path,state["placement105_cells"],switches=True)
        require(saved["subtypes"]==[subtype] and saved["record_indices"]==[0] and
                saved["placement_positions"]==state["placement105_positions"],"different saved placement")
        placed_name(engine,folder/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20/SavedCreature0",subtype)
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,
                task_handoffs=len(results),closed_companions=len(results),resumed_from_save=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
