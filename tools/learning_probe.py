"""Test CI learning switches and compare explicit action lists with typed host reads."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.world_probe import run
from tools.property_probe import snapshot
from tools.request_probe import program
from tools.stage_probe import BASE,PERMUTED
from tools.start_events import parse,parse_host_frames,require


def options(case):
    changes=(((False,0),),((True,0),),(),((False,1),),((False,0),(True,0)),(),(),((False,0),))
    actions=tuple((g,0 if case==6 and not g and a==5 else a,v,k) for g,a,v,k in PERMUTED)
    knowledge=() if case==7 else tuple(range(6)) if case in (5,6) else (0,)
    return dict(assign=True,late=True,setting=True,stage=13,actions=actions,properties=BASE,
                plain_key=True,release=True,hints=True,learning=changes[case],knowledge=knowledge,
                ticks=4 if case==7 else 10,watch=case==7)


def companion(engine,folder,label):
    checked_slot(folder,label,"ci",player="_T_e_s_t")
    path=folder/(label+"-tree")/"CreatureIsle/Profiles/_T_e_s_t/Saved Games/20/SavedCreature0"
    with path.open("rb") as stream:
        raw=stream.read(6007)
    result=subprocess.run([engine,"inspect-companion","ci","--learning"],input=raw,timeout=5,
                          stdout=subprocess.PIPE,check=True)
    data=json.loads(result.stdout)
    require(not data["executed"] and not data["world_loaded"],"incorrect component scope")
    return data


def verify(engine,level,camera,terrain,observed):
    results=[]
    for case in range(8):
        folder=observed/f"sync{148+case}"/"ci"
        opt=options(case)
        raw,_=program("ci",**opt)
        require(raw==(folder/"marker.chl").read_bytes(),"different author program")
        with (folder/"first.log").open("rb") as stream:
            event,frames,external=parse_host_frames(stream)
        saved=snapshot("ci",folder,engine,raw,"first")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace")
        # Compare the first read even when the script immediately drops it.
        original=[(frames[5][i-1][1],op[1]) for i,op in enumerate(frames[5])
                  if op[0]=="PUSH" and op[2]==2][:5]
        native=[(before[-2][1],after[-1][1])
                for call,(kind,before,after) in zip(state["sys_attempts"],state["sys_stacks"],strict=True)
                if call[0]==5 and call[-1]==18 and len(before)==4 and kind=="returned"]
        require(len(original)==5 and original==native,"different initial creature properties")
        require(saved["ticks"]==event["updates"] and not saved["tasks"] and
                saved["highest_task"]==1 and saved["state_roundtrip"] and saved["program_prefix_matched"] and
                saved["instructions"]==state["instructions"] and
                saved["pending_global_floats"]==len(external),"different exit state")
        changes=state["learning_changes"]
        require(changes==[[group,int(enable)] for enable,group in opt["learning"]],"switch command order")
        reads=iter(state["knowledge_reads"])
        for update in (6,7,8):
            calls=[]
            if update==7:
                for group,enabled in changes:
                    calls.extend([("POP",group),("POP",1),("POP",enabled)])
            targets=[(1,act) for act in opt["knowledge"]]
            if opt["watch"] and update==7:
                targets=[(0,0),(1,0)]
            for handle,action in targets:
                index,known=next(reads)
                require(index==action,"wrong action order")
                calls.extend([("POP",action),("POP",handle),("PUSH",known,6)])
            require(frames[update][:len(calls)]==calls,"wrong switch operands or knowledge reply")
        require(next(reads,None) is None,"extra query")
        first=companion(engine,folder,"first")
        require(first["stage"]==state["fallback_stage"] and first["elapsed"]==saved["ticks"]-5 and
                first["learning_enabled"]==state["learning_enabled"] and
                first["action_lists"]==state["action_lists"],"different companion state")
        if case==0:
            with (folder/"second.log").open("rb") as stream:
                resumed=parse(stream,"ci",resume=True)
            again=snapshot("ci",folder,engine,raw,"second")
            delta=again["ticks"]-saved["ticks"]
            require(delta>0 and delta==resumed["updates"] and not again["tasks"] and
                    again["instructions"]==saved["instructions"] and again["state_roundtrip"] and
                    again["program_prefix_matched"],"unexpected script restart")
            second=companion(engine,folder,"second")
            # This is the second sidecar on disk. It cannot identify a live world object.
            require(second["elapsed"]==delta and second["stage"]==0 and
                    second["action_lists"]==[[],[]] and second["learning_enabled"]==[1,1],
                    "second companion observation changed")
        results.append(dict(instructions=state["instructions"],reads=len(state["knowledge_reads"]),
                            switches=state["learning_enabled"]))
    return dict(profile="ci",cases=results,restart_updates=delta,full_world=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
