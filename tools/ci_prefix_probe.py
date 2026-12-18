"""Compare a CI named-entry prefix up to the first unresolved game draw."""
import argparse
from collections import defaultdict
import json
import struct
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.start_events import parse_startup_prefix,require
from tools.world_probe import run

# Number of consumed words and the types of produced words, including
# multi-word vector responses. Zero-argument commands can be invisible in
# Wine's stack interface. Only the observed words count as comparisons.
SERVICES={
    1:(3,()),2:(3,()),18:(2,(2,)),19:(3,()),20:(1,(3,3,3)),21:(4,()),23:(6,(4,)),24:(5,(4,)),
    22:(6,(2,)),30:(5,()),61:(1,(6,)),72:(4,()),245:(7,(4,)),524:(2,()),
    27:(0,(6,)),28:(0,()),29:(1,()),31:(4,()),34:(3,(4,)),43:(2,()),48:(7,(4,)),68:(5,()),80:(2,()),114:(0,(6,)),
    106:(1,()),107:(0,(2,)),281:(1,()),283:(2,()),319:(1,()),
    115:(0,()),122:(0,()),123:(0,()),138:(2,()),139:(1,(4,)),140:(1,(2,)),152:(1,()),161:(2,()),
    162:(2,()),163:(1,(6,)),190:(1,(4,)),201:(2,()),213:(1,(1,)),214:(1,(1,)),216:(4,()),
    243:(3,()),246:(1,()),249:(1,(6,)),265:(5,(4,)),327:(3,()),
    291:(2,()),314:(2,()),334:(3,()),336:(2,()),361:(1,(4,)),368:(4,(4,)),418:(2,()),464:(2,()),473:(2,()),478:(5,(4,)),484:(2,(6,)),485:(1,(4,)),510:(3,()),
    25:(2,(2,)),58:(6,(4,)),66:(7,(4,)),126:(0,(6,)),130:(8,(3,3,3)),456:(3,()),496:(3,()),498:(2,())
}


PENDING_TYPES={20:(4,),21:(4,3,3,3),24:(1,1,3,3,3),29:(6,),30:(4,3,3,3,2),31:(4,3,3,3),66:(4,2,3,3,3,1,6),72:(4,1,4,4),
               106:(2,),163:(4,),319:(1,),336:(4,1),456:(4,1,2),496:(6,4,1),498:(6,4)}


