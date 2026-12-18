"""Independent CI marker placement batches and closed object records."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.property_probe import bits


CASES={326:(),327:((8,0,None),(16,0,None)),328:((8,7008,None),(16,7022,None)),
       329:((8,7008,False),(16,7022,False)),330:((16,7022,True),(8,7008,True)),
       331:((8,7008,True),(16,7022,False))}


def program(number):
    code=[]
    table=bytearray()
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def read(slot):
        emit(2,7,bits(float(slot)),2)
    def inspect(slot):
        for service in (213,214,249):
            read(slot)
            emit(5,0,service)
            emit(3,1)
        read(slot)
        emit(5,0,20)
        for _ in range(3):
            emit(3,3)
    def marker(index,slot):
        emit(2,1,1)
        emit(2,1,0)
        for v in (655.+index*9.5,50.,750.+index*3.25):
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,24)
        emit(3,2,slot,2)
    def place(slot,kind,subtype):
        emit(2,2)
        emit(2,7,bits(float(slot)))
        emit(32,7,0,2)
        emit(3,1)
        emit(2,1,kind)
        emit(2,1,subtype)
        read(slot+2)
        emit(5,0,20)
        emit(5,0,24)
        emit(33,2,0,2)
    cases=CASES[number]
    tracks=1 if cases else 3
    for task in range(1,tracks+1):
        start=len(code)
        table+=f"Measure{task}\0probe.txt\0".encode()+words(1,0,4)
        table+=b"a\0b\0c\0d\0"+words(start,0,task)
        emit(22,1)
        if tracks==3 and task==1:
            emit(25,1,0,2)
            for target in (2,3):
                emit(24,1,target,2)
        else:
            marker(2*task-2,3)
            marker(2*task-1,4)
            emit(25,1,0,2)
            if cases:
                for slot,(subtype,text,flag) in enumerate(cases,1):
                    place(slot,47,subtype)
                    if text:
                        read(slot)
                        emit(2,1,text)
                        emit(5,0,336)
                    if flag is not None:
                        emit(2,6,int(flag))
                        read(slot)
                        emit(5,0,418)
                    inspect(slot)
            else:
                for slot in (2,1):
                    place(slot,8,7)
                    inspect(slot)
            emit(25,1,0,2)
            inspect(1)
            inspect(2)
        emit(25,1)
        emit(20,1,len(code)+2,2)
        code[start]=words(22,1,1,len(code),start+1)
        emit(27,1)
        emit(0,0,0,0)
    data=b"LHVM"+words(8,0,len(code))+b"".join(code)+words(1,1,tracks)+table
    data+=words(0,0)+bytes(4096)+words(1,2,0)+b"Null variable\0"
    return data,len(code)


def verify_siblings(engine,level,camera,terrain,observed):
    import json
    import subprocess
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import stack_events
    from tools.placement_probe import coordinate_file
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames,require
    from tools.world_probe import run
    folder=observed/"sync326/ci"
    raw,_=program(326)
    with (folder/"first.log").open("rb") as stream:
        event,frames=parse_frames(stream,"ci")
    save=snapshot("ci",folder,engine,raw,"first")
    world=checked_slot(folder,"first","ci",player="_T_e_s_t")
    state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
              "--session=0000,dialogue,empty-player,no-import,waits,trace")
    require(save["ticks"]==event["updates"] and not save["tasks"] and
            save["highest_task"]==3 and save["state_roundtrip"] and save["program_prefix_matched"] and
            save["instructions"]==state["instructions"],"different sibling exit state")
    require(stack_events(state)==frames and len(state["placement_cells"])==4,
            "different sibling position, order or return")
    path=folder/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20/20.sav"
    saved=subprocess.run([engine,"inspect-placements","ci",level,terrain,path],
                         input=coordinate_file(state["placement_cells"]),timeout=8,stdout=subprocess.PIPE,check=True)
    with path.open("rb") as stream:
        require(stream.read(len(world)+1)==world,"world input changed")
    require(json.loads(saved.stdout)["placement_positions"]==state["placement_positions"],
            "different saved sibling placement")
    return [326,sum(map(len,frames.values())),state["instructions"]]


def verify(engine,level,camera,terrain,observed):
    import tempfile
    from tools.bookmark_probe import checked_slot
    from tools.ci_names_probe import placed_name
    from tools.ci_prefix_probe import stack_events
    from tools.placement105_probe import inspect
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames,require
    from tools.world_probe import run
    results=[]
    defaults={}
    learned={}
    for number,rows in CASES.items():
        if not rows:
            continue
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        require((folder/"marker.chl").read_bytes()==raw,"different authored program")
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
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            info=inspect(engine,level,terrain,path,state["placement105_cells"],switches=True)
        require(info["placement_positions"]==state["placement105_positions"] and
                info["subtypes"]==[row[0] for row in rows] and
                state["placement105_classes"]==[47,47] and info["record_indices"]==[0,1] and
                len(set(info["saved_ids"]))==2,"different saved placements or identities")
        slot=folder/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20"
        require(state.get("placement105_names",[])==[[3+i,key] for i,(_,key,_) in enumerate(rows) if key],
                "name assignment differs")
        commands=[[i+3,int(flag)] for i,(_,_,flag) in enumerate(rows) if flag is not None]
        require(state.get("placement105_switches",[])==commands and
                info["switches"]==[int(flag is not False) for _,_,flag in rows],"different switch or target")
        for idx,(subtype,key,flag) in zip(info["record_indices"],rows,strict=True):
            result=placed_name(engine,slot/f"SavedCreature{idx}",subtype)
            if not key:
                defaults[subtype]=result
            elif number==328:
                require(result!=defaults[subtype],"unchanged default name")
                learned[key]=result
            else:
                require(result==learned[key],"changed name or wrong slot")
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,
                closed_companions=10,held_out_names=6,full_world=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
