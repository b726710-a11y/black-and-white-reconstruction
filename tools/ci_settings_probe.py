"""Paired CI settings with delayed, independent callers and closed controls."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.ci_calls_probe import program as calls

# Exercise the same external calls with two distinct subtype pairs.
SETTINGS={333:(333,()),334:(334,()),
          420:(334,((498,0),)),421:(334,((498,1),)),422:(334,((496,1,1),)),
          423:(334,((498,0),(496,1,1))),424:(333,((498,0),(496,1,1))),
          425:(333,((498,0),(496,1,1),(498,1),(496,0,1))),
          426:(334,((498,0),)),427:(333,((498,1),))}
MATCHES={426:(8,16),427:(8,12)}
LATER={481:(2,5035),482:(1,5036)}
DEFERRED={504:(3,5033),505:(4,5036),506:(5,5035)}


def program(number):
    if number in LATER or number in DEFERRED:
        delay,name=(LATER|DEFERRED)[number]
        return calls(333,settings=SETTINGS[424][1],first_delay=delay,first_name=name)
    template,settings=SETTINGS[number]
    return calls(template,settings=settings,matched_tattoo=MATCHES.get(number,()))


def verify(engine,level,camera,terrain,observed,*,later=False,deferred=False):
    import tempfile
    import subprocess
    import json
    from tools.placement_probe import coordinate_file
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import stack_events
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames, require
    from tools.world_probe import run
    results=[]
    delayed=DEFERRED if deferred else LATER if later else {}
    cases={key:SETTINGS[424] for key in delayed} if delayed else SETTINGS
    for number,(template,actions) in cases.items():
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        require(raw==(folder/"marker.chl").read_bytes(),"different authored input")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==5 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],f"different exit state {number}")
        require(stack_events(state)==frames and state["calls"]==2 and not state["blocked_calls"] and
                not state["queued_tasks"],f"different call, reference or turn {number}")
        data=checked_slot(folder,"first","ci",player="_T_e_s_t")
        runs=[(call,stack) for call,stack in zip(state["sys_attempts"],state["sys_stacks"],strict=True)
              if call[-1] in (496,498)]
        order=[3,2] if template==333 else [1,3]
        # The saved slot order stays the same when caller order changes.
        by_slot=[2,3] if template==333 else [1,3]
        kinds=[12,16 if template==333 else 8]
        handles=list(dict(state["placement105_names"]))
        require(handles==order,"different target order")
        planned=[]
        for handle in order:
            planned.extend((handle,action) for action in actions)
            if kinds[by_slot.index(handle)] in MATCHES.get(number,()):
                planned.append((handle,(496,1,1)))
        for (call,(status,before,after)),(target,action) in zip(runs,planned,strict=True):
            service,value,*indices=action
            delay=delayed[number][0] if delayed and target==by_slot[0] else 0
            require(status=="returned" and not after and call[0]==4+delay and call[-1]==service and
                    before==[[6,value],[4,target]]+[[1,index] for index in indices],
                    "wrong target or setting")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(data)
            result=subprocess.run([engine,"inspect-placements","ci",level,terrain,path,
                                   "--layout=105-settings"],input=coordinate_file(state["placement105_cells"]),
                                  stdout=subprocess.PIPE,timeout=6,check=True)
            saved=json.loads(result.stdout)
        require(not saved["world_loaded"] and not saved["executed"] and
                saved["record_indices"]==[0,1] and saved["subtypes"]==kinds and len(set(saved["saved_ids"]))==2 and
                saved["placement_positions"]==state["placement105_positions"] and
                saved["switches"]==[1,1],"changed companion identity, position or other flag")
        expected={a[0]:a[1] for a in actions}
        leash=expected.get(498,1)
        require(saved["leash_enabled"]==[leash,leash] and
                state.get("placement105_leash",[])==([[h,leash] for h in handles] if 498 in expected else []),
                "different leash permission")
        tattoos={handle:action[1] for handle,action in planned if action[0]==496}
        require(state.get("placement105_tattoo_one",[])==[[h,v] for h,v in tattoos.items()],
                "different tattoo command")
        slot=folder/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20"
        for index,kind in zip(saved["record_indices"],saved["subtypes"],strict=True):
            with (slot/f"SavedCreature{index}").open("rb") as stream:
                raw_companion=stream.read(6007)
            companion=json.loads(subprocess.run([engine,"inspect-companion","ci","--placed-settings"],
                                 input=raw_companion,check=True,timeout=5,stdout=subprocess.PIPE).stdout)
            require(not companion["world_loaded"] and not companion["executed"] and
                    companion["placed_subtype"]==kind and
                    companion["tattoo_one_enabled"]==tattoos.get(by_slot[index],0),
                    "different slot or saved tattoo")
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    if delayed:
        return dict(profile="ci",case_operations_instructions=results,settings_slots=2*len(results),
                    visuals_verified=False,player_interaction_verified=False)
    return dict(profile="ci",case_operations_instructions=results,control_slots=2,
                settings_slots=len(SETTINGS)-2,visuals_verified=False,player_interaction_verified=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--later",action="store_true",help="delay the caller of the subtype 12 companion only")
    group.add_argument("--deferred",action="store_true",help="compare longer delays for subtype 12")
    print(json.dumps(verify(**vars(parser.parse_args()))))
