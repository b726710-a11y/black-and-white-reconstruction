"""Original CHL signals for overlapping calls with one marker and two scalars."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import PROFILES, words
from tools.property_probe import bits
from tools.start_events import require


def program(profile, *, pause=True, repeat=False, reverse=False, nested=False):
    version,prop,query,_,create=PROFILES[profile]
    plain=version-7
    code=[]
    table=bytearray()
    def emit(op,kind,value=0,mode=plain):
        code.append(words(op,mode,kind,value,len(code)+1))
    def local(index):
        if version==7:
            emit(2,2,index,1)
        else:
            emit(2,7,bits(float(index)),2)
    def marker(x,slot=False):
        emit(2,1,1)
        emit(2,1)
        if slot:
            local(x)
        else:
            emit(2,2,bits(500.+x))
        emit(23,3)
        for v in (0.,512.):
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,create)
    def signal(x,slot=False):
        emit(2,1,prop)
        if slot and x==1:
            local(1)
        else:
            marker(x,slot)
        emit(5,0,query)
        emit(3,2)
    def call(x,target):
        marker(x)
        for v in (501.+x,502.+x):
            emit(2,2,bits(v))
        emit(24,1,target)
    tracks=5 if nested else 4
    for track in range(1,tracks+1):
        start=len(code)
        child=track>=4
        params=3 if child else 0
        table+=f"Signal{track}\0test.txt\0".encode()+words(1+child,0,params)
        if child:
            table+=b"point\0left\0right\0"
        table+=words(start,params,track)
        emit(22,1)
        if track==1:
            emit(25,1,0,plain+1)
            for target in ((3,2) if reverse else (2,3)):
                emit(24,1,target,plain+1)
        if track in (1,2):
            call(track*10,4)
            signal(track*10+3)
            if repeat:
                call(track*10+4,4)
                signal(track*10+7)
        elif track==3:
            for index in range(4):
                signal(30+index)
                emit(25,1,0,plain+1)
        else:
            for slot in (1,2,3):
                emit(3,2,slot,plain+1)
            signal(1,True)
            if nested and track==4:
                call(50,5)
            if pause:
                emit(25,1,0,plain+1)
            signal(2,True)
            signal(3,True)
        emit(25,1)
        emit(20,1,len(code)+2,plain+1)
        code[start]=words(22,plain,1,len(code),start+1)
        emit(27,1)
        emit(0,0,0,0)
    data=b"LHVM"+words(version,0,len(code))+b"".join(code)+words(1,1,tracks)+table+words(0)
    if version==8:
        data+=words(0)+bytes(4096)+words(1,2,0)+b"slot\0"
    return data,len(code)


def control(profile,complex_case):
    options=dict(pause=False,repeat=True,reverse=True,nested=True) if complex_case else {}
    return program(profile,**options)[0]


def expected(complex_case):
    # Each row holds the task number and its own signal values. Parameter
    # order is visible separately from the order in which the tasks run.
    if not complex_case:
        batches=[
            [(3,30),(4,10),(5,20)],
            [(3,31),(4,11,12),(5,21,22)],
            [(1,13),(2,23),(3,32)],
            [(3,33)],
        ]
    else:
        batches=[
            [(2,30),(4,10),(5,20),(6,50,51,52),(7,50,51,52)],
            [(2,31),(4,11,12),(5,21,22)],
            [(1,13),(2,32),(3,23),(8,14),(9,24),(10,50,51,52),(11,50,51,52)],
            [(2,33),(8,15,16),(9,25,26)],
            [(1,17),(3,27)],
        ]
    return [(tick,task,signal) for tick,batch in enumerate(batches,2)
            for task,*items in batch for signal in items]


def verify(engine,profile,folder,complex_case):
    """Compare only the generated program with its closed local Wine save."""
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames
    from tools.check_schedule import horizontal
    data=control(profile,complex_case)
    require((folder/"marker.chl").read_bytes()==data,"wrong test source")
    save=snapshot(profile,folder,engine,data,"first")
    with (folder/"first.log").open("rb") as stream:
        event,frames=parse_frames(stream,profile)
    require(save["ticks"]==event["updates"] and not save["tasks"] and
            save["highest_task"]==(11 if complex_case else 5) and
            save["instructions"]==(504 if complex_case else 196),
            "different update, active task or instruction count")
    # Only SYS readbacks have type 2 in this program. Verify the property
    # passed to each read as well as the bit pattern returned by the host.
    values=[]
    for tick,batch in frames.items():
        for i,op in enumerate(batch):
            if op[0]=="PUSH" and op[2]==2:
                require(i>=2 and batch[i-1]==("POP",PROFILES[profile][1]) and
                        batch[i-2][0]=="POP" and batch[i-2][1],"unexpected property read")
                values.append((tick,op[1]))
    require(values==[(tick,horizontal(n)) for tick,_,n in expected(complex_case)],
            "different update or marker value")
    return dict(profile=profile,instructions=save["instructions"],signals=len(values),
                tasks=save["highest_task"],state_roundtrip=save["state_roundtrip"])


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",type=Path)
    parser.add_argument("profile",choices=PROFILES)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--nested",action="store_true")
    args=parser.parse_args()
    print(json.dumps(verify(args.engine.resolve(),args.profile,args.folder,args.nested)))
