"""Four BW 1.20 presentation scopes. No claim about original audio or pixels."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.property_probe import snapshot
from tools.start_events import parse_frames,require
from tools.world_probe import run
from sdk.markers import autorun,words


def program(variant,music=False):
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    emit(25,1,0,1)
    emit(2,6,int(variant==1))
    emit(5,0,445)
    for service in ((120,30) if variant==1 else (30,120)):
        emit(5,0,service)
        emit(3,1)
    emit(5,0,128)
    for flag in (1,0):
        emit(2,6,flag)
        emit(5,0,32)
        if music:
            if flag:
                emit(2,1,53+variant)
                emit(5,0,44)
            else:
                emit(5,0,45)
        emit(25,1,0,1)
    for service in (129,31,121):
        emit(5,0,service)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=words(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    return autorun(7,b"".join(code)),len(code)


def verify(engine,level,camera,terrain,observed):
    instructions=[]
    for number,case,music in ((158,0,False),(159,1,False),(184,1,True),(185,0,True)):
        folder=observed/f"sync{number}"/"bw120"
        raw,_=program(case,music)
        require(raw==(folder/"marker.chl").read_bytes(),"different author program")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"bw120")
        checked_slot(folder,"first","bw120",player="_T_e_s_t")
        save=snapshot("bw120",folder,engine,raw,"first")
        state=run(engine,"bw120",raw,"probe-scene","auto",level,camera,terrain,"--session=0000,dialogue,trace")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],"different exit state")
        extra=[("POP",53+case)] if music else []
        require(frames=={2:[("POP",case),("PUSH",1,6),("PUSH",1,6),("POP",1)]+extra,3:[("POP",0)]},
                "unexpected operand, response or update")
        commands=[[2,445,case],[2,32,1]]
        commands+=([[2,44,53+case],[3,32,0],[3,45,0]] if music else [[3,32,0]])
        require(state["presentation_commands"]==commands and state.get("music_request")==(0 if music else None) and
                state["alignment_music_enabled"]==case and not state["widescreen"] and
                state["camera_events"]==["acquire","release"] and
                state["dialogue_events"]==["begin","end"] and state["speed_events"]==["begin","end"],
                "different presentation scope")
        require([row[-1] for row in state["sys_attempts"]][1:3]==([120,30] if case else [30,120]),
                "different acquisition order")
        instructions.append(save["instructions"])
    return dict(profile="bw120",instructions=instructions,rendering_verified=False,audio_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
