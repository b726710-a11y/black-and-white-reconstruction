"""Independent CI position and reference controls for class 4 local assignments."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.property_probe import bits


CASES={346:((78,36,83,85),0),347:((85,83,36,78),1),348:((36,78,36,83,85,78,36,36,78,78,36,36,36),2)}
POINTS=((634.251,0.,734.425),(777.5,53.,740.),(239.125,127.,385.375),(614.25,18.75,745.5))


def coordinates(number,index):
    shift=CASES[number][1]
    if shift<2:
        return POINTS[(index+shift)%len(POINTS)]
    return (654.25+3.625*index,104.25,750.5+4.125*(index%4))


def program(number,*,focus=None,delay=0,residents=None,commands=None):
    if residents:
        kinds,shift=residents,0
    elif focus is not None:
        kinds,shift=(36,)*4,0
    else:
        kinds,shift=CASES[number]
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def sample():
        for i in range(len(kinds)):
            emit(2,7,bits(float(i+1)),2)
            emit(5,0,20)
            for _ in range(3):
                emit(3,3)
    emit(22,1)
    for _ in range(1+delay):
        emit(25,1,0,2)
    for i,kind in enumerate(kinds):
        emit(2,2)
        emit(2,7,bits(float(i+1)))
        emit(32,7,0,2)
        emit(3,1)
        emit(2,1,4)
        emit(2,1,kind)
        for value in coordinates(348 if focus is not None or residents else number,i):
            emit(2,2,bits(value))
            emit(23,3)
        emit(5,0,24)
        emit(33,2,0,2)
    if commands:
        commands(emit,sample)
    if focus:
        for i in range(len(kinds)):
            emit(2,7,bits(float(i+1)),2)
            for value in focus:
                emit(2,2,bits(value))
                emit(23,3)
            emit(5,0,31)
    sample()
    if shift!=2 and delay!=40:
        emit(25,1,0,2)
        sample()
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    data=b"LHVM"+words(8,0,len(code))+b"".join(code)
    data+=words(1,1,1)+b"Measure\0probe.txt\0"+words(1,0,len(kinds))
    data+=b"".join(f"person{i}\0".encode() for i in range(len(kinds)))+words(0,0,1,0)
    data+=words(0)+bytes(4096)+words(1,2,0)+b"Null variable\0"
    return data,len(code)


def verify(engine,level,camera,terrain,observed,*,cases=CASES,source=program,check_focus=None):
    import json
    import subprocess
    import tempfile
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import stack_events
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames,require
    from tools.world_probe import run
    results=[]
    moved=responses=0
    for number in cases:
        folder=observed/f"sync{number}"/"ci"
        raw,_=source(number)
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
        require(stack_events(state)==frames,f"different position or handle {number}")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            action="inspect-steering" if check_focus else "inspect-residents"
            result=subprocess.run([engine,action,"ci",level,path],
                                  timeout=8,capture_output=True)
            require(not result.returncode,result.stderr[:200])
            info=json.loads(result.stdout)
        rows=sorted(info["moving_residents"])
        initial=state["island_origins"]
        require(not info["world_loaded"] and not info["executed"] and rows and
                [row[1:4] for row in rows]==[row[1:] for row in initial],
                f"different saved origin, subtype or order {number}")
        if check_focus is not None:
            check_focus(number,state,info)
        directions={r[0]:r[3] for r in info.get("resident_destinations",[])}
        for saved_id,_,x,z,px,pz,cx,cz,dx,dz,elapsed in rows:
            if elapsed:
                same=(px+dx,pz+dz)==(cx,cz)
                require((x,z)!=(cx,cz) and directions.get(saved_id,True)==same and
                        elapsed==save["ticks"]-max(frames),f"different last movement {number}")
                moved+=1
            else:
                require(check_focus and (x,z)==(px,pz)==(cx,cz) and save["ticks"]==max(frames),
                        f"unexpected stationary state {number}")
        responses+=len(state["position_words"])//3
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,
                moving_records=moved,position_responses=responses,full_world=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
