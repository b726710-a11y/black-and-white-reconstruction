"""Private CI comparison of moving the assigned object after a reference refresh."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.request_probe import program as request
from tools.stage_probe import BASE,PERMUTED


CASES={336:(634.251,0.,734.425),337:(777.5,53.,740.),338:None,339:(239.125,0.,385.375)}


def program(number):
    return request("ci",assign=True,late=True,setting=True,stage=13,actions=PERMUTED,
                   properties=BASE,plain_key=True,release=True,hints=True,rebind=True,ticks=5,
                   move=CASES[number],observe_position=True)


def verify(engine,level,camera,terrain,observed):
    import json
    import subprocess
    import tempfile
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import stack_events
    from tools.property_probe import snapshot
    from tools.start_events import parse_host_frames,require
    from tools.world_probe import run
    results=[]
    for number,destination in CASES.items():
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        require((folder/"marker.chl").read_bytes()==raw,"different authored program")
        with (folder/"first.log").open("rb") as stream:
            event,frames,external=parse_host_frames(stream)
        save=snapshot("ci",folder,engine,raw,"first")
        world=checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["state_roundtrip"] and save["program_prefix_matched"] and
                len(external)==save["pending_global_floats"] and save["instructions"]==state["instructions"],
                f"different saved state {number}")
        require(stack_events(state)==frames and state["object_globals"]==[[1,1]] and
                state["assigned_moved"]==(destination is not None) and
                state["position_words"]==state["assigned_position"]*3,
                f"different move, reference or response {number}")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            result=subprocess.run([engine,"inspect-assigned","ci",level,terrain,path],
                                  timeout=8,capture_output=True)
            require(not result.returncode,result.stderr[:200])
            info=json.loads(result.stdout)
        require(not info["world_loaded"] and not info["executed"] and info["saved_id"] and
                info["assigned_cell"]==state["assigned_cell"] and
                info["assigned_position"]==state["assigned_position"],f"different closed location {number}")
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,
                moves=3,position_responses=12,closed_locations=4,full_world=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
