"""Short live observations on the second CI entry in an isolated profile."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.ci_relative_creature_probe import program as create

CHANGES=((20,.5),(18,1.),(19,.51))
ALTERNATE=((19,.25),(18,.75),(20,.4))
CASES={448:(413,()),449:(413,CHANGES),450:(414,ALTERNATE),
       451:(413,CHANGES),452:(413,()),453:(414,CHANGES),
       454:(413,()),455:(413,()),456:(413,()),457:(413,CHANGES),
       458:(413,()),459:(413,()),460:(413,()),461:(414,ALTERNATE)}
CONTROL={454:4,457:4,458:1,459:2,460:3,461:4}
SWITCHES={462:(451,(1,)),463:(451,(1,0)),464:(457,(1,)),465:(457,(0,1))}


def program(number):
    number,switches=SWITCHES.get(number,(number,()))
    template,changes=CASES[number]
    return create(template,relative_changes=changes,samples=5,early=number==452,switches=switches,
                  refresh=number in (455,456,457),control=CONTROL.get(number,0),
                  move=(777.5,53.,740.) if number in (456,457) else None,
                  delayed_settings=((498,0),(496,1,1)) if number in (451,453,457) else ())

def verify(engine,level,camera,terrain,observed):
    import json
    import subprocess
    import tempfile
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import stack_events
    from tools.property_probe import snapshot
    from tools.start_events import parse,parse_host_frames,require
    from tools.world_probe import run

    def inspect(command,*args,data=None,sidecar=None):
        pair=[sidecar] if sidecar is not None else []
        value=subprocess.run([engine,command,"ci",*args,"--relative-values",*pair],input=data,
                             stdout=subprocess.PIPE,timeout=5,check=True)
        result=json.loads(value.stdout)
        require(not result["world_loaded"] and not result["executed"],"scope of save inspection")
        return result

    results=[]
    restarts=[]
    reads=writes=0
    with tempfile.TemporaryDirectory() as work:
        path=Path(work)/"20.sav"
        for number in (*CASES,*SWITCHES):
            template,switches=SWITCHES.get(number,(number,()))
            _,changes=CASES[template]
            folder=observed/f"sync{number}"/"ci"
            raw,_=program(number)
            require(raw==(folder/"marker.chl").read_bytes(),f"different authored input {number}")
            with (folder/"first.log").open("rb") as stream:
                event,frames,extra=parse_host_frames(stream)
            save=snapshot("ci",folder,engine,raw,"first")
            state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                      "--session=0000,dialogue,empty-player,no-import,waits,trace")
            require(save["ticks"]==event["updates"] and not save["tasks"] and
                    save["highest_task"]==2 and save["state_roundtrip"] and save["program_prefix_matched"] and
                    save["instructions"]==state["instructions"] and state["completed"] and
                    len(extra)==save.get("pending_global_floats",0),f"different exit state {number}")
            require(stack_events(state)==frames,f"different operations or reference lifetime {number}")

            slot=folder/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20"
            path.write_bytes(checked_slot(folder,"first","ci",player="_T_e_s_t"))
            world=inspect("inspect-relative",level,terrain,path,sidecar=slot/"SavedCreature1")
            companion=inspect("inspect-companion",data=(slot/"SavedCreature1").read_bytes())
            created,=[a[0] for a in state["sys_attempts"] if a[-1]==66]
            require(state["relative_handle"]!=state["assigned_handle"] and
                    world["relative_id"]!=world["saved_id"] and world["relative_slot"]==1 and
                    world["relative_cell"]==state["relative_cell"] and
                    world["relative_position"]==state["relative_position"] and
                    companion["placed_subtype"]==1 and companion["elapsed"]==event["updates"]-created,
                    f"wrong second identity, placement or age {number}")
            require(world["assigned_state_byte"]==1 and world["companion_values_match"] and
                    world["relative_values"]==state["relative_values"]==companion["relative_values"],
                    f"closed relative properties differ {number}")
            require(world["relative_spell_immunity"]==(switches[-1] if switches else 0) and
                    state.get("relative_spell_immunity")== (switches[-1] if switches else None) and
                    [a[0] for a in state["sys_attempts"] if a[-1]==524]==[created+2]*len(switches),
                    f"unexpected relative switch value or timing {number}")
            if number in (449,461,462):
                with (folder/"second.log").open("rb") as stream:
                    reopened=parse(stream,"ci",resume=True)
                second=snapshot("ci",folder,engine,raw,"second")
                delta=second["ticks"]-save["ticks"]
                require(reopened["resumed"] and reopened["closed"] and
                        reopened["_identity"]==event["_identity"] and
                        reopened["updates"]==delta>0 and
                        reopened["exit_updates"]==reopened["save_updates"]==[delta] and
                        not second["tasks"] and second["state_roundtrip"] and second["program_prefix_matched"] and
                        second["instructions"]==save["instructions"] and second["highest_task"]==2,
                        f"different restart state {number}")
                other=folder/"second-tree"/slot.relative_to(folder/"first-tree")/"SavedCreature1"
                path.write_bytes(checked_slot(folder,"second","ci",player="_T_e_s_t"))
                restored=inspect("inspect-relative",level,terrain,path,sidecar=other)
                after=inspect("inspect-companion",data=other.read_bytes())
                require(restored["assigned_state_byte"]==0 and restored["companion_values_match"] and
                        all(restored[key]==world[key] for key in ("saved_id","relative_id","relative_slot",
                            "relative_cell","relative_position","relative_values","relative_spell_immunity")) and
                        after["elapsed"]==companion["elapsed"]+delta and
                        after["relative_values"]==companion["relative_values"],
                        f"identity, elapsed ticks or values changed after reopening {number}")
                restarts.append([number,save["ticks"],second["ticks"]])
            queries=[a for a in state["sys_attempts"] if a[0]>created and a[-1]==18]
            updates=[a for a in state["sys_attempts"] if a[0]>created and a[-1]==19]
            require(len(queries)==15+len(changes) and len(updates)==len(changes) and
                    len({a[0] for a in queries})==5,f"missing property sample {number}")
            reads+=len(queries)
            writes+=len(updates)
            results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,reads=reads,writes=writes,
                saved_pairs=len(results)+len(restarts),wine_restarts=restarts,full_restore=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
