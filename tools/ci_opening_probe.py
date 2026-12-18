"""Independent CI PRNG controls. Run with the project root on sys.path.

371 and 372 share a workload. 373 omits the three placements. 374 omits
the assignment. No commercial script or supplied answer enters this code.
"""
from functools import lru_cache
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import struct

from sdk.markers import words
from tools.placement105_probe import samples
from tools.property_probe import bits
from tools.random_probe import OTHER,WIDE
from tools.request_probe import program as request
from tools.stage_probe import BASE,PERMUTED
from tools.start_events import require


CASES={371:(True,True,WIDE[:6]),372:(True,True,OTHER[:6]),
       373:(True,False,WIDE[:6]),374:(False,True,WIDE[:6]),381:(False,False,OTHER[:6]),
       382:(True,True,((8,52),(0,91),(1,8),(3,3),(44,151),(2,1234)))}


def program(number):
    assigned,placed,intervals=CASES[number]
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def pause():
        emit(25,1,0,2)

    emit(22,1)
    if assigned:
        # Keep the authored request probe's setup, without its trailing
        # handler. One extra yield after the failed request delays creation
        # from update 5 to 6. The setup has no jumps or nested handlers.
        source,count=request("ci",assign=True,late=True,setting=True,stage=13,
                             actions=PERMUTED,properties=BASE,plain_key=True,
                             release=True,hints=True,ticks=0)
        prefix=b"LHVM"+words(8,1)+b"result\0"+words(count)
        require(source.startswith(prefix),"unexpected request globals")
        body=source[len(prefix):len(prefix)+20*count]
        inserted=0
        for op,mode,kind,arg,_ in list(struct.iter_unpack("<5I",body))[1:-4]:
            require(op not in (0,1,20,22,27),"unexpected request branch")
            emit(op,kind,arg,mode)
            if op==5 and arg==243:
                pause()
                inserted+=1
        require(inserted==1,"missing or repeated request")
    else:
        for _ in range(5):
            pause()
    pause()
    if placed:
        # Slot 1 is the assignment global. Preserve three independent locals.
        for slot,(kind,point) in enumerate(zip((47,47,12),samples(2 if number==382 else 1)[:3],strict=True),2):
            emit(2,1,kind)
            emit(2,1,12)
            for value in point:
                emit(2,2,bits(value))
                emit(23,3)
            emit(5,0,24)
            emit(3,2,slot,2)
    pause()
    for lo,hi in intervals:
        emit(2,2,bits(lo))
        emit(2,2,bits(hi))
        emit(5,0,25)
        emit(3,1)
    pause()  # Keep local reference releases out of update 8.
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    data=b"LHVM"+words(8,1)+b"result\0"+words(len(code))+b"".join(code)
    data+=words(1,1,1)+b"Measure\0probe.txt\0"+words(1,1,3)
    data+=b"a\0b\0c\0"+words(0,0,1,0)
    data+=words(0)+bytes(4096)+words(2,2,0)+b"Null variable\0"+words(2,0)+b"result\0"
    return data,len(code)


MASK=(1<<32)-1


def advance(x):
    x=(9377*x+9439)&MASK
    return (x>>13)|((x<<19)&MASK)


def previous(x):
    return ((((x<<13)&MASK)|(x>>19))-9439)*2178858849&MASK


def f32(n):
    return struct.unpack("<f",struct.pack("<f",n))[0]


FACTOR=f32(1/65535)


def result(state,lo,hi):
    product=f32((state%65535)*(hi-lo+1))
    return int(f32(lo+f32(product*FACTOR)))


@lru_cache(maxsize=1)
def _wide():
    return tuple(result(r,0,65534) for r in range(65535))


def recover(values):
    """Before the first of six WIDE draws in a single uninterrupted batch."""
    require(len(values)==6 and all(type(v) is int and 0<=v<=65534 for v in values),
            "expected six integral WIDE results")
    scale=_wide()
    candidates=[]
    for residue,v in enumerate(scale):
        if v!=values[0]:
            continue
        for x in range(residue,MASK+1,65535):
            y=advance(x)
            if scale[y%65535]==values[1] and scale[advance(y)%65535]==values[2]:
                candidates.append(previous(x))
                require(len(candidates)==1,"ambiguous CI phase")
    require(len(candidates)==1,"no matching CI phase")
    check_values(candidates[0],WIDE[:6],values)
    return candidates[0]


