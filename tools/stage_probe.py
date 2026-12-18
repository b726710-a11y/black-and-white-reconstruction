"""Verify isolated exit and restart records against the independent scene reader."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.bookmark_probe import checked_slot
from tools.property_probe import bits,snapshot
from tools.request_probe import program,check_frames
from tools.start_events import parse,require
from tools.world_probe import run

# Inputs specified by the test author. Do not copy a commercial script.
SINGLE=((0,1,1,1.),)
MIXED=((0,3,1,1.),(0,5,1,1.),(0,1,1,1.),(1,21,1,1.),(1,14,1,1.))
PERMUTED=tuple((g,i,1,1.) for g,i in ((1,22),(0,5),(1,14),(0,4),(1,21),(0,1),(0,3)))

def companion(folder,label,engine):
    checked_slot(folder,label,"ci")
    slot=folder/(label+"-tree")/"CreatureIsle/Profiles/_M_e_a_s_u_r_e/Saved Games/20"
    path=slot/"SavedCreature0"
    with path.open("rb") as stream:
        raw=stream.read(6007)
    require(5978<=len(raw)<=6006,"unsupported companion")
    output=subprocess.run([engine,"inspect-companion","ci"],input=raw,timeout=5,
                          stdout=subprocess.PIPE,check=True)
    state=json.loads(output.stdout)
    require(state["profile"]=="ci" and not state["executed"] and not state["world_loaded"],
            "companion scope mismatch")
    return state

BASE=((32,1.),(4,0.),(1,1.),(35,0.))
INVERTED=((35,1.),(1,0.),(4,1.),(32,0.))
ZERO_ONE=((1,0.),(32,1.),(4,0.),(35,0.))
ZERO_32=((4,0.),(35,0.),(32,0.),(1,1.))


def cases():
    for index in range(53,69):
        stage={54:12,55:None}.get(index,13)
        settings={61:INVERTED,63:ZERO_ONE,64:ZERO_32}.get(index,BASE)
        yield index,dict(alternate=index in (54,56,58,61,62,65,68),assign=True,late=True,setting=True,
            stage=stage,actions=() if index<57 else {57:SINGLE,58:MIXED}.get(index,PERMUTED),
            properties=settings if index>=60 else (),plain_key=index>=62,
            release=index in (62,66,67,68),hints={67:True,68:False}.get(index),
            ticks=10 if index>=67 else 5)


def nested(engine,level,camera,terrain,observed):
    from tools.schedule_probe import program,child_signals,observations,decode,compare
    counts=[]
    for index,gated,call in [(69,False,False),(70,True,False),(71,True,True),(72,True,True)]:
        data,_=program("ci",delay=True,gated=gated,call=call,spawn=3,overlap=index==72)
        save,_,frames,_=observations(observed/("stage"+str(index))/"ci",engine,data)
        require(not save["tasks"] and save["highest_task"]==6+int(call),"wrong last child")
        events=decode(frames,child_signals(gated,call,index==72),gated=gated)
        state=run(engine,"ci",data,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits")
        compare(state,events,save["instructions"])
        require(not state["queued_tasks"] and state["async_starts"]==[2,3]+
                [i+int(call) for i in (4,5,6)],"bad child order")
        counts.append(save["instructions"])
    return counts


def verify(engine,level,camera,terrain,observed):
    from sdk.markers import words
    from tools.radius_probe import verify as radius
    from tools.schedule_probe import scalars,observations,decode
    readbacks=0
    for array in (False,True):
        source,n=scalars("ci",array,reset=True)
        folder=observed/("stage83" if array else "stage82")/"ci"
        save,_,frames,_=observations(folder,engine,source)
        events=decode(frames,{3:[(11*i)%19 if i%2 else 0 for i in range(19)]})
        native=run(engine,"ci",source,"probe-level","auto",level)
        require(save["instructions"]==native["instructions"]==n+1==467 and not save["tasks"] and
                save["globals"]==20+2*array and native["x_words"]==[v for _,_,v in events],
                "reference reset differs")
        readbacks+=len(events)
    from tools.start_events import parse_host_frames
    restarts=pending=traces=executed=0
    for index,options in cases():
        folder=observed/("stage"+str(index))/"ci"
        data,n=program("ci",**options)
        with (folder/"first.log").open("rb") as stream:
            event,frames,external=parse_host_frames(stream)
        check_frames(frames,**options)
        ticks=options["ticks"]
        save=snapshot("ci",folder,engine,data,"first")
        require(save["ticks"]==event["updates"] and save["state_roundtrip"] and
                save["instructions"]==n+ticks+2 and save["highest_task"]==1 and not save["tasks"],
                "unexpected completed snapshot")
        expected=list(range(5,12)) if index in (62,66,67) else []
        require([i for i,_ in external]==expected and save.get("pending_global_floats",0)==len(expected),
                "different pending host calls")
        if external:
            # This generator always ends with its two initializer records.
            prefix=data[:-41]
            raw=prefix+words(len(external),len(external),0)
            raw+=b"".join(words(2,value) for _,value in external)
            with (folder/"first.sav").open("rb") as stream:
                require(stream.read(len(raw))==raw,"host arguments changed or reordered")
            pending+=len(external)
        first=companion(folder,"first",engine)
        stage=options["stage"]
        actions=[[i for g,i,_,_ in options["actions"] if g==group] for group in range(2)]
        released=options["release"]
        age=save["ticks"]-5
        scalars={"1":bits(1.),"32":bits(1.),"35":0}
        scalars.update({str(key):bits(v) for key,v in options["properties"] if key!=4})
        if released:
            require(age in (37,38),"unmeasured release exit")
            scalars["32"]-=1302*age
        require(first["stage"]==(stage or 0) and first["elapsed"]==age and
                first["active_rows"]=={None:0,12:31,13:33}[stage] and
                bool(first["nonzero_rows"])==released and first["action_lists"]==actions and
                first["tail_flags"]==[int(bool(stage))]*3 and first["property_bits"]==scalars,
                "unexpected first companion")
        if index in (53,54,55,58,61):
            with (folder/"second.log").open("rb") as stream:
                later=parse(stream,"ci",resume=True)
            after=snapshot("ci",folder,engine,data,"second")
            require(later["resumed"] and later["closed"] and event["_identity"]==later["_identity"] and
                    later["save_updates"]==later["exit_updates"]==[later["updates"]] and
                    after["ticks"]==save["ticks"]+later["updates"] and after["state_roundtrip"] and
                    not after["tasks"] and after["instructions"]==save["instructions"],
                    "restart identity or clock changed")
            second=companion(folder,"second",engine)
            require(second["stage"]==second["active_rows"]==second["nonzero_rows"]==0 and
                    second["elapsed"]==later["updates"] and second["action_lists"]==[[],[]] and
                    first["tail_flags"]==second["tail_flags"] and
                    second["property_bits"]=={"1":scalars["1"],"32":bits(1.),"35":0},
                    "unexpected second companion")
            restarts+=1
        native=run(engine,"ci",data,"probe-scene","auto",level,camera,terrain,
                   "--session=0000,dialogue,empty-player,no-import,waits",status=3 if index==61 else 0)
        require(native.get("fallback_stage")==stage and native.get("action_lists",[[],[]])==actions and
                native.get("stage_tail_flags",[0]*3)==first["tail_flags"],"native phase mismatch")
        traces+=1
        if index==61:
            require(native["stop"]["reason"]=="stage_value","ignored unverified write")
            continue
        executed+=1
        settings=[[k,bits(v)] for k,v in options["properties"]]
        expected=[[k,value-(1302*age if released and k==32 else 0)]
                  for age in range(ticks) for k,value in settings]
        require(native["instructions"]==save["instructions"] and native["completed"] and
                native["fallback_lookups"]==[1]*ticks and
                native["key20_reads"]==[bits(1.)+27*age*released for age in range(ticks)] and
                native.get("plain_key20")== (bits(1.) if options["plain_key"] else None) and
                native.get("stage_reads",[])==expected and native.get("stage_writes",[])==settings and
                native.get("released_handle",0)==int(released),"native readbacks differ")
    return dict(profile="ci",controls=traces,completed=executed,stopped=traces-executed,
                cold_restarts=restarts,retained_arguments=pending,
                child_instructions=nested(engine,level,camera,terrain,observed),
                radius=radius(engine,level,camera,terrain,observed),reset_reads=readbacks,world_loaded=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
