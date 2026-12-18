"""Private CI property 8 and action lists after two independent calls."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.ci_calls_probe import program as calls

# Keys map to two measurements in creation order, including inverted scheduling.
CASES={432:(334,((None,None),(None,None))),
       433:(334,((.6,None),(.8,None))),
       434:(334,((.8,None),(.6,21))),
       435:(333,((.6,21),(.8,None))),
       436:(334,((.6,None),(.8,21))),
       437:(333,((.8,None),(.6,None)))}


def program(number):
    template,properties=CASES[number]
    return calls(template,properties=properties,property_delay=3 if number in (436,437) else 0)



def verify(engine,level,camera,terrain,observed):
    import json
    import subprocess
    import tempfile
    from tools.ci_calls_probe import CASES as templates,replay
    from tools.placement_probe import coordinate_file
    from tools.property_probe import bits
    from tools.start_events import require
    results=[]
    reads=actions=0
    for number,(template,changes) in CASES.items():
        order,subtype,_=templates[template]
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        state,world,frames=replay(engine,level,camera,terrain,folder,number,raw,order)
        by_slot=[2,3] if template==333 else [1,3]
        initial=[bits(.2),bits(.28 if subtype==8 else .25)]
        overrides={handle:bits(value) for handle,(value,_) in zip(by_slot,changes,strict=True)
                   if value is not None}
        enabled={handle:[[],[action]] for handle,(_,action) in zip(by_slot,changes,strict=True)
                 if action is not None}
        require(dict(state.get("placement105_property8",[]))==overrides and
                dict(state.get("placement105_actions",[]))==enabled,"different live target")
        actions+=len(enabled)
        reads+=sum(row[-1]==18 for row in state["sys_attempts"])
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            result=subprocess.run([engine,"inspect-placements","ci",level,terrain,path,
                                   "--layout=105-property8"],input=coordinate_file(state["placement105_cells"]),
                                  stdout=subprocess.PIPE,timeout=6,check=True)
            saved=json.loads(result.stdout)
        require(saved["subtypes"]==[12,subtype] and saved["record_indices"]==[0,1] and
                saved["placement_positions"]==state["placement105_positions"] and
                saved["property8_bits"]==initial and not saved["world_loaded"] and
                not saved["executed"] and len(set(saved["saved_ids"]))==2,"different saved property copies")
        slot=folder/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20"
        for index,handle in enumerate(by_slot):
            with (slot/f"SavedCreature{index}").open("rb") as stream:
                companion=json.loads(subprocess.run([engine,"inspect-companion","ci","--placed-settings"],
                         stdin=stream,timeout=6,check=True,stdout=subprocess.PIPE).stdout)
            require(companion["placed_subtype"]==saved["subtypes"][index] and
                    companion["property8_bits"]==initial[index] and
                    companion["action_lists"]==enabled.get(handle,[[],[]]),"different closed companion")
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,reads=reads,saved_actions=actions,
                closed_companions=2*len(results),reload_verified=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
