"""Check the BW black overlay and its completion signal on three closed controls."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.check_scene_host import properties
from tools.property_probe import bits,snapshot
from tools.resident_probe import program
from tools.start_events import parse_frames,require
from tools.world_probe import run

# Independent exit logs give the first offset at which the query returned true.
CASES=((1,12,145,121),(0,10,117,100),(1,7,82,71))
DETAIL=((3,1),(1,1),(2,1))


def execute(engine,level,camera,terrain,i):
    flag,duration,turns,finished=CASES[i]
    raw,_=program("bw120",detail=DETAIL,transition=(flag,duration,turns))
    state=run(engine,"bw120",raw,"probe-scene","auto",level,camera,terrain,"--session=0000,dialogue,trace")
    require(state["detail_modes"]==[[3,3,7,flag]] and state["detail_mode7_handles"]==[3] and
            state["fade_commands"]==[[3,241,0],[3,242,duration]] and
            state["fade_finished"]==1 and state["fade_alpha_word"]==0,"different fade setup or end")
    queries=state["fade_queries"]
    expected=[[3,1]]+[[3+j,int(j>=finished)] for j in range(turns)]
    require([row[:2] for row in queries]==expected and queries[0][2]==queries[1][2]==bits(255.) and
            all(0<=a[2]<=b[2] for a,b in zip(queries[1:],queries)),"incorrect fade response or direction")
    if duration==12:
        require(queries[121][1:]==[0,0],"the zero opacity boundary was rounded away")
    return raw,state


def verify(engine,level,camera,terrain,observed):
    instructions=[]
    totals=[]
    for i,(_,duration,_,finished) in enumerate(CASES):
        folder=observed/f"sync{194+i}"/"bw120"
        raw,state=execute(engine,level,camera,terrain,i)
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"bw120",batch_limit=80,frame_limit=146)
        save=snapshot("bw120",folder,engine,raw,"first")
        checked_slot(folder,"first","bw120",player="_T_e_s_t")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],"different exit state")
        detail=[("POP",x) for pair in DETAIL for x in pair]
        require(frames[2][-len(detail):]==detail,"wrong resident detail setup")
        properties([],False,{2:frames[2][:-len(detail)],3:frames[3][:12]},state)
        loop={}
        for call,transition in zip(state["sys_attempts"],state["sys_stacks"],strict=True):
            tick,_,_,_,op=call
            if op not in (349,241,242,243):
                continue
            status,before,after=transition
            require(status=="returned","incomplete transition")
            loop.setdefault(tick,[]).extend([("POP",x) for _,x in reversed(before)])
            loop[tick].extend(("PUSH",x,t) for t,x in after)
        require(loop=={3:frames[3][12:],**{k:v for k,v in frames.items() if k>3}} and
                min(frames)==2 and len(frames)==len(loop)+1,"wrong stack words or signal timing")
        instructions.append(save["instructions"])
        totals.append([duration,finished,len(state["fade_queries"])])
    return dict(profile="bw120",instructions=instructions,duration_finish_queries=totals,
                queries=sum(x[2] for x in totals),original_pixels_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
