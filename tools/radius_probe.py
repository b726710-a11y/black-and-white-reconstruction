"""Short generated CHL 8 controls for a radius query on isolated declarations."""
import math
import re
from sdk.markers import autorun,words
from tools.property_probe import bits
from tools.start_events import require


def isolated(level,kind=2):
    with level.open("rb") as stream:
        raw=stream.read((2<<20)+1)
    require(len(raw)<=2<<20,"level budget")
    require(kind in (0,2,30,34),"unsupported control")
    pattern=(rb'^CREATE_ABODE\([0-9]+, "([0-9.]+),([0-9.]+)"' if kind in (0,2) else
             rb'^CREATE_MOBILE_STATIC\("([0-9.]+),([0-9.]+)", '+str(kind).encode()+b',')
    points=[(float(a),float(b)) for a,b in re.findall(pattern,raw,re.M)]
    if kind==0:
        centers=[(float(a),float(b)) for a,b in
                 re.findall(rb'^CREATE_TOWN_CENTRE\([0-9]+, "([0-9.]+),([0-9.]+)"',raw,re.M)]
        return (centers+points)[:96]
    require(1<=len(points)<=2048,"declaration count")
    return [(x,z) for i,(x,z) in enumerate(points)
            if 20<=x<=4076 and 20<=z<=4076 and
            all(i==j or math.hypot(x-a,z-b)>20 for j,(a,b) in enumerate(points))][:32]


def requests(points,alternate,kind=2):
    if kind==0:
        for offset in (0.,.85,1.75):
            for x,z in points:
                yield ((x-offset*.8,160.,z+offset*.6) if alternate else (x+offset,0.,z))
        return
    if kind!=2:
        for offset in (0.,4.,9.,11.,16.):
            for x,z in points:
                yield (x,96.,z-offset) if alternate else (x+offset,0.,z)
        return
    offsets=(0.,1.5,1.98,2.025,4.,16.)
    for d in offsets:
        for x,z in points:
            dx,dz=(0.,-d) if alternate else (d,0.)
            if alternate==2:
                dx,dz=-.6*d,.8*d
            yield x+dx,1.5 if alternate==2 else (2. if alternate else 0.),z+dz


def program(profile,points,alternate=False,*,read_x=False,kind=2):
    require(profile=="ci" and 1<=len(points)<=(96 if kind==0 else 32),"unsupported radius control")
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    for i,point in enumerate(requests(points,alternate,kind)):
        if i%16==0:
            emit(25,1,0,2)
        if read_x:
            emit(2,1,25)
        emit(2,1,2 if kind in (0,2) else 33)
        emit(2,1,5000 if kind in (0,2) else kind)
        for v in point:
            emit(2,2,bits(v))
            emit(23,3)
        if kind:
            emit(2,2,bits(2. if kind==2 else 10.))
        emit(2,6)
        emit(5,0,48 if kind else 23)
        emit(5,0,18 if read_x else 249)
        emit(3,2 if read_x else 1)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    return autorun(8,b"".join(code)),len(code)


def verify(engine,level,camera,terrain,observed):
    from tools.schedule_probe import observations
    from tools.world_probe import run
    checks=hits=readbacks=0
    for index,kind,variant in [(73,2,0),(74,2,1),(75,2,2),(76,34,0),
                               (77,30,1),(78,34,1),(79,30,0),(80,0,0),(81,0,1)]:
        points=isolated(level,kind)
        read_x=index!=73
        source,n=program("ci",points,variant,read_x=read_x,kind=kind)
        folder=observed/("stage"+str(index))/"ci"
        save,_,frames,_=observations(folder,engine,source)
        require(not save["tasks"] and save["highest_task"]==1 and
                save["instructions"]==n+len(frames)-1,"unexpected radius snapshot")
        requests_list=list(requests(points,variant,kind))
        require(list(frames)==list(range(2,2+math.ceil(len(requests_list)/16))),"radius batches")
        native=run(engine,"ci",source,"probe-scene","auto",level,camera,terrain,
                   "--session=0000,dialogue,empty-player,no-import,waits")
        require(native["instructions"]==save["instructions"] and native["completed"],"radius execution")
        results=[]
        found=[]
        for tick,events in frames.items():
            items=iter(events)
            def expect(*args):
                require(next(items,None)==args,"radius stack order")
            start=(tick-2)*16
            for point in requests_list[start:start+16]:
                radius=[bits(2. if kind==2 else 10.)] if kind else []
                for v in (0,*radius,*map(bits,reversed(point)),
                          5000 if kind in (0,2) else kind,2 if kind in (0,2) else 33):
                    expect("POP",v)
                obj=next(items,None)
                require(obj and obj[0]=="PUSH" and obj[2]==4,"radius result")
                expect("POP",obj[1])
                found.append(bool(obj[1]))
                if read_x:
                    expect("POP",25)
                value=next(items,None)
                require(value and value[0]=="PUSH" and value[2]==(2 if read_x else 6),
                        "radius readback type")
                results.append(value[1])
            require(next(items,None) is None,"extra radius operations")
        key="nearby_abode_rows" if kind==2 else "nearby_mobile_rows"
        presence=[bool(v) for v in native[key]] if kind else [True]*len(native["abode_towns"])
        require(presence==found and
                native["x_words" if read_x else "valid_reads"]==results,"different radius response")
        checks+=len(found)
        hits+=sum(found)
        readbacks+=len(results)*read_x
    return dict(queries=checks,hits=hits,x_readbacks=readbacks)