def check_values(state,intervals,values):
    require(type(state) is int and 0<=state<=MASK and len(intervals)==len(values)==6,
            "invalid comparison state or batch length")
    for (lo,hi),value in zip(intervals,values,strict=True):
        state=advance(state)
        require(type(value) is int and value==result(state,lo,hi),"different CI draw")
    return state


def read_batch(frame,intervals):
    require(len(intervals)==6 and len(frame)==18,"unexpected draw traffic")
    values=[]
    for i,(lo,hi) in enumerate(intervals):
        high,low,pushed=frame[3*i:3*i+3]
        require(high==("POP",bits(hi)) and low==("POP",bits(lo)) and len(pushed)==3
                and pushed[0]=="PUSH" and pushed[2]==2,"different CI draw operands")
        v=struct.unpack("<f",words(pushed[1]))[0]
        require(lo<=v<=hi and v==int(v) and bits(int(v))==pushed[1],"nonintegral CI result")
        values.append(int(v))
    return values


def phase(number,frames,*,initial=None):
    """Pass the frames returned by parse_host_frames after checking the slot."""
    assigned,placed,intervals=CASES[number]
    required=({3,6} if assigned else set())|({7} if placed else set())|{8}
    require(required<=frames.keys()<=required|{9},"unexpected active updates")
    values=read_batch(frames[8],intervals)
    if number in (372,381,382):
        require(initial is not None,"supply a prior control state")
    else:
        require(initial is None,"WIDE control cannot use a supplied phase")
        initial=recover(values)
    final=check_values(initial,intervals,values)
    return dict(control=number,initial=initial,final=final,calibration=0 if number in (372,381,382) else 3,
                held_out=6 if number in (372,381,382) else 3,world_random_state_verified=False)


def no_action(observed):
    """Remove script draws from a disjoint series of twelve draws per tick."""
    from tools.random_probe import program as baseline
    from tools.start_events import parse_frames
    from tools.bookmark_probe import checked_slot
    folder=observed/"sync165"/"ci"
    require((folder/"marker.chl").read_bytes()==baseline(WIDE)[0],"different no-action program")
    checked_slot(folder,"first","ci",player="_T_e_s_t")
    with (folder/"first.log").open("rb") as stream:
        _,frames=parse_frames(stream,"ci")
    states=[]
    for tick in range(2,9):
        frame=frames[tick]
        require(len(frame)==36,"unexpected no-action batch")
        start=recover(read_batch(frame[:18],WIDE[:6]))
        mid=check_values(start,WIDE[:6],read_batch(frame[:18],WIDE[:6]))
        end=check_values(mid,WIDE[6:],read_batch(frame[18:],WIDE[6:]))
        states.append((start,end))
    base=states[-1][0]
    for _ in range(12*(len(states)-1)):
        base=previous(base)
    return base


def advances(base,goal):
    matches=[]
    for count in range(4097):
        if base==goal:
            matches.append(count)
        base=advance(base)
    require(len(matches)==1,"no unique CI advance count within budget")
    return matches[0]


