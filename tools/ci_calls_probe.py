"""Independent CI controls for two pending invocations of the same script."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.property_probe import bits


CASES={332:((2,3),8,0),333:((3,2),16,1),334:((2,3),8,1)}
STAGGERED={415:((2,3),8,1),416:((3,2),16,1)}
SHARED={507:((3,2),16,1),508:((2,3),8,1),509:((2,3),16,1)}


def program(number,*,settings=(),matched_tattoo=(),properties=(),property_delay=0,
            first_delay=0,first_name=5033):
    order,subtype,delay=(CASES | STAGGERED | SHARED)[number]
    globals_count=int(number in SHARED)
    code=[]
    table=bytearray()
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def index(slot):
        # Only the second caller's companion outlives its local frame.
        return slot if task==3 and slot==1 else globals_count+slot
    def read(slot):
        emit(2,7,bits(float(index(slot))),2)
    def inspect():
        for service in (213,214,249):
            read(1)
            emit(5,0,service)
            emit(3,1)
    def literal(kind,sub,point,slot):
        emit(2,1,kind)
        emit(2,1,sub)
        for value in point:
            emit(2,2,bits(value))
            emit(23,3)
        emit(5,0,24)
        emit(3,2,index(slot),2)
    for task in range(1,5):
        start=len(code)
        table+=f"Measure{task}\0probe.txt\0".encode()+words(1,globals_count,2)
        table+=b"a\0b\0"+words(start,int(task==4),task)
        emit(22,1)
        if task==1:
            emit(25,1,0,2)
            for target in order:
                emit(24,1,target,2)
        elif task in (2,3):
            if task==2:
                literal(47,12,(634.25,32.25,734.125),1)
            else:
                literal(1,0,(655.,50.,750.),2)
            emit(25,1,0,2)
            if task==3:
                if number==509:
                    for _ in range(6):
                        emit(25,1,0,2)
                emit(2,2)
                emit(2,7,bits(1.))
                emit(32,7,0,2)
                emit(3,1)
                emit(2,1,47)
                emit(2,1,subtype)
                read(2)
                emit(5,0,20)
                emit(5,0,24)
                emit(33,2,0,2)
            read(1)
            emit(2,1,first_name if task==2 else 7008 if subtype==8 else 7022)
            emit(5,0,336)
            if task==2:
                for _ in range(first_delay+int(number in STAGGERED)):
                    emit(25,1,0,2)
            read(1)
            emit(24,1,4)
            if properties:
                value,action=properties[task-2]
                if value is not None:
                    emit(2,1,8)
                    read(1)
                    emit(30,0,1,0)
                    emit(30,0,1,0)
                    emit(5,2,18)
                    emit(3,1)
                    emit(2,2,bits(value))
                    emit(5,2,19)
                if action is not None:
                    read(1)
                    for v in (1,action,1):
                        emit(2,1,v)
                    emit(2,2,bits(1.))
                    emit(5,0,68)
                for step in range(property_delay+1):
                    if step==1:
                        inspect()
                    if step:
                        emit(25,1,0,2)
                    emit(2,1,8)
                    read(1)
                    emit(5,0,18)
                    emit(3,1)
            if not property_delay:
                inspect()
        else:
            emit(3,2,index(1),2)
            emit(2,2)
            emit(3,2,index(2),2)
            if delay:
                emit(25,1,0,2)
            for service,enabled,*parameters in settings:
                emit(2,6,enabled)
                read(1)
                for value in parameters:
                    emit(2,1,value)
                emit(5,0,service)
            if matched_tattoo:
                emit(2,2)
                emit(2,7,bits(2.))
                emit(32,7,0,2)
                emit(3,1)
                read(1)
                emit(5,0,214)
                emit(23,2)
                emit(33,2,0,2)
                for wanted in matched_tattoo:
                    read(2)
                    emit(2,1,wanted)
                    emit(23,2)
                    emit(14,2)
                emit(13,1)
                emit(1,1,len(code)+5,2)
                emit(2,6,1)
                read(1)
                emit(2,1,1)
                emit(5,0,496)
            inspect()
        emit(25,1)
        emit(20,1,len(code)+2,2)
        code[start]=words(22,1,1,len(code),start+1)
        emit(27,1)
        emit(0,0,0,0)
    data=b"LHVM"+words(8,globals_count)+b"shared\0"*globals_count+words(len(code))+b"".join(code)+words(1,1,4)+table
    data+=words(0,0)+bytes(4096)+words(1+globals_count,2,0)+b"Null variable\0"
    if globals_count:
        data+=words(2,0)+b"shared\0"
    return data,len(code)


def replay(engine,level,camera,terrain,folder,number,raw,order,*,synchronous=2):
    """Match the closed task, every stack event and both callers."""
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import stack_events
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames,require
    from tools.world_probe import run
    require((folder/"marker.chl").read_bytes()==raw,"different authored program")
    with (folder/"first.log").open("rb") as stream:
        event,frames=parse_frames(stream,"ci")
    save=snapshot("ci",folder,engine,raw,"first")
    world=checked_slot(folder,"first","ci",player="_T_e_s_t")
    state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
              "--session=0000,dialogue,empty-player,no-import,waits,trace")
    require(save["ticks"]==event["updates"] and not save["tasks"] and
            save["highest_task"]==1+len(order)+synchronous and save["state_roundtrip"] and save["program_prefix_matched"] and
            save["instructions"]==state["instructions"],f"different exit state {number}")
    require(stack_events(state)==frames and state["async_starts"]==list(order) and
            state["calls"]==synchronous and not state["queued_tasks"] and
            (state["blocked_calls"]==[] if synchronous else "blocked_calls" not in state),
            f"different calls, reference or turn {number}")
    return state,world,frames


def verify(engine,level,camera,terrain,observed,staggered=False,shared=False):
    import tempfile
    from tools.ci_names_probe import placed_name
    from tools.placement105_probe import inspect
    from tools.start_events import require
    results=[]
    cases=SHARED if shared else STAGGERED if staggered else CASES
    for number,(order,subtype,delay) in cases.items():
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        state,world,frames=replay(engine,level,camera,terrain,folder,number,raw,order)
        if shared:
            require(state["object_globals"]==[[1,3]],"companion lost when its caller returned")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            info=inspect(engine,level,terrain,path,state["placement105_cells"],switches=True,shared=shared)
        if shared:
            require(info["record_variants"]==[0,6] and not info["world_loaded"] and
                    not info["executed"],"different shared companion record")
        require(info["placement_positions"]==state["placement105_positions"] and
                info["subtypes"]==[12,subtype] and info["record_indices"]==[0,1] and
                len(set(info["saved_ids"]))==2,"different saved placements or identities")
        slot=folder/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20"
        for index,kind in enumerate(info["subtypes"]):
            placed_name(engine,slot/f"SavedCreature{index}",kind)
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,
                synchronous_calls=2*len(results),closed_companions=2*len(results),full_world=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--staggered",action="store_true")
    group.add_argument("--shared",action="store_true")
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
