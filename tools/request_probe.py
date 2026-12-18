"""CHL 8 handle lifetime checks on a fresh isolated profile after a failed lookup."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require

POINTS=((614.25,18.75,745.5),(645.,13.,765.))


def program(profile,alternate=False,assign=False,*,ticks=5,late=False,setting=False,
            stage=None,actions=(),properties=(),plain_key=False,release=False,hints=None,
            learning=(),knowledge=(),watch=False,rebind=False,move=None,observe_position=False,
            extended_reads=False,knowledge_only_after=None):
    require(profile=="ci","unsupported profile")
    require(knowledge_only_after is None or
            (extended_reads and knowledge and 4<=knowledge_only_after<ticks),
            "expected an extended action-list read")
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def point():
        for v in POINTS[int(alternate)]:
            emit(2,2,bits(v))
            emit(23,3)
    def valid():
        emit(5,0,249)
        emit(3,1)
    def lookup():
        emit(2,2,bits(1.))
        emit(5,0,190)
        valid()
    emit(22,1)
    emit(25,1,0,2)
    if late:
        emit(25,1,0,2)
    lookup()
    point()
    emit(5,0,243)
    for _ in range(3-int(late)):
        emit(25,1,0,2)
    lookup()
    emit(2,2)
    emit(2,7,bits(1.))
    emit(32,7,0,2)
    emit(3,1)
    emit(2,1,12)
    emit(2,1)
    point()
    emit(5,0,24)
    emit(33,2,0,2)
    if assign:
        emit(2,2,bits(1.))
        emit(2,7,bits(1.),2)
        emit(5,0,80)
    def key(index=20):
        emit(2,1,index)
        emit(2,7,bits(1.),2)
    if setting:
        key()
        emit(30,0,1,0)
        emit(30,0,1,0)
        emit(5,2,18)
        emit(3,1)
        emit(2,2,bits(1.))
        emit(5,2,19)
    if stage is not None:
        emit(2,7,bits(1.),2)
        emit(2,1,stage)
        emit(5,0,201)
    for group,index,enabled,weight in actions:
        emit(2,7,bits(1.),2)
        emit(2,1,group)
        emit(2,1,index)
        emit(2,1,enabled)
        emit(2,2,bits(weight))
        emit(5,0,68)
    for index,value in properties:
        key(index)
        emit(30,0,1,0)
        emit(30,0,1,0)
        emit(5,2,18)
        emit(3,1)
        emit(2,2,bits(value))
        emit(5,2,19)
    if plain_key:
        key()
        emit(5,0,18)
        emit(3,1)
    if hints is not None:
        emit(2,6,int(hints))
        emit(5,0,246)
    if release:
        emit(2,7,bits(1.),2)
        emit(5,0,152)
    for age in range(ticks):
        if age:
            emit(25,1,0,2)
        if age==2:
            if rebind:
                emit(2,2)
                emit(2,7,bits(1.))
                emit(32,7,0,2)
                emit(3,1)
                emit(2,2,bits(1.))
                emit(5,0,190)
                emit(33,2,0,2)
            if move is not None:
                emit(2,7,bits(1.),2)
                for v in move:
                    emit(2,2,bits(v))
                    emit(23,3)
                emit(5,0,21)
            for enabled,group in learning:
                emit(2,6,int(enabled))
                emit(2,7,bits(1.),2)
                emit(2,1,group)
                emit(5,0,510)
            if watch:
                # One turn in a nested handler, then leave on the next test.
                inner=len(code)
                emit(22,1)
                emit(2,7,bits(2.),2)
                emit(2,2)
                emit(14,2)
                branch=len(code)
                emit(1,1,0,2)
                for ref in (2,1):
                    emit(2,7,bits(float(ref)),2)
                    emit(2,1,0)
                    emit(5,0,484)
                    emit(3,1)
                emit(2,2,bits(1.))
                emit(3,2,2,2)
                emit(20,1,inner+1)
                code[branch]=words(1,2,1,len(code),branch+1)
                emit(25,1)
                emit(20,1,len(code)+2,2)
                code[inner]=words(22,1,1,len(code),inner+1)
                emit(27,1)
        if observe_position and age>=2:
            emit(2,7,bits(1.),2)
            emit(5,0,20)
            for _ in range(3):
                emit(3,3)
        if age in (1,2,3) or (extended_reads and age>=4):
            if extended_reads:
                emit(2,2)
                emit(2,1)
                emit(5,0,484)
                emit(3,1)
            for action in knowledge:
                emit(2,7,bits(1.),2)
                emit(2,1,action)
                emit(5,0,484)
                emit(3,1)
        if knowledge_only_after is not None and age>=knowledge_only_after:
            continue
        emit(2,7,bits(1.),2)
        emit(23,4)
        valid()
        lookup()
        if setting:
            key()
            emit(5,2,18)
            emit(3,1)
        for index,_ in properties:
            key(index)
            emit(5,2,18)
            emit(3,1)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    data=b"LHVM"+words(8,1)+b"result\0"+words(len(code))+b"".join(code)
    data+=words(1,1,1)+b"Request\0test.txt\0"+words(1,1,int(watch))
    data+=(b"count\0" if watch else b"")+words(0,0,1,0)
    data+=words(0)+bytes(4096)+words(2,2,0)+b"Null variable\0"+words(2,0)+b"result\0"
    return data,len(code)


def check_frames(frames,alternate,assign,late,setting,stage=None,actions=(),
                 properties=(),plain_key=False,release=False,hints=None,ticks=5):
    initial=None
    def lookup(handle):
        return [("POP",bits(1.)),("PUSH",handle,4),("POP",handle),("PUSH",handle,6)]
    point=list(map(bits,POINTS[alternate]))
    args=[("POP",v) for v in reversed(point)]
    make=args+[("POP",0),("POP",12),("PUSH",1,4),("POP",1)]
    bind=[("POP",1),("POP",bits(1.))] if assign else []
    check=[("POP",1),("PUSH",1,6)]+lookup(assign)
    if setting:
        require(5 in frames and len(frames[5])>15,"missing first property read")
        row=frames[5][15]
        require(row[0]=="PUSH" and row[2]==2 and row[1]!=bits(1.),"initial read")
        initial=row[1]
        bind+=[("POP",1),("POP",20),row,("POP",bits(1.)),("POP",1),("POP",20)]
        check+=[("POP",1),("POP",20),("PUSH",bits(1.),2)]
    if stage is not None:
        bind+=[("POP",stage),("POP",1)]
    for group,index,enabled,weight in actions:
        bind+=[("POP",v) for v in (bits(weight),enabled,index,group,1)]
    for index,value in properties:
        previous=float(index in (1,32))
        bind+=[("POP",1),("POP",index),("PUSH",bits(previous),2),
               ("POP",bits(value)),("POP",1),("POP",index)]
        check+=[("POP",1),("POP",index),("PUSH",bits(0. if index==4 else value),2)]
    if plain_key:
        bind+=[("POP",1),("POP",20),("PUSH",bits(1.),2)]
    if hints is not None:
        bind+=[("POP",int(hints))]
    if release:
        bind+=[("POP",1)]
    expected={2+int(late):lookup(0)+args,5:lookup(0)+make+bind+check}
    for age in range(1,ticks):
        trial=list(check)
        if release:
            trial[8]=("PUSH",bits(1.)+27*age,2)
            for j,(index,_) in enumerate(properties):
                if index==32:
                    trial[11+3*j]=("PUSH",bits(1.)-1302*age,2)
        expected[5+age]=trial
    require(frames==expected,"creation, assignment or lookup trace mismatch")
    return initial


def verify(engine,level,camera,terrain,observed):
    from tools.schedule_probe import observations
    from tools.world_probe import run
    initial=set()
    for i in range(7):
        assign=int(i not in (0,2))
        alternate=int(i in (2,3,6))
        late=i>=4
        setting=i>=5
        data,n=program("ci",alternate,assign,late=late,setting=setting)
        folder=observed/("request"+str(i+42))/"ci"
        save,_,frames,_=observations(folder,engine,data)
        require(not save["tasks"] and save["highest_task"]==1 and save["globals"]==2 and
                save["instructions"]==n+7==89+3*assign+28*setting,"unexpected request snapshot")
        observed_initial=check_frames(frames,alternate,assign,late,setting)
        point=list(map(bits,POINTS[alternate]))
        if setting:
            initial.add(observed_initial)
        native=run(engine,"ci",data,"probe-scene","auto",level,camera,terrain,
                   "--session=0000,dialogue,empty-player,no-import,waits")
        require(native["instructions"]==n+7 and native["empty_player_reads"]==2 and
                native["missing_import_at"]==point and native["object_globals"]==[[1,1]] and
                native["valid_reads"]==[0,0]+[1,assign]*5 and native["fallback_handle"]==1 and
                native["assigned_handle"]==assign and native["fallback_lookups"]==[assign]*5,
                "native handle trace mismatch")
        if setting:
            require(native["discarded_key20"] and native["written_key20"]==bits(1.) and
                    native["key20_reads"]==[bits(1.)]*5,"different setting")
    return dict(profile="ci",cases=7,validity=84,after_creation=35,assigned=25,
                discarded_initial=2,distinct_initial=len(initial),readbacks=10,
                world_loaded=False,updates_per_case=5)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
