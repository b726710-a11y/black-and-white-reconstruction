"""Cross-check starting town belief and a timed polling task using owned BW 1.20 data."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.property_probe import snapshot
from tools.start_events import parse_frames
from tools.world_probe import run
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require
from tools.town_probe import read_rows


def program(profile,level,*,turns=1,change=None,players=(0,1),extra=0):
    require(profile=="bw120" and 1<=turns<=7 and 0<=extra<=5,"invalid town control")
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append(words(op,mode,kind,value,len(code)+1))
    rows=read_rows(profile,level)
    def read_all():
        for i in range(1,len(rows)+1):
            for player in players:
                emit(2,2,i,1)
                emit(2,2,bits(player))
                emit(5,0,247)
                emit(3,2)
    emit(22,1)
    for _ in range(turns):
        emit(25,1,0,1)
    for i,(x,z) in enumerate(rows.values(),1):
        emit(2,1,9)
        emit(2,1,5000)
        for v in x,0.,z:
            emit(2,2,bits(v))
            emit(23,3)
        emit(2,2,bits(10.))
        emit(2,6)
        emit(5,0,51)
        emit(3,2,i,1)
    read_all()
    if change:
        require(all(1<=i<=len(rows) for i,_,_ in change),'invalid town index')
        for i,player,value in change:
            emit(2,2,i,1)
            emit(2,2,bits(player))
            emit(2,2,bits(value))
            emit(5,0,325)
        read_all()
    emit(25,1,0,1)
    read_all()
    for _ in range(extra):
        emit(25,1,0,1)
        read_all()
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=words(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    n=len(rows)
    names=b''.join(f"t{i}\0".encode()for i in range(n))
    header=b"LHVM"+words(7,n)+names+words(len(code))
    table=words(1,1,1)+b"Inspect\0probe.txt\0"+words(1,n,0,0,0,1,0)
    return header+b"".join(code)+table,len(code)+1


def poll_program(profile,level,*,index=0,threshold=1.,begin=1,stop_after=5,overlap=0,lead=0):
    require(profile=="bw120" and 1<=begin<=6 and 1<=stop_after<=120 and 0<=overlap<=3 and 0<=lead<=2,"invalid polling control")
    x,z=list(read_rows(profile,level).values())[index]
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append(words(op,mode,kind,value,len(code)+1))
    def mark(flag):
        emit(2,6,flag)
        emit(5,0,445)
    def close(start):
        emit(25,1)
        emit(20,1,len(code)+2,1)
        code[start]=words(22,0,1,len(code),start+1)
        emit(27,1)
    def lookup():
        emit(2,1,9)
        emit(2,1,5000)
        for v in x,0.,z:
            emit(2,2,bits(v))
            emit(23,3)
        emit(2,2,bits(10.))
        emit(2,6)
        emit(5,0,51)
        emit(3,2,1,1)
    def measure():
        emit(2,2,1,1)
        emit(2,2,bits(1.))
        emit(5,0,247)
    emit(22,1)
    for _ in range(begin):
        emit(25,1,0,1)
    lookup()
    emit(24,1,2,1)
    if overlap:
        for _ in range(overlap):
            emit(25,1,0,1)
        emit(24,1,3)
    for _ in range(stop_after):
        emit(25,1,0,1)
    emit(2,2,bits(1.))
    emit(3,2,2,1)
    mark(1)
    close(0)
    emit(0,0)
    second=len(code)
    emit(22,1)
    emit(25,1,0,1)
    inner=len(code)
    emit(22,1)
    emit(2,2,2,1)
    emit(2,2,bits(0.))
    emit(14,2)
    leave=len(code)
    emit(1,1,0,1)
    measure()
    emit(2,2,bits(threshold))
    emit(16,2)
    branch=len(code)
    emit(1,1,0,1)
    emit(2,2,1,1)
    emit(2,2,bits(1.))
    emit(2,2,bits(0.))
    emit(5,0,325)
    emit(20,1,len(code)+1,1)
    start=len(code)
    code[branch]=words(1,1,1,start,branch+1)
    emit(2,2,bits(10.))
    emit(21,2)
    emit(1,1,start)
    emit(20,1,inner+1)
    code[leave]=words(1,1,1,len(code),leave+1)
    close(inner)
    mark(0)
    measure()
    emit(3,2)
    close(second)
    emit(0,0)
    if overlap:
        called=len(code)
        emit(22,1)
        for _ in range(lead):
            emit(25,1,0,1)
        mark(0)
        retry=len(code)
        emit(2,2,bits(8.5))
        emit(21,2)
        emit(1,1,retry)
        mark(1)
        close(called)
        emit(0,0)
    header=b"LHVM"+words(7,2)+b"place\0stop\0"+words(len(code))
    table=words(1,1,3 if overlap else 2)+b"Main\0clock.txt\0"+words(1,2,0,0,0,1)
    table+=b"Watch\0clock.txt\0"+words(1,2,0,second,0,2)
    if overlap:
        table+=b"Caller\0clock.txt\0"+words(1,2,0,called,0,3)
    table+=words(0)
    return header+b"".join(code)+table,len(code)+1


def execute(engine,level,camera,terrain,raw,status=0):
    return run(engine,"bw120",raw,"probe-scene","auto",level,camera,terrain,
               "--session=0000,dialogue,waits,trace",status=status)


def compare(state,frames,*,signatures=None,binding=51):
    if signatures is None:
        signatures={51:(7,1),247:(2,1),325:(3,0),445:(1,0)}
    loop={}
    refs=iter(state["sys_references"])
    calls=zip(state["sys_attempts"],state["sys_stacks"],strict=True)
    for index,(call,(status,before,after)) in enumerate(calls,1):
        tick,_,_,_,op=call
        require(status=="returned","incomplete action")
        inputs,outputs=signatures[op]
        require((len(before),len(after))==(inputs,outputs),"unexpected call signature")
        row=loop.setdefault(tick,[])
        row.extend(("POP",x) for _,x in reversed(before))
        row.extend(("PUSH",x,t) for t,x in after)
        if op==binding:
            handle=after[0][1]
            require(after[0][0]==4 and handle and next(refs,None)==[index,tick,0,handle],
                    "wrong initial assignment")
            row.append(("POP",handle))
    require(next(refs,None) is None and loop==frames,"different arguments, returns or timing")
    return sum(map(len,loop.values()))


CASES={
    222:dict(turns=6),
    223:dict(turns=1,change=((5,1,.75),(1,1,1.25),(2,0,.25))),
    224:dict(turns=3,change=((1,1,.5),(2,1,1.25),(3,1,.5),(4,1,.25),(5,1,0.),(6,1,1.))),
    225:dict(index=0,threshold=1.,begin=1),
    226:dict(index=4,threshold=.25,begin=5),
    227:dict(turns=1,change=((1,1,0.),(2,1,1.25),(3,1,1.5),(4,1,1.1),(5,1,1.5),(6,1,2.)),extra=4),
    228:dict(index=0,threshold=2.,begin=2,stop_after=105),
    229:dict(turns=3,change=((6,1,1.25),(5,1,1.25),(4,1,1.25),(3,1,1.25),(2,1,1.25)),extra=4),
    230:dict(turns=1,change=((5,1,1.125),),extra=4),
    249:dict(index=4,threshold=.25,begin=5,overlap=2),
    250:dict(index=4,threshold=.25,begin=5,overlap=1,lead=1),
    251:dict(index=0,threshold=1.,begin=1,overlap=1,lead=2),
    252:dict(index=4,threshold=.25,begin=4,overlap=3,lead=0,stop_after=22),
}


def verify(engine,level,camera,terrain,observed):
    results=[]
    for number,params in CASES.items():
        folder=observed/f"sync{number}"/"bw120"
        poll="index" in params
        raw,_=(poll_program if poll else program)("bw120",level,**params)
        state=execute(engine,level,camera,terrain,raw)
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"bw120",batch_limit=600,frame_limit=16)
        checked_slot(folder,"first","bw120",player="_T_e_s_t")
        save=snapshot("bw120",folder,engine,raw,"first")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1+poll+int('overlap' in params) and save["state_roundtrip"] and
                save["program_prefix_matched"] and save["instructions"]==state["instructions"],
                f"different exit state {number}")
        operations=compare(state,frames)
        results.append([number,min(frames),max(frames),operations,state["instructions"]])
    return dict(profile="bw120",case_first_last_operations_instructions=results)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
