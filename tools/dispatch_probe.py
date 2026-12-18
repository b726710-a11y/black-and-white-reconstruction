"""Two queued starts, a typed position binding and original marker witnesses."""
import json
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import PROFILES, words
from tools.property_probe import bits, verify_snapshot
from tools.start_events import parse_frames, require

POINT = (545.25, 16., 880.5)


def program(profile):
    version, prop, query, _, create = PROFILES[profile]
    plain = version - 7
    code = []
    table = bytearray()

    def emit(op, kind, value=0, flags=plain):
        code.append(words(op, flags, kind, value, len(code)+1))

    def point(coords):
        for v in coords:
            emit(2, 2, bits(v))
            emit(23, 3)

    def signal(n):
        emit(2, 1, prop)
        emit(2, 1, 1)
        emit(2, 1)
        point((500.+n, 0., 512.))
        emit(5, 0, create)
        emit(5, 0, query)
        emit(3, 2)

    for track in (1, 2, 3):
        pc = len(code)
        table += f"Track{track}\0test.txt\0".encode() + words(1,0,0,pc,0,track)
        emit(22, 1)
        if track==1:
            emit(25, 1, 0, plain+1)
            point(POINT)
            emit(2, 2, bits(20.))
            emit(2, 1, 0)
            emit(2, 1, 1)
            emit(5, 0, 61 if version==7 else 58)
            emit(3, 2)
            signal(10)
            emit(24, 1, 2, plain+1)
            signal(11)
            emit(24, 1, 3, plain+1)
            signal(12)
        else:
            signal(track*10)
        if track!=3:
            emit(25, 1, 0, plain+1)
            signal(track*10+3)
        emit(25, 1)
        emit(20, 1, len(code)+2, plain+1)
        code[pc] = words(22, plain, 1, len(code), pc+1)
        emit(27, 1)
        emit(0, 0, 0, 0)
    data = b"LHVM" + words(version, 0, len(code)) + b"".join(code)
    data += words(1, 1, 3) + table + words(0)
    if version == 8:
        data += words(0) + bytes(4096) + words(1, 2, 0) + b"slot\0"
    return data, len(code)


def arguments(profile, *, gated=False):
    """Test argument order and independent locals across eleven starts."""
    version, _, _, position, create = PROFILES[profile]
    valid = 256 if version==7 else 249
    plain = version - 7
    code=[]

    def emit(op, kind, value=0, flags=plain):
        code.append(words(op, flags, kind, value, len(code)+1))

    def local(index):
        index+=int(gated)
        if version==7:
            emit(2,2,index,plain+1)
        else:
            emit(2,7,bits(float(index)),plain+1)

    def close(start):
        emit(25,1)
        emit(20,1,len(code)+2,plain+1)
        code[start]=words(22,plain,1,len(code),start+1)
        emit(27,1)
        emit(0,0,0,0)

    emit(22,1)
    emit(25,1,0,plain+1)
    emit(2,2)
    emit(23,4)
    emit(5,0,valid)
    emit(3,1)
    for i in range(11):
        emit(2,1,1)
        emit(2,1)
        for v in (520.+i, 12., 510.):
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,create)
        for n in (4120+i,2):
            emit(2,1,n)
            emit(23,2)
        emit(24,1,2,plain+1)
    if gated:
        emit(24,1,3,plain+1)
        emit(24,1,4,plain+1)
        guard=len(code)
        local(0)
        emit(23,4)
        emit(5,0,valid)
        emit(1,1,guard)
    close(0)
    start=len(code)
    emit(22,1)
    for index in (1,2,3):
        emit(3,2,index+int(gated),plain+1)
    emit(25,1,0,plain+1)
    local(1)
    emit(5,0,valid)
    emit(3,1)
    local(1)
    emit(5,0,position)
    for _ in range(3):
        emit(3,3)
    emit(2,1,1)
    emit(2,1)
    emit(2,2,bits(560.))
    emit(23,3)
    for index in (2,3):
        local(index)
        emit(23,3)
    emit(5,0,create)
    emit(3,2)
    close(start)
    if gated:
        setter=len(code)
        emit(22,1)
        emit(25,1,0,plain+1)
        emit(2,1,1)
        emit(2,1)
        for v in (610., 12., 510.):
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,create)
        emit(3,2,1,plain+1)
        close(setter)
        tail=len(code)
        emit(22,1)
        emit(25,1,0,plain+1)
        close(tail)
    g=int(gated)
    data=b"LHVM"+words(version,g)+(b"gate\0" if gated else b"")
    data+=words(len(code))+b"".join(code)+words(1,1,2+2*g)
    data+=b"Start\0test.txt\0"+words(1,g,0,0,0,1)
    data+=b"Track\0test.txt\0"+words(2,g,3)+b"a\0b\0c\0"+words(start,3,2)
    if gated:
        data+=b"Setter\0test.txt\0"+words(1,1,0,setter,0,3)
        data+=b"Tail\0test.txt\0"+words(1,1,0,tail,0,4)
    data+=words(0)
    if version==8:
        data+=words(0)+bytes(4096)
        if gated:
            data+=words(2,2,0)+b"Null variable\0"+words(2,0)+b"gate\0"
        else:
            data+=words(1,2,0)+b"slot\0"
    return data,len(code)


