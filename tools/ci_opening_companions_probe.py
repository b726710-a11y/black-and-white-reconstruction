"""Authored CI controls for two subtype-12 companions at age nine."""
from pathlib import Path
import struct
import sys
import argparse,json,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.ci_opening_probe import program as opening
from tools.property_probe import bits
from tools.start_events import parse_host_frames,require
from tools.bookmark_probe import checked_slot
from tools.property_probe import snapshot
from tools.ci_opening_probe import advance,advances,no_action,phase,FACTOR,f32
from tools.ci_prefix_probe import stack_events
from tools.world_probe import run


def source(variant,*,strict_end=False,peer_weight=None):
    require(variant in ("apply","observe"),"unmeasured aged control")
    if peer_weight is not None:
        require(strict_end and variant=="apply" and type(peer_weight) is int and peer_weight in (1,10),
                "unknown peer action control")
    raw,n=opening(371)
    header=b"LHVM"+words(8,1)+b"result\0"
    start=len(header)+4
    require(raw.startswith(header+words(n)),"unexpected assignment globals")
    ops=[list(x[:4]) for x in struct.iter_unpack("<5I",raw[start:start+n*20])]
    table=raw[start+n*20:]
    at=next(i for i,row in enumerate(ops) if row==[5,1,0,25])-2
    require(ops[at-1]==[25,2,1,0] and ops[at-2]==[3,2,2,4] and
            ops[:at].count([25,2,1,0])==7,"changed opening control")
    code=ops[:at]
    def emit(op,kind,value=0,mode=1):
        code.append([op,mode,kind,value])
    def ref(slot):emit(2,7,bits(float(slot)),2)
    def integer(v):emit(2,1,v)
    def host(service):emit(5,0,service)
    def pause():emit(25,1,0,2)
    def read(slot,key):
        integer(key);ref(slot);host(18);emit(3,1)
    def pair(slot,key,value):
        if variant=="observe":
            read(slot,key)
            return
        integer(key);ref(slot)
        emit(30,0,1,0);emit(30,0,1,0)
        emit(5,2,18);emit(3,1)
        emit(2,2,bits(abs(value)))
        if value<0:emit(7,2)
        emit(5,2,19)
    def action(slot,group,key,weight=1):
        ref(slot);integer(group);integer(key);integer(1)
        emit(2,2,bits(float(weight)));host(68)

    # Keep the first seven updates of 371. Three distinct placements
    # occupy local slots 2,3,4. The assignment inhabits global slot 1.
    for low,high in ((35.,60.),(180.,200.)):
        emit(2,2,bits(low));emit(2,2,bits(high));host(25);emit(3,1)
    for slot,name in ((2,5033),(3,5035),(4,5036)):
        ref(slot);integer(name);host(336)
    for tick in range(9,17):
        pause()
        if tick in (9,11,13):
            slot=(tick-9)//2+2
            emit(2,6,0);ref(slot);host(498)
            emit(2,6,1);ref(slot);integer(1);host(496)
            ref(slot);host(214);emit(3,1)

    for slot,scale,alignment in ((2,.9,.3),(3,1.,-.3)):
        pair(slot,8,scale);pair(slot,19,alignment)
        if slot==3:
            pair(slot,18,1.)
        if variant=="apply":
            for group,key in ((1,21),(1,22),(0,0)):
                action(slot,group,key)
    if peer_weight is not None:
        pair(4,20,.3);pair(4,19,0.)
        for group,key in ((1,21),(1,22),(0,0)):
            action(4,group,key,peer_weight)
    for slot in (2,3):
        for key in (8,19,18):
            read(slot,key)
    for key in ((20,19,8,18) if peer_weight is not None else (20,19)):
        read(4,key)
    pause()
    emit(25,1);emit(20,1,len(code)+2,2)
    code[0]=[22,1,1,len(code)]
    # The originals used mode 1 on END. Leave the engine's stricter
    # encoding intact, and separately compare canonical termination.
    emit(27,1);emit(0,0,0,0 if strict_end else 1)
    return header+words(len(code))+b"".join(words(*op,j) for j,op in enumerate(code,1))+table,len(code)

