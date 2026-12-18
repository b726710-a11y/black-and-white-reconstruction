"""Paired CI action requests in isolated profiles, with two distinct marker positions."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.ci_prefix_probe import stack_events
from tools.ci_relative_creature_probe import program as compose
from tools.ci_relative_values_probe import CHANGES
from tools.property_probe import snapshot
from tools.start_events import parse,parse_host_frames,require
from tools.world_probe import run

CASES={466:(False,0),467:(True,0),468:(True,1),469:(False,1)}
WAITS={470:(False,0),471:(True,0),472:(True,1),473:(False,1)}
NESTED={510:(True,1),511:(False,0)}
PEERS={512:(1,),513:(2,1),514:(3,2),515:(4,),516:(),517:(3,2),518:(3,2)}
RECEIVERS={516:1,517:1,518:2}


def program(n,*,guard_keys=(),guard_delay=None):
    active,index=(True,1) if n in PEERS else (CASES|WAITS|NESTED)[n]
    nested=n in NESTED or n in PEERS
    timed=n in WAITS or nested
    samples=1 if timed else 5
    return compose(413,samples=samples,relative_changes=CHANGES,switches=(1,),delayed_settings=((498,0),(496,1,1)),control=4,
                   target=((640.5,23.,724.25),(601.75,23.,778.25))[index],
                   action=189 if active else None,reads=tuple(range(samples)),pause=1. if timed else None,
                   create_in_child=n in (472,473) or nested,nested_settings=nested,peers=PEERS.get(n,()),
                   receivers=RECEIVERS.get(n,0),guard_keys=guard_keys,guard_delay=guard_delay)


def check_guard(engine,inputs,number,folder,baseline):
    """Compare new local queries to closed records, without claiming a new Wine run."""
    detail=folder/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20/SavedCreature1"
    saved=json.loads(subprocess.run([engine,"inspect-companion","ci","--placed"],input=detail.read_bytes(),
                     stdout=subprocess.PIPE,timeout=5,check=True).stdout)
    require(not saved["executed"] and not saved["world_loaded"] and saved["stage"]==0 and
            saved["placed_subtype"]==1 and not saved["active_rows"],"unexpected secondary record")
    keys=(1,32,35) if number==517 else (35,1,32)
    raw,_=program(number,guard_keys=keys)
    state=run(engine,"ci",raw,"probe-scene","auto",*inputs,
              "--session=0000,dialogue,empty-player,no-import,waits,trace,markers")
    handle=baseline["relative_handle"]
    require(state["completed"] and handle!=state["assigned_handle"] and
            all(state[k]==v for k,v in baseline.items() if k not in
                ("instructions","steps","sys_attempts","sys_stacks","sys_references")) and
            [r[1:] for r in state["sys_references"]]==[r[1:] for r in baseline["sys_references"]] and
            state["sys_references"][-1]==[len(state["sys_attempts"]),14,handle,0],
            "changed scheduler, state or release")
    def calls(output):
        return [(a[0],a[1],a[2],a[-1],b) for a,b in
                zip(output["sys_attempts"],output["sys_stacks"],strict=True)]
    expected=calls(baseline)
    index=len(expected)-RECEIVERS[number]+1
    expected[index:index]=[(14,11,8,18,["returned",[[1,k],[4,handle]],[[2,saved["property_bits"][str(k)]]]])
                           for k in keys]
    require(calls(state)==expected,"different initial field or control sequence")
    return [number,len(keys)]


def verify(engine,level,camera,terrain,observed,*,wait=False,nested=False,guarded=False):
    nested=nested or guarded
    checks=[]
    results=[]
    restarts=[]
    markers={}
    turns=[]
    cases=(NESTED|{k:(True,1) for k in PEERS}) if nested else WAITS if wait else CASES
    for number,(active,index) in cases.items():
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        require((folder/"marker.chl").read_bytes()==raw,"different action program")
        with (folder/"first.log").open("rb") as stream:
            event,frames,extra=parse_host_frames(stream)
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace,markers")
        require(state["completed"] and stack_events(state)==frames,f"different operations {number}")
        marker,=state["marker_offsets"]
        require(markers.setdefault(index,marker[1:])==marker[1:],f"control marker changed {number}")
        expected={"code":189,"target":marker[1:],"effect_verified":False} if active else None
        handle=state["relative_handle"]
        peers=PEERS.get(number,())
        creator=2+len(peers)
        receivers=RECEIVERS.get(number,0)
        last_callee=creator+int(nested)+sum(peers)
        calls=list(zip(state["sys_attempts"],state["sys_stacks"],strict=True))
        arguments=[[4,handle],[1,189],[4,marker[0]],[4,0]]
        requests=[(a[0],a[1],b) for a,b in calls if a[-1]==72]
        require(requests==([(11,creator,["returned",arguments,[]])] if active else []) and
                state.get("relative_action")==expected,f"unexpected request {number}")
        query=["returned",[[4,handle]],[[3,v] for v in state["relative_position"]]]
        positions=[(a[0],a[1],b) for a,b in calls if a[-1]==20 and a[0]>=11]
        if wait or nested:
            created,=[a for a,_ in calls if a[-1]==66]
            child=index or nested
            woke=18 if child else 19
            if nested:
                task=creator+1+len(peers)
                woke-=1+sum(peers)
                require([a[:2]+[a[-1]] for a,_ in calls if a[-1] in (498,496)]==
                        [[10,task,498],[10,task,496]] and state["calls"]==2+sum(peers) and
                        not state["blocked_calls"] and not state["queued_tasks"],
                        "changed settings caller or order")
            require(created[:2]==[9,creator if child else 1] and state["wait_updates"]==[woke-11] and
                    positions==[(woke,creator,query),(woke+1,1,query)],f"different wake or caller {number}")
            if receivers:
                reads=[(a[0],a[1],b) for a,b in calls if a[-1]==249 and a[0]>woke+1]
                require(reads==[(woke+2,last_callee+i+1,["returned",[[4,handle]],[[6,1]]])
                                for i in range(receivers)],"lost recipient or changed turn order")
            turns.append([number,woke,woke+1])
        else:
            require(positions==[(i,2 if i<16 else 1,query) for i in range(11,17)],
                    f"different positions or caller {number}")

        def closed(label):
            save=snapshot("ci",folder,engine,raw,label)
            require(save["state_roundtrip"] and save["program_prefix_matched"] and not save["tasks"] and
                    save["highest_task"]==last_callee+receivers and
                    save["instructions"]==state["instructions"],
                    f"different script state {number} {label}")
            slot=folder/(label+"-tree")/"CreatureIsle/Profiles/_T_e_s_t/Saved Games/20"
            with tempfile.TemporaryDirectory() as work:
                path=Path(work)/"20.sav"
                path.write_bytes(checked_slot(folder,label,"ci",player="_T_e_s_t"))
                data=subprocess.run([engine,"inspect-relative","ci",level,terrain,path,
                                     "--relative-action",slot/"SavedCreature1"],
                                    stdout=subprocess.PIPE,timeout=5,check=True)
            world=json.loads(data.stdout)
            require(not world["executed"] and not world["world_loaded"] and
                    world["relative_id"]!=world["saved_id"] and world["relative_slot"]==1 and
                    world["assigned_state_byte"]==int(label=="first") and world["companion_values_match"] and
                    world["relative_action"]==expected and
                    all(world[k]==state[k] for k in ("relative_cell","relative_position","relative_values",
                                                      "relative_spell_immunity")),
                    f"different target, identity or properties {number} {label}")
            return save,(world["saved_id"],world["relative_id"])

        save,ids=closed("first")
        require(save["ticks"]==event["updates"] and len(extra)==save.get("pending_global_floats",0),
                f"exit clock or stack mismatch {number}")
        if active and not (wait or nested):
            with (folder/"second.log").open("rb") as stream:
                reopened=parse(stream,"ci",resume=True)
            second,restored_ids=closed("second")
            delta=second["ticks"]-save["ticks"]
            require(reopened["resumed"] and reopened["closed"] and ids==restored_ids and
                    reopened["_identity"]==event["_identity"] and reopened["updates"]==delta>0 and
                    reopened["exit_updates"]==reopened["save_updates"]==[delta],
                    f"exit and reopen do not agree {number}")
            restarts.append([number,save["ticks"],second["ticks"]])
        if guarded and number in (517,518):
            checks.append(check_guard(engine,(level,camera,terrain),number,folder,state))
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    require(markers[0][:2]!=markers[1][:2],"both requests used the same cell")
    report=dict(profile="ci",case_operations_instructions=results,saved_pairs=len(results)+len(restarts),
                wine_restarts=restarts,effect_verified=False,full_restore=False)
    if wait or nested:
        report["child_and_parent_turns"]=turns
    if guarded:
        require(checks==[[517,3],[518,3]],"missing guarded controls")
        report["local_variants"]=dict(closed_record_reads=checks,executed_in_original=False)
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--wait",action="store_true",help="compare two child start times with and without a request")
    group.add_argument("--nested",action="store_true",help="compare settings passed to a third task")
    group.add_argument("--guarded",action="store_true",help="also compare local reader variants to two closed saves")
    print(json.dumps(verify(**vars(parser.parse_args()))))
