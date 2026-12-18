"""Observe a CHL 8 nested false branch and the next test of a separate gate."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require


def program(early):
    require(type(early) is bool,"unknown nested wait control")
    names=[b"p\0",b"q\0",b"gate\0"]
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append([op,mode,kind,value])
        return len(code)-1
    def mark(index):
        code[index][3]=len(code)
    def signal(index):
        emit(2,1,25)
        emit(2,1,1)
        emit(2,1)
        for v in (510.+index,0.,512.):
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,24)
        emit(5,2,18)
        emit(3,2)
    def equal(index):
        at=emit(2,7,bits(float(index)),2)
        emit(2,2,bits(1.))
        emit(14,2)
        return at
    def store(index,value):
        emit(2,2,bits(float(value)))
        emit(3,2,index,2)
    outer=emit(22,1)
    inner=emit(22,1)
    store(1,0)
    store(2,0)
    emit(24,1,2,2)
    gate=equal(3)
    emit(1,1,gate)
    signal(4)
    emit(25,1)
    leave_inner=emit(20,1,0,2)
    mark(inner)
    signal(1)
    equal(1)
    equal(2)
    emit(13,1)
    failed=emit(1,1,0,2)
    signal(5)
    emit(28,1)
    exit_both=emit(20,1,0,2)
    mark(failed)
    emit(27,1)
    mark(leave_inner)
    emit(25,1)
    leave_outer=emit(20,1,0,2)
    mark(outer)
    signal(2)
    emit(27,1)
    mark(leave_outer)
    mark(exit_both)
    signal(6)
    emit(0,0,0,0)
    child=emit(22,1)
    store(1,0)
    store(2,0)
    store(3,int(early))
    emit(25,1,0,2)
    signal(3)
    store(3,1)
    emit(25,1)
    done=emit(20,1,0,2)
    mark(child)
    emit(27,1)
    mark(done)
    emit(0,0,0,0)
    raw=b"LHVM"+words(8,len(names))+b"".join(names)+words(len(code))
    raw+=b"".join(words(*op,i+1) for i,op in enumerate(code))
    raw+=words(1,1,2)
    for i,at in enumerate((0,child),1):
        raw+=f"Check{i}\0probe.txt\0".encode()+words(1,len(names),0,at,0,i)
    raw+=words(0,0)+bytes(4096)+words(len(names)+1,2,0)+b"Null variable\0"
    raw+=b"".join(words(2,0)+name for name in names)
    return raw,len(code)


def expected(early):
    # 1 and 2 mark the inner and outer handler, 3 the sibling. Marker
    # 4 is after the gate, 5 in the interrupt path, 6 after both handlers.
    order={2:(1,2,4,6,3)} if early else {2:(1,2,3),3:(1,2,4,6)}
    frames={}
    handle=1
    for tick,signals in order.items():
        events=[]
        for signal in signals:
            x=510.+signal
            events.extend(("POP",v) for v in (bits(512.),0,bits(x),0,1))
            center=bits(int(x*65536/10)*10/65536)
            events.extend((("PUSH",handle,4),("POP",handle),("POP",25),("PUSH",center,2)))
            handle+=1
        frames[tick]=events
        handle-=1
    return frames


def compare(early,frames,instructions):
    # One additional visit costs the 34 instructions in both handlers
    # and four more instructions for the normal gate.
    require(frames==expected(early) and instructions==(104 if early else 142),
            "different first visit, outer handler or retry")


def verify(engine,observed):
    from tools.ci_clock_probe import closed
    reports=[]
    for number,early in ((607,False),(608,True)):
        raw,count=program(early)
        with (observed/f"sync{number}/ci/marker.chl").open("rb") as stream:
            require(stream.read(len(raw)+1)==raw and count==114,"different control source")
        frames,saved=closed(engine,observed,number,raw,2)
        compare(early,frames,saved["instructions"])
        reports.append([number,sum(map(len,frames.values())),saved["instructions"]])
    return dict(profile="ci",case_operations_instructions=reports)


if __name__=="__main__":
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