def verify(engine,level,camera,terrain,observed,*,world=None,script=None,log=None,diagnose_next=False):
    import tempfile
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import (stack_events,compare_calibrated,display_boundary,
                                       StackDifference,verify as compare_prefix)
    from tools.start_events import parse_host_frames,parse_startup_prefix
    from tools.property_probe import snapshot
    from tools.world_probe import run
    session="--session=0000,dialogue,empty-player,no-import,waits,trace"
    base=no_action(observed)
    table={0:base}
    events={}
    # Freeze all four rows before opening the other interval families or
    # looking at any output of the supplied entry.
    for number in (373,374,371,372,381,382):
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        require((folder/"marker.chl").read_bytes()==raw,"different authored program")
        with (folder/"first.log").open("rb") as stream:
            event,frames,external=parse_host_frames(stream)
        save=snapshot("ci",folder,engine,raw,"first")
        checked_slot(folder,"first","ci",player="_T_e_s_t")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                len(external)==save.get("pending_global_floats",0),f"different exit state {number}")
        assigned,placed,intervals=CASES[number]
        group=int(assigned)+2*int(placed)
        if intervals==WIDE[:6]:
            outcome=phase(number,frames)
            require(group not in table,"duplicate control")
            table[group]=advances(base,outcome["initial"])
        else:
            require(len(table)==4,"incomplete model")
            initial=base
            if group:
                for _ in range(table[group]):
                    initial=advance(initial)
            outcome=phase(number,frames,initial=initial)
        events[number]=group,outcome,raw,frames,save["instructions"]
    cases=[]
    with tempfile.TemporaryDirectory() as work:
        path=Path(work)/"CI opening.tsv"
        path.write_text("".join(f"{key}\t{value}\n" for key,value in table.items()),encoding="ascii")
        for number,(group,outcome,raw,frames,count) in events.items():
            state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,"--ci-opening",path,session)
            require(state["opening_activity"]==group and state["opening_advances"]==(table[group] if group else 0)
                    and state["instructions"]==count and state["random_state"]==outcome["final"]
                    and state["draw_rows_used"]==1 and stack_events(state,release_after_yield=True)==frames,
                    f"different CI opening recreation {number}")
            cases.append([number,group,sum(map(len,frames.values())),count])
        report=dict(profile="ci",workload_advances=[0,table[1],table[2],table[3]],
                    control_group_operations_instructions=cases,control_only_draws=9,
                    held_out_draws=27,world_random_state_verified=False)
        if diagnose_next or any((world,script,log)):
            require(all((world,script,log)),"expected world, script and log together")
            before=compare_prefix(engine,level,camera,terrain,world,script,log)
            with log.open("rb") as stream:
                _,frames=parse_startup_prefix(stream,"ci",14)
            trial=run(engine,"ci",script.read_bytes(),"probe-scene","452",level,camera,terrain,
                      "--seed-ci",world,"--ci-opening",path,session,status=3)
            require(trial.get("opening_activity")==3 and trial["opening_advances"]==table[3],
                    "unexpected entry workload")
            summary=compare_calibrated(trial,frames,before,boundary=display_boundary(9))
            report["entry_prediction"]=dict(instructions=summary["instructions"],
                complete_updates=summary["complete_updates"],partial_update=summary["partial_update"],
                operations=summary["stack_operations_including_calibration"],
                pending=summary["matching_pending_operands"],predicted_draws=len(trial["random_draws"]),
                fitted_to_entry_draws=0,stop=summary["stop"])
            # Compare a separate one-step display input. Neither the absolute
            # duration nor a uniform frame interval is a measured game clock.
            clock=Path(work)/"wide.tsv"
            clock.write_bytes(b"0\t2000\n8\t0\n9\t100\n")
            displayed=run(engine,"ci",script.read_bytes(),"probe-scene","452",level,camera,terrain,
                          "--seed-ci",world,"--ci-opening",path,"--ci-transition",clock,session,status=3)
            require(displayed["random_draws"]==trial["random_draws"] and
                    displayed["widescreen_queries"]==[[8,0],[9,0]],"different input before display step")
            extended=compare_calibrated(displayed,frames,before,boundary=display_boundary(10))
            child=displayed["relative_handle"]
            child_changes=[(turn,old,new) for _,turn,old,new in displayed["sys_references"]
                           if child in (old,new)]
            require(child!=displayed["assigned_handle"] and child in displayed["highlight_answers"] and
                    child_changes[:3]==[(8,0,child),(8,child,0),(9,0,child)] and
                    any(h["scripted"] and not h["controlled"] for h in displayed["highlights"]) and
                    displayed["relative_name"] and len(displayed["field_origins"])==1 and
                    displayed["field_origins"][0][0]!=child,"lost identity after the display step")
            report["display_step"]=dict(instructions=extended["instructions"],
                operations=extended["stack_operations_including_calibration"],
                pending=extended["matching_pending_operands"],stop=extended["stop"],
                simulated_ms=100,clock_verified=False)
            # Keep the one-step boundary independently reproducible. Supply
            # two further artificial clock readings only in a separate run.
            clock.write_bytes(b"0\t2000\n8\t0\n9\t100\n10\t200\n11\t300\n")
            later=run(engine,"ci",script.read_bytes(),"probe-scene","452",level,camera,terrain,
                      "--seed-ci",world,"--ci-opening",path,"--ci-transition",clock,session,status=3)
            require(later["random_draws"]==trial["random_draws"] and
                    later["widescreen_queries"]==[[8,0],[9,0],[10,0],[11,0]] and
                    later["async_starts"]==displayed["async_starts"] and
                    later["sys_references"][:len(displayed["sys_references"])]==displayed["sys_references"],
                    "different input, handoff or reference before the extended comparison")
            measured=compare_calibrated(later,frames,before,boundary=display_boundary(12))
            report["display_series"]=dict(instructions=measured["instructions"],
                complete_updates=measured["complete_updates"],partial_update=measured["partial_update"],
                operations=measured["stack_operations_including_calibration"],
                pending=measured["matching_pending_operands"],stop=measured["stop"],
                simulated_intervals_ms=[100,100,100],clock_verified=False)
            # Keep the three-interval run reproducible, then extend the input
            # one reading at a time. Never use an observed word as input.
            for intervals in range(4,7 if diagnose_next else 6):
                last=8+intervals
                clock.write_text("0\t2000\n"+"".join(f"{i}\t{(i-8)*100}\n" for i in range(8,last+1)),
                                 encoding="ascii",newline="\n")
                step=run(engine,"ci",script.read_bytes(),"probe-scene","452",level,camera,terrain,
                         "--seed-ci",world,"--ci-opening",path,"--ci-transition",clock,session,status=3)
                require(step["random_draws"]==trial["random_draws"] and
                        step["widescreen_queries"]==[[i,0] for i in range(8,last+1)] and
                        step["sys_references"][:len(later["sys_references"])]==later["sys_references"],
                        "changed draw, transition or reference in extended comparison")
                boundary=display_boundary(last+1)
                if intervals==6:
                    # Check the receiving task, local identity and untouched
                    # timer separately from the observed stack words.
                    boundary=(14,"follower_clock_required",166,48630,21,0)
                    held=step["relative_handle"]
                    reads=step["sys_attempts"][-9:-5]
                    returned=step["sys_stacks"][-9:-5]
                    require(step["async_starts"]==displayed["async_starts"]+[6,166] and
                            held==displayed["relative_handle"]!=step["assigned_handle"] and
                            step["wait_updates"][-2:]==[1,20] and
                            step.get("parked_recipient")==dict(update=14,task=28,pc=326,handle=held,
                                                               seconds_bits=0x40400000,wake_verified=False) and
                            reads==[[14,28,6,278,249],[14,28,6,282,18],[14,28,6,297,18],[14,28,6,312,18]] and
                            returned==[["returned",[[4,held]],[[6,1]]]]+
                                [["returned",[[1,k],[4,held]],[[2,v]]]
                                 for k,v in ((1,0x3f800000),(32,0x3f800000),(35,0))],
                            "different handoff, recipient reads or pending timer")
                    primary=step["assigned_handle"]
                    left=[[3,v] for v in step["assigned_position"]]
                    right=[[3,v] for v in step["position_words"][-3:]]
                    valid,fire,location,marker,distance=step["sys_stacks"][-5:]
                    flag=fire[2]
                    markers={after[-1][1] for call,(_,args,after) in
                             zip(step["sys_attempts"],step["sys_stacks"],strict=True)
                             if call[-1]==24 and args[-5:-3]==[[1,1],[1,0]] and after and after[-1][0]==4}
                    require(step["sys_attempts"][-5:]==[[14,29,166,pc,service] for pc,service in
                            ((48610,249),(48613,163),(48615,20),(48617,20),(48618,22))] and
                            step["assigned_moved"] and valid==["returned",[[4,primary]],[[6,1]]] and
                            fire==["returned",[[4,primary]],[[6,0]]] and
                            location==["returned",flag+[[4,primary]],flag+left] and
                            marker[1][:-1]==flag+left and marker[1][-1][0]==4 and
                            marker[1][-1][1] in markers-{0,held,primary} and marker[2]==flag+left+right and
                            distance[1]==flag+left+right and distance[2][:1]==flag and
                            step["stack"]==[[2,bits(.1)]],"different follower condition or pending timer")
                try:
                    summary=compare_calibrated(step,frames,before,boundary=boundary)
                except StackDifference as error:
                    if not diagnose_next:
                        raise
                    report["divergence"]=dict(error.details,simulated_intervals_ms=[100]*intervals,
                                              clock_verified=False,matched=False)
                    break
                report[f"display_{intervals}"]=dict(summary,simulated_intervals_ms=[100]*intervals,
                                                   clock_verified=False)
                later=step
        return report


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    for name in ("world","script","log"):
        parser.add_argument("--"+name,type=Path)
    parser.add_argument("--diagnose-next",action="store_true",
                        help="also compare the sixth interval up to the follower timer")
    result=verify(**vars(parser.parse_args()))
    print(json.dumps(result))
    if "divergence" in result:
        raise SystemExit(3)
