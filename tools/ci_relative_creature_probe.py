"""Private CI identity controls for the relative creation service."""
from pathlib import Path
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.ci_opening_probe import program as opening
from tools.property_probe import bits
from tools.start_events import require


CASES={408:((),0),409:(((634.25,32.25,734.125),),0),
       410:(((645.75,41.,743.5),),1),
       411:(((634.25,32.25,734.125),),0),
       412:(((645.75,41.,743.5),),1),
       413:(((634.25,32.25,734.125),),0),
       414:(((645.75,41.,743.5),),1)}
NAMES={411:6996,412:7008,413:7008,414:6996}
CALLS={413,414}
DELAYED={430:(413,((498,0),(496,1,1))),
         431:(414,((498,0),(496,1,1),(498,1),(496,0,1)))}


def program(number,*,delayed_settings=(),relative_changes=(),samples=0,early=False,
            refresh=False,move=None,control=0,switches=(),target=None,action=None,reads=(),pause=None,
            create_in_child=False,nested_settings=False,peers=(),receivers=0,guard_keys=(),guard_delay=None,
            follower_radius=None):
    points,delay=CASES[number]
    require(not nested_settings or (create_in_child and delayed_settings and samples==1),
            "expected one delayed settings call")
    require(not peers or (nested_settings and len(peers)<=2 and all(1<=n<=4 for n in peers)),
            "expected one or two independent callers")
    require(not receivers or (nested_settings and receivers in (1,2)),"unexpected recipient count")
    require(not guard_keys or receivers,"missing property reader")
    require(guard_delay is None or guard_keys,"missing guarded property reads")
    require(follower_radius is None or (receivers==2 and target and guard_delay is not None),
            "expected guarded peers and a target marker")
    recipient=4+2*len(peers)
    raw,count=opening(373)
    prefix=b"LHVM"+words(8,1)+b"result\0"+words(count)
    require(raw.startswith(prefix),"unexpected assignment input")
    body=raw[len(prefix):len(prefix)+20*count]
    # Keep the authored single assignment and replace the subsequent
    # random queries with a new test after the next yield.
    ops=list(struct.iter_unpack("<5I",body))
    first=next(i for i,row in enumerate(ops) if row[:4]==(5,1,0,25))
    require(ops[first-3][:4]==(25,2,1,0),"unexpected controller")
    code=[words(*row) for row in ops[:first-2]]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def ref(slot):
        emit(2,7,bits(float(slot)),2)
    if refresh:
        emit(2,2)
        emit(2,7,bits(1.))
        emit(32,7,0,2)
        emit(3,1)
        emit(2,2,bits(1.))
        emit(5,0,190)
        emit(33,2,0,2)
    if move:
        ref(1)
        for value in move:
            emit(2,2,bits(value))
            emit(23,3)
        emit(5,0,21)
    for service in (114,27)[:control]:
        emit(5,0,service)
        emit(3,1)
    if control>=3:
        emit(5,0,122)
    if control==4:
        emit(2,6,1)
        emit(5,0,29)
    if target:
        emit(2,2)
        emit(2,7,bits(3.))
        emit(32,7,0,2)
        emit(3,1)
        emit(2,1,1)
        emit(2,1,0)
        for v in target:
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,24)
        emit(33,2,0,2)
    def create(slot,point):
        emit(2,2)
        emit(2,7,bits(float(slot)))
        emit(32,7,0,2)
        emit(3,1)
        ref(1)
        emit(2,2,bits(1.))
        for value in point:
            emit(2,2,bits(value))
            emit(23,3)
        emit(2,1,1)
        emit(2,6,1)
        emit(5,0,66)
        emit(33,2,0,2)
        if number in NAMES:
            ref(slot)
            emit(2,1,NAMES[number])
            emit(5,0,336)
    if create_in_child:
        require(number in CALLS and len(points)==1 and not delay and not early,"expected one synchronous worker")
        for i in range(len(peers)):
            emit(24,1,4+2*i,2)
        emit(24,1,2)
    else:
        for _ in range(1+delay-int(early)):
            emit(25,1,0,2)
    for slot,point in enumerate(points,2):
        if not create_in_child:
            create(slot,point)
        if number in CALLS and not create_in_child:
            ref(slot)
            emit(24,1,2)
        if receivers:
            ref(slot)
            for receiver in range(receivers):
                emit(24,1,recipient+receiver,2)
        for service in (249,213,214,20):
            ref(slot)
            emit(5,0,service)
            if service==20:
                for _ in range(3):
                    emit(3,3)
            else:
                emit(3,1)
    if control==4:
        emit(2,6,0)
        emit(5,0,29)
    for service in reversed((115,28,123)[:control]):
        emit(5,0,service)
    emit(25,1,0,2)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    names=[b"result\0",b"item\0"]
    if target:
        names.append(b"point\0")
    table=b"Measure\0probe.txt\0"+words(1,len(names),0,0,0,1)
    if number in CALLS:
        start=len(code)
        table+=b"ReadBack\0probe.txt\0"+words(1,len(names))
        emit(22,1)
        if create_in_child:
            table+=words(0,start,0,2)
            slot=2
            emit(25,1,0,2)
            create(slot,points[0])
        else:
            table+=words(2)+b"a\0b\0"+words(start,1,2)
            slot=len(names)+1
            emit(3,2,slot,2)
            emit(2,2)
            emit(3,2,slot+1,2)
        if nested_settings:
            ref(slot)
            emit(24,1,3)
        elif delayed_settings:
            emit(25,1,0,2)
            for service,value,*indices in delayed_settings:
                emit(2,6,value)
                ref(slot)
                for idx in indices:
                    emit(2,1,idx)
                emit(5,0,service)
        if samples:
            for step in range(samples):
                if not nested_settings:
                    emit(25,1,0,2)
                if step==0:
                    for key,value in relative_changes:
                        emit(2,1,key)
                        ref(slot)
                        emit(30,0,1,0)
                        emit(30,0,1,0)
                        emit(5,2,18)
                        emit(3,1)
                        emit(2,2,bits(value))
                        emit(5,2,19)
                    for enabled in switches:
                        emit(2,6,enabled)
                        ref(slot)
                        emit(5,0,524)
                    if action is not None:
                        require(target is not None,"action needs a target")
                        ref(slot)
                        emit(2,1,action)
                        ref(3)
                        emit(2,4)
                        emit(5,0,72)
                    if pause is not None:
                        retry=len(code)
                        emit(2,2,bits(pause))
                        emit(21,2)
                        emit(1,1,retry)
                if step in reads:
                    ref(slot)
                    emit(5,0,20)
                    for _ in range(3):
                        emit(3,3)
                for key in (() if pause is not None else (20,18,19)):
                    emit(2,1,key)
                    ref(slot)
                    emit(5,0,18)
                    emit(3,1)
        for service in (214,213,249):
            ref(slot)
            emit(5,0,service)
            emit(3,1)
        emit(25,1)
        emit(20,1,len(code)+2,2)
        code[start]=words(22,1,1,len(code),start+1)
        emit(27,1)
        emit(0,0,0,0)
    if nested_settings:
        start=len(code)
        table+=b"Settings\0probe.txt\0"+words(1,len(names),2)+b"a\0b\0"+words(start,1,3)
        slot=len(names)+1
        emit(22,1)
        emit(3,2,slot,2)
        emit(2,2)
        emit(3,2,slot+1,2)
        emit(25,1,0,2)
        for service,value,*indices in delayed_settings:
            emit(2,6,value)
            ref(slot)
            for idx in indices:
                emit(2,1,idx)
            emit(5,0,service)
        emit(25,1)
        emit(20,1,len(code)+2,2)
        code[start]=words(22,1,1,len(code),start+1)
        emit(27,1)
        emit(0,0,0,0)
    for i,repeat in enumerate(peers):
        # An independent caller requests one immediate return per update.
        # These tasks never access the timer or the companion.
        for j in (0,1):
            start=len(code)
            script=4+2*i+j
            table+=f"Helper{script}\0probe.txt\0".encode()+words(1,len(names),0,start,0,script)
            emit(22,1)
            if not j:
                emit(25,1,0,2)
                for _ in range(repeat):
                    emit(24,1,script+1)
            emit(25,1)
            emit(20,1,len(code)+2,2)
            code[start]=words(22,1,1,len(code),start+1)
            emit(27,1)
            emit(0,0,0,0)
    for receiver in range(receivers):
        start=len(code)
        table+=f"Watch{receiver}\0probe.txt\0".encode()+words(1)
        follower=receiver and guard_delay is not None
        if follower:
            table+=words(len(names),1)+b"flag\0"
        else:
            table+=words(len(names),0) if receiver else words(0,1)+b"held\0"
        table+=words(start,int(not receiver),recipient+receiver)
        emit(22,1)
        if not receiver:
            emit(3,2,1,2)
        emit(25,1,0,2)
        guarded=guard_keys and not receiver
        if guarded or follower:
            guard=len(code)
            emit(22,1)
        if follower:
            emit(2,2)
            emit(2,2)
            emit(14,2)
            skip=len(code)
            emit(1,1,0,2)
        ref(2 if receiver and not follower else 1)
        if not receiver or follower:
            emit(23,4)
        emit(5,0,249)
        if guarded:
            # A local read-only control. Discard each result independently.
            skip=len(code)
            emit(1,1,0,2)
            for key in guard_keys:
                emit(2,1,key)
                ref(1)
                emit(5,0,18)
                emit(3,1)
            if guard_delay is not None:
                emit(2,2,bits(guard_delay))
                emit(21,2)
                emit(1,1,len(code)-2)
        elif follower:
            # Inspect the primary handle while the other task holds its own.
            valid=len(code)
            emit(1,1,0,2)
            ref(1)
            emit(5,0,163)
            if follower_radius is None:
                emit(3,1)
            else:
                for slot in (1,3):
                    ref(slot)
                    emit(5,0,20)
                emit(5,0,22)
                emit(2,2,bits(follower_radius))
                emit(19,2)
                emit(12,1)
                emit(1,1,len(code)+3,2)
                emit(5,0,114)  # Unrelated camera query, must not execute.
                emit(3,1)
                emit(20,1,len(code)+1,2)
            code[valid]=words(1,2,1,len(code),valid+1)
            if follower_radius is not None:
                emit(2,2,bits(.1))
                emit(21,2)
                emit(1,1,len(code)-2)
        else:
            emit(3,1)
        if guarded or follower:
            code[skip]=words(1,2,1,len(code),skip+1)
            emit(25,1)
            emit(20,1,len(code)+2,2)
            code[guard]=words(22,1,1,len(code),guard+1)
            emit(27,1)
        emit(25,1)
        emit(20,1,len(code)+2,2)
        code[start]=words(22,1,1,len(code),start+1)
        emit(27,1)
        emit(0,0,0,0)
    data=b"LHVM"+words(8,len(names))+b"".join(names)+words(len(code))+b"".join(code)
    data+=words(1,1,1+int(number in CALLS)+int(nested_settings)+2*len(peers)+receivers)+table+words(0)
    data+=words(0)+bytes(4096)+words(1+len(names),2,0)+b"Null variable\0"
    for name in names:
        data+=words(2,0)+name
    return data,len(code)


