"""Generated tag 105 placement controls, including immediate handle release."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.placement_probe import coordinate_file
from tools.property_probe import bits,snapshot
from tools.start_events import parse_frames,require
from tools.world_probe import run


def samples(variant):
    heights=(0.,128.,60.,30.,2.)
    return [(634.25+10.042*i,heights[i] if variant==2 else 32.25+i*1.375,734.125+3.99*i)
            for i in range(5 if variant else 1)]


def program(variant,points=None,*,kind=47,subtypes=None,read_types=False):
    require(variant in range(4),"unknown test case")
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def read():
        if read_types:
            for service in (213,214):
                emit(2,7,bits(1.),2)
                emit(5,0,service)
                emit(3,1)
        emit(2,7,bits(1.),2)
        emit(5,0,249)
        emit(3,1)
        emit(2,7,bits(1.),2)
        emit(5,0,20)
        for _ in range(3):
            emit(3,3)
    emit(22,1)
    emit(25,1,0,2)
    for i,point in enumerate(samples(variant) if points is None else points):
        if variant==2 and i%2:emit(25,1,0,2)
        emit(2,1,kind)
        emit(2,1,12 if subtypes is None else subtypes[i])
        for value in point:
            emit(2,2,bits(value))
            emit(23,3)
        emit(5,0,24)
        if variant==3:
            emit(3,2)
        else:
            emit(3,2,1,2)
            read()
    if not variant:
        emit(25,1,0,2)
        read()
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    data=b"LHVM"+words(8,0,len(code))+b"".join(code)
    data+=words(1,1,1)+b"Measure\0probe.txt\0"+words(1,0,1)+b"item\0"+words(0,0,1,0)
    data+=words(0)+bytes(4096)+words(1,2,0)+b"Null variable\0"
    return data,len(code)


def verify(engine,level,camera,terrain,observed):
    result=[]
    for index,(kind,variant) in enumerate(((47,0),(47,1),(47,2),(47,3),(12,0),(12,2))):
        folder=observed/f"sync{130+index}"/"ci"
        raw,n=program(variant,kind=kind)
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and
                save["instructions"]==n+len(frames)-1==state["instructions"],
                "different task, exit state or instruction count")
        points=state["placement105_positions"]
        require(state["placement105_classes"]==[kind]*len(points),"wrong creation class")
        streams={t:iter(entries) for t,entries in frames.items()}
        def take(tick,*values):
            for value in values:
                require(next(streams[tick],None)==("POP",value),"argument, assignment or release differs")
        def read(tick,handle,position):
            take(tick,handle)
            require(next(streams[tick],None)==("PUSH",1,6),"invalid reference")
            take(tick,handle)
            for value in position:
                require(next(streams[tick],None)==("PUSH",value,3),"position mismatch")
        previous=0
        for i,(x,y,z) in enumerate(samples(variant)):
            t=2+((i+1)//2 if variant==2 else 0)
            take(t,bits(z),bits(y),bits(x),12,kind)
            item=next(streams[t],None)
            require(item and item[0]=="PUSH" and item[2]==4 and item[1],"missing object")
            handle=item[1]
            if variant!=3:
                # The plain stack discard has no host POP. A local assignment does.
                take(t,handle)
                if previous:
                    take(t,previous)
                read(t,handle,points[i])
                previous=handle
        if not variant:
            t+=1
            read(t,previous,points[0])
        if previous:
            take(t,previous)
        require(all(next(stream,None) is None for stream in streams.values()),"unexpected host operation")
        from tools.bookmark_probe import checked_slot
        with tempfile.TemporaryDirectory() as work:
            world=Path(work)/"20.sav"
            world.write_bytes(checked_slot(folder,"first","ci",player="_T_e_s_t"))
            info=inspect(engine,level,terrain,world,state["placement105_cells"])
        require(info["placement_positions"]==points and len(set(info["saved_ids"]))==len(points)
                and info["record_indices"]==list(range(len(points))),
                "saved coordinates or identities differ")
        result.append(dict(kind=kind,objects=len(points),instructions=n+len(frames)-1,updates=len(frames)))
    return result


def inspect(engine,level,terrain,world,cells,*,switches=False,shared=False):
    layout="--layout=105-shared" if shared else "--layout=105-switch" if switches else "--layout=105"
    result=subprocess.run([engine,"inspect-placements","ci",level,terrain,world,layout],
                          input=coordinate_file(cells),timeout=10,capture_output=True)
    require(not result.returncode,result.stderr[:200])
    return json.loads(result.stdout)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
