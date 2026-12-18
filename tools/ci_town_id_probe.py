"""Independent CHL 8 controls for retained town handles and saved desire boosts."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.property_probe import bits
from tools.town_probe import read_rows


CASES={343:(0,9),344:(9,0),345:(7,0)}


def program(number,level):
    first,second=CASES[number]
    rows=read_rows("ci",Path(level))
    if 6 in rows or first==second or second not in rows:
        raise ValueError("unexpected control towns")
    x,z=rows[first]
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def find(slot,key):
        emit(2,2)
        emit(2,7,bits(float(slot)))
        emit(32,7,0,2)
        emit(3,1)
        emit(2,2,bits(float(key)))
        emit(5,0,361)
        emit(33,2,0,2)
    def write(slot,value):
        emit(2,7,bits(float(slot)),2)
        emit(2,1,6)
        emit(2,2,bits(value))
        emit(5,0,334)
    emit(22,1)
    emit(2,1,9)
    emit(2,1,5000)
    for value in (x,0.,z):
        emit(2,2,bits(value))
        emit(23,3)
    emit(2,2,bits(10.))
    emit(2,6)
    emit(5,0,48)
    emit(3,2,1,2)
    emit(25,1,0,2)
    find(2,first)
    write(2,.25)
    find(3,second)
    write(3,.75)
    find(4,second)
    write(4,.5)
    emit(2,2,bits(6.))
    emit(5,0,361)
    emit(3,1)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    data=b"LHVM"+words(8,0,len(code))+b"".join(code)
    data+=words(1,1,1)+b"Measure\0probe.txt\0"+words(1,0,4)
    data+=b"a\0b\0c\0d\0"+words(0,0,1,0)
    data+=words(0)+bytes(4096)+words(1,2,0)+b"Null variable\0"
    return data,len(code)


def verify(engine,level,camera,terrain,observed):
    import tempfile
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import stack_events
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames,require
    from tools.world_probe import run,program as world_program
    results=[]
    for number,(first,second) in CASES.items():
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number,level)
        require((folder/"marker.chl").read_bytes()==raw,"different authored program")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        world=checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],f"different exit state {number}")
        require(stack_events(state)==frames and state["town_ids"]==[first,first,second,second,None],
                f"different town, handle or write order {number}")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            inspection=run(engine,"ci",world_program("ci",level,"inspect")[0],"probe-world","auto",level,path)
        changes={i:b for i,slot,_,b in state["town_desires"] if slot==6}
        closed={i:b for i,slot,_,b in inspection["town_desires"] if slot==6}
        require(changes=={first:bits(.25),second:bits(.5)} and
                closed=={i:changes.get(i,0) for i in read_rows("ci",level)},f"different saved boosts {number}")
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,
                writes=9,retained_matches=6,misses=3,full_world=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