CASES={557:"apply",558:"observe"}


def word(raw,i):
    require(i>=0 and i+4<=len(raw),"short word")
    return struct.unpack_from("<I",raw,i)[0]


def control(engine,observed,n,program,executed,*,highest_task=1):
    d=observed/f"sync{n}/ci"
    require((d/"first.sha256").is_file(),f"missing completed capture {n}")
    world=checked_slot(d,"first","ci",player="_T_e_s_t")
    save=snapshot("ci",d,engine,program,"first")
    with (d/"first.log").open("rb") as stream:event,frames,extra=parse_host_frames(stream)
    require(save["ticks"]==event["updates"] and not save["tasks"] and save["highest_task"]==highest_task and
            save["program_prefix_matched"] and save["state_roundtrip"] and save["instructions"]==executed and
            len(extra)==save.get("pending_global_floats",0),f"exit state {n}, {save['instructions']} expected {executed}")
    slot=d/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20"
    records=[]
    for j in (1,2,3):
        with (slot/f"SavedCreature{j}").open("rb") as stream:records.append(stream.read(6007))
    return save["ticks"],frames,world,records


def companion(raw,groups,*,tattoo=True,linked=False):
    require(raw[:8]==words(50,12),"different companion profile")
    units=word(raw,28)
    require(units in (6,8,9),"unknown name extent")
    for j in range(units):
        require(raw[32+2*j]!=0 and raw[33+2*j]==0,"invalid name")
    require(raw[32+2*units:60+2*units]==bytes(28),"bad trailer")
    shift=27-2*units
    pre=5211-shift
    segment=words(len(groups[0]),*groups[0],len(groups[1]),*groups[1])
    pos=pre+len(segment)
    require(len(raw)==5978-shift+len(segment)-8 and raw[pre:pos]==segment and
            raw[pos:pos+4]==words(1) and word(raw,pos+12)==(13 if linked else 0),
            "different saved lists or layout")
    require(word(raw,len(raw)-17)==int(tattoo)*2 and word(raw,8)&2==int(tattoo)*2,"different tattoo")
    return [word(raw,pos+i) for i in (24,74,4)]


def world_record(world,cell,index):
    point=words(*cell)
    at=-1
    found=[]
    while (at:=world.find(point,at+1))>=0:
        if at>=17 and world[at-17:at-13]==words(105) and world[at+18:at+26]==point:
            found.append(at)
    require(len(found)==1,"missing or duplicate placement")
    pos=found[0]
    extra=word(world,pos+154)
    base=pos+8*extra
    # In 557 there is an extra extent before the third closed slot.
    # Require unique closed slot and coordinate copies without attributing
    # that extra extent to a generic layout or searching for scalar values.
    if index==3:
        tag=words(50,0,0xff00+index)
        require(world.count(tag)==1 and world.count(point)==3,"ambiguous third companion")
        base=world.index(tag)-158
        require(pos<=base<=pos+2048 and world.index(point,pos+26)==base+683,
                "third companion position not linked to the saved profile")
    require(extra in (0,1) and word(world,pos+14)==0xa38 and
            word(world,base+158)==50 and word(world,base+166)==0xff00+index and
            world[base+683:base+691]==point and word(world,pos+38)==word(world,base+719),
            "different placement, slot or scalar copy")
    return [word(world,base+i) for i in (715,719,723)]


def after(variant,strength):
    change=variant=="apply"
    require(change or variant=="observe","bad variant")
    scale=[bits(.2)]*3
    alignment=[0]*3
    power=list(strength)
    frames=[]
    def read(obj,key,value):
        frames.extend([("POP",obj),("POP",key),("PUSH",value,2)])
    def mutate(obj,key,values,new):
        read(obj,key,values[obj-2])
        if change:
            frames.extend([("POP",new),("POP",obj),("POP",key)])
            values[obj-2]=new
    for obj,size,sign in ((2,.9,.3),(3,1.,-.3)):
        mutate(obj,8,scale,bits(size))
        mutate(obj,19,alignment,bits(sign))
        if obj==3:mutate(obj,18,power,bits(1.))
        if change:
            for group,key in ((1,21),(1,22),(0,0)):
                frames.extend(("POP",x) for x in (bits(1.),1,key,group,obj))
    for obj in (2,3):
        for key,values in ((8,scale),(19,alignment),(18,power)):
            read(obj,key,values[obj-2])
    read(4,20,bits(.2));read(4,19,0)
    return frames,[[p,bits(.2),a] for p,a in zip(power,alignment,strict=True)]


