"""Generated CHL 8 feature selectors. Real labels and host output stay local."""
import argparse
import json
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require


def samples(level,table):
    with table.open("rb") as stream:
        raw=stream.read(2049)
    require(len(raw)<=2048,"type table budget")
    labels={s.upper():int(k) for k,s in (line.split(b"\t") for line in raw.splitlines())}
    with level.open("rb") as stream:
        raw=stream.read((2<<20)+1)
    require(len(raw)<=2<<20,"level budget")
    entries=re.findall(rb'^CREATE_(NEW_FEATURE|ANIMATED_STATIC)\("([0-9.]+),([0-9.]+)", "([^"]+)"',raw,re.M)
    return [(i,labels[name.upper()],float(x),float(z))
            for i,(kind,x,z,name) in enumerate(entries,1)
            if kind==b"NEW_FEATURE" and name.upper() in labels]


def queries(points,variant):
    if variant>=8:
        entries=[p for p in points if p[1] in (43,44)]
        require(len(entries)==10,"array controls")
        return entries if variant%2==0 else entries[::-1]
    if variant in (4,5,6,7):
        row,kind,x,z=next(p for p in points if p[1]==89)
        dx,dz=((0.,0.),(0.,-5.),(3.,4.),(-3.,-4.))[variant-4]
        return [(row,kind,x+dx,z+dz)]
    entries=[p for p in points if p[1]==90]
    require(1<=len(entries)<=32,"feature controls")
    if variant==0:
        wrong=next(p for p in points if p[1]==89)
        return entries+[(0,90,*wrong[2:]),(0,90,200.,200.)]
    return entries if variant==1 else entries[::-1]


def index_order(variant):
    return list(range(10)) if variant%2==0 else [(3*i+2)%10 for i in range(10)]


