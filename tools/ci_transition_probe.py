"""Sample the CI widescreen completion flag on both edges in authored programs."""
import argparse
import json
from pathlib import Path
import tempfile
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import autorun,words
from tools.bookmark_probe import checked_slot
from tools.ci_prefix_probe import stack_events
from tools.property_probe import snapshot
from tools.start_events import parse_frames,require
from tools.world_probe import run


CASES={401:(0,18,18),402:(6,13,16),403:(0,37,3),404:(1,5,32)}


def program(number):
    delay,wide,normal=(1,1,1) if number==405 else CASES[number]
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    for _ in range(1+delay):
        emit(25,1,0,2)
    for service in (114,27):
        emit(5,0,service)
        emit(3,1)
    emit(5,0,122)
    for flag,updates in ((1,wide),(0,normal)):
        emit(2,6,flag)
        emit(5,0,29)
        for i in range(updates):
            if i:
                emit(25,1,0,2)
            emit(5,0,126)
            if number==405 and flag:
                emit(1,1,len(code)-1)
            else:
                emit(3,1)
        if number!=405:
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
    differences=[]
    for number in (*CASES,405):
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        require((folder/"marker.chl").read_bytes()==raw,"different authored program")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        checked_slot(folder,"first","ci",player="_T_e_s_t")
        save=snapshot("ci",folder,engine,raw,"first")
        def replay(*args,status=0):
            return run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                       *args,"--session=0000,dialogue,trace",status=status)
        stopped=replay(status=3)
        require(stopped["stop"]["reason"]=="widescreen_clock_required" and
                stopped["widescreen_queries"]==[[min(frames),0]] and stopped["stack"]==[],
                "missing clock silently inferred")
        with tempfile.TemporaryDirectory() as work:
            time=Path(work)/"wide.tsv"
            time.write_bytes(b"0\t2000\n"+b"".join(f"{i}\t{i*100}\n".encode() for i in range(1,43)))
            state=replay("--ci-transition",time)
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],f"different exit state {number}")
        expected=stack_events(state)
        for tick in sorted(set(frames)|set(expected)):
            actual=frames.get(tick,[])
            predicted=expected.get(tick,[])
            require(len(actual)==len(predicted),"different request count")
            for left,right in zip(actual,predicted,strict=True):
                if left!=right:
                    require({left,right}=={("PUSH",1,6),("PUSH",0,6)},"different control")
                    differences.append([number,tick,left[1],right[1]])
        results.append([number,sum(map(len,frames.values())),state["instructions"],
                        len(state["widescreen_queries"])])
    # Keep both failures reproducible. A new difference is a regression.
    # A clock change also needs a fresh review against these fixed inputs.
    require(differences==[[402,34,0,1],[404,12,1,0]],"uniform clock comparison changed")
    return dict(profile="ci",case_operations_instructions_queries=results,
                uniform_clock_differences=differences,original_clock_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--uniform",action="store_true",help="Require an exact match with 100 ms per update")
    args=parser.parse_args()
    uniform=vars(args).pop("uniform")
    result=verify(**vars(args))
    print(json.dumps(result))
    if uniform and result["uniform_clock_differences"]:
        raise SystemExit(1)
