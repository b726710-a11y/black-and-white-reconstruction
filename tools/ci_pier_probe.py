"""Reissue the six measured CI radius lookups against independently closed inventories."""
from pathlib import Path
import struct
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require


def program(points):
    require(len(points)==6,"six queries required")
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    emit(25,1,0,2)
    for x,z in points:
        emit(2,2)
        emit(2,7,bits(3.))
        emit(32,7,0,2)
        emit(3,1)
        emit(2,1,3)
        emit(2,1,73)
        for v in (x,0.,z):
            emit(2,2,bits(v))
            emit(23,3)
        emit(2,2,bits(30.))
        emit(2,6)
        emit(5,0,48)
        emit(33,2,0,2)
        for service,flag in ((291,1),(418,0)):
            emit(2,6,flag)
            emit(2,7,bits(3.),2)
            emit(5,0,service)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    raw=b"LHVM"+words(8,1)+b"pad\0"+words(len(code))+b"".join(code)
    raw+=words(1,1,1)+b"Survey\0probe.txt\0"+words(1,1,2)+b"a\0b\0"+words(0,0,1,0)
    raw+=words(0)+bytes(4096)+words(2,2,0)+b"Null variable\0"+words(2,0)+b"pad\0"
    return raw,len(code)


def expected(points,first):
    out=[]
    for i,(x,z) in enumerate(points):
        handle=first+i
        out.extend(("POP",v) for v in (0,bits(30.),bits(z),0,bits(x),73,3))
        out.extend((("PUSH",handle,4),("POP",handle)))
        if i:
            out.append(("POP",handle-1))
        out.extend(("POP",v) for v in (handle,1,handle,0))
    return out


def queries(frame):
    require(len(frame)>=83,"incomplete reference prefix")
    def f(i):
        return struct.unpack("<f",words(frame[i][1]))[0]
    points=[]
    for at in (0,13,27,41,55,69):
        points.append((f(at+4),f(at+2)))
    require(frame[:83]==expected(points,223),"different query group")
    return points


def verify(engine,level,camera,terrain,observed):
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import stack_events
    from tools.start_events import parse_startup_prefix
    from tools.world_probe import run
    with (observed/"sync167/ci/interrupted.log").open("rb") as stream:
        _,frames=parse_startup_prefix(stream,"ci",18)
    points=queries(frames[17])
    raw,count=program(points)
    reports=[]
    with tempfile.TemporaryDirectory() as work:
        source=Path(work)/"inventory.sav"
        for number in (526,527,528,529):
            source.write_bytes(checked_slot(observed/f"sync{number}/ci","first","ci",player="_T_e_s_t"))
            state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,"--identify",source,
                      "--session=0000,dialogue,empty-player,no-import,waits,trace")
            require(state["completed"] and state["instructions"]==count and
                    stack_events(state)=={2:expected(points,1)+[("POP",6)]} and
                    state["pier_changes"]==[[i,i+1] for i in range(6)]+[[6,0]] and
                    state["pier_protections"]==[[row,i,1,1] for i,row in enumerate((25,21,42,28,187,188),1)],
                    "different selection, release or switches")
            reports.append(number)
    return dict(profile="ci",initial_inventories=reports,matched_events=83,isolated_instructions=count)


if __name__=="__main__":
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
