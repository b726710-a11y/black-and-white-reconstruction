"""Verify BW position and object influence references using local experiment copies."""
import argparse
import json
from pathlib import Path
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.bw_belief_probe import execute
from tools.bw_placed_probe import placements
from tools.property_probe import snapshot
from tools.start_events import parse_frames
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require


def program(profile,points,*,delay=1,updates=1,release=True,radius=50.,strength=1.,inspect=True):
    require(profile=="bw120" and 1<=len(points)<=10 and 1<=delay<=8 and
            0<=updates<=5,"invalid binding control")
    code=[]
    def emit(op,t,value=0,mode=0):
        code.append(words(op,mode,t,value,len(code)+1))
    def point(p):
        for v in p:
            emit(2,2,bits(v))
            emit(23,3)
    def read(i):
        for service in (220,221,256) if inspect else (256,):
            emit(2,2,i,1)
            emit(5,0,service)
            emit(3,1)
        if inspect:
            emit(2,2,i,1)
            emit(5,0,23)
            for _ in range(3):
                emit(3,3)
    emit(22,1)
    for _ in range(delay):
        emit(25,1,0,1)
    point(points[0])
    emit(2,2,bits(radius))
    emit(2,1)
    emit(2,1)
    emit(5,0,61)
    emit(3,2,1,1)
    read(1)
    for i,coords in enumerate(points[1:],2):
        emit(2,1,8)
        emit(2,1,5)
        point(coords)
        emit(5,0,27)
        emit(3,2,i,1)
        emit(2,2,i,1)
        emit(2,2,bits(strength))
        emit(2,1)
        emit(2,1)
        emit(5,0,60)
        emit(3,2,len(points)+1,1)
        read(len(points)+1)
        if release:
            emit(2,2,len(points)+1,1)
            emit(5,0,159)
    for _ in range(updates):
        emit(25,1,0,1)
        read(1)
        if len(points)>1:
            read(len(points)+1)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=words(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    n=len(points)+1
    names=b''.join(f"b{i}\0".encode()for i in range(n))
    header=b"LHVM"+words(7,n)+names+words(len(code))
    table=words(1,1,1)+b"Inspect\0probe.txt\0"+words(1,n,0,0,0,1,0)
    return header+b"".join(code)+table,len(code)+1


def cases(trace):
    flat=[(544.25,4.,600.50),(561.5,2.,635.125)]
    points=placements(trace)[7:14]
    return {
        237:dict(points=flat[:1],updates=2),
        238:dict(points=flat,updates=3),
        239:dict(points=points,delay=7,updates=3),
        243:dict(points=points,delay=7,updates=3,release=False),
    }


def compare(state,frames):
    loop={}
    refs=iter(state["sys_references"])
    previous=0
    calls=zip(state["sys_attempts"],state["sys_stacks"],strict=True)
    for index,(call,(status,before,after)) in enumerate(calls,1):
        tick,_,_,_,op=call
        require(status=="returned","incomplete action")
        inputs,outputs={27:(5,1),61:(6,1),60:(4,1),159:(1,0),
                        23:(1,3),220:(1,1),221:(1,1),256:(1,1)}[op]
        require((len(before),len(after))==(inputs,outputs),"unexpected call signature")
        row=loop.setdefault(tick,[])
        row.extend(("POP",x) for _,x in reversed(before))
        row.extend(("PUSH",x,t) for t,x in after)
        if op in (27,60,61):
            handle=after[0][1]
            old=previous if op==60 else 0
            require(after[0][0]==4 and handle and next(refs,None)==[index,tick,old,handle],
                    "wrong assignment or overwritten reference")
            row.append(("POP",handle))
            if old:
                row.append(("POP",old))
            if op==60:
                previous=handle
    require(next(refs,None) is None and loop==frames,"different arguments, returns or timing")
    return sum(map(len,loop.values()))


def check_world(world,state):
    # A position field carries its own radius and vertical offset. The
    # attached record precedes the two copies of the object's coordinates.
    (field,x,z,offset),=state["field_origins"]
    (handle,_,_,_,radius,mode),=state["position_bindings"]
    cell=struct.pack("<II",x,z)
    require(world.count(cell)==1 and field==handle and not mode,"missing or ambiguous field")
    at=world.index(cell)
    require(world[at+8:at+26]==struct.pack("<IBBIII",offset,0,6,0,2,radius),
            "different fixed field")
    held={v for _,v in state["object_globals"]}
    released=set(state.get("field_releases",[]))
    placed={p[0]:p[2:4] for p in state.get("placed_objects",[])}
    attached=state.get("attached_fields",[])
    require(len(placed)==len(attached) and released<={item[0] for item in attached},
            "different attached field count")
    for handle,target,radius in attached:
        cell=struct.pack("<II",*placed[target])
        require(world.count(cell)==3 and radius==bits(1.),"missing attached coordinates")
        at=world.index(cell)
        flags=(2 if handle in released else 6) if handle in held else 0
        require(world[at+8:at+14]==struct.pack("<IBB",0,0,flags) and
                world[at+18:at+22]==words(84) and world[at+35:at+43]==cell and
                world[at+53:at+61]==cell,"different attached record or reference flags")
    return len(attached)


def verify(engine,level,camera,terrain,observed,zone_report):
    results=[]
    for number,params in cases(json.loads(zone_report.read_bytes())).items():
        folder=observed/f"sync{number}"/"bw120"
        raw,_=program("bw120",**params)
        state=execute(engine,level,camera,terrain,raw)
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"bw120",batch_limit=990,frame_limit=12)
        world=checked_slot(folder,"first","bw120",player="_T_e_s_t")
        save=snapshot("bw120",folder,engine,raw,"first")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"]
                and save["instructions"]==state["instructions"],f"different exit state {number}")
        operations=compare(state,frames)
        retained=check_world(world,state)
        results.append([number,operations,state["instructions"],retained])
    return dict(profile="bw120",case_operations_instructions_retained=results)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed","zone_report"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
