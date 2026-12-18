"""Verify opening home coordinates separately from current position and distance."""
from pathlib import Path
import argparse,json,sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.ci_opening_companions_probe import calibrate,companion,control,word,world_record
from tools.ci_opening_probe import f32
from tools.ci_opening_workers_probe import HOME_CASES,file_link,program,world_link
from tools.ci_prefix_probe import stack_events
from tools.property_probe import bits
from tools.start_events import require
from tools.world_probe import run


def home_cells(xyz):
    def fixed(value):
        return int(f32(value*f32(65536/10)))
    # SYS20 returns the coordinates of the marker, already stored as
    # a fixed point. SYS216 converts the returned binary32 values again.
    return [fixed(f32(fixed(f32(xyz[i]))*(10/65536))) for i in (0,2)]


def verify(engine,level,camera,terrain,observed):
    rows,_=calibrate(engine,observed)
    baseline,_=program(link="second")
    _,_,_,prior=control(engine,observed,570,baseline,518,highest_task=4)
    summary=[]
    versions=[]
    for number,(xyz,distance) in HOME_CASES.items():
        raw,count=program(link="second",home=number)
        executed=537 if distance is None else 540
        require(count+51==executed,"different home control")
        ticks,frames,world,records=control(engine,observed,number,raw,executed,highest_task=4)
        with tempfile.TemporaryDirectory() as work:
            clock=Path(work)/"opening.tsv"
            clock.write_text("".join(f"{i}\t{v}\n" for i,v in enumerate(rows)),encoding="ascii")
            state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,"--ci-opening",clock,
                      "--session=0000,dialogue,empty-player,no-import,waits,trace")
        ops=sum(map(len,frames.values()))
        require(state["completed"] and state["instructions"]==executed and ticks>=17 and
                state["dispatch_update"]==17 and state["async_starts"]==[2,3,3] and
                state["queued_tasks"]==0 and stack_events(state)==frames and
                state["placement105_links"]==[[7,5]] and ops==(356 if distance is None else 358),
                "different home control or scheduling")
        cells=state["placement105_cells"]
        home=home_cells(xyz)
        stored=None if distance is None else int(distance)
        require(state["placement105_home"]==[[7,*home,0]] and
                state.get("placement105_distance",[])==([] if stored is None else [[7,bits(float(stored))]]),
                "different home or distance")
        sample=97 if stored is None else 99
        require(frames[16][sample:sample+4]==[("POP",7)]+
                [("PUSH",v,3) for v in state["placement105_positions"][2]],
                "different immediate current position")
        world_link(world,cells,2,home=home)
        require(records[:2]==prior[:2],"different linked or unrelated companion")
        for i,record in enumerate(records,1):
            file_link(record,2 if i==3 else 0,distance=stored if i==3 else None)
            closed=companion(record,((0,),(21,22)),linked=i==3)
            if i<3:
                require(world_record(world,cells[i-1],i)==closed,"changed placement")
            else:
                position=world.index(words(*cells[2]))
                base=world.index(words(50,0,0xff03))-158
                require(word(world,position+14)==0xa38 and word(world,position+38)==bits(.2) and
                        [word(world,base+i) for i in (715,719,723)]==closed and
                        closed==companion(prior[2],((0,),(21,22)),linked=True),
                        "changed peer identity or closed properties")
        versions.append(records[2])
        summary.append([number,ops,executed,ticks,home,stored])
    first,second,other=versions
    require(first[:-41]==second[:-41] and first[-37:]==second[-37:] and
            first[-41:-37]!=second[-41:-37]!=other[-41:-37],"different distance field")
    return dict(profile="ci",case_operations_instructions_ticks_home_distance=summary,
                immediate_position_unchanged=True,subsequent_behavior_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
