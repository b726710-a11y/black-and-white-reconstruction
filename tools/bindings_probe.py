"""Local typed binding probes. No editor records or level data in this source."""
from pathlib import Path
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import PROFILES,words
from tools.property_probe import bits


def program(profile, subtypes=(), bookmarks=(), *, sample_points=(), focus_only=False,
            searches=(), player=False, locate=True, timers=False, arithmetic=False):
    version,_,_,position,create=PROFILES[profile]
    plain=version-7
    code=[]
    def emit(op,kind,value=0,mode=plain):
        code.append(words(op,mode,kind,value,len(code)+1))
    def point(row):
        for v in row:
            emit(2,2,bits(v))
            emit(23,3)
    def readpos():
        emit(5,0,position)
        for _ in range(3):
            emit(3,3)
    emit(22,1)
    emit(25,1,0,plain+1)
    if arithmetic:
        for opcode in (4,6):
            emit(2,1,1)
            emit(2,1)
            point((40.5,23.,90.25))
            point((2.,1.5,4.))
            emit(opcode,3)
            emit(5,0,create)
            readpos()
        for opcode in (4,6,8,9):
            emit(2,1,1)
            emit(2,1)
            point((42.,))
            emit(2,2,bits(12.))
            emit(2,2,bits(4.))
            emit(opcode,2)
            emit(23,3)
            point((90.,))
            emit(5,0,create)
            readpos()
    elif timers and version==8:
        for i in (3,1,2):
            emit(2,2)
            emit(2,7,bits(float(i)))
            emit(32,7,0,2)
            emit(3,1)
            emit(2,2)
            emit(5,0,139)
            emit(33,2,0,2)
        for order in ((3,2,1),(1,2,3)):
            if order[0]==1:
                emit(25,1,0,plain+1)
            for i in order:
                for query in (249,140,141):
                    emit(2,7,bits(float(i)),2)
                    emit(23,4)
                    emit(5,0,query)
                    emit(3,1 if query==249 else 2)
    elif timers:
        for i in (1,2,3):
            emit(2,2)
            emit(5,0,146)
            emit(3,2,i,plain+1)
        for order in ((3,2,1),(1,2,3)):
            if order[0]==1:
                emit(25,1,0,plain+1)
            for i in order:
                for query in (256,147,148):
                    emit(2,2,i,plain+1)
                    emit(23,4)
                    emit(5,0,query)
                    emit(3,1 if query==256 else 2)
    elif searches:
        for sample in searches:
            emit(2,1,2)
            emit(2,1,5000)
            point(sample)
            emit(2,6)
            emit(5,0,26 if version==7 else 23)
            if locate:
                readpos()
            else:
                emit(3,2)
    elif version==7 or focus_only:
        for i,k in enumerate(subtypes):
            emit(2,1,4)
            emit(2,1,k)
            point(sample_points[i] if sample_points else (540.25+15*i, 17.5, 650.75))
            emit(5,0,create)
            emit(3,2,i+1,plain+1)
            emit(2,2,i+1,plain+1)
            readpos()
        for key in bookmarks:
            emit(2,1,key)
            emit(5,0,82 if version==7 else 79)
            for _ in range(3):
                emit(3,3)
        if not focus_only:
            point((614.25,18.75,745.5))
            emit(5,0,36)
            emit(3,2)
        emit(25,1,0,plain+1)
        for i in range(len(subtypes)):
            emit(2,2,i+1,plain+1)
            readpos()
        for key in reversed(bookmarks):
            emit(2,1,key)
            emit(5,0,82 if version==7 else 79)
            for _ in range(3):
                emit(3,3)
    else:
        def reference(i):
            emit(2,2,0)
            emit(2,7,bits(float(i)))
            emit(32,7,0,2)
            emit(3,1)
        def read(i):
            emit(2,7,bits(float(i)),2)
            emit(23,4)
            emit(5,0,249)
            emit(3,1)
            emit(2,7,bits(float(i)),2)
            emit(23,4)
            readpos()
        for i in (3,1,2):
            reference(i)
            if player:
                emit(2,2,bits(1.))
                emit(5,0,190)
            else:
                emit(2,1,1)
                emit(2,1)
                point((540.25+15*i,17.5,650.75))
                emit(5,0,create)
            emit(33,2,0,2)
            read(i)
        emit(25,1,0,plain+1)
        for i in (1,2,3):
            read(i)
    emit(25,1)
    emit(20,1,len(code)+2,plain+1)
    code[0]=words(22,plain,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    n=3 if timers or (version==8 and not (focus_only or searches)) else len(subtypes)
    names=[f"v{i}".encode()+b"\0" for i in range(n)]
    data=b"LHVM"+words(version,n)+b"".join(names)+words(len(code))+b"".join(code)
    data+=words(1,1,1)+b"Inspect\0probe.txt\0"+words(1,n,0,0,0,1,0)
    if version==8:
        data+=words(0)+bytes(4096)+words(n+1,2,0)+b"Null variable\0"
        data+=b"".join(words(2,0)+name for name in names)
    return data,len(code)


def offsets(level):
    """Test on isolated buildings only. All positions are derived at run time."""
    import re
    from tools.start_events import require
    with level.open("rb") as stream:
        raw=stream.read((2 << 20)+1)
    require(len(raw)<=2 << 20,"level size")
    rows=[(float(x),float(z)) for x,z in re.findall(
        rb'^CREATE_ABODE\([0-9]+, "([0-9.]+),([0-9.]+)"',raw,re.M)]
    require(0<len(rows)<=2048,"building count")
    for x,z in rows[:10]:
        if not (2<x<4094 and 2<z<4094):
            continue
        if sum((a-x)**2+(b-z)**2<=20**2 for a,b in rows)!=1:
            continue
        for dx,y,dz in ((0,0,0),(1.13,17.2,.5),(-1.5,0,0),(0,32,1.5),(0,0,-1.5),
                        (1.,12.,-1.),(-1.,12.,1.),(-1.,12.,-1.),(1.5,0,0)):
            yield x+dx,y,z+dz


def verify(profile,engine,level,camera,terrain,private):
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames, require
    from tools.world_probe import run
    base=profile=="bw120"
    subtypes=(49,53,52) if base else ()
    indexes=(0,5,6,175,199,219,215,287)
    cases={
        "bindings":dict(subtypes=subtypes,bookmarks=(199,219,215)),
        "focus":dict(subtypes=subtypes,bookmarks=indexes,focus_only=True,
                     sample_points=((1880.,111.,2640.),(1880.,2.,2640.),(1850.,12.,2620.)))
    }
    if base:
        cases.update(
            slope=dict(subtypes=subtypes,focus_only=True,
                       sample_points=((1881.25,111.,2642.75),(1887.75,2.,2646.25),(1855.5,12.,2623.25))),
            diagonal=dict(subtypes=subtypes,focus_only=True,
                          sample_points=((1859.375,66.,2626.625),(1884.84375,1.,2644.84375),
                                         (1855.125,28.,2624.875))))
    report={}
    for name,args in cases.items():
        d=private/name/profile
        source,count=program(profile,**args)
        count+=1  # Empty exception handler on the second update.
        with (d/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,profile)
        state=snapshot(profile,d,engine,source,"first")
        require(state["profile"]==profile and state["program_prefix_matched"] and
                state["state_roundtrip"] and state["highest_task"]==1 and not state["tasks"]
                and state["instructions"]==count and state["ticks"]==event["updates"],
                "different program, saved task or exit count")
        result=run(engine,profile,source,"probe-scene","auto",level,camera,terrain,
                   "--session=0000,dialogue")
        require(result["instructions"]==count and list(frames)==[2,3],"phase or step mismatch")
        vectors=0
        for phase in range(2):
            stream=iter(frames[phase+2])
            def expect(*op):
                require(next(stream,None)==op,"different host stack operation in "+name)
            def vector():
                rows=[next(stream,None) for _ in range(3)]
                require(all(row and row[0]=="PUSH" and row[2]==3 for row in rows),"missing vector")
                return [row[1] for row in rows]
            def half(key):
                words=result[key]
                return words[phase*len(words)//2:(phase+1)*len(words)//2]
            positions=[]
            focuses=[]
            reference=not base and name=="bindings"
            order=((3,1,2) if not phase else (1,2,3)) if reference else range(len(subtypes))
            for i in order:
                handle=(3,1,2).index(i)+1 if reference else i+1
                if not phase:
                    sample=args.get("sample_points")
                    row=sample[i] if sample else (540.25+15*i,17.5,650.75)
                    for value in reversed(row):
                        expect("POP",bits(value))
                    expect("POP",0 if reference else subtypes[i])
                    expect("POP",1 if reference else 4)
                    expect("PUSH",handle,4)
                    expect("POP",handle)
                if reference:
                    expect("POP",handle)
                    expect("PUSH",1,6)
                expect("POP",handle)
                positions.extend(vector())
            keys=() if reference else args.get("bookmarks",())
            for key in reversed(keys) if phase else keys:
                expect("POP",key)
                focuses.extend(vector())
            if base and name=="bindings" and not phase:
                for value in (745.5,18.75,614.25):
                    expect("POP",bits(value))
                expect("PUSH",4,4)
                require(result["flock_handles"]==[4],"flock handle")
            require(next(stream,None) is None,"extra stack operations")
            require(positions==half("position_words") and focuses==half("focus_words"),
                    "different position or focus words")
            vectors+=len(positions)+len(focuses)
        if reference:
            require(result["valid_reads"]==[1]*6 and result["object_globals"]==[[1,2],[2,3],[3,1]],
                    "indirect marker identity changed")
        report[name]=dict(instructions=count,exact_coordinate_words=vectors)
    extra="nearby" if base else "player"
    options=dict(searches=tuple(offsets(level))) if base else dict(player=True)
    source,count=program(profile,**options)
    folder=private/extra/profile
    with (folder/"first.log").open("rb") as stream:
        event,frames=parse_frames(stream,profile,batch_limit=990 if base else 256)
    saved=snapshot(profile,folder,engine,source,"first")
    require(saved["state_roundtrip"] and saved["program_prefix_matched"] and not saved["tasks"]
            and saved["highest_task"]==1 and saved["ticks"]==event["updates"]
            and saved["instructions"]==count+int(not base),"different exit snapshot")
    if base:
        require(list(frames)==[2] and len(options["searches"])==63,"different search set")
        stack=iter(frames[2])
        centers=[]
        for handle,(x,y,z) in enumerate(options["searches"],1):
            for value in (0,bits(z),bits(y),bits(x),5000,2):
                require(next(stack)==("POP",value),"wrong search query")
            require(next(stack)==("PUSH",handle,4) and next(stack)==("POP",handle),"unknown search handle")
            position=[next(stack) for _ in range(3)]
            require(all(r[0]=="PUSH" and r[2]==3 for r in position),"missing building position")
            centers.extend((position[0][1],position[2][1]))
        require(next(stack,None) is None,"extra building operation")
        # Host position readback is an independent oracle. The reader only
        # binds the search. No claim is made for dynamic building heights.
        reduced,steps=program(profile,**options,locate=False)
        model=run(engine,profile,reduced,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue")
        require(model["instructions"]==steps and model["building_xz_words"]==centers,
                "building identity changed")
        report[extra]=dict(host_steps=count,query_steps=steps,exact_xz_words=len(centers))
        source,count=program(profile,timers=True)
        folder=private/"timers"/profile
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,profile)
        saved=snapshot(profile,folder,engine,source,"first")
        require(saved["state_roundtrip"] and saved["program_prefix_matched"] and not saved["tasks"]
                and saved["highest_task"]==1 and saved["ticks"]==event["updates"]
                and saved["instructions"]==count+1,"different timer snapshot")
        expected={2:[],3:[]}
        for i in (1,2,3):
            expected[2].extend([("POP",0),("PUSH",i,4),("POP",i)])
        for k,ids in ((2,(3,2,1)),(3,(1,2,3))):
            for i in ids:
                expected[k].extend([("POP",i),("PUSH",1,6),("POP",i),("PUSH",0,2),
                                    ("POP",i),("PUSH",bits(.1) if k==3 else 0,2)])
        require(frames==expected,"different timer behavior")
        timers=run(engine,profile,source,"probe-scene","auto",level,camera,terrain,
                   "--session=0000,dialogue")
        require(timers["instructions"]==count+1 and timers["valid_reads"]==[1]*6 and
                timers["timer_reads"]==[0]*6+[0,bits(.1)]*3,"timer state mismatch")
        report["timers"]=dict(instructions=count+1,valid_reads=6,exact_time_words=12)
        source,count=program(profile,arithmetic=True)
        folder=private/"arithmetic"/profile
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,profile)
        saved=snapshot(profile,folder,engine,source,"first")
        require(saved["state_roundtrip"] and saved["program_prefix_matched"] and not saved["tasks"]
                and saved["ticks"]==event["updates"] and saved["highest_task"]==1 and
                saved["instructions"]==count and list(frames)==[2],"different arithmetic trace")
        calc=run(engine,profile,source,"probe-scene","auto",level,camera,terrain,
                 "--session=0000,dialogue")
        expected=[]
        points=[(42.5,24.5,94.25),(38.5,21.5,86.25)]+[(42.,y,90.) for y in (16.,8.,48.,3.)]
        for i,(x,y,z) in enumerate(points):
            expected.extend(("POP",k) for k in (bits(z),bits(y),bits(x),0,1))
            expected.extend([("PUSH",i+1,4),("POP",i+1)])
            expected.extend(("PUSH",v,3) for v in calc["position_words"][3*i:3*i+3])
        require(calc["instructions"]==count and expected==frames[2],"different arithmetic results")
        report["arithmetic"]=dict(instructions=count,exact_coordinate_words=18)
    else:
        lookup=[("POP",bits(1.)),("PUSH",0,4)]
        missing=[("POP",0),("PUSH",0,6),("POP",0)]+[("PUSH",0,3)]*3
        require(frames=={2:(lookup+missing)*3,3:missing*3},"different player presence")
        result=run(engine,profile,source,"probe-scene","auto",level,camera,terrain,
                   "--session=0000,dialogue,empty-player")
        require(result["valid_reads"]==[0]*6 and result["object_globals"]==[[1,0],[2,0],[3,0]]
                and result["position_words"]==[0]*18 and result["empty_player_reads"]==3
                and result["instructions"]==count+1,"unexpected empty-player outcome")
        report[extra]=dict(instructions=count+1,valid_reads=6,zero_coordinate_words=18)
    return dict(profile=profile,controls=report)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=PROFILES)
    for name in ("engine","level","camera","terrain","private"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
