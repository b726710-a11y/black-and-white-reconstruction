"""Check BW 1.20 marker handles, live properties and inventory changes on closed slots."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.property_probe import snapshot
from tools.resident_motion_probe import number,fixed
from tools.start_events import parse_frames
from tools.world_probe import run
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require


def program(profile,items,*,points=None,local=False,convert=False,release=True,readback=True):
    require(profile=="bw120" and 1<=len(items)<=12,"invalid marker group")
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append(words(op,mode,kind,value,len(code)+1))
    def ref(i):
        emit(2,2,i,1)
    def property_read(i):
        emit(2,1,24)
        ref(i)
        emit(5,2,21)
        emit(3,1)
    def read(i):
        for service in (220,221,256):
            ref(i)
            emit(5,0,service)
            emit(3,1)
        ref(i)
        emit(5,0,23)
        for _ in range(3):
            emit(3,3)
        property_read(i)
    emit(22,1)
    emit(25,1,0,1)
    for i,(ident,category) in enumerate(items,1):
        emit(2,1,1)
        for v in (points[i-1] if points else (550.25+15*(i-1),17.5,650.75)):
            emit(2,2,bits(v))
            emit(23,3)
        emit(2,1,0)
        emit(5,0,272)
        emit(3,2,i,1)
        if readback:
            read(i)
        ref(i)
        for value in (ident,category):
            if convert:
                emit(2,2,bits(float(value)))
                emit(23,1)
            else:
                emit(2,1,value)
        emit(5,0,334)
        emit(2,1,24)
        ref(i)
        property_read(i)
        emit(2,2,bits(0.))
        emit(5,2,22)
        if readback:
            property_read(i)
        if release:
            ref(i)
            emit(5,0,159)
    if readback:
        emit(25,1,0,1)
        for i in range(1,len(items)+1):
            read(i)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=words(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    n=len(items)
    names=b''.join(f"h{i}\0".encode()for i in range(n))
    if local:
        return (b"LHVM"+words(7,0,len(code))+b"".join(code)+words(1,1,1)+b"Inspect\0probe.txt\0"+
                words(1,0,n)+names+words(0,0,1,0)),len(code)+1
    header=b"LHVM"+words(7,n)+names+words(len(code))
    table=words(1,1,1)+b"Inspect\0probe.txt\0"+words(1,n,0,0,0,1,0)
    return header+b"".join(code)+table,len(code)+1


def origins(trace):
    require(trace["profile"]=="bw120" and trace["entry"]==510,"unexpected scene")
    points=[]
    for call,(status,args,out) in zip(trace["sys_attempts"],trace["sys_stacks"],strict=True):
        if call[-1]!=27 or status!="returned" or not 13<=out[-1][1]<=23:
            continue
        require(args[:2]==[[1,1],[1,0]] and out==[[4,13+len(points)]],"different marker binding")
        x,y,z=(number(v) for t,v in args[2:] if t==3)
        points.append((number(bits(fixed(x)*10/65536)),y,number(bits(fixed(z)*10/65536))))
    require(len(points)==11,"missing start markers")
    return points


def cases(points):
    return {
        216:dict(items=((4411,2),)),
        217:dict(items=((4391,1),(4400,3)),release=False),
        218:dict(items=((4300,2),(4301,2),(4302,2)),points=points[:3]),
        219:dict(items=tuple((4200+i,2)for i in range(11)),points=points,local=True,readback=False),
        220:dict(items=((4310,2),(4311,2)),points=points[:2],local=True,release=False),
        221:dict(items=tuple((4500+i,i%4)for i in range(11)),points=points,local=True,
                 readback=False,convert=True),
    }


def compare(state,frames):
    loop={}
    refs=iter(state["sys_references"])
    calls=zip(state["sys_attempts"],state["sys_stacks"],strict=True)
    for index,(call,(status,before,after)) in enumerate(calls,1):
        tick,_,_,_,op=call
        require(status=="returned","incomplete action")
        n={21:2,22:3,23:1,159:1,220:1,221:1,256:1,272:5,334:3}[op]
        prefix=len(before)-n
        require(prefix>=0 and before[:prefix]==after[:prefix],"unrelated operands changed")
        row=loop.setdefault(tick,[])
        row.extend(("POP",x) for _,x in reversed(before[prefix:]))
        row.extend(("PUSH",x,t) for t,x in after[prefix:])
        if op==272:
            handle=after[-1][1]
            require(next(refs,None)==[index,tick,0,handle],"wrong initial assignment")
            row.append(("POP",handle))
    for boundary,tick,handle,value in refs:
        require(boundary==len(state["sys_attempts"]) and handle and not value,"unexpected local release")
        loop[tick].append(("POP",handle))
    require(loop==frames,"different marker arguments, returns or timing")
    return sum(map(len,loop.values()))


def verify(engine,level,camera,terrain,observed,zone_report):
    points=origins(json.loads(zone_report.read_bytes()))
    def inventory(i):
        data=checked_slot(observed/f"sync{i}"/"bw120","first","bw120",player="_T_e_s_t")
        with tempfile.TemporaryDirectory(prefix="markers-") as work:
            world=Path(work)/"profil închis.sav"
            world.write_bytes(data)
            result=subprocess.run([engine,"inspect-highlights","bw120",level,world],
                                  input=b"",capture_output=True,check=True,timeout=8)
            info=json.loads(result.stdout)
            require(data==world.read_bytes() and info["profile"]=="bw120" and
                    not info["executed"] and not info["world_loaded"],"different inspection scope")
            return info["markers"]
    base=inventory(212)
    require(len(base)==6 and all(not row[6] for row in base),"unexpected starting inventory")
    totals=[]
    for i,options in cases(points).items():
        folder=observed/f"sync{i}"/"bw120"
        raw,_=program("bw120",**options)
        state=run(engine,"bw120",raw,"probe-scene","auto",level,camera,terrain,"--session=0000,dialogue,trace")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"bw120",batch_limit=900,frame_limit=3)
        save=snapshot("bw120",folder,engine,raw,"first")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],"different exit state")
        count=compare(state,frames)
        saved=inventory(i)
        require(saved[-len(base):]==base,"baseline inventory changed")
        rows=saved[:-len(base)]
        require(len(rows)==len(state["highlights"]),"wrong lifetime")
        for (ident,info,x,z,key,kind,flag,offset,held),row in zip(reversed(rows),state["highlights"],strict=True):
            require(ident and info==2087 and flag and held==int(not options.get("release",True)) and
                    [x,z]==row["cell"] and row["scripted"] and not row["controlled"] and
                    [key,kind,offset]==[row["script_id"],row["category"],row["height_offset_bits"]],
                    "wrong saved marker")
        totals.append([i,count,len(options["items"]),len(rows)])
    return dict(profile="bw120",cases=totals,baseline=len(base),operations=sum(r[1] for r in totals),
                created=sum(r[2] for r in totals),retained=sum(r[3] for r in totals))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed","zone_report"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
