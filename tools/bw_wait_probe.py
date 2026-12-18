"""Verify BW wait, call and return order against four independently closed test profiles."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.property_probe import snapshot
from tools.start_events import parse_frames
from tools.world_probe import run
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require


def program(profile,turns,*,nested=False,sibling=False,owner=1,seconds=8.5,guarded=False,repeated=False):
    require(profile=="bw120" and 1<=turns<=5 and owner in (1,2),"invalid wait control")
    require(not guarded or (nested and not sibling),"guard needs a single call chain")
    require(not repeated or guarded,"repeated waits need a completed guard")
    code=[]
    table=bytearray()
    def emit(op,kind,value=0,mode=0):
        code.append(words(op,mode,kind,value,len(code)+1))
    def signal(value):
        emit(2,6,value)
        emit(5,0,445)
    def wait(duration):
        signal(0)
        retry=len(code)
        emit(2,2,bits(duration))
        emit(21,2)
        emit(1,1,retry)
        signal(1)
    count=3 if nested else 1
    require(nested or not sibling,'sibling requires nested calls')
    for i in range(1,count+1+int(sibling)):
        start=len(code)
        table+=f"Step{i}\0clock.txt\0".encode()+words(1,0,0,start,0,i)
        emit(22,1)
        if i==1:
            for _ in range(turns):
                emit(25,1,0,1)
        if sibling and i==owner:
            emit(24,1,4,1)
        if i>count:
            signal(0)
            emit(25,1,0,1)
            signal(1)
        elif i==count:
            wait(seconds)
            if guarded:
                # Elapsed time before the successful equality is discarded.
                for _ in range(68):
                    emit(25,1,0,1)
                guard=len(code)
                emit(2,2)
                emit(2,2)
                emit(14,2)
                emit(1,1,guard)
                wait(3.5)
                # This time the four prior yields count toward the interval.
                for _ in range(4):
                    emit(25,1,0,1)
                wait(3.5)
                if repeated:
                    # The diagnostic host stops while retrying interval 32.
                    # Ask for one more complete interval on the same task.
                    for _ in range(30):
                        wait(3.5)
        else:
            signal(1)
            emit(24,1,i+1)
            signal(0)
        emit(25,1)
        emit(20,1,len(code)+2,1)
        code[start]=words(22,0,1,len(code),start+1)
        emit(27,1)
        emit(0,0)
    return b"LHVM"+words(7,0,len(code))+b"".join(code)+words(1,1,count+int(sibling))+table+words(0),len(code)

CASES=({},dict(nested=True),dict(nested=True,sibling=True),dict(nested=True,sibling=True,owner=2))


def execute(engine,level,camera,terrain,i,*,seconds=8.5,status=0):
    raw,_=program("bw120",2 if i==2 else 5,**CASES[i],seconds=seconds)
    state=run(engine,"bw120",raw,"probe-scene","auto",level,camera,terrain,
              "--session=0000,dialogue,waits,trace",status=status)
    return raw,state


def verify(engine,level,camera,terrain,observed,guarded=False):
    results=[]
    for i,case in enumerate((*CASES,dict(nested=True,guarded=True)) if guarded else CASES):
        extra=case.get("guarded",False)
        folder=observed/f"sync{538 if extra else 212+i}"/"bw120"
        if extra:
            raw,_=program("bw120",5,**case)
            state=run(engine,"bw120",raw,"probe-scene","auto",level,camera,terrain,
                      "--session=0000,dialogue,waits,trace")
            require(state["wait_updates"]==[85,35,31] and state["instructions"]==807,
                    "guard did not reset the task clock")
        else:
            raw,state=execute(engine,level,camera,terrain,i)
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"bw120")
        checked_slot(folder,"first","bw120",player="_T_e_s_t")
        save=snapshot("bw120",folder,engine,raw,"first")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==(4 if case.get("sibling") else 3 if case else 1) and
                save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],"different exit state")
        loop={}
        for tick,op,value in state["presentation_commands"]:
            require(op==445,"unrelated signal")
            loop.setdefault(tick,[]).append(("POP",value))
        require(loop==frames and not state["clock_advanced"] and not state.get("queued_tasks"),
                "signal order or update mismatch")
        results.append([min(loop),max(loop),state["instructions"]])
    report=dict(profile="bw120",seconds=8.5,start_last_instructions=results)
    if guarded:
        report["additional_waits"]=[3.5,3.5]
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--guarded",action="store_true",help="also check independent control 538")
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