def calibrate(engine,observed):
    # Reconstruct the four opening rows from controls independent of the
    # target writes. Infer all three offsets only on 371, then hold them fixed.
    base=no_action(observed)
    rows=[base]
    for number in (373,374):
        folder=observed/f"sync{number}/ci"
        raw,_=opening(number)
        checked_slot(folder,"first","ci",player="_T_e_s_t")
        require((folder/"marker.chl").read_bytes()==raw,"different opening workload")
        with (folder/"first.log").open("rb") as stream:
            _,frames,_=parse_host_frames(stream)
        rows.append(advances(base,phase(number,frames)["initial"]))
    reference=None
    for n in (371,372,382):
        raw,count=opening(n)
        _,frames,_,records=control(engine,observed,n,raw,count+7)
        values=[companion(item,((),()),tattoo=False) for item in records]
        require(all(v[1:]==[bits(.2),0] for v in values),"different early fields")
        if reference is None:
            clock=phase(n,frames)["initial"]
            rows.append(advances(base,clock))
            reference=[v[0] for v in values]
            cursor=base
            matches=[[],[],[]]
            for step in range(1,rows[3]+1):
                cursor=advance(cursor)
                delta=f32(f32((cursor%65535)*f32(.2))*FACTOR)
                value=bits(f32(f32(f32(.23)+delta)-f32(.1)))
                for i in range(3):
                    if value==reference[i]:
                        matches[i].append(step)
            require(matches==[[550],[1120],[1691]],"ambiguous or shifted samples")
        else:
            phase(n,frames,initial=clock)
            require([v[0] for v in values]==reference,"different early strengths")
    return rows,reference


def verify(engine,level,camera,terrain,observed):
    rows,initial=calibrate(engine,observed)
    results=[]
    with tempfile.TemporaryDirectory() as work:
        clock=Path(work)/"opening.tsv"
        clock.write_text("".join(f"{i}\t{v}\n" for i,v in enumerate(rows)),encoding="ascii")
        def execute(data,status):
            return run(engine,"ci",data,"probe-scene","auto",level,camera,terrain,"--ci-opening",clock,
                       "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
        for n,variant in CASES.items():
            raw,count=source(variant)
            ticks,frames,world,records=control(engine,observed,n,raw,count+15)
            stopped=execute(raw,3)
            require(stopped["stop"]["reason"]=="return_state" and stopped["stop"]["pc"]==count-1 and
                    not stopped["stack"] and stopped["instructions"]==count+14 and
                    stack_events(stopped)=={k:v for k,v in frames.items() if k<17},
                    "different pending END or operations before release")
            canonical,_=source(variant,strict_end=True)
            at=23+20*(count-1)+4
            require(raw[:at]+words(0)+raw[at+4:]==canonical,"more than END mode changed")
            state=execute(canonical,0)
            require(ticks>=17 and state["instructions"]==count+15 and
                    stack_events(state,release_after_yield=True)==frames,"different canonical release")
            predicted,fields=after(variant,initial)
            require(frames[16]==predicted and frames[17]==[("POP",j) for j in (2,3,4)],
                    "different live properties or references")
            cells=state["placement105_cells"]
            for index,(cell,record,values) in enumerate(zip(cells,records,fields,strict=True),1):
                groups=((0,),(21,22)) if variant=="apply" and index<3 else ((),())
                require(companion(record,groups)==values==world_record(world,cell,index),
                        "different saved companion or world fields")
            results.append([n,sum(map(len,frames.values())),count+15])
    return dict(profile="ci",case_operations_instructions=results,closed_companions=6,
                measured_steps=[550,1120],original_end_accepted=False,
                canonical_release_verified=True,full_replay=False,reload_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
