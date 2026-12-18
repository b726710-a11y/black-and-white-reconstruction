"""Generated CHL 8 probes for replacing an object in a single local variable."""
import argparse
import json
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require


def samples(level):
    with level.open("rb") as stream:
        raw=stream.read((2<<20)+1)
    require(len(raw)<=2<<20,"level size")
    rows=re.findall(rb'^CREATE_ANIMATED_STATIC\("([0-9.]+),([0-9.]+)",',raw,re.M)
    require(len(rows)==5,"expected five isolated rows")
    return [(float(x),float(z)) for x,z in rows]


def pause(variant,i):
    return bool(i) and (variant in (1,6) or (variant==5 and i in (1,4,5,6))
                        or (variant==7 and i in (2,4,6)) or (variant==8 and i==5)
                        or (variant==9 and i in (4,5)) or (variant==10 and i==5)
                        or (variant==11 and i in (3,5)))


def program(points,variant=0,*,slot=1):
    require(len(points)==5 and variant in range(12) and 1<=slot<=55,"probe budget")
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    emit(25,1,0,2)
    for i,(index,x,y,z) in enumerate(queries(points,variant)):
        if pause(variant,i):
            emit(25,1,0,2)
        emit(2,2)
        emit(2,7,bits(float(slot)))
        emit(32,7,0,2)
        emit(3,1)
        emit(2,1,3)
        emit(2,1,5000)
        for v in x,y,z:
            emit(2,2,bits(v))
            emit(23,3)
        emit(2,2,bits(10.))
        emit(2,6)
        emit(5,0,48)
        emit(33,2,0,2)
        if variant in (2,3,4):
            emit(2,6,(index^variant)&1)
            emit(2,7,bits(float(slot)),2)
            emit(5,0,291)
        emit(2,7,bits(float(slot)),2)
        emit(5,0,249)
        emit(3,1)
        emit(2,1,25)
        emit(2,7,bits(float(slot)),2)
        emit(5,0,18)
        emit(3,2)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    names=[f"pad{i}\0".encode() for i in range(slot-1)]
    data=b"LHVM"+words(8,len(names))+b"".join(names)+words(len(code))+b"".join(code)
    data+=words(1,1,1)+b"Inspect\0probe.txt\0"+words(1,len(names),1)+b"item\0"+words(0,0,1,0)
    data+=words(0)+bytes(4096)+words(slot,2,0)+b"Null variable\0"
    data+=b"".join(words(2,0)+name for name in names)
    return data,len(code)


def queries(points,variant):
    order={0:(0,1,2,3,4,0,0),1:(4,3,2,1,0,4),5:(0,0,1,0,1,0,1),
           6:(0,1,0,1,0,1,0),7:(1,0,1,0,1,0,1),
           8:(0,1,2,3,1,3,2),9:(0,1,2,0,3,1,2),
           10:(0,1,2,3,0,1,2),11:(0,1,0,2,0,1,2)}
    for index in order.get(variant,range(5)):
        x,z=points[index]
        if variant==4:
            yield index,x+(-.9 if index%2 else .9),3.,z+(-1.2 if index%3 else 1.2)
        elif variant==1:
            yield index,x+1.5,6.,z
        else:
            yield index,x,0.,z