def program(points,variant):
    require(variant in range(12),"control")
    indexed=variant>=8
    base=65 if indexed else 55 if variant==3 else 78 if variant>=4 else 79
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    for i,(_,subtype,x,z) in enumerate(queries(points,variant)):
        if not i or (variant!=1 and i%8==0):
            emit(25,1,0,2)
        if variant:
            emit(2,2,bits(float(index_order(variant)[i])) if indexed else 0)
            emit(2,7,bits(float(base)))
            emit(32,7,0,2)
            emit(3,1)
        emit(2,1,3)
        emit(2,1,subtype)
        coordinates=(x,3. if variant&1 else 0.,z) if subtype==89 else (x,z)
        for v in coordinates:
            emit(2,2,bits(v))
            emit(23,3)
        if subtype==89:
            emit(2,2,bits(15.))
        else:
            emit(2,3)
            emit(29,1)
        emit(2,6)
        emit(5,0,48 if subtype==89 else 23)
        if variant:
            emit(33,2,0,2)
            if indexed:
                continue
            emit(2,6,(variant-4)//2 if subtype==89 else 1 if variant==3 else i%2)
            emit(2,7,bits(float(base)),2)
            emit(5,0,291)
            if subtype==89:
                emit(2,6,variant&1)
                emit(2,7,bits(float(base)),2)
                emit(5,0,418)
            emit(2,1,25)
            emit(2,7,bits(float(base)),2)
            emit(5,0,18)
            emit(3,2)
        else:
            emit(5,0,249)
            emit(3,1)
    if indexed:
        emit(25,1,0,2)
        if variant>=10:
            # Walk our own slots using a zero-initialized counter.
            cursor=bits(float(base+10))
            start=len(code)+1
            emit(22,1,start+24)
            emit(2,7,cursor,2)
            emit(2,2,bits(10.))
            emit(19,2)
            emit(1,1,start+22,2)
            emit(2,1,26)
            emit(2,7,cursor,2)
            emit(2,2,bits(float(base)))
            emit(4,2)
            emit(34,7,0,2)
            emit(30,0,1,0)
            emit(30,0,1,0)
            emit(5,2,18)
            emit(2,2,bits(2. if variant==10 else 8.))
            emit(6,2)
            emit(5,2,19)
            emit(2,2)
            emit(2,7,cursor)
            emit(32,7,0,2)
            emit(2,2,bits(1.))
            emit(4,2)
            emit(33,2,0,2)
            emit(20,1,start)
            emit(25,1)
            emit(20,1,start+25,2)
            emit(27,1)
        for i in range(10):
            for key in (25,26):
                emit(2,1,key)
                emit(2,7,bits(float(base+i)),2)
                emit(5,0,18)
                emit(3,2)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    names=b"".join(b"LHVMA\0" if indexed and base<55+i<base+10 else
                   f"local{i}\0".encode() for i in range(25))
    pads=[f"pad{i}\0".encode() for i in range(54)]
    data=b"LHVM"+words(8,len(pads))+b"".join(pads)+words(len(code))+b"".join(code)
    data+=words(1,1,1)+b"Inspect\0probe.txt\0"+words(1,len(pads),25)+names+words(0,0,1,0)
    data+=words(0)+bytes(4096)+words(len(pads)+1,2,0)+b"Null variable\0"
    data+=b"".join(words(2,0)+name for name in pads)
    return data,len(code)


def verify(engine,level,camera,terrain,table,observed):
    from tools.bookmark_probe import checked_slot
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames,parse
    from tools.world_probe import run
    import subprocess
    points=samples(level,table)
    require([sum(s==t for _,s,x,z in points) for t in (90,89,44,43)]==[32,1,9,1],
            "control coverage")
    records=commands=checks=readings=restarts=changes=offsets=0
    for variant in range(12):
        indexed=variant>=8
        loop=variant>=10
        folder=observed/f"point{109+variant}"/"ci"
        data,n=program(points,variant)
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci",batch_limit=512)
        save=snapshot("ci",folder,engine,data,"first")
        require(event["updates"]==save["ticks"] and not save["tasks"] and
                save["instructions"]==n+(223 if loop else len(frames)-1) and save["highest_task"]==1,
                "unexpected exit state")
        streams={t:iter(entries) for t,entries in frames.items()}
        def take(tick,*words):
            for word in words:
                require(next(streams[tick],None)==("POP",word),"operand or lifetime mismatch")
        valid=[]
        values=[]
        handles=[]
        writes=[]
        vertical=[]
        applied=[]
        slots=[None]*10
        old=0
        requests=queries(points,variant)
        for i,(row,kind,x,z) in enumerate(requests):
            tick=2+(i//8 if variant!=1 else 0)
            if kind==89:
                take(tick,0,bits(15.),bits(z),bits(3. if variant&1 else 0.),bits(x),89,3)
            else:
                take(tick,0,bits(z),0,bits(x),kind,3)
            ref=next(streams[tick],None)
            require(ref and ref[0]=="PUSH" and ref[2]==4 and bool(ref[1])==bool(row),
                    "wrong result type, missed or invented match")
            handle=ref[1]
            take(tick,handle)
            if indexed:
                slots[index_order(variant)[i]]=(handle,row)
                handles.append([0,handle])
                continue
            if variant==0:
                require(next(streams[tick],None)==("PUSH",int(bool(row)),6),"validity mismatch")
                valid.append(int(bool(row)))
                continue
            if old:
                take(tick,old)
            handles.append([old,handle])
            old=handle
            enable=(variant-4)//2 if kind==89 else 1 if variant==3 else i%2
            take(tick,handle,enable)
            if kind==89:
                take(tick,handle,variant&1)
            take(tick,handle,25)
            value=next(streams[tick],None)
            require(value and value[0]=="PUSH" and value[2]==2,"wrong readback type")
            values.append(value[1])
            writes.append([row,enable<<6])
        if old:
            take(tick,old)
            handles.append([old,0])
        delta=bits(-2. if variant==10 else -8.) if loop else 0
        if indexed:
            require(len({h for h,r in slots})==10,"live handles alias")
            if loop:
                for tick,(handle,row) in enumerate(slots,4):
                    take(tick,handle,26)
                    require(next(streams[tick],None)==("PUSH",0,2),"unexpected initial offset")
                    vertical.append([row,0])
                    take(tick,delta,handle,26)
                    applied.append([row,delta])
            tick=14 if loop else 4
            for handle,row in slots:
                take(tick,handle,25)
                value=next(streams[tick],None)
                require(value and value[0]=="PUSH" and value[2]==2,"invalid X type")
                values.append(value[1])
                take(tick,handle,26)
                require(next(streams[tick],None)==("PUSH",delta,2),"unexpected offset")
                vertical.append([row,delta])
            for handle,row in slots:
                take(tick,handle)
                handles.append([handle,0])
        require(list(frames)==list(range(2,tick+1)) and
                all(next(stream,None) is None for stream in streams.values()),"extra stack events")
        state=run(engine,"ci",data,"probe-scene","auto",level,camera,terrain,table,
                  "--session=0000,dialogue,empty-player,no-import,waits")
        radius=4<=variant<8
        switch=8 if radius and not variant&1 else 0
        require(state["completed"] and state["instructions"]==save["instructions"] and
                state["point_rows"]==[p[0] for p in requests] and
                state["array_changes" if indexed else "radius_changes" if radius else "point_changes"]==handles and
                state.get("offset_reads",[])==vertical and state.get("offset_writes",[])==applied and
                state.get("loop_updates",0)==(10 if loop else 0) and
                state.get("radius_switches",[])==([[requests[0][0],switch]] if radius else []) and
                state.get("valid_reads",[])==valid and state["x_words"]==values and
                state["point_settings"]==writes,"different native state")
        commands+=len(writes)+int(radius)+len(applied)
        offsets+=len(vertical)
        readings+=len(values)
        checks+=len(valid)
        changes+=len(handles)
        masks=dict(writes)
        expected=[[s,row,masks.get(row,0)]+([switch] if s==89 else [delta] if s in (43,44) else [])
                  for row,s,x,z in points]
        for phase in (("first","second") if variant in (1,2,6,7,10,11) else ("first",)):
            if phase=="second":
                with (folder/"second.log").open("rb") as stream:
                    later=parse(stream,"ci",resume=True)
                after=snapshot("ci",folder,engine,data,phase)
                require(later["resumed"] and later["closed"] and event["_identity"]==later["_identity"] and
                        later["save_updates"]==later["exit_updates"]==[later["updates"]] and
                        after["ticks"]==save["ticks"]+later["updates"] and
                        not after["tasks"] and after["instructions"]==save["instructions"],
                        "unexpected restart or replay")
                restarts+=1
            original=checked_slot(folder,phase,"ci")
            path=next((folder/(phase+"-tree")).rglob("20.sav"))
            output=subprocess.run([engine,"inspect-features","ci",level,table,path],
                                  timeout=8,stdout=subprocess.PIPE,check=True)
            discovered=subprocess.run([engine,"inspect-features","ci",level,"--identify",path],
                                      timeout=8,stdout=subprocess.PIPE,check=True)
            require(output.stdout==discovered.stdout,"discovered rows differ from explicit types")
            fresh=run(engine,"ci",data,"probe-scene","auto",level,camera,terrain,"--identify",path,
                      "--session=0000,dialogue,empty-player,no-import,waits")
            require(fresh==state,"identification changed initial state")
            with path.open("rb") as stream:
                require(stream.read(len(original)+1)==original,"world input changed")
            require(json.loads(output.stdout)=={"profile":"ci","executed":False,"world_loaded":False,
                    "feature_records":expected},"wrong saved fields")
            records+=len(expected)
    return dict(profile="ci",controls=variant+1,validity=checks,x_readbacks=readings,
                local_changes=changes,commands=commands,cold_restarts=restarts,
                matched_records=records,offset_reads=offsets,world_loaded=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","table","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
