"""CI dialogue, camera and speed ownership around widescreen changes."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import autorun,words
from tools.bookmark_probe import checked_slot
from tools.ci_prefix_probe import stack_events
from tools.property_probe import snapshot
from tools.start_events import parse_frames,require
from tools.world_probe import run


CASES={393:((1,1),(0,1)),394:((1,12),(0,2),(1,8),(0,1))}


def program(number):
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    emit(25,1,0,2)
    for service in (114,27):
        emit(5,0,service)
        emit(3,1)
    emit(5,0,122)
    for flag,updates in CASES[number]:
        emit(2,6,flag)
        emit(5,0,29)
        for _ in range(updates):
            emit(25,1,0,2)
    for service in (123,28,115):
        emit(5,0,service)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    return autorun(8,b"".join(code)),len(code)


def verify(engine,level,camera,terrain,observed):
    results=[]
    for number,transitions in CASES.items():
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        require(raw==(folder/"marker.chl").read_bytes(),"different authored program")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        checked_slot(folder,"first","ci",player="_T_e_s_t")
        save=snapshot("ci",folder,engine,raw,"first")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,"--session=0000,dialogue,trace")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],"different exit state")
        tick=2
        expected=[]
        for flag,updates in transitions:
            expected.append([tick,29,flag])
            tick+=updates
        # The closing calls have no stack traffic in the reference log.
        # Check their turn and order separately, including the empty batch.
        calls=[[row[0],row[-1]] for row in state["sys_attempts"]]
        scope=[[2,op] for op in (114,27,122)]+[row[:2] for row in expected]
        scope+=[[tick,op] for op in (123,28,115)]
        require(calls==scope and tick not in frames and stack_events(state)=={**frames,tick:[]} and
                state["presentation_commands"]==expected and
                not state["widescreen"] and state["camera_events"]==["acquire","release"] and
                state["dialogue_events"]==["begin","end"] and state["speed_events"]==["begin","end"],
                "different presentation scope")
        results.append([number,sum(map(len,frames.values())),save["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,
                transitions=6,rendering_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