def verify(engine,level,camera,terrain,observed):
    import subprocess
    from tools import house_probe
    from tools.bookmark_probe import checked_slot
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames,parse
    from tools.world_probe import run
    local_reads=building_reads=changes=settings=matches=0
    lifetimes=[]
    for label in range(94,109):
        folder=observed/f"local{label}"/"ci"
        building=99<=label<=101
        variant=int(label==101) if building else (label-94 if label<99 else label-97)
        if building:
            points=house_probe.samples(level,label>=100)
            data,n=house_probe.program(points,variant)
        else:
            points=samples(level)
            data,n=program(points,variant,slot=55 if label==98 else 1)
        save=snapshot("ci",folder,engine,data,"first")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["instructions"]==n+len(frames)-1 and save["highest_task"]==1,
                "unexpected exit state")
        handles={}
        origins={}
        rows_used=[]
        values=[]
        events=[]
        writes=[]
        previous=0
        streams={t:iter(entries) for t,entries in frames.items()}
        def take(tick,*words):
            for word in words:
                require(next(streams[tick],None)==("POP",word),"argument or lifetime mismatch")
        def search(tick,index,x,y,z):
            take(tick,0,bits(2. if building else 10.),bits(z),bits(y),bits(x),5000,2 if building else 3)
            ref=next(streams[tick],None)
            require(ref and ref[0]=="PUSH" and ref[2]==4 and ref[1],"missing result")
            # A released number can designate a different row in a later
            # update. Never allow two live objects to share the same number.
            if ref[1] in origins:
                old_tick,old_index=origins[ref[1]]
                require(index==old_index or (not building and old_tick<tick and ref[1]!=previous),
                        "distinct live objects alias")
            origins[ref[1]]=(tick,index)
            handles[index]=ref[1]
            take(tick,ref[1])
            return ref[1]
        def inspect(tick,index,enable):
            handle=handles[index]
            if enable is not None:
                take(tick,handle,enable)
            take(tick,handle)
            require(next(streams[tick],None)==("PUSH",1,6),"invalid reference")
            take(tick,handle,25)
            value=next(streams[tick],None)
            require(value and value[0]=="PUSH" and value[2]==2,"missing X word")
            values.append(value[1])
        if building:
            rows=house_probe.rows(level,points)
            for i,(x,z) in enumerate(points):
                search(2+i//8,i,x,0.,z)
            base=2+(len(points)-1)//8+variant
            for i,row in enumerate(rows):
                tick=base+i//8
                enable=(variant^(i//3))&1
                inspect(tick,i,enable)
                writes.append([row,enable<<6])
            take(tick,*handles.values())
            building_reads+=len(values)
        else:
            tick=2
            for i,(index,x,y,z) in enumerate(queries(points,variant)):
                tick+=int(pause(variant,i))
                handle=search(tick,index,x,y,z)
                if previous:
                    take(tick,previous)
                events.append([previous,handle])
                rows_used.append(index+1)
                previous=handle
                enable=(index^variant)&1 if variant in (2,3,4) else None
                if enable is not None:
                    writes.append([index+1,enable<<6])
                inspect(tick,index,enable)
            events.append([previous,0])
            take(tick,previous)
            lifetimes.append([v for _,v in events[:-1]])
            local_reads+=len(values)
            changes+=len(events)
        require(list(frames)==list(range(2,tick+1)) and
                all(next(stream,None) is None for stream in streams.values()),"extra stack events")
        state=run(engine,"ci",data,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits")
        family="abode" if building else "animated"
        require(state["completed"] and state["instructions"]==save["instructions"] and
                state["x_words"]==values and state["valid_reads"]==[1]*len(values) and
                state.get("local_changes",[])==events and state.get("local_rows",[])==rows_used and
                state[family+"_settings"]==writes,
                "native assignments or settings differ")
        settings+=len(writes)
        expected={row:0 for row in (house_probe.rows(level,house_probe.samples(level,True))
                                    if building else range(1,len(points)+1))}
        expected.update(writes)
        wanted=[[2 if building else 3,row,flag] for row,flag in expected.items()]
        for phase in (("first","second") if label in (96,97,100,101) else ("first",)):
            if phase=="second":
                with (folder/"second.log").open("rb") as stream:
                    later=parse(stream,"ci",resume=True)
                after=snapshot("ci",folder,engine,data,phase)
                require(later["resumed"] and later["closed"] and event["_identity"]==later["_identity"] and
                        later["save_updates"]==later["exit_updates"]==[later["updates"]] and
                        after["ticks"]==save["ticks"]+later["updates"] and
                        not after["tasks"] and after["instructions"]==save["instructions"],
                        "restart clock or program replay")
            original=checked_slot(folder,phase,"ci")
            path=next((folder/(phase+"-tree")).rglob("20.sav"))
            action="inspect-abodes" if building else "inspect-animated"
            output=subprocess.run([engine,action,"ci",level,path],timeout=8,stdout=subprocess.PIPE,check=True)
            with path.open("rb") as stream:
                require(stream.read(len(original)+1)==original,"world input changed")
            require(json.loads(output.stdout)=={"profile":"ci","executed":False,"world_loaded":False,
                    family+"_records":wanted},"wrong saved fields")
            matches+=len(wanted)
    return dict(profile="ci",controls=15,local_reads=local_reads,local_changes=changes,
                temporary_handles=lifetimes,
                building_reads=building_reads,commands=settings,cold_restarts=4,
                matched_records=matches,world_loaded=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
