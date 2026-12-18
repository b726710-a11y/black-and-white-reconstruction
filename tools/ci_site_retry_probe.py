"""Verify repeated home reads and the interleaved host reference in closed runs."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.bookmark_probe import checked_slot
from tools.ci_opening_companions_probe import companion,word
from tools.ci_opening_workers_probe import file_link,program
from tools.ci_site_action_probe import sample
from tools.property_probe import bits,snapshot
from tools.start_events import parse_host_frames,require


def reads(steps):
    return [("POP",7),("POP",20),("PUSH",bits(.3)+108*steps,2),
            ("POP",7),("POP",19),("PUSH",0,2),("POP",7),("POP",19),("PUSH",0,2)]


def compare(reference,frames,wide,repeat=False):
    first=reference[17]
    finish=reference[26]
    require(len(first)==136 and len(finish)==32 and
            first[70:76]==[("POP",0),("POP",11),("POP",248),("POP",3),("POP",3),("PUSH",0,6)] and
            first[120:126]==[("POP",0),("POP",5),("POP",75),("POP",5),("POP",5),("PUSH",0,6)] and
            first[126:128]==[("POP",7),("PUSH",12,1)],"different reference workers")
    # Replace the ten-poll sequence with the two workers' first queries
    # and releases. In both short controls LE exits on that first poll.
    expected={k:v for k,v in reference.items() if k<17}
    expected[8]=[("PUSH",1,6),("PUSH",1,6)]+([("POP",1)] if wide else [])+reference[8]
    step=int(not wide)
    expected[17]=first[:76]+finish[11:17]+first[85:126]+finish[19:25]+reads(step)+finish[25:]
    expected[18]=reads(2*step)
    expected[19]=reads(3*step)+first[126:128]+first[-1:]
    if repeat:
        require(wide,"unexpected repeat without wide control")
        # GE lets both workers retain their references until poll three.
        a,b=first[74:76],first[124:126]
        expected[17]=first[:76]+first[85:126]+reads(0)
        expected[18]=a+b+reads(0)
        expected[19]=a+finish[11:17]+b+finish[19:25]+reads(0)+first[126:128]+finish[25:]+first[-1:]
    expected[20]=([("POP",0)] if wide else [])+first[128:-1]
    expected[23]=reference[25][:9]+reference[25][-3:]
    require(frames==expected,"different home or worker sequence")


def host(save,event,external,reference,repeat=False):
    require(save["ticks"]==event["updates"] and save["state_roundtrip"] and
            save["program_prefix_matched"] and save["highest_task"]==5 and not save["tasks"] and
            save["pending_global_floats"]==len(external)==7 and save["host_stack_history"]==[8,1] and
            [t for t,_ in external]==[6,7,20,21,22,23,24] and event["host_reference_pairs"]==[(19 if repeat else 17,10)] and
            save["pending_float_words"]==[v for _,v in external]==[v for _,v in reference],
            "different interleaved host history")


def verify(engine,observed,repeat=False):
    reference,values,_=sample(engine,observed/"sync641/ci",641)
    rows=[]
    cases=[(664,True,30,833,513),(665,False,33,829,511)]
    if repeat:
        cases.append((671,True,33,893,521))
    for number,wide,ticks,executed,operations in cases:
        three_polls=number==671
        directory=observed/f"sync{number}/ci"
        data,count=program(link="second",home=581,worker=588,observer=number)
        save=snapshot("ci",directory,engine,data,"first")
        world=checked_slot(directory,"first","ci",player="_T_e_s_t")
        with (directory/"first.log").open("rb") as stream:
            event,frames,external=parse_host_frames(stream,interleaved=True)
        host(save,event,external,values,three_polls)
        require(save["ticks"]==ticks and save["instructions"]==executed==count+135+60*int(three_polls) and
                sum(map(len,frames.values()))==operations,"different retry exit")
        compare(reference,frames,wide,three_polls)
        tag=words(50,0,0xff03)
        require(world.count(tag)==1 and world.index(tag)>=158,"missing or duplicate peer")
        base=world.index(tag)-158
        slot=directory/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20"
        with (slot/"SavedCreature3").open("rb") as stream:
            record=stream.read(6007)
        file_link(record,2,distance=350)
        age=ticks-(20 if wide else 16)
        require(frames[16][-11:-9]==[("POP",7),("POP",18)] and frames[16][-9][0::2]==("PUSH",2) and
                companion(record,((0,),(21,22)),linked=True)==[word(world,base+i) for i in (715,719,723)]==
                [frames[16][-9][1]-138*age,bits(.3)+108*age,0],"different closed companion")
        rows.append([number,ticks,executed,operations,age])
    return dict(profile="ci",case_ticks_instructions_operations_active=rows,home_reads_per_case=3,
                repeated_worker_polls=repeat,host_history=[8,1])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","observed"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--repeat",action="store_true",help="also require the three-poll control")
    print(json.dumps(verify(**vars(parser.parse_args()))))
