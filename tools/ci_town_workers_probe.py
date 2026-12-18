"""Two author-written CHL 8 workers retaining distinct marker and town arguments."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.property_probe import bits


def program(reverse=False):
    code=[]
    table=bytearray()
    markers=list(range(1,12))
    if reverse:
        markers.reverse()
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def ref(slot):
        emit(2,7,bits(float(slot)),2)
    for task,count,arity in ((1,13,0),(2,2,2),(3,12,11)):
        start=len(code)
        table+=f"Group{task}\0probe.txt\0".encode()+words(1,0,count)
        table+=b"".join(f"Item{i}\0".encode() for i in range(count))+words(start,arity,task)
        emit(22,1)
        if task==1:
            for slot in markers:
                emit(2,1,1)
                emit(2,1)
                for value in (2800.+slot*10,34.,2270.-slot*10):
                    emit(2,2,bits(value))
                    emit(23,3)
                emit(5,0,24)
                emit(3,2,slot,2)
            for _ in range(9):
                emit(25,1,0,2)
            for slot,source in ((12,1),(13,11)):
                emit(2,2)
                emit(2,7,bits(float(slot)))
                emit(32,7,0,2)
                emit(3,1)
                emit(2,2)
                ref(source)
                emit(5,0,20)
                emit(2,1,3)
                emit(5,0,478)
                emit(33,2,0,2)
            ref(11)
            ref(13)
            emit(24,1,2,2)
            for slot in range(1,11):
                ref(slot)
            ref(12)
            emit(24,1,3,2)
        else:
            for slot in range(1,arity+1):
                emit(3,2,slot,2)
            if task==3:
                emit(2,2)
                emit(3,2,12,2)
            emit(25,1,0,2)
            for slot in range(1,arity):
                ref(slot)
                emit(5,0,20)
                for _ in range(3):
                    emit(3,3)
        emit(25,1)
        emit(20,1,len(code)+2,2)
        code[start]=words(22,1,1,len(code),start+1)
        emit(27,1)
        emit(0,0,0,0)
    data=b"LHVM"+words(8,0,len(code))+b"".join(code)+words(1,1,3)+table+words(0)
    data+=words(0)+bytes(4096)+words(1,2,0)+b"Null variable\0"
    return data,len(code)


def verify_case(engine,level,camera,terrain,observed,number):
    from tools.bookmark_probe import checked_slot
    from tools.ci_create_town_probe import closed_frames
    from tools.ci_prefix_probe import stack_events
    from tools.property_probe import snapshot
    from tools.start_events import require
    from tools.world_probe import run
    require(number in (528,529),"unknown worker control")
    folder=observed/f"sync{number}"/"ci"
    reverse=number==529
    raw,_=program(reverse)
    require((folder/"marker.chl").read_bytes()==raw,"different authored worker input")
    with (folder/"first.log").open("rb") as stream:
        event,frames,released=closed_frames(stream)
    saved=snapshot("ci",folder,engine,raw,"first")
    checked_slot(folder,"first","ci",player="_T_e_s_t")
    state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
              "--session=0000,dialogue,empty-player,no-import,waits,trace")
    require(saved["ticks"]==event["updates"] and not saved["tasks"] and saved["highest_task"]==3 and
            saved["state_roundtrip"] and saved["program_prefix_matched"] and
            saved["instructions"]==state["instructions"] and state["completed"],"different worker exit")
    ids=list(range(11,0,-1) if reverse else range(1,12))
    args=[ids[-1],13,*ids[:10],12]
    require(stack_events(state)==frames and state["async_starts"]==[2,3] and
            state["town_releases"]==released and state["created_towns"]==[] and
            frames[10][22:35]==frames[11][-13:]==[("POP",i) for i in args] and
            [row[:2] for row in state["sys_attempts"][-11:]]==[[11,2]]+[[11,3]]*10,
            "different arguments, release or scheduling")
    return [number,sum(map(len,frames.values())),state["instructions"]]


def verify(engine,level,camera,terrain,observed):
    rows=[verify_case(engine,level,camera,terrain,observed,number) for number in (528,529)]
    return dict(profile="ci",case_operations_instructions=rows,
                parameters=[2,11],release_operations=8,worker_bodies_verified=False)


if __name__=="__main__":
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