def guarded(profile):
    return arguments(profile,gated=True)


def verify(profile,engine,directory):
    d=directory/"dispatch"/profile
    data,n=program(profile)
    with (d/"first.log").open("rb") as stream:
        event,frames=parse_frames(stream,profile)
    require(list(frames)==[2,3], "dispatch timing")
    expected=[]
    for tick,signals in [(2,(10,11,12,20,30)),(3,(13,23))]:
        stack=iter(frames[tick])
        def pop(*args):
            for value in args:
                require(next(stack,None)==("POP",value),"argument order")
        def handle():
            value=next(stack,None)
            require(value and value[0]=="PUSH" and value[2]==4 and value[1],"missing object")
            return value[1]
        if tick==2:
            pop(1,0,bits(20.),*map(bits,reversed(POINT)))
            handle()
        for signal in signals:
            pop(bits(512.),0,bits(500.+signal),0,1)
            pop(handle(),PROFILES[profile][1])
            value=next(stack,None)
            require(value and value[0]=="PUSH" and value[2]==2, "missing property result")
            expected.append(value[1])
        require(next(stack,None) is None,"trailing activity")
    verify_snapshot(profile,d,engine,data,event,n,3)
    output=subprocess.run([engine,"probe-entry",profile,"auto"],input=data,capture_output=True,
                          timeout=6,check=True)
    state=json.loads(output.stdout)
    require(state["completed"] and state["instructions"]==n and state["async_starts"]==[2,3]
            and state["dispatch_update"]==3 and state["queued_tasks"]==0 and state["x_words"]==expected
            and state["position_bindings"]==[[1,*map(bits,POINT),bits(20.),1]],"dispatch mismatch")
    return dict(profile=profile,instructions=n,updates=[2,3],markers=len(expected),tasks=3)


def verify_arguments(profile,engine,directory,gated):
    from tools.property_probe import snapshot
    d=directory/("guarded" if gated else "arguments")/profile
    data,_=arguments(profile,gated=gated)
    with (d/"first.log").open("rb") as stream:
        event,frames=parse_frames(stream,profile)
    state=snapshot(profile,d,engine,data,"first")
    require(state["profile"]==profile and state["program_prefix_matched"] and state["state_roundtrip"]
            and not state["tasks"] and state["highest_task"]==(14 if gated else 12)
            and state["ticks"]==event["updates"],"wrong exit snapshot")
    require(list(frames)==([2,3,4] if gated else [2,3]),"wrong argument timing")
    result=json.loads(subprocess.run([engine,"probe-entry",profile,"auto"],input=data,capture_output=True,
                                     timeout=6,check=True).stdout)
    require(result["completed"] and result["instructions"]==state["instructions"]
            and result["async_starts"]==[2]*11+([3,4] if gated else []) and result["queued_tasks"]==0
            and result["dispatch_update"]==(4 if gated else 3) and result["guard_retries"]==2*int(gated),
            "different instruction or dispatch count")
    stream=iter(frames[2])
    handles=[]
    returned=[]
    def expect(*op):
        require(next(stream,None)==op,"unexpected argument or stack lifetime")
    def valid(obj):
        expect("POP",obj)
        expect("PUSH",int(bool(obj)),6)
        returned.append(int(bool(obj)))
    def create(x,y,z):
        for v in (bits(z),bits(y),bits(x),0,1):
            expect("POP",v)
        obj=next(stream,None)
        require(obj and obj[0]=="PUSH" and obj[2]==4 and obj[1],"missing marker")
        return obj[1]
    def finish():
        for h in handles:
            expect("POP",h)
        require(next(stream,None) is None,"trailing host data")
    valid(0)
    for i in range(11):
        handles.append(create(520.+i,12.,510.))
    require(len(set(handles))==11,"aliased markers")
    if gated:
        valid(0)
    finish()
    stream=iter(frames[3])
    if gated:
        valid(0)
    coords=iter(result["position_words"])
    for i,h in enumerate(handles):
        valid(h)
        expect("POP",h)
        for _ in range(3):
            expect("PUSH",next(coords,None),3)
        create(560.,4120.+i,2.)
    if gated:
        gate=create(610.,12.,510.)
        expect("POP",gate)
    finish()
    if gated:
        stream=iter(frames[4])
        valid(gate)
        require(next(stream,None) is None,"trailing guard call")
    require(next(coords,None) is None and result["valid_reads"]==returned,"property or validity mismatch")
    return dict(instructions=state["instructions"],tasks=state["highest_task"],
                ticks=list(frames),position_words=33,validity_checks=len(returned))


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=PROFILES)
    parser.add_argument("engine",type=Path)
    parser.add_argument("directory",type=Path)
    args=vars(parser.parse_args())
    print(json.dumps(dict(start=verify(**args),arguments=verify_arguments(**args,gated=False),
                          guarded=verify_arguments(**args,gated=True))))
