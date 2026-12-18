"""Private CHL 8 controls for two neutral town requests and retained identifiers."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require
from tools.town_probe import read_rows

POINTS=((2800.,43.,2270.),(2890.,24.,2060.))
ORDER={526:(1,2),527:(2,1)}


def program(number,level):
    rows=read_rows("ci",Path(level))
    next_id=max(rows)+1
    require(next_id<=65533,"test keys exceed town lookup range")
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def query(key):
        emit(2,2,bits(float(key)))
        emit(5,0,361)
        emit(3,1)
    emit(22,1)
    for slot,point in enumerate(POINTS,1):
        emit(2,1,1)
        emit(2,1)
        for value in point:
            emit(2,2,bits(value))
            emit(23,3)
        emit(5,0,24)
        emit(3,2,slot,2)
    for slot in (3,4):
        emit(2,2)
        emit(3,2,slot,2)
    for _ in range(9):
        emit(25,1,0,2)
    query(next_id)
    query(next_id+1)
    for slot,marker in enumerate(ORDER[number],3):
        emit(2,2)
        emit(2,7,bits(float(slot)))
        emit(32,7,0,2)
        emit(3,1)
        emit(2,2)
        emit(2,7,bits(float(marker)),2)
        emit(5,0,20)
        emit(2,1,3)
        emit(5,0,478)
        emit(33,2,0,2)
    for turn in (0,1):
        if turn:
            emit(25,1,0,2)
        for key in (next_id+1,next_id,next_id+2):
            query(key)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    data=b"LHVM"+words(8,0,len(code))+b"".join(code)
    data+=words(1,1,1)+b"Measure\0probe.txt\0"+words(1,0,4)
    data+=b"a\0b\0c\0d\0"+words(0,0,1,0)
    data+=words(0)+bytes(4096)+words(1,2,0)+b"Null variable\0"
    return data,len(code)


def closed_frames(stream):
    """Recognize the two script-container releases immediately after update eleven."""
    from io import BytesIO
    import re
    from tools.start_events import LINE,parse_frames
    raw=stream.read((32<<20)+1)
    require(len(raw)<=32<<20,"oversized CI trace")
    lines=raw.splitlines(keepends=True)
    records=[]
    for i,line in enumerate(lines):
        match=LINE.fullmatch(line.rstrip(b"\r\n"))
        if match:
            records.append((i,match.groups()))
    returns=[i for i,(_,r) in enumerate(records) if r[1:3]==(b"RET",b"LookIn")]
    require(len(returns)>=12,"short CI trace")
    start=returns[10]
    block=records[start+1:start+9]
    require(len(block)==8 and records[start+9][1][1:3]==(b"CALL",b"LookIn"),
            "unexpected release activity")
    released=[]
    for i in (0,4):
        push,res,pop,out=(item for _,item in block[i:i+4])
        require(all(row[0]==records[start][1][0] for row in (push,res,pop,out)) and
                push[1:3]==(b"CALL",b"PUSH") and pop[1:3]==(b"CALL",b"POP") and
                res[1:4]==(b"RET",b"PUSH",b"") and out[1:4]==(b"RET",b"POP",b"") and
                push[5]==res[5] and pop[5]==out[5] and not push[4] and not pop[4] and res[4] and out[4]
                and re.fullmatch(rb"[0-9a-fA-F]{8},00000004",push[3]) and
                re.fullmatch(rb"[0-9a-fA-F]{8}",pop[3]) and int(out[4],16)==int(push[3][:8],16)>0,
                "invalid release pair")
        released.append(int(out[4],16))
    require(released[0]!=released[1],"repeated town release")
    for pos,_ in block:
        lines[pos]=b""
    event,frames=parse_frames(BytesIO(b"".join(lines)),"ci")
    return event,frames,released


def verify(engine,level,camera,terrain,observed):
    import tempfile
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import stack_events
    from tools.property_probe import snapshot
    from tools.world_probe import run,program as world_program
    rows=read_rows("ci",level)
    first=max(rows)+1
    results=[]
    for number,order in ORDER.items():
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number,level)
        require((folder/"marker.chl").read_bytes()==raw,"different authored town program")
        with (folder/"first.log").open("rb") as stream:
            event,frames,released=closed_frames(stream)
        saved=snapshot("ci",folder,engine,raw,"first")
        world=checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace")
        require(saved["ticks"]==event["updates"] and not saved["tasks"] and saved["highest_task"]==1 and
                saved["state_roundtrip"] and saved["program_prefix_matched"] and
                saved["instructions"]==state["instructions"] and state["completed"],"different exit state")
        created=[dict(id=first+i,player=0,tribe=3,xz=list(POINTS[m-1][::2])) for i,m in enumerate(order)]
        require(stack_events(state)==frames and state["town_creations"]==created and
                state["town_ids"]==[None,None]+[first+1,first,None]*2 and
                state["town_releases"]==released and state["created_towns"]==[],
                "different creation order, binding or release")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            inventory=run(engine,"ci",world_program("ci",level,"inspect")[0],"probe-world","auto",level,path)
        require({row[0] for row in inventory["town_desires"]}==set(rows),"unexpected saved town list")
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,
                created=4,retained_matches=8,release_operations=8,retained_in_exit_save=0)


if __name__=="__main__":
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
