"""Verify independent BW 1.20 type-8 creations against private logs and world copies."""
import argparse
import json
from pathlib import Path
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.bw_belief_probe import execute,compare
from tools.bw_highlight_probe import origins
from tools.property_probe import snapshot
from tools.resident_motion_probe import number,fixed
from tools.start_events import parse_frames
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require


def program(profile,points,*,delay=1,updates=1,subtype=6,kind=True,settings=()):
    require(profile=="bw120" and 1<=len(points)<=16 and 1<=delay<=8 and
            0<=updates<=5,"invalid object control")
    code=[]
    def emit(op,t,value=0,mode=0):
        code.append(words(op,mode,t,value,len(code)+1))
    def read(i):
        if kind:
            for service in (220,221,256):
                emit(2,2,i,1)
                emit(5,0,service)
                emit(3,1)
        emit(2,2,i,1)
        emit(5,0,23)
        for _ in range(3):
            emit(3,3)
    emit(22,1)
    for _ in range(delay):
        emit(25,1,0,1)
    for i,point in enumerate(points,1):
        emit(2,1,8)
        emit(2,1,subtype)
        for v in point:
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,27)
        emit(3,2,i,1)
        read(i)
    for i,move,pick in settings:
        require(1<=i<=len(points) and move in (0,1) and pick in (0,1),"invalid settings")
        for service,flag in ((168,move),(169,pick)):
            emit(2,6,flag)
            emit(2,2,i,1)
            emit(5,0,service)
    for _ in range(updates):
        emit(25,1,0,1)
        for i in range(1,len(points)+1):
            read(i)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=words(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    n=len(points)
    names=b''.join(f"o{i}\0".encode()for i in range(n))
    header=b"LHVM"+words(7,n)+names+words(len(code))
    table=words(1,1,1)+b"Inspect\0probe.txt\0"+words(1,n,0,0,0,1,0)
    return header+b"".join(code)+table,len(code)+1


def placements(trace):
    require(trace["profile"]=="bw120" and trace["entry"]==510,"unexpected scene")
    points=[]
    for call,(status,args,out) in zip(trace["sys_attempts"],trace["sys_stacks"],strict=True):
        if call[2]!=219 or call[-1]!=27 or status!="returned" or args[:2]!=[[1,1],[1,0]]:
            continue
        require(out==[[4,35+len(points)]] and len(args)==5 and all(t==3 for t,v in args[2:]),
                "different marker reference")
        x,y,z=(number(v) for t,v in args[2:])
        points.append((number(bits(fixed(x)*10/65536)),y,number(bits(fixed(z)*10/65536))))
    require(len(points)==18,"unexpected number of placement markers")
    return points


def cases(trace):
    flat=[(550.25,17.5,650.75),(605.5,0.,660.75),(674.,29.,672.)]
    points=placements(trace)
    return {
        231:dict(points=flat,updates=3),
        232:dict(points=origins(trace)[:8],delay=7,updates=3),
        233:dict(points=flat,updates=3,subtype=5),
        234:dict(points=flat,updates=3,subtype=5,settings=((1,0,0),(2,0,1),(3,1,0))),
        235:dict(points=points[1:9],delay=7,updates=3),
        240:dict(points=points[1:12],delay=7,updates=3,subtype=5),
        236:dict(points=points[1:12],delay=7,updates=3,subtype=5,
                 settings=((1,0,0),(2,0,0),(6,0,0),(7,1,1),(8,1,0),(9,0,1))),
    }


def check_world(world,placed,prior=None):
    identities=set()
    inventory={}
    for handle,subtype,x,z,offset,interaction in placed:
        cell=struct.pack("<II",x,z)
        require(world.count(cell)==2,"ambiguous or missing coordinates")
        at=world.index(cell)
        require(at+34<=len(world) and world[at+18:at+26]==cell,"unexpected object layout")
        live,kind,observed,tag=struct.unpack_from("<IBBI",world,at+8)
        initial,identity=struct.unpack_from("<II",world,at+26)
        require((live,kind,initial)==(0 if subtype==5 else offset,3 if subtype==5 else 0,offset),
                f"wrong location or interaction bits for handle {handle}")
        require(tag and identity and identity not in identities,"ambiguous world binding")
        key=(handle,subtype,x,z,offset,tag,identity)
        if prior is not None:
            require(key in prior and not interaction & ~0x30 and
                    observed==((prior[key]&~0x30)|interaction),"different full byte after commands")
        else:
            require(not interaction and (observed==0x86 or (subtype==5 and observed==0x87)),
                    "unmeasured initial flags")
        inventory[key]=observed
        identities.add(identity)
    require(prior is None or prior.keys()==inventory.keys(),"paired creation inventory differs")
    return inventory


def verify(engine,level,camera,terrain,observed,zone_report):
    results=[]
    inventories={}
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
        operations=compare(state,frames,binding=27,signatures={
            27:(5,1),23:(1,3),220:(1,1),221:(1,1),256:(1,1),168:(2,0),169:(2,0)})
        require(len(state["placed_objects"])==len(params["points"]),"incomplete placement")
        baseline={234:233,236:240}.get(number)
        require(bool(baseline)==bool(params.get("settings")),"missing independent baseline")
        inventories[number]=check_world(world,state["placed_objects"],
                                        inventories[baseline] if baseline else None)
        results.append([number,len(params["points"]),operations,state["instructions"]])
    return dict(profile="bw120",case_objects_operations_instructions=results,
                paired_bytes=14,initial_bit0_predicted=False,
                initial_zero_bits=sum(not (v&1) for v in inventories[240].values()))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed","zone_report"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