def named_watch(state,site,opened,members,request):
    """Match the three home reads and both *different* timers in the final observer."""
    calls,stacks=state["sys_attempts"],state["sys_stacks"]
    names=state.get("placement105_names",[])
    submitted=request<len(calls)
    repeated=submitted and "completed" in state["ci_site_actions"][2]
    if submitted:
        calls,stacks=calls[:request],stacks[:request]
    require(len(calls)>=15 and site and opened and len(members)==3 and opened==members[2][0] and
            len(names)==5 and names[-1][1]==7022 and state.get("widescreen")==1 and
            state.get("placement105_links")==[[opened,members[1][0]]] and
            state.get("placement105_property20")==[[opened,0x3e99999a]] and
            [opened,0] in state.get("placement105_property19",()),"different held companion")
    actor=names[-1][0]
    turn,task,script=calls[-1][:3]
    identifiers=[actor,site,*(r[0] for r in members)]
    require(turn==17 and all(type(v) is int and v>0 for v in identifiers) and len(set(identifiers))==5 and
            [actor,[[],[1,2,4,5,22]]] in state.get("placement105_actions",()) and
            [r[4] for r in calls[-12:]]==[18,18,18,163,18,140,61,140,20,20,22,72] and
            all(r[:3]==[turn,task,script] for r in calls[-9:]) and
            all(r[:3]==[turn,task-1,calls[-12][2]] for r in calls[-12:-9]),"different worker sequence")
    timers=[stacks[i][2][0][1] for i,r in enumerate(calls)
            if r[:3]==[turn-1,task,script] and r[4]==139 and stacks[i][0:2]==["returned",[[2,0]]]
            and len(stacks[i][2])==1 and stacks[i][2][0][0]==4]
    require(len(timers)==2 and all(type(a) is int and a>0 and a not in identifiers for a in timers) and
            timers[0]+1==timers[1],"different timer allocation")
    # Only the first timer is armed. Convert integral milliseconds
    # using the measured binary32 scale, preserving the rounding at 19.9.
    scale=struct.unpack("<f",struct.pack("<f",.001))[0]
    elapsed=[struct.unpack("<I",struct.pack("<f",ms*scale))[0] for ms in (19900,19800)]
    history=state.get("timer_reads")
    require(isinstance(history,list) and len(history) in ((4,6) if repeated else (2,)) and
            all(type(x) is int for x in history) and
            history==[0,0,0,elapsed[0],0,elapsed[1]][:len(history)],"different timer history")
    pos=stacks[-4][2]
    marker=stacks[-3][2][3:]
    loads=[stacks[i] for i,r in enumerate(calls)
           if r[0]==14 and r[4]==20 and len(stacks[i][1])==5 and stacks[i][1][2:4]==[[1,47],[1,16]]]
    require(len(loads)==1 and len(pos)==len(marker)==3 and pos[::2]==marker[::2] and
            len(stacks[-3][1])==4 and len(state.get("placement105_positions",()))==5 and
            loads[0][2][-3:]==marker and loads[0][1][-1]==stacks[-3][1][-1] and
            pos==[[3,x] for x in state["placement105_positions"][-1]],"different source marker")
    receiver=[[4,actor]]
    expected=[
        ([[1,20],[4,opened]],[[2,0x3e99999a]]),
        ([[1,19],[4,opened]],[[2,0]]),
        ([[1,19],[4,opened]],[[2,0]]),
        (receiver,[[6,0]]),
        ([[1,1],[4,site]],[[2,0x3e99999a]]),
        ([[6,0],[4,timers[1]]],[[6,0],[2,0]]),
        (receiver,[[6,1]]),
        ([[6,1],[4,timers[0]]],[[6,1],[2,0]]),
        (receiver,pos),
        (pos+loads[0][1][-1:],pos+marker),
        (pos+marker,[[2,0]])]
    require(all(type(x) is int for _,a,b in stacks[-12:] for entry in a+b for x in entry) and
            stacks[-12:-1]==[["returned",a,b] for a,b in expected] and
            stacks[-1]==["returned" if submitted else "stopped",receiver+[[1,163],[4,site],[4,0]],[]],"different worker operands")
    if submitted:
        arm=state["sys_attempts"][request]
        result=state["sys_stacks"][request]
        order=state["ci_site_actions"][2]
        require(arm==[turn,task,script,calls[-1][3]+9,138] and
                result==["returned",[[4,timers[0]],[2,0x41a00000]],[]] and
                all(type(x) is int for pair in result[1] for x in pair) and
                {k:v for k,v in order.items() if k!="completed"}==
                dict(actor=actor,action=163,target=site,started=turn) and
                all(type(v) is int for k,v in order.items() if k!="completed") and
                (not repeated or order["completed"] is False),"different named request or timer")
    if not repeated:
        return range(0)
    # The same two requests, three home reads and five named reads
    # execute in task order before the following sibling can run.
    source=[i for i,r in enumerate(calls) if r[0]==turn and r[1] in (task-3,task-2) and r[-1]==61]
    require(len(source)==2 and [calls[i][1] for i in source]==[task-3,task-2],
            "different primary workers")
    origins=source+list(range(request-12,request-4))
    retry=set()
    for delta,next_time in enumerate(elapsed[:len(history)//2-1],1):
        again=[[turn+delta,*calls[i][1:]] for i in origins]
        first=[i for i,r in enumerate(state["sys_attempts"]) if r==again[0]]
        require(len(first)==1,"missing repeated worker group")
        at=first[0]
        later=state["sys_stacks"][at:at+10]
        require(state["sys_attempts"][at:at+10]==again and
                later[:8]==[stacks[i] for i in origins[:8]] and
                later[8:]==[["returned",receiver,[[6,0]]],
                            ["returned",[[6,0],[4,timers[0]]],[[6,0],[2,next_time]]]] and
                all(type(x) is int for _,a,b in later for word in a+b for x in word),
                "different repeated workers or timers")
        retry.update(range(at+1,at+11))
    return retry


def stack_events(state,*,pending_draw=False,pending_call=False,release_after_yield=False,release_after_call=False):
    calls=state["sys_attempts"]
    stacks=state["sys_stacks"]
    require(calls and len(calls)==len(stacks),"missing stack transitions")
    last=calls[-1][0]
    if release_after_yield:
        require(not (pending_draw or pending_call or state["stop"]) and state["completed"] and
                state["yields"]==last,"expected completion after final yield")
    if release_after_call:
        marker=stacks[0][2]
        require(not (pending_draw or pending_call or state["stop"] or release_after_yield) and
                state["completed"] and state["calls"]==1 and not state["blocked_calls"] and
                state["yields"]+1==last and state["handler_steps"]==last and
                calls[0][-1]==24 and len(marker)==1 and marker[0][0]==4 and marker[0][1] and
                [row for row in state["sys_references"] if row[1]>last]==[[len(calls),last+1,marker[0][1],0]] and
                calls[-1][-1]==152,
                "expected the suspended caller to release its marker")
    refs=defaultdict(list)
    for count,tick,old,new in state["sys_references"]:
        final_release=((release_after_yield or release_after_call) and count==len(calls) and
                       tick==last+1 and old and not new)
        require(0<count<=len(calls)-int(pending_draw or pending_call) and
                (final_release or calls[count-1][0]<=tick<=(calls[count][0] if count<len(calls) else last)) and
                (old or new),
                "reference outside observed range")
        refs[count].append((tick,old,new))
    primary_read=empty_read=primary_index=None
    repeated=False
    pile_read=None
    abodes=state.get("created_abodes",[])
    site=abodes[0].get("id") if len(abodes)==1 else None
    opened=state.get("placement105_release_request")
    members=state.get("placement105_names",[])[:3]
    named=pending_call and state["stop"].get("reason")=="named_site_action_required"
    orders=state.get("ci_site_actions",[])
    armed=[i for i,r in enumerate(calls) if r[-1]==138]
    require(len(orders)<=3 and len(armed)==int(len(orders)==3) and not (armed and named),
            "different armed timer count")
    request=armed[0] if armed else len(calls) if named else 0
    retry=named_watch(state,site,opened,members,request) if armed or named else range(0)
    relative_read=False
    expected=defaultdict(list)
    for pos,(call,row) in enumerate(zip(calls,stacks,strict=True),1):
        turn,task,script,pc,service=call
        require(1<=turn<=last and (pos==1 or calls[pos-2][0]<=turn),"out of order call")
        status,before,after=row
        if service==249 and status=="returned" and before==[[4,0]] and after==[[6,0]] and \
                type(after[0][1]) is int:
            empty_read=(turn,task,script)
        if service==485:
            require(status=="returned" and turn in (11,12,17) and type(site) is int and site>0 and
                    abodes[0].get("subtype")==42 and abodes[0].get("health")==.3 and
                    len(before) in (1,3) and before[-1]==[4,site] and type(before[-1][1]) is int and
                    (len(before)==1 or (before[0]==[2,0] and before[1][0]==7)) and
                    after==before[:-1]+[[4,0]] and type(after[-1][1]) is int,"unverified wood pile")
            pile_read=(turn,task,script)
        # Only the trailing sequence validated above includes these
        # named companion reads. Keep earlier site and follower checks.
        late=request-9<pos<=request or pos in retry
        if service==140:
            require(late,"unexpected timer read")
        if service==163 and not late and (pile_read==(turn,task,script) or (turn==17 and opened)):
            require(status=="returned" and len(before)==1 and before[0][0]==4 and
                    type(before[0][1]) is int and after==[[6,0]] and type(after[0][1]) is int,
                    "different opening fire response")
            target=before[0][1]
            if target in (site,0):
                require(pile_read==(turn,task,script),"different fire source")
            else:
                require(turn==17 and len(members)==3 and opened==members[2][0] and
                        state.get("placement105_links")==[[opened,members[1][0]]] and
                        target in [m[0] for m in members[:2]],"different opening worker")
        elif service==163 and not late:
            # Both reads belong to the same observer. A different task
            # holds the relative throughout the two intervening waits.
            held=state.get("parked_recipient") or {}
            primary=state.get("assigned_handle")
            require(all(type(held.get(k)) is int and held[k]>0 for k in ("update","task","handle"))
                    and held["task"]!=task and type(primary) is int and primary>0 and primary!=held["handle"] and
                    held["handle"]==state.get("relative_handle") and held.get("wake_verified") is False and
                    pos>1 and calls[pos-2][:3]==call[:3] and calls[pos-2][-1]==249 and
                    stacks[pos-2]==["returned",before,[[6,1]]] and type(stacks[pos-2][2][0][1]) is int,
                    "different follower")
            if turn==held["update"]:
                require(before==[[4,primary]] and type(before[0][1]) is int,"different primary")
                if status=="returned":
                    primary_read=(turn,task,script)
                    primary_index=pos-2
            elif turn==held["update"]+4:
                require(relative_read and not repeated and primary_read==(turn-4,task,script) and
                        primary_index is not None and before==[[4,primary]] and type(before[0][1]) is int and
                        status=="returned" and after==[[6,0]],"different repeated actor")
                a,b=primary_index,pos-2
                original=calls[a:a+5]
                require([row[-1] for row in original]==[249,163,20,20,22] and
                        all(row[:3]==[turn-4,task,script] for row in original) and
                        calls[b:b+5]==[[turn,*row[1:]] for row in original] and
                        stacks[b:b+5]==stacks[a:a+5] and
                        all(type(x) is int for _,args,result in stacks[b:b+5]
                            for word in args+result for x in word),"different repeated follower")
                repeated=True
            else:
                require(not relative_read and turn==held["update"]+2 and before==[[4,held["handle"]]] and
                        type(before[0][1]) is int and primary_read==(turn-2,task,script) and
                        empty_read==(turn-1,task,script) and calls[pos-2][3]==pc-3,
                        "different held relative")
                relative_read=True
            if status=="returned":
                require(after in ([[6,0]],[[6,1]]) and type(after[0][1]) is int and
                        not (relative_read and after[0][1]), "invalid fire query response")
        if (pending_draw or pending_call) and pos==len(calls):
            # Compare input words only. The stopped call has no native
            # effect or result and must not count as executed.
            stop=state["stop"]
            if pending_call and service==126 and stop.get("reason")=="widescreen_clock_required":
                require(call[2:]==[stop["script"],stop["pc"],stop["operand"]] and
                        turn==state["dispatch_update"] and status=="stopped" and
                        not (before or after or state["stack"]),"unexpected transition wait")
                continue
            signature=(2,2) if pending_draw else PENDING_TYPES.get(service)
            if service in (24,66):
                # The destination of a suspended assignment is below the
                # arguments. No POP for either reference word occurs here.
                require(len(before)==len(signature)+2 and before[0]==[2,0] and before[1][0]==7 and
                        0<=before[1][1]<=0xffffffff and before[2][1],"expected a pending destination")
                if service==66:
                    require(before[8][1] in (0,1),"invalid creation flag")
                else:
                    require(stop.get("reason")=="unsupported_object" and before[2:4]==[[1,41],[1,16]],
                            "unexpected pending object")
                slot=struct.unpack("<f",struct.pack("<I",before[1][1]))[0]
                require(1<=slot<=16777216 and slot.is_integer(),"invalid destination slot")
            relative_name=(service==336 and stop.get("reason")=="relative_creature_name_unverified" and
                           len(before)==2 and before[0][1]==state.get("relative_handle") and
                           state.get("relative_model") and state["relative_model"]!=before[0][1])
            dispatch=state.get("dispatch_update")
            if relative_name and dispatch is None and not state["calls"] and task==1:
                dispatch=state["yields"]+1
            identified=bool(before and before[0][1])
            if service in (496,498):
                identified=(len(before)==len(signature) and before[0][1] in (0,1) and before[1][1] and
                            any(row[0]==before[1][1] for row in state.get("placement105_names",())))
            delayed=service in (496,498) and stop.get("reason")=="companion_setting_age"
            transfer=service==30 and stop.get("reason")=="transfer_service"
            follower=service==163 and stop.get("reason")=="follower_query_unverified"
            action=service==72 and stop.get("reason")=="watch_action_required"
            foundation=service==20 and stop.get("reason")=="watch_foundation_required"
            if service==20:
                require(foundation and turn==17 and site and opened and len(members)==3 and pos>1 and
                        before==stacks[pos-2][2]+[[4,site]] and calls[pos-2][:3]==call[:3] and
                        calls[pos-2][-1]==20 and stacks[pos-2][1]==[[6,1],[4,members[1][0]]] and
                        len(before)==5 and before[0]==[6,1] and pile_read==tuple(call[:3]) and
                        all(x[0]==3 for x in before[1:4]),"unexpected pending foundation")
            if service==72 and not named:
                require(action and turn==17 and site and opened and len(members)==3 and
                        before==[[4,members[0][0]],[1,248],[4,site],[4,0]] and
                        pile_read==(turn,task,script) and pos>4 and
                        [c[-1] for c in calls[pos-5:pos-1]]==[18,19,18,19] and
                        all(c[:3]==call[:3] for c in calls[pos-5:pos-1]) and
                        [members[0][0],0x3f800000] in state.get("placement105_property32",()) and
                        [members[0][0],0] in state.get("placement105_property35",()),
                        "unexpected site action")
            if service==163:
                require(follower,"unexpected pending follower")
            if service==30:
                # The child has only prepared the request. Require the exact
                # vector returned to that task and its own property write.
                require(transfer and len(before)==5 and before[-1]==[2,0] and pos>1 and
                        calls[pos-2][:3]==call[:3] and calls[pos-2][-1]==20 and
                        stacks[pos-2][2]==before[:-1] and
                        [before[0][1],0x3f800000] in state.get("placement105_property32",()),
                        "unexpected transfer arguments")
            require((pending_draw and service==25) or
                    (pending_call and signature and (stop.get("reason")=="unbound_sys" or relative_name or
                                                      delayed or transfer or follower or action or foundation or
                                                      (named and service==72) or service==24) and
                     call[2:]==[stop.get("script"),stop.get("pc"),stop.get("operand")] and
                     turn==dispatch and
                     (service in (24,66) or foundation or (len(before)==len(signature) and identified))),
                    "unexpected pending call")
            args=before[-len(signature):]
            require(status=="stopped" and not after and before==state["stack"] and
                    tuple(v[0] for v in args)==signature,
                    "consumed or mistyped pending operands")
            expected[turn].extend(("POP",x) for kind,x in reversed(args))
            continue
        require(status=="returned" and service in SERVICES,"unmeasured host boundary")
        if service==61 and not late:
            require(turn==17 and site and opened and len(members)==3 and len(orders) in (1,2,3) and
                    pos>1 and calls[pos-2][:3]==call[:3] and calls[pos-2][-1]==72 and
                    len(before)==1 and before[0][0]==4 and type(before[0][1]) is int and
                    after==[[6,0]] and type(after[0][1]) is int and pile_read==tuple(call[:3]),
                    "different site request or agenda")
            index=int(before[0][1]==members[1][0])
            actor=members[index][0]
            target=actor if index else site
            action=75 if index else 248
            require(index<len(orders) and before==[[4,actor]] and
                    orders[index]==dict(actor=actor,action=action,target=target,started=turn,completed=False) and
                    orders[index]["completed"] is False and
                    stacks[pos-2][1]==before+[[1,action],[4,target],[4,0]],"different action receiver")
            if index:
                require(pos>4 and [c[-1] for c in calls[pos-5:pos-2]]==[20,20,22] and
                        all(c[:3]==call[:3] for c in calls[pos-5:pos-2]) and
                        stacks[pos-5][1]==[[6,1],[4,actor]] and stacks[pos-4][1][-1]==[4,site] and
                        stacks[pos-3][2][0]==[6,1] and 0<=stacks[pos-3][2][1][1]<0x42c80000,
                        "unexpected self action")
        if service==216:
            homes=state.get("placement105_home",[])
            require(turn==16 and pos>1 and len(before)==4 and tuple(k for k,v in before)==(4,3,3,3)
                    and calls[pos-2][:3]==call[:3] and calls[pos-2][-1]==20 and
                    stacks[pos-2][2]==before and len(homes)==1 and len(homes[0])==4 and
                    homes[0][0]==before[0][1] and homes[0][-1]==0,
                    "unverified home point")
        if service==464:
            distances=state.get("placement105_distance",[])
            require(turn==16 and pos>1 and calls[pos-2][:3]==call[:3] and calls[pos-2][-1]==216 and
                    len(before)==2 and before[0]==stacks[pos-2][1][0] and before[1][0]==2 and
                    len(distances)==1 and len(distances[0])==2 and distances[0][0]==before[0][1],
                    "unverified home distance")
        if service==473:
            require(turn==16 and len(before)==2 and all(kind==4 and value for kind,value in before) and
                    before[0]!=before[1] and state.get("placement105_links")==[[v for kind,v in before]],
                    "unverified opening link")
        inputs,types=SERVICES[service]
        preserved=len(before)-inputs
        require(preserved>=0 and after[:preserved]==before[:preserved] and
                tuple(k for k,v in after[preserved:])==types,f"wrong stack shape at {pc}")
        expected[turn].extend(("POP",v) for k,v in reversed(before[preserved:]))
        expected[turn].extend(("PUSH",v,k) for k,v in after[preserved:])
        for tick,old,new in refs[pos]:
            for value in (new,old):
                if value:
                    expected[tick].append(("POP",value))
    return expected


def compare(state,frames):
    calls=state["sys_attempts"]
    stop=state["stop"]
    require(calls and all(row[-1]!=25 for row in calls[:-1]) and stop and
            stop["reason"]=="random_state_required" and stop["operand"]==25 and
            calls[-1][2:]==[stop["script"],stop["pc"],25],"expected unresolved first draw")
    last=calls[-1][0]
    require(last==state["dispatch_update"] and last==max(frames),"different last update")
    expected=stack_events(state,pending_draw=True)
    for tick in range(1,last+1):
        actual=frames.get(tick,[])
        batch=expected[tick]
        if tick==last:
            require(len(actual)>len(batch) and actual[len(batch)][0::2]==("PUSH",2),
                    "missing original draw result")
            actual=actual[:len(batch)]
        require(len(batch)==len(actual),f"different operation count on update {tick}")
        for index,(native,original) in enumerate(zip(batch,actual,strict=True),1):
            require(native==original,f"different stack word on update {tick}, operation {index}")
    return dict(profile="ci",complete_updates=last-1,partial_update=last,
                stack_operations=sum(map(len,expected.values()))-2,matching_pending_operands=2,
                original_exit_verified=False,draw_result_verified=False)


def display_boundary(update):
    """Expected stop of the supplied CI transition script, independent of the run."""
    return (update,"widescreen_clock_required",58,14450,5,126)


class StackDifference(ValueError):
    """Keep the first divergent operation separate from a validated prefix."""
    def __init__(self,update,observed,native):
        index=next((i for i,(a,b) in enumerate(zip(observed,native)) if a!=b),
                   min(len(observed),len(native)))
        self.details=dict(update=update,operation=index+1,
                          observed=observed[index] if index<len(observed) else None,
                          native=native[index] if index<len(native) else None,
                          observed_count=len(observed),native_count=len(native))
        super().__init__(f"different calibrated stack on update {update}, operation {index+1}")


def compare_calibrated(state,frames,baseline,*,boundary=None):
    """Conditional trace comparison, kept out of the independent result."""
    drawn=baseline["partial_update"]
    last=state["dispatch_update"]
    require(state.get("stop") and drawn<=last<=max(frames) and
            state.get("draw_rows_used")==1 and
            len(state.get("random_draws",()))==2 and all(r[0]==drawn for r in state["random_draws"]),
            "unexpected conditional boundary")
    stop=state["stop"]
    pending=stop.get("op")==5
    require(pending or boundary is not None,"unverified non-service boundary")
    if boundary is not None:
        actual=(last,*(stop.get(k) for k in ("reason","script","pc","op","operand")))
        require(actual==boundary and all(type(a)==type(b) for a,b in zip(actual,boundary)),
                "different conditional stop")
    expected=stack_events(state,pending_call=pending)
    require(max(expected)==last and sum(call[-1]==25 for call in state["sys_attempts"])==2 and
            sum(call[-1]==130 for call in state["sys_attempts"])>=1,"missing conditional operations")
    for tick in range(1,last+1):
        actual=frames.get(tick,[])
        batch=expected[tick]
        if tick==last:
            require(len(actual)>len(batch),"missing conditional boundary")
            if pending and stop.get("operand") in (126,163):
                # The supplied result is outside the executed prefix. Only
                # verify that this call can return a boolean here.
                reply=actual[len(batch)]
                require(reply[0::2]==("PUSH",6) and type(reply[1]) is int and reply[1] in (0,1),
                        "missing pending boolean")
            actual=actual[:len(batch)]
        if actual!=batch:
            raise StackDifference(tick,actual,batch)
    unconsumed=len(PENDING_TYPES.get(state["stop"]["operand"],())) if pending else 0
    total=sum(map(len,expected.values()))-unconsumed
    require(total>baseline["stack_operations"]+baseline["matching_pending_operands"],
            "no additional stack words")
    return dict(instructions=state["instructions"],complete_updates=last-1,partial_update=last,
                stack_operations_including_calibration=total,
                matching_pending_operands=unconsumed,
                calibration_draws=2,stop=state["stop"],world_random_state_verified=False)


def verify(engine,level,camera,terrain,world,script,log,calibration=()):
    with log.open("rb") as stream:
        event,frames=parse_startup_prefix(stream,"ci",8)
    require(event["entry"]=="IsleControl" and event["task"]==1,"unexpected original entry")
    with script.open("rb") as stream:
        data=stream.read((8<<20)+1)
    require(len(data)<=8<<20,"input script budget")
    state=run(engine,"ci",data,"probe-scene","452",level,camera,terrain,"--seed-ci",world,
              "--session=0000,dialogue,empty-player,no-import,waits,trace",status=3)
    result=compare(state,frames)
    if calibration:
        with log.open("rb") as stream:
            _,frames=parse_startup_prefix(stream,"ci",9)
        require(1<=len(calibration)<=8,"calibration file budget")
        # An alternative seed must actually be distinct. Always run the
        # uncalibrated prefix first so supplying a clock cannot promote it.
        finals=set()
        for path in calibration:
            trial=run(engine,"ci",data,"probe-scene","452",level,camera,terrain,"--seed-ci",world,
                      "--draw-state",path,"--session=0000,dialogue,empty-player,no-import,waits,trace",status=3)
            report=compare_calibrated(trial,frames,result,boundary=display_boundary(9))
            require(trial["random_state"] not in finals and
                    result.setdefault("conditional",report)==report,"repeated seed or different boundary")
            finals.add(trial["random_state"])
        result["conditional_states"]=len(finals)
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","world","script","log"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--calibration",action="append",type=Path,
                        help="also check a separate trace with an explicit one-turn draw plan")
    print(json.dumps(verify(**vars(parser.parse_args()))))
