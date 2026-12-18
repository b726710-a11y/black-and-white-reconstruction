"""Read-only comparison of local, generated CHL 8 task controls."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools import schedule_probe
from tools.property_probe import bits
from tools.start_events import require
from tools.town_probe import read_rows
from tools.world_probe import run


def batches(followers,join=None):
    result=schedule_probe.child_signals(True,True,True)
    result[6].remove(22)  # The worker exits immediately after starting its children.
    for index in range(8,9+followers):
        result[6].append(index*10)
        result[7].append(index*10+1)
    if join is not None:
        result[6].append(140)
        if join:
            result[7].append(141)
    return result


def decode(frames,rows,followers,join=None):
    """Match both lifetimes. Discard host handles after matching their uses."""
    witness={tick:list(ops) for tick,ops in frames.items()}
    require(all(tick in witness for tick in (2,6,7)),"incomplete lifetime")
    def take(tick,position,*values):
        events=witness[tick]
        require(events[position:position+len(values)]==[("POP",v) for v in values],
                "different argument, assignment or release")
        del events[position:position+len(values)]
    def select(tick,position,row):
        x,z=row
        take(tick,position,0,bits(10.),bits(z),0,bits(x),5000,9)
        events=witness[tick]
        require(position<len(events),"no town result")
        ref=events.pop(position)
        require(len(ref)==3 and ref[0]=="PUSH" and ref[2]==4 and ref[1],"unknown town result")
        take(tick,position,ref[1])
        return ref[1]
    first=select(2,9,rows[0])
    tick,pos=(6,11) if join is None else (7+join,0)
    require(tick in witness,"missing parent continuation")
    second=select(tick,pos,rows[1])
    require(first!=second,"town handles coincide")
    # Both locals must be released on return. A second synchronous call
    # delays the parent, with the child still updating A across a yield.
    take(tick,pos,first,bits(.75),6,second)
    take(6,11+4*9,first,bits(.25),6,first)
    take(tick,len(witness[tick])-1-int(tick==7),second)
    take(7,9,bits(-.5),6,first)
    take(7,len(witness[7])-1,first)
    return schedule_probe.decode(witness,batches(followers,join),gated=True)


def source(rows,followers,join=None):
    return schedule_probe.program("ci",delay=True,gated=True,call=True,spawn=3,
                                  overlap=True,towns=rows,followers=followers,join=join)[0]


def check_state(native,ids,events,followers,count,join=None):
    schedule_probe.compare(native,events,count)
    a,b=ids
    changes=[[a,6,bits(.25)],[a,6,bits(-.5)]]
    changes.insert(0 if join is None else 1+join,[b,6,bits(.75)])
    require(native["town_ids"]==ids and native["boost_changes"]==changes,
            "parent and child did not retain the expected towns")
    require(native["calls"]==1+(join is not None) and not native["queued_tasks"] and
            native["async_starts"]==[2,3,5,6,7,*range(8,9+followers)] and
            native["guard_retries"]==4 and native["dispatch_update"]==11,
            "different task count, start order or final update")


def verify(engine,level,camera,terrain,observed):
    from tools import building_probe
    towns=list(read_rows("ci",level).items())[:2]
    result=[]
    for label,reverse,followers,join in [(84,False,0,None),(85,True,5,None),(86,False,7,None),
                                         (87,False,5,1),(88,True,5,0)]:
        keys,rows=zip(*(towns[::-1] if reverse else towns))
        data=source(rows,followers,join)
        tasks=8+followers+(join is not None)
        save,_,frames,_=schedule_probe.observations(observed/f"handoff{label}"/"ci",engine,data)
        require(not save["tasks"] and save["highest_task"]==tasks,
                "reference still active or missing tasks")
        events=decode(frames,rows,followers,join)
        state=run(engine,"ci",data,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits")
        check_state(state,list(keys),events,followers,save["instructions"],join)
        result.append(dict(instructions=save["instructions"],signals=len(events),tasks=tasks))
    buildings=building_probe.verify(engine,level,camera,terrain,observed)
    return dict(profile="ci",controls=result,buildings=buildings,world_loaded=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
