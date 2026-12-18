"""Own CHL 8 controls for a request at the current point and at another marker."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.ci_dispatch_value_probe import program as create


CASES={488:(483,True),489:(486,True),490:(486,False),491:(483,False)}
NEAR={495:(483,True),496:(483,False)}
PAUSES={497:(True,"literal"),498:(False,"literal"),499:(True,"condition"),500:(True,"sample"),
        501:(True,"sample"),502:(False,"condition")}


def program(number):
    if number in PAUSES:
        enabled,guard=PAUSES[number]
        return create(483,movement=enabled,wait_near=True,pause=guard,extra_yield=number in (501,502))
    template,enabled=(NEAR if number in NEAR else CASES)[number]
    return create(template,movement=enabled,wait_near=number in NEAR)


def verify(engine,level,camera,terrain,observed,pause=False):
    import json
    import subprocess
    import tempfile
    from tools.ci_calls_probe import replay
    from tools.placement105_probe import coordinate_file,inspect
    from tools.start_events import require

    results=[]
    changed=0
    cases=({n:(483,enabled) for n,(enabled,_) in PAUSES.items()} if pause else CASES|NEAR)
    for number,(template,enabled) in cases.items():
        folder=observed/f"sync{number}"/"ci"
        state,world,frames=replay(engine,level,camera,terrain,folder,number,
                                  program(number)[0],(2,3),synchronous=0)
        requests=state.get("transfer_requests",[])
        distant=template==486
        expected=[214,20,18,19]+([20,30] if enabled else [])+[20,20,22]
        if pause:
            start=6 if number in (501,502) else 5
            samples=20 if PAUSES[number][1]=="sample" else 0
            expected+=[20]*samples
            turns=[row[0] for row in state["sys_attempts"] if row[1]==3]
            require(state["wait_updates"]==[20] and turns[-1]==start+20 and
                    turns[len(expected)-samples:-1]==list(range(start+1,start+samples+1)) and
                    state["sys_attempts"][-1][:2]==[start+21,2],"changed child retry or parent wake")
        expected.append(20)
        child=[service for _,task,_,_,service in state["sys_attempts"] if task==3]
        require(child==expected and len(requests)==int(enabled),"changed transfer sequence")
        if enabled:
            require(requests[0][:2]==[3,2 if distant else 1] and not requests[0][-1] and
                    state["transfer_motion_simulated"] is False,"changed request or scope")
        cells=state["placement105_cells"]
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            data=subprocess.run([engine,"inspect-placements","ci",level,terrain,path,
                                 "--layout=105-motion"],input=coordinate_file(cells),
                                capture_output=True,timeout=5,check=True)
            saved=json.loads(data.stdout)
            require(not saved["world_loaded"] and not saved["executed"] and saved["saved_id"] and
                    saved["initial_cell"]==cells[0],"changed initial cell")
            moved=saved["paired_cell"]!=cells[0]
            require(moved==(enabled and distant),"changed closed coordinate relation")
            if not moved:
                plain=inspect(engine,level,terrain,path,cells,switches=True)
                require(plain["saved_ids"]==[saved["saved_id"]] and plain["subtypes"]==[8],
                        "changed stationary identity")
            changed+=moved
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,
                closed_worlds=len(results),changed_pairs=changed,
                trajectory_verified=False,resumed_from_save=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--pause",action="store_true")
    print(json.dumps(verify(**vars(parser.parse_args()))))
