"""Read-only local controls for an unresolved 1.20 proximity request."""
import json
import math
from pathlib import Path
import re
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import autorun, words
from tools.property_probe import bits
from tools.start_events import require
from tools.town_probe import read_rows


def inputs(level,trace):
    read_rows("bw120",level)
    with level.open("rb") as f:
        raw=f.read((2<<20)+1)
    with trace.open("rb") as f:
        body=f.read((1<<20)+1)
    require(len(raw)<=2<<20 and len(body)<=1<<20,"input budget")
    state=json.loads(body)
    stop=state["stop"]
    stack=state["stack"]
    require(state["profile"]=="bw120" and not state["completed"] and stop["op"]==5
            and stop["operand"]==51 and stop["reason"]=="unsupported_search_type"
            and [row[0] for row in stack]==[1,1,3,3,3,2,6] and stack[:2]==[[1,8],[1,52]]
            and stack[-1]==[6,0],"not a 1.20 type-8 subtype-52 stop")
    x,y,z,radius=[struct.unpack("<f",words(value))[0] for _,value in stack[2:6]]
    rows=re.findall(rb'^CREATE_MOBILE_STATIC\("([0-9.]{1,12}),([0-9.]{1,12})", 52, ',raw,re.M)
    require(len(rows)==1 and radius==30. and all(math.isfinite(v) for v in (x,y,z)),
            "expected one candidate and a finite query")
    a,b=map(float,rows[0])
    require(math.hypot(x-a,z-b)<1. and 40<a<4050 and 40<b<4050,"candidate not local")
    return (x,y,z),(a,b)


def samples(level,trace):
    (x,y,z),(a,b)=inputs(level,trace)
    return [(x,y,z,30.,0),(x,y,z,30.,1),(x,0.,z,30.,0),(x,100.,z,30.,0),
            (x,y,z,.125,0),(x,y,z,1.,0),(a,y,b,1.,0),
            (a-31.,y,b,30.,0),(a-29.,y,b,30.,0),(a+29.,y,b,30.,0),(a+31.,y,b,30.,0),
            (a,y,b-29.,30.,0),(a,y,b+31.,30.,0),(x,y,z,30.,0)]


