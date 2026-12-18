"""Check the companion reference after START, with and without SYS152."""
from pathlib import Path
import argparse,json,sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.ci_opening_companions_probe import calibrate,companion,control,word,world_record
from tools.ci_opening_home_probe import home_cells
from tools.ci_opening_workers_probe import HOME_CASES,file_link,program,world_link
from tools.ci_prefix_probe import stack_events
from tools.property_probe import bits
from tools.start_events import require
from tools.world_probe import run


def verify(engine,level,camera,terrain,observed):
    rows,_=calibrate(engine,observed)
    source,_=program(link="second",home=581)
    _,_,_,prior=control(engine,observed,581,source,540,highest_task=4)
    home=home_cells(HOME_CASES[581][0])
    summary=[]
    closed=[]
    for number in (587,588):
        release=number==588
        raw,count=program(link="second",home=581,worker=number)
        executed=549 if release else 547
        require(count+51==executed,"different worker program")
        ticks,frames,world,records=control(engine,observed,number,raw,executed,highest_task=5)
        with tempfile.TemporaryDirectory() as work:
            clock=Path(work)/"opening.tsv"
            clock.write_text("".join(f"{i}\t{v}\n" for i,v in enumerate(rows)),encoding="ascii")
            state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,"--ci-opening",clock,
                      "--session=0000,dialogue,empty-player,no-import,waits,trace")
        ops=sum(map(len,frames.values()))
        bindings=[3,5,7,3,2,5,4,7]
        require(state["completed"] and state["instructions"]==executed and ticks>=17 and
                state["dispatch_update"]==17 and state["async_starts"]==[2,3,3,4] and
                state["queued_tasks"]==0 and stack_events(state)==frames and ops==358+release and
                state.get("placement105_release_request")== (7 if release else None) and
                frames[16][-8:]==[("POP",x) for x in bindings] and
                frames[17][-17:]==[("POP",7),("PUSH",12,1)]+
                     [("POP",x) for x in [3,5,7,2,4,6,8,*bindings]] and
                state["sys_attempts"][-1][:3]==[17,5,4] and state["sys_attempts"][-1][-1]==213,
                "different binding, release or timing")
        cells=state["placement105_cells"]
        world_link(world,cells,2,home=home)
        require(records[:2]==prior[:2],"other companion changed")
        for i,record in enumerate(records,1):
            file_link(record,2 if i==3 else 0,distance=350 if i==3 else None)
            values=companion(record,((0,),(21,22)),linked=i==3)
            if i<3:
                require(world_record(world,cells[i-1],i)==values,"different unrelated placement")
            else:
                base=world.index(words(50,0,0xff03))-158
                require([word(world,base+i) for i in (715,719,723)]==values,"different closed peer")
                closed.append(values)
        summary.append([number,ops,executed,ticks])
    require(closed[0]==companion(prior[2],((0,),(21,22)),linked=True) and
            0<closed[1][0]<closed[0][0] and closed[0][1]<closed[1][1]<bits(1.) and
            closed[0][2]==closed[1][2],"different closed comparison")
    return dict(profile="ci",case_operations_instructions_ticks=summary,retained_reference=True,
                later_values_simulated=False,original_worker_body_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
