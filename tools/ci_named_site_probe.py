"""Verify the named CI companion's request and the two independent timers."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.ci_opening_probe import f32
from tools.ci_site_action_probe import planar_distance
from tools.ci_worker_watch_probe import named_timer
from tools.property_probe import bits,snapshot
from tools.start_events import parse_frames,parse_host_frames,require


def sample(engine,observed,number):
    require(number in (645,652,653),"unknown timer control")
    directory=observed/f"sync{number}/ci"
    data,_=named_timer(True,request={645:None,652:False,653:True}[number])
    checked_slot(directory,"first","ci",player="_T_e_s_t")
    save=snapshot("ci",directory,engine,data,"first")
    with (directory/"first.log").open("rb") as stream:
        if number==645:
            event,frames=parse_frames(stream,"ci")
        else:
            event,frames,external=parse_host_frames(stream,standalone=True)
            require(not external and event["host_reference_pairs"]==[(52 if number==652 else 75,7)],
                    "different external object")
    ticks,ops,executed={645:(23,162,252),652:(63,1515,1566),653:(83,1935,1994)}[number]
    require(save["ticks"]==event["updates"]==ticks and sum(map(len,frames.values()))==ops and
            save["state_roundtrip"] and save["program_prefix_matched"] and save["highest_task"]==5 and
            not save["tasks"] and not save.get("pending_global_floats") and save["instructions"]==executed,
            "different control exit")
    return frames


def compare_samples(frames,requested,position):
    # Nothing is read on ages 41..50. The short control ends at age 40.
    ages=[*range(41),*(range(51,64) if requested else ())]
    require([t-12 for t in frames if t>=12]==ages,"different sample times")
    ready=[]
    for age in ages:
        tick=12+age
        before=frames[tick]
        if age==0:
            before=before[65+4*int(requested)+2:]
        elif age==8:
            require(before[:1]==[("POP",0)],"missing widescreen release")
            before=before[1:]
        if age==ages[-1]:
            require(before[-6:]==[("POP",i) for i in (2,4,5,6,7,8)],"different reference releases")
            before=before[:-6]
        require(len(before)==32 and before[0]==("POP",3) and before[1][0::2]==("PUSH",6) and
                before[1][1] in (0,1),"different response shape")
        if before[1][1]:
            ready.append(age)
        remaining=bits((20000-100*age)*f32(.001))
        require(before[2:]==[
            ("POP",8),("POP",1),("PUSH",bits(.3),2),("POP",3),("PUSH",0,6),
            ("POP",8),("PUSH",0,4),("POP",0),("PUSH",0,6),("POP",8),("PUSH",0,6),
            ("POP",4),("PUSH",remaining,2),("POP",5),("PUSH",0,2),*position],
            "different site, fire, timer or position")
    require(ready==(list(range(57,64)) if requested else ages),"different PLAYED transition")
    return ready[0]


def compare(timer,idle,requested):
    # Keep the original three observations before adding the site,
    # including the positions returned to the original named actor.
    initial={t:row for t,row in timer.items() if t<12}
    initial[11]=initial[11]+[("PUSH",1,6),("PUSH",1,6),("POP",1)]
    for frames in (idle,requested):
        require(initial=={t:row for t,row in frames.items() if t<12},"different named setup")
    seq=idle[12]
    require(len(seq)==99 and len(requested[12])==103,"different site setup length")
    def horizontal(v):
        return bits(int(f32(v*f32(65536./10.)))*(10./65536.))
    push=seq[8:11]
    require(all(x[0::2]==("PUSH",3) for x in push) and
            [x[1] for x in push]==[horizontal(676.),bits(34.),horizontal(728.)],"different marker")
    pop=[("POP",x[1]) for x in reversed(push)]
    require(seq[:39]==[
        ("POP",bits(728.)),("POP",bits(34.)),("POP",bits(676.)),("POP",0),("POP",1),
        ("PUSH",6,4),("POP",6),("POP",6),*push,("POP",3),*pop,("POP",0),
        ("PUSH",7,4),("POP",7),("POP",6),*push,*pop,("POP",42),("POP",2),
        ("PUSH",8,4),("POP",8),("POP",8),("POP",1),("PUSH",bits(1.),2),
        ("POP",bits(.3)),("POP",8),("POP",1),("POP",0),("POP",7),("POP",8),("PUSH",7,4)] and
        seq[39:41]+seq[44:67]==timer[12][:25] and seq[41:44]==[("POP",8),("POP",1),("PUSH",bits(.3),2)],
        "different named actor, site or town")
    require(requested[12][:71]==seq[:65]+[("POP",0),("POP",8),("POP",163),("POP",3)]+seq[65:67],
            "different action or timer")
    position=seq[-15:]
    require(position[1:4]==timer[12][9:12] and position[5]==push[0] and position[7]==push[2],
            "different position subjects")
    distance=planar_distance(position,3,8)
    compare_samples(idle,False,position)
    first=compare_samples(requested,True,position)
    return dict(profile="ci",samples=[41,54],first_ready_age=first,distance_bits=distance,
                site_health_changed=False,unread_ages=[41,50])


def verify(engine,observed):
    return compare(*(sample(engine.resolve(),observed,k) for k in (645,652,653)))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",type=Path)
    parser.add_argument("observed",type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