def program(level,trace,flags=None):
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    emit(25,1,0,1)
    probes=samples(level,trace)
    if flags is not None:
        require(flags in ("01","10","00","11"),"invalid mobile configuration")
        probes=probes[:1]*2
    for i,(x,y,z,radius,exclude) in enumerate(probes):
        if flags is not None:
            emit(2,6,int(flags[i]))
        emit(2,1,8)
        emit(2,1,52)
        for value in (x,y,z):
            emit(2,2,bits(value))
            emit(23,3)
        emit(2,2,bits(radius))
        emit(2,6,exclude)
        emit(5,0,51)
        if flags is not None:
            emit(5,0,169-i)
            continue
        emit(5,0,23)
        for _ in range(3):
            emit(3,3)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=words(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    return autorun(7,b"".join(code)),len(code)


def observe(level,trace,directory,engine):
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames
    data,count=program(level,trace)
    with (directory/"first.log").open("rb") as stream:
        event,frames=parse_frames(stream,"bw120")
    state=snapshot("bw120",directory,engine,data,"first")
    require(list(frames)==[2] and state["state_roundtrip"] and state["program_prefix_matched"]
            and not state["tasks"] and state["highest_task"]==1 and state["ticks"]==event["updates"]
            and state["instructions"]==count,"trace or exit state mismatch")
    stream=iter(frames[2])
    handles=[]
    positions=[]
    for x,y,z,radius,exclude in samples(level,trace):
        for expected in (exclude,bits(radius),bits(z),bits(y),bits(x),52,8):
            require(next(stream,None)==("POP",expected),"incorrect argument order")
        response=next(stream,None)
        require(response and response[0]=="PUSH" and response[2]==4,"missing object response")
        handle=response[1]
        require(next(stream,None)==("POP",handle),"returned object not passed to position query")
        coords=[next(stream,None) for _ in range(3)]
        require(all(c and c[0]=="PUSH" and c[2]==3 for c in coords),"missing coordinates")
        handles.append(handle)
        positions.append(tuple(c[1] for c in coords))
    require(next(stream,None) is None,"extra operations")
    expected=[1,2,3,4,0,5,6,0,7,8,0,9,0,10]
    require(handles==expected,"different inclusion or handle ordering")
    require(len({v for n,v in zip(handles,positions) if n})==1 and
            all(pos==(0,0,0) for n,pos in zip(handles,positions) if not n),
            "different object position or missing-result encoding")
    return data,count,handles,[v for pos in positions for v in pos]




def recorded_flags(level,trace,folder):
    """Match both fixed-point position fields before reading one record byte."""
    from hashlib import sha256
    from sdk.profile import world_header
    _,center=inputs(level,trace)
    def single(number):
        return struct.unpack("<f",struct.pack("<f",number))[0]
    position=words(*(int(single(single(v)/10)*65536) for v in center))
    paths=list((folder/"first-tree").rglob("20.sav"))
    require(len(paths)==1,"one world file required")
    with paths[0].open('rb') as f:
        world=f.read((16<<20)+1)
    with (paths[0].parent/"SaveGame.inf").open("rb") as f:
        world_header("bw120",20,f.read(261),world)
    with (paths[0].parent/"Script_20.sav").open("rb") as f:
        script=f.read((16<<20)+1)
    with (folder/"first.sha256").open("rb") as digest:
        require(len(script)<=16<<20 and sha256(script).hexdigest().encode()==digest.read(65),
                "wrong companion for world copy")
    require(0<len(world)<=16<<20 and world.count(position)==2,"ambiguous or missing coordinates")
    at=world.index(position)
    require(world[at+18:at+26]==position,"unexpected coordinate layout")
    return world[at+13],world


def flag_trace(level,trace,root,engine,settings):
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames
    folder=root/("flags"+settings)/"bw120"
    data,count=program(level,trace,settings)
    state=snapshot("bw120",folder,engine,data,"first")
    with (folder/"first.log").open("rb") as stream:
        event,frames=parse_frames(stream,"bw120")
    require(state["state_roundtrip"] and state["program_prefix_matched"] and not state["tasks"]
            and state["highest_task"]==1 and state["ticks"]==event["updates"]
            and state["instructions"]==count,"mismatched interaction control")
    x,y,z,radius,exclude=samples(level,trace)[0]
    expected=[]
    for i,setting in enumerate(settings,1):
        expected.extend(("POP",arg) for arg in (exclude,bits(radius),bits(z),bits(y),bits(x),52,8))
        expected.extend([("PUSH",i,4),("POP",i),("POP",int(setting))])
    require(frames=={2:expected},"different interaction trace")
    return data,count,*recorded_flags(level,trace,folder)


def verify(level,trace,directory,engine,camera,terrain):
    from tools.world_probe import run
    data,count,handles,positions=observe(level,trace,directory,engine)
    result=run(engine,"bw120",data,"probe-scene","auto",level,camera,terrain,"--session=0000,dialogue")
    require(result["instructions"]==count and result["mobile_handles"]==handles and
            result["position_words"]==positions,"reader and reference differ")
    require(recorded_flags(level,trace,directory)[0]==128,"unexpected initial flags")
    compared=0
    for settings in ("00","10","01","11"):
        control,n,byte,world=flag_trace(level,trace,directory.parents[1],engine,settings)
        model=run(engine,"bw120",control,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue")
        pickup,move=map(int,settings)
        require(model["instructions"]==n and model["mobile_handles"]==[1,2] and
                model["mobile_commands"]==[[169,1,pickup],[168,2,move]] and
                model["mobile_settings"]==[pickup,move],"settings or aliasing changed")
        predicted=128+(1-pickup)*32+(1-move)*16
        require(byte==predicted,"saved setting differs")
        # A separate process receives the world and a read-only query
        # program. It never sees the settings that produced this world.
        import tempfile
        with tempfile.TemporaryDirectory() as work:
            copy=Path(work)/"20.sav"
            copy.write_bytes(world)
            cold=run(engine,"bw120",data,"probe-scene","auto",level,camera,terrain,
                     copy,"--session=0000,dialogue")
            require(cold["restored_mobile_byte"]==byte and not cold["mobile_commands"] and
                    cold["mobile_settings"]==[pickup,move] and copy.read_bytes()==world,
                    "lost flags or changed save on independent read")
        compared+=1
    return dict(profile="bw120",instructions=count,queries=len(handles),hits=sum(map(bool,handles)),
                exact_words=len(positions),flag_pairs=compared,
                scope="one initial subtype with a unique candidate")


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("level","trace","directory","engine","camera","terrain"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
