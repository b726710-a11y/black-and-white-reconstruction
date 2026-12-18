"""Private controls for two independent creations at marker positions."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.ci_placed_probe import program as create

CASES={438:(315,()),439:(315,(1,0)),440:(316,(0,1)),441:(317,(1,1)),
       442:(315,(1,0)),443:(317,(0,1))}


def program(number):
    template,switches=CASES[number]
    return create(template,object_type=(41,16),switches=switches,global_targets=number in (442,443))


def verify(engine,level,camera,terrain,observed):
    import json
    import subprocess
    import tempfile
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import stack_events
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames,require
    from tools.world_probe import run
    results=[]
    controls=0
    for number,(_,switches) in CASES.items():
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        require(raw==(folder/"marker.chl").read_bytes(),"different authored input")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        world=checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],f"different exit state {number}")
        require(stack_events(state)==frames and state["completed"],f"different stack {number}")
        # A local variable is released at the end of the task. Globals
        # outlive the task. Neither word of a global is popped on exit.
        released=[old for _,_,old,new in state["sys_references"] if old in (3,4) and not new]
        global_targets=number in (442,443)
        require(released==([] if global_targets else [4,3]),"changed reference lifetime")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            result=subprocess.run([engine,"inspect-feature-cells","ci",level,path,"--layout=117"],
                                  timeout=6,check=True,stdout=subprocess.PIPE)
            require(path.read_bytes()==world,"world changed during inspection")
            saved=json.loads(result.stdout)
        expected=[[3+i,v] for i,v in enumerate(reversed(switches))]
        require(state["spawn_settings"]==expected and not saved["world_loaded"] and
                not saved["executed"],"wrong setting target or effect")
        by_handle=dict(expected)
        by_id=dict(saved["spawn_settings"])
        require(dict(saved["reference_bits"])==dict.fromkeys(by_id,6 if global_targets else 0),
                "unexpected saved reference bits")
        live={(x,z):by_handle.get(handle,0) for handle,x,z in state["spawn_cells"]}
        closed={(x,z):by_id.get(identity) for identity,x,z in saved["feature_cells"]}
        require(len(live)==len(closed)==len(by_id)==2 and live==closed and
                len(saved["feature_cells"])==2 and [row[0] for row in state["spawn_cells"]]==[3,4],
                "different cell, saved identity or setting")
        controls+=len(switches)
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,closed_records=len(results)*2,
                settings=controls,world_restored=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
