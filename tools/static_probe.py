"""Generated CHL 8 controls for a saved flag on isolated static declarations."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.property_probe import bits
from tools.radius_probe import isolated
from tools.start_events import require

OPS=(291,161,162)


def samples(level):
    result=[(kind,x,z) for kind in (34,30) for x,z in isolated(level,kind)]
    require(1<=len(result)<=12,"static control budget")
    return result


def expected(level,points,mask):
    with level.open("rb") as stream:
        raw=stream.read((2<<20)+1)
    require(len(raw)<=2<<20,"level size")
    rows={30:[],34:[]}
    for x,z,kind in re.findall(rb'^CREATE_MOBILE_STATIC\("([0-9.]+),([0-9.]+)", (30|34),',raw,re.M):
        rows[int(kind)].append((float(x),float(z)))
    result=[]
    for i,(kind,x,z) in enumerate(points):
        flags=(48,112,32,96,16,80,0,64)[(i^mask)&7]
        result.append([kind,rows[kind].index((x,z))+1,flags])
    return result


def program(points,mask):
    require(1<=len(points)<=12 and mask in (0,1,7),"invalid control")
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    for i,(kind,x,z) in enumerate(points):
        if i%6==0:
            emit(25,1,0,2)
        emit(2,1,33)
        emit(2,1,kind)
        for v in x,0.,z:
            emit(2,2,bits(v))
            emit(23,3)
        emit(2,2,bits(10.))
        emit(2,6)
        emit(5,0,48)
        emit(3,2,i+1,2)
    emit(25,1,0,2)
    for i in range(len(points)):
        for j,op in enumerate(OPS):
            emit(2,6,((i^mask)>>j)&1)
            emit(2,7,bits(float(i+1)),2)
            emit(5,0,op)
        emit(2,1,25)
        emit(2,7,bits(float(i+1)),2)
        emit(5,0,18)
        emit(3,2)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    n=len(points)
    names=[f"item{i}\0".encode() for i in range(n)]
    data=b"LHVM"+words(8,n)+b"".join(names)+words(len(code))+b"".join(code)
    data+=words(1,1,1)+b"Inspect\0probe.txt\0"+words(1,n,0,0,0,1,0)
    data+=words(0)+bytes(4096)+words(n+1,2,0)+b"Null variable\0"
    data+=b"".join(words(2,0)+name for name in names)
    return data,len(code)


def verify(engine,level,camera,terrain,observed):
    from tools.bookmark_probe import checked_slot
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames,parse
    from tools.world_probe import run
    points=samples(level)
    require(len(points)==12,"unexpected control coverage")
    results=[]
    for label,mask in [(91,0),(92,1),(93,7)]:
        folder=observed/f"static{label}"/"ci"
        data,n=program(points,mask)
        save=snapshot("ci",folder,engine,data,"first")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["instructions"]==n+2 and save["highest_task"]==1 and
                list(frames)==[2,3,4],"unexpected exit state")
        handles=[]
        for tick in (2,3):
            ops=iter(frames[tick])
            for kind,x,z in points[6*(tick-2):6*(tick-1)]:
                for v in (0,bits(10.),bits(z),0,bits(x),kind,33):
                    require(next(ops,None)==("POP",v),"wrong search parameter")
                handle=next(ops,None)
                require(handle and handle[0]=="PUSH" and handle[2]==4 and handle[1] and
                        handle[1] not in handles and next(ops,None)==("POP",handle[1]),
                        "missing reference assignment")
                handles.append(handle[1])
            require(next(ops,None) is None,"extra lookup")
        ops=iter(frames[4])
        commands=[]
        readings=[]
        for i,handle in enumerate(handles):
            for j,number in enumerate(OPS):
                value=((i^mask)>>j)&1
                require(next(ops,None)==("POP",handle) and next(ops,None)==("POP",value),
                        "wrong handle or value")
                commands.append([number,i+1,value])
            require(next(ops,None)==("POP",handle) and next(ops,None)==("POP",25),
                    "wrong readback")
            word=next(ops,None)
            require(word and word[0]=="PUSH" and word[2]==2,"wrong readback type")
            readings.append(word[1])
        require(next(ops,None) is None,"extra command")
        prediction=expected(level,points,mask)
        state=run(engine,"ci",data,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits")
        require(state["completed"] and state["instructions"]==save["instructions"] and
                state["static_commands"]==commands and state["static_settings"]==prediction and
                state["x_words"]==readings,"wrong native reference sequence")
        for phase in (("first","second") if label in (91,93) else ("first",)):
            if phase=="second":
                with (folder/"second.log").open("rb") as stream:
                    later=parse(stream,"ci",resume=True)
                after=snapshot("ci",folder,engine,data,phase)
                require(later["resumed"] and later["closed"] and event["_identity"]==later["_identity"] and
                        later["save_updates"]==later["exit_updates"]==[later["updates"]] and
                        after["ticks"]==save["ticks"]+later["updates"] and
                        not after["tasks"] and after["instructions"]==save["instructions"],
                        "wrong restart, clock or script replay")
            original=checked_slot(folder,phase,"ci")
            path=next((folder/(phase+"-tree")).rglob("20.sav"))
            with path.open("rb") as stream:
                require(stream.read(len(original)+1)==original,"world input changed")
            output=subprocess.run([engine,"inspect-static","ci",level,path],
                                  timeout=8,stdout=subprocess.PIPE,check=True)
            require(json.loads(output.stdout)==dict(profile="ci",executed=False,world_loaded=False,
                    static_records=sorted(prediction)),"saved fields differ")
            results.append(len(prediction))
    return dict(profile="ci",controls=3,commands=108,x_readbacks=36,cold_restarts=2,
                matched_records=sum(results),world_loaded=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
