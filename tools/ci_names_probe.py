"""Independent CHL 8 name ID and persistent record controls."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.bookmark_probe import checked_slot
from tools.ci_prefix_probe import stack_events
from tools.placement105_probe import inspect,samples
from tools.property_probe import bits,snapshot
from tools.start_events import parse_frames,require
from tools.world_probe import run


CASES={
    319: (),
    320: ((1,5033),(2,5035),(3,5036)),
    321: ((3,5033),(1,5035),(2,5036)),
    322: ((2,5035),(1,5033),(3,5036),(3,5035),(1,5036),(2,5033)),
}


def program(number):
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def read(slot):
        emit(2,7,bits(float(slot)),2)
    emit(22,1)
    emit(25,1,0,2)
    for slot,(kind,point) in enumerate(zip((47,47,12),samples(1)[:3],strict=True),1):
        emit(2,1,kind)
        emit(2,1,12)
        for v in point:
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,24)
        emit(3,2,slot,2)
    emit(25,1,0,2)
    for slot,text in CASES[number]:
        read(slot)
        emit(2,1,text)
        emit(5,0,336)
    for slot in (2,1,3):
        read(slot)
        emit(5,0,249)
        emit(3,1)
        read(slot)
        emit(5,0,20)
        for _ in range(3):
            emit(3,3)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    data=b"LHVM"+words(8,0,len(code))+b"".join(code)
    data+=words(1,1,1)+b"Measure\0probe.txt\0"+words(1,0,3)+b"a\0b\0c\0"+words(0,0,1,0)
    data+=words(0)+bytes(4096)+words(1,2,0)+b"Null variable\0"
    return data,len(code)


def placed_name(engine,path,subtype=12):
    with path.open("rb") as stream:
        raw=stream.read(6007)
    result=subprocess.run([engine,"inspect-companion","ci","--placed"],input=raw,timeout=5,
                          stdout=subprocess.PIPE,check=True)
    data=json.loads(result.stdout)
    require(not data["world_loaded"] and not data["executed"] and data["placed_subtype"]==subtype,
            "invalid companion scope or subtype")
    # Compare locally only. Do not write strings or their digests into reports.
    return raw[32:32+2*data["placed_name_units"]]


def observe(engine,level,camera,terrain,observed,number,raw,assignments,highest_task=1):
    folder=observed/f"sync{number}"/"ci"
    require((folder/"marker.chl").read_bytes()==raw,"different authored program")
    with (folder/"first.log").open("rb") as stream:
        event,frames=parse_frames(stream,"ci")
    save=snapshot("ci",folder,engine,raw,"first")
    state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
              "--session=0000,dialogue,empty-player,no-import,waits,trace")
    require(save["ticks"]==event["updates"] and not save["tasks"] and
            save["highest_task"]==highest_task and save["state_roundtrip"] and save["program_prefix_matched"] and
            save["instructions"]==state["instructions"],f"different exit state {number}")
    require(stack_events(state)==frames,f"different operands, return, reference or turn {number}")
    require(state.get("placement105_names",[])==[list(item) for item in dict(assignments).items()] and
            sum(call[-1]==336 for call in state["sys_attempts"])==len(assignments),"wrong text ID or target")
    slot=folder/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20"
    world=checked_slot(folder,"first","ci",player="_T_e_s_t")
    with tempfile.TemporaryDirectory() as work:
        path=Path(work)/"20.sav"
        path.write_bytes(world)
        info=inspect(engine,level,terrain,path,state["placement105_cells"])
    require(info["placement_positions"]==state["placement105_positions"] and
            state["placement105_classes"]==[47,47,12] and info["record_indices"]==[0,1,2] and
            len(set(info["saved_ids"]))==3,"different saved placements or identities")
    names=[placed_name(engine,slot/f"SavedCreature{i}") for i in info["record_indices"]]
    return [number,sum(map(len,frames.values())),state["instructions"]],names,state


def verify(engine,level,camera,terrain,observed):
    results=[]
    for number,assignments in CASES.items():
        row,names,state=observe(engine,level,camera,terrain,observed,number,program(number)[0],assignments)
        if number==319:
            defaults=names
        elif number==320:
            require(len(set(names))==3 and names[0]!=defaults[0] and names[1:]==defaults[1:],
                    "no distinct assignment control")
            dictionary={key:names[slot-1] for slot,key in assignments}
        else:
            mapping=dict(state["placement105_names"])
            require(names==[dictionary[mapping[slot]] for slot in (1,2,3)],
                    "wrong saved target, order or overwrite")
        results.append(row)
    return dict(profile="ci",case_operations_instructions=results,
                closed_companions=12,held_out_names=6,full_world=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
