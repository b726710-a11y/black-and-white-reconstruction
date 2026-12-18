"""Compare BW replacement actions, polling and subsequent waits in local controls."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.bw_played_probe import program,run
from tools.property_probe import snapshot
from tools.start_events import parse_frames,require


def operands(orders):
    return [("POP",x) for _,_,person,clip,count in orders for x in (count,clip,person,200,person)]


def reply_pattern(number,signals):
    """Check the commands and typed replies in both the trace and the native client."""
    orders=[[304,1,2,210,2],[308,1,1,207,1]]
    signals[304]+=operands(orders[:1])
    signals[308]=operands(orders[1:])+signals[308]
    reads=[]
    for tick in range(308,404 if number==591 else 327):
        done=int(tick>=326)
        signals.setdefault(tick,[]).extend([("POP",1),("PUSH",done,6)])
        reads.append([tick,1,1,207,done])
    if number==592:
        signals[326].append(("POP",1))
    return orders,reads


def verify(engine,live,observed,*,paired=False,third=False,fourth=False,reply=False):
    results=[]
    listeners=[]
    fourth=fourth or reply
    third=third or fourth
    cases=(590,) if fourth else (589,) if third else (578,579) if paired else (559,560,561,562)
    for number in ((591,592) if reply else cases):
        guarded=number>560
        delay=2 if reply or number in (562,578,589,590) else 0
        sign=-1 if number!=560 else 1
        options=(dict(speaker=True,guard=True,hold=156 if delay else 0,post_wait=delay)
                 if guarded else dict(samples=96,replacement=sign,ordered=(1,2)))
        if paired or third:
            # Move two yields across the first wake. Only the original
            # successful test should restart the task's 100 ms clock.
            options["second_wait"]=2-delay
            options["half_wait"]=third
            options["short_wait"]=fourth
        if reply:
            options["reply"]="poll" if number==591 else "guard"
        folder=observed/f"sync{number}/bw120"
        raw,_=program("bw120",**options)
        require(raw==(folder/"marker.chl").read_bytes(),"different replacement control")
        checked_slot(folder,"first","bw120",player="_T_e_s_t")
        save=snapshot("bw120",folder,engine,raw,"first")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"bw120",frame_limit=119 if number==591 else 110,
                                      batch_limit=110)
        require(event["closed"] and save["ticks"]==event["updates"] and not save["tasks"] and
                save["state_roundtrip"] and save["program_prefix_matched"],"unexpected exit")
        with tempfile.TemporaryDirectory() as work:
            state=run(live,Path(work),raw,extended=number==591)
        require(not state["stop"] and state["instructions"]==save["instructions"],
                "different end or instruction count")
        issue=267 if delay else 111 if guarded else 3
        expected=[[issue,1,1,224,1],[issue,1,2,223,1],
                  [issue,1,1,393,sign&0xffffffff],[issue,1,2,392,sign&0xffffffff]]
        args=operands(expected)
        replies=[]
        row=frames[issue]
        if guarded:
            signals={issue+7:[("POP",1)]}
            if paired or third:
                signals[issue+7+25]=[("POP",0)]
            if third:
                signals[issue+7+25+5]=[("POP",1)]
            if fourth:
                signals[issue+7+25+5+4]=[("POP",0)]
            if reply:
                orders,replies=reply_pattern(number,signals)
                expected.extend(orders)
            require(row[-21:]==args+[("POP",0)] and state["turns"]==max(signals) and
                    {t:ops for t,ops in frames.items() if t>issue}==signals,
                    "different completion or wake")
        else:
            require(row[5:25]==args and state["turns"]==98,"different operands or duration")
        require(state["resident_animations"][-len(expected):]==expected,"replacement timing mismatch")
        checks=state["resident_played"]
        prior=16 if guarded else 192
        require(len(checks)==prior+len(replies) and checks[prior:]==replies,
                "missing or different status reads")
        for t,task,person,clip,done in checks[:prior]:
            require(task==1 and clip==(407 if guarded else 394-person),"wrong receiver")
            offset=0 if guarded else len(frames[t])-4+(person-1)*2
            if guarded and t==issue-15:
                offset=len(frames[t])-2
            require(frames[t][offset:offset+2]==[("POP",person),("PUSH",done,6)],
                    "different PLAYED result or type")
        if reply:
            require(checks[:prior]==[[t,1,3,407,int(t==issue)] for t in range(issue-15,issue+1)],
                    "different speaker prefix")
            first=next(t for t,_,_,_,done in checks[prior:] if done)
            listeners.append(dict(case=number,reads=len(replies),first_positive=first))
        results.append([number,len(checks),issue,state["turns"],save["instructions"]])
    report=dict(cases=results,reads=sum(v[1] for v in results),longer_loops_verified=False)
    if reply:
        report["listener_207"]=listeners
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--paired",action="store_true",help="verify the linked 0.7 s and 2.5 s waits")
    group.add_argument("--third",action="store_true",help="include the next half-second interval")
    group.add_argument("--fourth",action="store_true",help="include both the half-second and 0.4 s intervals")
    group.add_argument("--reply",action="store_true",help="verify 210/207 and two PLAYED polling modes")
    for name in ("engine","live","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