def verify(engine,level,camera,terrain,observed,delayed=False):
    import json
    import subprocess
    import tempfile
    from tools.bookmark_probe import checked_slot
    from tools.ci_names_probe import placed_name
    from tools.ci_prefix_probe import stack_events
    from tools.property_probe import snapshot
    from tools.start_events import parse_host_frames
    from tools.world_probe import run

    def inspect(command,*args,data=None):
        value=subprocess.run([engine,command,"ci",*args],input=data,stdout=subprocess.PIPE,
                             timeout=5,check=True)
        result=json.loads(value.stdout)
        require(not result["world_loaded"] and not result["executed"],"scope of save inspection")
        return result

    controls=[]
    player=None
    positions={}
    names={}
    cases={n:(n,()) for n in CASES}
    if delayed:
        cases.update(DELAYED)
    for number,(template,actions) in cases.items():
        points,delay=CASES[template]
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(template,delayed_settings=actions)
        require(raw==(folder/"marker.chl").read_bytes(),"different authored input")
        with (folder/"first.log").open("rb") as stream:
            event,frames,extra=parse_host_frames(stream)
        save=snapshot("ci",folder,engine,raw,"first")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1+int(template in CALLS) and save["state_roundtrip"] and
                save["program_prefix_matched"] and
                save["instructions"]==state["instructions"] and state["completed"] and
                len(extra)==save.get("pending_global_floats",0),f"different exit state {number}")
        require(stack_events(state)==frames,f"different operations or reference lifetime {number}")

        slot=folder/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20"
        world=checked_slot(folder,"first","ci",player="_T_e_s_t")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            saved=inspect("inspect-relative" if points else "inspect-assigned",level,terrain,path)
        model=(saved["saved_id"],saved["assigned_cell"],saved["assigned_position"])
        if player is None:
            player=model
        primary=inspect("inspect-companion","--learning",data=(slot/"SavedCreature0").read_bytes())
        require(model==player and primary["stage"]==state["fallback_stage"]==13 and
                primary["elapsed"]==event["updates"]-6,"player entry changed")
        created=[c[0] for c in state["sys_attempts"] if c[-1]==66]
        require(created==([9+delay] if points else []),"creation turn or count")
        controls.append([number,sum(map(len,frames.values())),state["instructions"]])
        if not points:
            require("relative_handle" not in state and not (slot/"SavedCreature1").exists(),
                    "unexpected second entry in control")
            continue
        require(state["relative_model"]==state["assigned_handle"]!=state["relative_handle"] and
                saved["relative_id"]!=saved["saved_id"] and saved["relative_slot"]==1 and
                saved["relative_cell"]==state["relative_cell"] and
                saved["relative_position"]==state["relative_position"],"wrong second identity or position")
        detail=(slot/"SavedCreature1").read_bytes()
        companion=inspect("inspect-companion","--placed",data=detail)
        if delayed:
            explicit=inspect("inspect-companion","--placed-settings",data=detail)
            settings={a[0]:a[1] for a in actions}
            require(state.get("relative_leash_enabled")==settings.get(498) and
                    saved["relative_leash_enabled"]==settings.get(498,1) and
                    state.get("relative_tattoo_one")==settings.get(496) and
                    explicit["tattoo_one_enabled"]==settings.get(496,0) and
                    [c[0] for c in state["sys_attempts"] if c[-1] in (496,498)]==
                    [created[0]+1]*len(actions),"wrong second companion settings or timing")
        require(companion["placed_subtype"]==1 and companion["stage"]==0 and
                companion["elapsed"]==event["updates"]-created[0] and
                not companion["active_rows"] and not companion["nonzero_rows"],"unexpected initial state")
        # Compare the private strings in memory only. Do not output localized data.
        name=detail[32:32+2*companion["placed_name_units"]]
        text=NAMES.get(template)
        require(state.get("relative_name")==text,"wrong text identifier")
        require(names.setdefault(text,name)==name,"different name for the same text")
        require(positions.setdefault(points,saved["relative_cell"])==saved["relative_cell"],
                "name changed the saved cell")
    require(len(positions)==2 and len(set(names.values()))==len(names),"missing position or name contrast")
    other=observed/"sync328/ci/first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20"
    require(placed_name(engine,other/"SavedCreature0",8)==names[7008],"text differs across subtypes")
    return dict(profile="ci",case_operations_instructions=controls,second_entries=len(controls)-1,
                measured_positions=len(positions),name_variants=len(names),
                full_restore=False,learning_verified=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delayed",action="store_true")
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
