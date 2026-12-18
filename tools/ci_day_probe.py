"""Authored CI controls for day conversion, pausing and elapsed time."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import autorun,words
from tools.property_probe import bits


CASES={385:(16.,False),386:(12.,True),387:(7.3,False),388:(23.98,True)}
HOURS=(8.,12.,16.,20.,6.5,7.3,3.5,7.5,8.5,15.5,22.,1.25)


def program(number):
    hour,running=CASES[number]
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def read():
        emit(5,0,107)
        emit(3,2)
    emit(22,1)
    emit(25,1,0,2)
    for value in (*HOURS,hour):
        emit(2,2,bits(value))
        emit(5,0,106)
        read()
    emit(2,6,int(running))
    emit(5,0,281)
    read()
    for _ in range(8):
        emit(25,1,0,2)
        read()
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    return autorun(8,b"".join(code)),len(code)


def verify(engine,level,camera,terrain,observed):
    import json
    import struct
    import subprocess
    import tempfile
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import stack_events
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames,require
    from tools.world_probe import run
    def number(word):
        return struct.unpack("<f",struct.pack("<I",word))[0]
    def single(value):
        return number(bits(value))
    step=single(single(10/708)*single(.1))
    results=[]
    for n,(hour,running) in CASES.items():
        folder=observed/f"sync{n}"/"ci"
        raw,_=program(n)
        require((folder/"marker.chl").read_bytes()==raw,"different authored program")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        world=checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],f"different exit state {n}")
        require(stack_events(state)==frames and state["day_running"]==int(running) and
                state["day_requests"]==list(map(bits,(*HOURS,hour))),f"different clock responses {n}")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            result=subprocess.run([engine,"inspect-day","ci",level,path],timeout=8,capture_output=True)
            require(not result.returncode and path.read_bytes()==world,result.stderr[:200])
            info=json.loads(result.stdout)
        # CHL reads at the beginning of each turn. The closed slot includes
        # the final world update after the last callback.
        remaining=event["updates"]-max(frames)+1
        require(0<remaining<=512,"unmeasured time gap")
        expected=number(state["day_internal"])
        if running:
            for _ in range(remaining):
                expected=single(expected+step)
                if expected>=24:
                    expected=single(expected-24.)
        require(not info["executed"] and not info["world_loaded"] and
                info["day_running"]==int(running) and info["day_internal"]==bits(expected),
                f"different saved clock or running flag {n}")
        results.append([n,sum(map(len,frames.values())),state["instructions"],len(state["day_reads"])])
    return dict(profile="ci",case_operations_instructions_reads=results,
                closed_clocks=len(results),full_world=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
