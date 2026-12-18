"""CI resident motion controls with matched untreated residents and optional animation."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.ci_resident_probe import program as residents
from tools.property_probe import bits,snapshot
from tools.bookmark_probe import checked_slot
from tools.ci_prefix_probe import stack_events
from tools.start_events import parse_frames,require
from tools.world_probe import run


KINDS=(83,78,78,83)
PAIR=((1,371),(3,403))
CASES={397:(0,()),398:(0,PAIR),399:(39,((2,403),(4,371))),400:(40,PAIR)}


def program(number):
    delay,requests=CASES[number]
    def controls(emit,sample):
        for service in (114,27):
            emit(5,0,service)
            emit(3,1)
        emit(5,0,122)
        emit(2,6,1)
        emit(5,0,29)
        emit(2,1,32)
        emit(5,0,319)
        for slot in range(1,len(KINDS)+1):
            emit(2,6,1)
            emit(2,7,bits(float(slot)),2)
            emit(5,0,283)
        for slot,action in requests:
            emit(2,7,bits(float(slot)),2)
            emit(2,1,action)
            emit(2,2,bits(1.0))
            emit(7,2)
            emit(5,0,456)
        emit(2,1,31)
        emit(5,0,319)
        emit(2,6,0)
        emit(5,0,29)
        for service in (123,28,115):
            emit(5,0,service)
    return residents(number,delay=delay,residents=KINDS,commands=controls)


def verify(engine,level,camera,terrain,observed):
    results=[]
    controls={}
    for number,(delay,commands) in CASES.items():
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        require((folder/"marker.chl").read_bytes()==raw,"different authored program")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        world=checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace")
        require(save["ticks"]==event["updates"]==42 and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],f"different exit state {number}")
        require(stack_events(state)==frames,f"different operations {number}")
        turn=2+delay
        require(state.get("clip_commands",[])==[[turn,i,clip] for i,clip in commands],
                f"different request order {number}")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            result=subprocess.run([engine,"inspect-animations","ci",level,path],
                                  timeout=8,capture_output=True)
            require(not result.returncode and path.read_bytes()==world,result.stderr[:200])
            info=json.loads(result.stdout)
        rows=sorted(info["animation_residents"])
        require(not info["world_loaded"] and not info["executed"] and
                len(rows)==len(state["island_origins"])==len(KINDS) and
                [r[0] for r in rows]==list(range(rows[0][0],rows[0][0]+len(rows))),"saved identity order")
        observed_clips=[]
        for (saved,kind,clip,loop,elapsed,px,pz,x,z),(slot,subtype,ox,oz) in zip(rows,state["island_origins"],strict=True):
            require(kind==subtype==KINDS[slot-1] and saved-rows[0][0]+1==slot and
                    elapsed==save["ticks"]-max(frames),f"different resident {number}")
            if not elapsed:
                require((ox,oz)==(px,pz)==(x,z),f"different initial position {number}")
            if clip:
                observed_clips.append([slot,clip,loop])
        require(state.get("resident_clips",[])==observed_clips and len(observed_clips)==len(commands),
                f"different clip state {number}")
        if delay==0:
            controls[number]=[r[:2]+r[4:] for r in rows]
        results.append([number,sum(map(len,frames.values())),state["instructions"],save["ticks"]-turn])
    require(controls[397]==controls[398],"animation changed movement in the paired control")
    return dict(profile="ci",case_operations_instructions_age=results,saved_residents=16,active_clips=6,
                movement_pairs=4,rendered=False,restarted=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
