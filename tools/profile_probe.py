"""Verify the empty Creature Isle test profile before and after a load request."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words,autorun
from tools.start_events import require
from tools.property_probe import bits


def program(profile,alternate=False):
    require(profile=="ci","wrong player profile")
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def query():
        emit(2,2,bits(1.))
        emit(5,0,190)
        emit(5,0,249)
        emit(3,1)
    emit(22,1)
    emit(25,1,0,2)
    query()
    for value in ((645.,13.,765.) if alternate else (614.25,18.75,745.5)):
        emit(2,2,bits(value))
        emit(23,3)
    emit(5,0,243)
    query()
    for i in range(4):
        emit(25,1,0,2)
        query()
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    return autorun(8,b"".join(code)),len(code)+4


def verify(engine,level,editor,terrain,observed):
    from tools.bookmark_probe import checked_slot
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames
    from tools.world_probe import run
    profile="ci"
    lookup=[("POP",bits(1.)),("PUSH",0,4),("POP",0),("PUSH",0,6)]
    for i,point in enumerate(((614.25,18.75,745.5),(645.,13.,765.))):
        folder=observed/("profile"+str(30+i))/profile
        data,n=program(profile,bool(i))
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,profile)
        expected={2:lookup+[("POP",bits(v)) for v in reversed(point)]+lookup}
        expected.update({frame:lookup for frame in range(3,7)})
        require(frames==expected,"load request or host observations differ")
        state=snapshot(profile,folder,engine,data,"first")
        require(state["state_roundtrip"] and state["program_prefix_matched"] and not state["tasks"]
                and state["highest_task"]==1 and state["ticks"]==event["updates"] and
                state["instructions"]==n==45,"unmatched test program or exit")
        checked_slot(folder,"first",profile)
        result=run(engine,profile,data,"probe-scene","auto",level,editor,terrain,
                   "--session=0000,dialogue,empty-player,no-import")
        require(result["missing_import_at"]==list(map(bits,point)) and result["valid_reads"]==[0]*6
                and result["empty_player_reads"]==6 and result["instructions"]==n,
                "reader disagrees with empty-profile observations")
    return dict(profile=profile,host="Wine",native="probe-scene",cases=2,
                presence_checks=12,imported=False,world_loaded=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","editor","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
