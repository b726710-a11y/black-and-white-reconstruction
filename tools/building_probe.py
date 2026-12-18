"""Local CHL 8 reference checks for isolated, initially declared buildings."""
from sdk.markers import words
from tools.property_probe import bits
from tools.radius_probe import isolated
from tools.start_events import require


def samples(level,reverse=False):
    points=isolated(level)[:8]
    require(len(points)>=2,"need distinct isolated declarations")
    if reverse:
        points.reverse()
    return [(x+(-1.0 if reverse else .75),160. if reverse else 0.,z+.5)
            for x,z in points]


def program(points):
    require(2<=len(points)<=8,"building probe budget")
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    emit(25,1,0,2)
    for i,point in enumerate(points,1):
        emit(2,2)
        emit(2,7,bits(float(i)))
        emit(32,7,0,2)
        emit(3,1)
        emit(2,1,2)
        emit(2,1,5000)
        for v in point:
            emit(2,2,bits(v))
            emit(23,3)
        emit(2,6)
        emit(5,0,23)
        emit(33,2,0,2)
    n=len(points)
    for turn in range(3):
        if turn:
            emit(25,1,0,2)
        for i in order(n,turn):
            emit(2,7,bits(float(i)),2)
            emit(5,0,249)
            emit(3,1)
            emit(2,1,25)
            emit(2,7,bits(float(i)),2)
            emit(5,0,18)
            emit(3,2)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    names=[f"site{i}\0".encode() for i in range(n)]
    data=b"LHVM"+words(8,n)+b"".join(names)+words(len(code))+b"".join(code)
    data+=words(1,1,1)+b"Inspect\0probe.txt\0"+words(1,n,0,0,0,1,0)
    data+=words(0)+bytes(4096)+words(n+1,2,0)+b"Null variable\0"
    data+=b"".join(words(2,0)+name for name in names)
    return data,len(code)


def order(n,turn):
    return [1+(i if turn==0 else n-1-i if turn==1 else (i+1)%n) for i in range(n)]


def verify(engine,level,camera,terrain,observed):
    from tools.schedule_probe import observations
    from tools.world_probe import run
    reads=0
    for label in (89,90):
        points=samples(level,label==90)
        data,n=program(points)
        save,_,frames,_=observations(observed/f"handoff{label}"/"ci",engine,data)
        require(not save["tasks"] and save["highest_task"]==1 and save["instructions"]==n+2 and
                list(frames)==[2,3,4],"unexpected building task")
        handles=[]
        results=[]
        for tick,ops in frames.items():
            stream=iter(ops)
            def take(*op):
                require(next(stream,None)==op,"building reference changed")
            if tick==2:
                for point in points:
                    for word in (0,*map(bits,reversed(point)),5000,2):
                        take("POP",word)
                    ref=next(stream,None)
                    require(ref and ref[0]=="PUSH" and ref[2]==4 and ref[1] and ref[1] not in handles,
                            "missing or repeated building handle")
                    handles.append(ref[1])
                    take("POP",ref[1])
            for i in order(len(points),tick-2):
                take("POP",handles[i-1])
                take("PUSH",1,6)
                take("POP",handles[i-1])
                take("POP",25)
                value=next(stream,None)
                require(value and value[0]=="PUSH" and value[2]==2,"missing X word")
                results.append(value[1])
            require(next(stream,None) is None,"unexpected building event")
        native=run(engine,"ci",data,"probe-scene","auto",level,camera,terrain,
                   "--session=0000,dialogue,empty-player,no-import,waits")
        require(native["instructions"]==n+2 and native["completed"] and
                native["x_words"]==results and native["valid_reads"]==[1]*len(results),
                "different building state")
        reads+=len(results)
    return dict(valid=reads,x_words=reads)
