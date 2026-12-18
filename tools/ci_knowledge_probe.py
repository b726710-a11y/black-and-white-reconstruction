"""Private CI action-list queries, including an empty target on every turn."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.learning_probe import options,companion
from tools.request_probe import program as request
from tools.start_events import parse_host_frames,require


def program(number):
    case={428:5,429:6,524:5,525:6}[number]
    opt=options(case)
    if number in (524,525):
        # Keep all other property and validity calls within their original
        # range. Only the action-list queries continue after age nine.
        opt.update(ticks=45,knowledge_only_after=10)
    return request("ci",**opt,extended_reads=True)


def verify(engine,level,camera,terrain,observed,*,extended=False):
    from tools.ci_prefix_probe import stack_events
    from tools.property_probe import snapshot
    from tools.world_probe import run
    results=[]
    signatures=[]
    ages=44 if extended else 9
    for number in ((524,525) if extended else (428,429)):
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        require((folder/"marker.chl").read_bytes()==raw,"different authored input")
        with (folder/"first.log").open("rb") as stream:
            event,frames,extra=parse_host_frames(stream)
        saved=snapshot("ci",folder,engine,raw,"first")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace")
        require(saved["ticks"]==event["updates"] and not saved["tasks"] and
                saved["highest_task"]==1 and saved["state_roundtrip"] and saved["program_prefix_matched"] and
                saved["instructions"]==state["instructions"] and
                len(extra)==saved.get("pending_global_floats",0),f"different exit state {number}")
        require(stack_events(state)==frames,f"different operations or reference lifetime {number}")
        first=companion(engine,folder,"first")
        require(first["stage"]==state["fallback_stage"]==13 and first["elapsed"]==saved["ticks"]-5 and
                first["learning_enabled"]==state["learning_enabled"] and
                first["action_lists"]==state["action_lists"],"different companion state")
        known=[int(i in first["action_lists"][0]) for i in range(6)]
        signatures.append(known)
        row=[[0,0]]+[[i,v] for i,v in enumerate(known)]
        require(state["knowledge_reads"]==row*ages and
                [c[0] for c in state["sys_attempts"] if c[-1]==484]==[t for t in range(6,6+ages) for _ in row] and
                all(t<=14 or op==484 for t,_,_,_,op in state["sys_attempts"]),
                "different age or reply for empty and assigned targets")
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    require(signatures[0][0]!=signatures[1][0] and signatures[0][5]!=signatures[1][5],
            "missing action list contrast")
    return dict(profile="ci",case_operations_instructions=results,replies=14*ages,
                empty_targets=2*ages,learning_verified=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--extended",action="store_true",help="verify the two 44-update read controls")
    print(json.dumps(verify(**vars(parser.parse_args()))))
