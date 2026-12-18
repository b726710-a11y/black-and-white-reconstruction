"""Replay authored CI marker controls against a checked initial inventory and closed test slots."""
import argparse
import json
from pathlib import Path
import struct
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.bookmark_probe import checked_slot
from tools.flower_probe import scene
from tools.property_probe import bits,snapshot
from tools.start_events import parse_frames,require


def program(variant,*,points=(),kind=0,category=1,subtype=0):
    """Variant -1 is the read-only inventory control. 3 needs caller-supplied points."""
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def point(dx=0.,dy=0.,dz=0.):
        for v in (634.25+dx,32.25+dy,734.125+dz):
            emit(2,2,bits(v))
            emit(23,3)
    def ref():
        emit(2,7,bits(1.),2)
    def query(dx=0.,dy=0.,dz=0.,exclude=0,sub=0,store=False):
        emit(2,1,37)
        emit(2,1,sub)
        point(dx,dy,dz)
        emit(2,6,exclude)
        emit(5,0,23)
        if store:
            emit(3,2,1,2)
            read()
        else:
            emit(5,0,249)
            emit(3,1)
    def read():
        for service in (213,214,249):
            ref()
            emit(5,0,service)
            emit(3,1)
        ref()
        emit(5,0,20)
        for _ in range(3):
            emit(3,3)
    emit(22,1)
    emit(25,1,0,2)
    if variant==3:
        x,y,z=points[0]
        query(x-634.25,y-32.25,z-734.125)
        for x,z in points[1:]:
            for sub in (0,5000):
                query(dx=x-634.25,dz=z-734.125,sub=sub,store=True)
        emit(25,1,0,2)
    elif variant!=-1:
        query(sub=subtype)
        emit(2,1,0)
        emit(2,1,kind)
        point()
        emit(5,0,265)
        emit(3,2,1,2)
        read()
        if variant==0:
            query()
            query(exclude=1)
            query(dx=4.5)
            query(dx=7.)
            query(dy=40.)
            query(sub=1)
            query(sub=5000)
        else:
            ref()
            emit(2,1,23)
            emit(2,1,category)
            emit(5,0,327)
        emit(25,1,0,2)
        if variant==0:
            query()
        else:
            read()
        if variant!=2:
            ref()
            emit(5,0,152)
        if variant==4:
            query(exclude=1)
        emit(25,1,0,2)
        if variant==0:
            query()
            query(exclude=1)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    data=b"LHVM"+words(8,0,len(code))+b"".join(code)
    data+=words(1,1,1)+b"Measure\0probe.txt\0"+words(1,0,1)+b"item\0"+words(0,0,1,0)
    data+=words(0)+bytes(4096)+words(1,2,0)+b"Null variable\0"
    return data,len(code)


def verify(engine,level,camera,terrain,initial,observed,stop):
    def execute(raw,world):
        return scene(engine,raw,level,camera,terrain,"--import-highlights",world)
    def inventory(world):
        return sorted(execute(program(-1)[0],world)["highlights"],key=lambda row:row["saved_id"])
    before=inventory(initial)
    require(len(before)==17 and not any(r["scripted"] for r in before),"unexpected initial inventory")
    blocked=json.loads(stop.read_bytes())
    require(blocked["profile"]=="ci" and blocked["stop"]["pc"]==721 and
            blocked["stop"]["operand"]==23 and blocked["stack"][:2]==[[1,37],[1,0]] and
            blocked["stack"][5:]==[[6,0]],"expected the original search operands")
    xyz=[struct.unpack("<f",struct.pack("<I",v))[0] for t,v in blocked["stack"][2:5] if t==3]
    points=[xyz]+[[round(v/6553.6,4) for v in before[i]["cell"]] for i in (1,2,4)]
    results=[]
    for case in range(5):
        folder=observed/f"sync{140+case}"/"ci"
        raw,n=program(case,points=points)
        require(raw==(folder/"marker.chl").read_bytes(),"different author program")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        state=execute(raw,initial)
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"]==n-1+state["handler_steps"],"different exit state")
        for tag,key in ((1,"highlight_queries"),(3,"position_words"),(4,"highlight_answers"),(6,"valid_reads")):
            values=[op[1] for line in frames.values() for op in line if op[0]=="PUSH" and op[2]==tag]
            require(values==state.get(key,[]),"different result for "+key)
        with tempfile.TemporaryDirectory() as work:
            world=Path(work)/"20.sav"
            world.write_bytes(checked_slot(folder,"first","ci",player="_T_e_s_t"))
            saved=inventory(world)
        created=case in (0,1,4)
        require(saved[:len(before)]==before and len(saved)==len(before)+created,"unexpected inventory delta")
        if created:
            require(saved[-1]["saved_id"]>before[-1]["saved_id"] and saved[-1]["scripted"],"missing identity")
            # A newly allocated script reference cannot predict a native saved ID.
            saved[-1]["saved_id"]=0
        actual=sorted(state["highlights"],key=lambda row:row["saved_id"] or 2**32)
        require(actual==saved,"different saved highlight properties")
        results.append(dict(instructions=state["instructions"],persisted=created,
                            returns=len(state["highlight_answers"])))
    return dict(profile="ci",initial=len(before),cases=results,full_world=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","initial","observed","stop"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
