"""Verify the third opening companion with independent scale and property 20."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.ci_opening_companions_probe import (after,calibrate,companion,control,source,word,world_record)
from tools.ci_prefix_probe import stack_events
from tools.property_probe import bits
from tools.start_events import require
from tools.world_probe import run


def peer(weight):
    return source("apply",strict_end=True,peer_weight=weight)


def check_peer(world,cell,expected):
    # The field associated with property 20 is distinct from the first
    # scale copy. Never force equality by replacing the first measurement.
    key=words(*cell)
    header=words(50,0,0xff03)
    require(world.count(key)==3 and world.count(header)==1,"peer identity")
    pos=world.index(key)
    base=world.index(header)-158
    require(world[pos-17:pos-13]==words(105) and word(world,pos+14)==0xa38 and
            word(world,pos-4)==0xc0000000 and world[pos+18:pos+26]==key and
            world[base+683:base+691]==key and pos<=base<=pos+2048 and
            word(world,pos+38)==bits(.2),"different peer or first scale")
    require([word(world,base+i) for i in (715,719,723)]==expected,"different strength, 20 or 19")
    return word(world,pos+38)


def expected(weight,power):
    opening,fields=after("apply",power)
    t=opening[:60]
    for key,old,new in ((20,.2,.3),(19,0.,0.)):
        t.extend([("POP",4),("POP",key),("PUSH",bits(old),2),
                  ("POP",bits(new)),("POP",4),("POP",key)])
    for group,item in ((1,21),(1,22),(0,0)):
        t.extend(("POP",x) for x in (bits(weight),1,item,group,4))
    t.extend(opening[60:-6])
    for key,value in ((20,bits(.3)),(19,0),(8,bits(.2)),(18,power[2])):
        t.extend([("POP",4),("POP",key),("PUSH",value,2)])
    fields[2][1]=bits(.3)
    return t,fields


def verify(engine,level,camera,terrain,observed):
    rows,initial=calibrate(engine,observed)
    records_by_weight={}
    results=[]
    for number,weight in ((563,10),(564,1)):
        raw,n=peer(weight)
        ticks,frames,world,records=control(engine,observed,number,raw,n+15)
        require(ticks>=17,"incomplete peer control")
        with tempfile.TemporaryDirectory() as work:
            clock=Path(work)/"opening.tsv"
            clock.write_text("".join(f"{i}\t{v}\n" for i,v in enumerate(rows)),encoding="ascii")
            state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,"--ci-opening",clock,
                      "--session=0000,dialogue,empty-player,no-import,waits,trace")
        t,fields=expected(weight,initial)
        require(state["instructions"]==n+15 and stack_events(state,release_after_yield=True)==frames and
                frames[16]==t and state["placement105_property20"]==[[4,bits(.3)]] and
                state["placement105_property8"]==[[2,bits(.9)],[3,bits(1.)]] and
                state["placement105_action_weight"]==[[4,bits(weight)]] and
                state["placement105_actions"]==[[i,[[0],[21,22]]] for i in (2,3,4)],
                "unexpected action order, peer property or operations")
        cells=state["placement105_cells"]
        for i,(record,cell,field) in enumerate(zip(records,cells,fields,strict=True),1):
            require(companion(record,((0,),(21,22)))==field,"different placed lists or fields")
            if i<3:
                require(world_record(world,cell,i)==field,"different first or second companion")
            else:
                check_peer(world,cell,field)
        records_by_weight[weight]=records
        results.append(dict(number=number,weight=weight,operations=sum(map(len,frames.values())),
                            ticks=ticks,instructions=n+15,live8=bits(.2),live20=bits(.3)))
    a,b=records_by_weight[10],records_by_weight[1]
    require(a[:2]==b[:2],"other companion changed")
    x,y=a[2],b[2]
    shift=27-2*word(x,28)
    start=4623-shift
    differences=[(i,u,v) for i,(u,v) in enumerate(zip(x,y,strict=True)) if u!=v]
    require(differences==[(start+8*21,190,19),(start+8*22,110,11)],"different category deltas")
    return dict(cases=results,category_deltas=differences,arbitrary_weights_verified=False,
                behavior_verified=False,reload_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
