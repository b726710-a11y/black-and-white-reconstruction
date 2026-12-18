"""Synthetic register, retain and query probe for the two private Wine lab hosts."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.start_events import parse_frames, require
from sdk.markers import PROFILES, words
from tools.property_probe import bits

POINTS = ((512.25, 0., 512.), (575.875, 18., 516.))
SEARCHES = ((512., 512., 10.), (575., 516., 10.), (605., 500., 8.),
            (512., 512., 16.), (575., 516., 16.))
SWITCHES = (0, 1, 0)


def program(profile, points=POINTS, *, yields=(0,), signal=False, services=False):
    require(len(points)==2,"two original points required")
    require(type(yields) is tuple and yields in ((), (0,), (0,1,2)), "unknown yield control")
    version, prop, query, _, create = PROFILES[profile]
    plain = version - 7
    names = [b"First", b"Second"]
    if version == 8:
        names.append(b"Clock")
    code = []
    def emit(op, kind, value=0, mode=plain):
        code.append(words(op, mode, kind, value, len(code)+1))

    emit(22,1)
    for slot, point in enumerate(points,1):
        if slot-1 in yields:
            emit(25,1,0,plain+1)
        emit(2,1,1)
        emit(2,1)
        for v in point:
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,create)
        emit(3,2,slot,plain+1)
    if 2 in yields:
        emit(25,1,0,plain+1)
    if services:
        for enabled in SWITCHES:
            emit(2,6,enabled)
            emit(2,2,bits(1.))
            emit(5,0,254 if version==7 else 247)
        for x,z,radius in SEARCHES:
            emit(2,1,prop)
            emit(2,1,1)
            emit(2,1)
            for v in (x,0.,z):
                emit(2,2,bits(v))
                emit(23,3)
            emit(2,2,bits(radius))
            emit(2,6)
            emit(5,0,51 if version==7 else 48)
            emit(5,0,query)
            emit(3,2)
    for slot in (2,1,2):
        emit(2,1,prop)
        if version==8:
            emit(2,7,bits(float(slot)),plain+1)
        else:
            emit(2,2,slot,plain+1)
        emit(5,0,query)
        emit(3,2)
    if version==8:
        emit(2,2,bits(0.))
        emit(5,0,139)
        emit(3,2,3,plain+1)
    emit(25,1)
    emit(20,1,len(code)+2+(4 if signal else 0),plain+1)
    code[0] = words(22,plain,1,len(code),1)
    if signal:
        emit(2,1,prop)
        emit(2,4)
        emit(5,0,query)
        emit(3,2)
    emit(27,1)
    emit(0,0,0,0)
    data = b"LHVM" + words(version,len(names)) + b"".join(n+b"\0" for n in names)
    data += words(len(code)) + b"".join(code)
    data += words(1,1,1) + b"Probe\0objects.txt\0" + words(1,len(names),0,0,0,1,0)
    if version==8:
        data += words(0)+bytes(4096)+words(len(names)+1)
        for n in [b"Null variable",*names]:
            data += words(2,0)+n+b"\0"
    return data,len(code)


CONTROLS = {"direct": ((), False), "single": ((0,), False), "triple": ((0,1,2), True)}


def compare(profile, engine, trace, snapshot, control="single"):
    """Compare tag, order, retained identity and actual property bits on a lab run."""
    pauses,signal = CONTROLS[control]
    source,count = program(profile,yields=pauses,signal=signal)
    with trace.open("rb") as f:
        event,frames = parse_frames(f,profile)
    expected = {1+len(pauses):23+3*int(profile=="ci")}
    if signal:
        expected = {2:10, 3:10, 4:12+3*int(profile=="ci")}
    require({tick:len(batch) for tick,batch in frames.items()}==expected,
            "wrong resume order or unexpected stack activity")
    def read(action, argument):
        result = subprocess.run([engine,action,profile,argument],input=source,
                                timeout=10,check=True,capture_output=True)
        return json.loads(result.stdout)
    state = read("inspect-save",snapshot)
    require(state["state_roundtrip"] and not state["tasks"] and state["ticks"]==event["updates"]
            and state["highest_task"]==1,"wrong program or non-idle snapshot")
    model = read("probe-entry","auto")
    handler_size = 5 if signal else 1
    require(model["completed"] and model["steps"]==count-handler_size
            and model["yields"]==len(pauses) and model["handler_steps"]==len(pauses)*handler_size
            and model["instructions"]==model["steps"]+model["handler_steps"]==state["instructions"],
            "unexpected dispatch count")
    ids = []
    actual = []
    operations = (item for batch in frames.values() for item in batch)

    def pop(expected):
        require(next(operations,None)==("POP",expected),"incorrect argument or order")

    def push(tag):
        result = next(operations,None)
        require(result and result[0]=="PUSH" and result[2]==tag,"incorrect result tag")
        return result[1]

    def retain():
        handle = push(4)
        require(handle and handle not in ids,"expected distinct nonzero handles")
        ids.append(handle)
        pop(handle)

    def on_resume():
        if signal:
            pop(0)
            pop(PROFILES[profile][1])
            actual.append(push(2))
            require(actual[-1]==0,"nonzero null marker signal")

    for x,y,z in POINTS:
        on_resume()
        for arg in (bits(z),bits(y),bits(x),0,1):
            pop(arg)
        retain()
    on_resume()
    for slot in (2,1,2):
        pop(ids[slot-1])
        pop(PROFILES[profile][1])
        actual.append(push(2))
    if profile=="ci":
        pop(0)
        retain()
    require(next(operations,None) is None,"extra host calls")
    require(model["x_words"]==actual and model["markers_created"]==2
            and model["zero_requests"]==int(profile=="ci"),"property bits or creation count differ")
    # Verify the IDs in the independent, serialized host state. Never assume
    # a native SDK ID has the same numeric value as another process's handle.
    prefix = len(source)
    if profile=="ci":
        prefix -= 4+4*8+len(b"Null variable\0First\0Second\0Clock\0")
    raw = snapshot.read_bytes()
    cursor = prefix+16
    require(state["globals"]==len(ids)+1,"unexpected global variable count")
    for slot in range(len(ids)+1):
        fmt = "<II" if profile=="ci" else "<BI"
        tag,value = struct.unpack_from(fmt,raw,cursor)
        cursor = raw.index(0,cursor+struct.calcsize(fmt))+1
        if slot:
            require((tag,value)==(4,ids[slot-1]),"object identity changed before save")
    stable = model["object_globals"]
    require([key for key,_ in stable]==list(range(1,len(ids)+1))
            and len({v for _,v in stable if v})==len(ids),"native global identity mismatch")
    return {"profile":profile,"observed_updates":event["updates"],"native_steps":model["steps"],
            "handler_steps":model["handler_steps"],"observed_instructions":state["instructions"],
            "control":control,"frames":list(frames),"same_x_words":True,"retained_objects":len(ids)}


def signals(profile,engine,controls):
    """Recheck paired points against a different family of retained synthetic traces."""
    from tools.wait_probe import CASES, timeline
    expected = {}
    observations = 0
    for case in sorted(CASES):
        source = controls/(case+"-"+profile)/"first.log"
        with source.open("rb") as stream:
            session,frames = parse_frames(stream,profile)
        if case in ("pending","restart"):
            with source.with_name("second.log").open("rb") as stream:
                resumed,later = parse_frames(stream,profile,resume=True)
            require(session["_identity"] and resumed["_identity"]==session["_identity"],
                    "profile changed across recordings")
            frames.update({session["updates"]+tick:values for tick,values in later.items()})
        timeline(profile,case,frames)
        for frame in frames.values():
            for i in range(0,len(frame),9):
                x = struct.unpack("<f",words(frame[i+2][1]))[0]
                result = frame[i+8][1]
                require(expected.setdefault(x,result)==result,"control varies across repetitions")
                observations += 1
    keys = sorted(expected)
    require(keys,"no control values")
    for index in range(0,len(keys),2):
        a,b = keys[index],keys[(index+1)%len(keys)]
        raw,_ = program(profile,((a,0.,512.),(b,0.,512.)))
        proc = subprocess.run([engine,"probe-entry",profile,"auto"],input=raw,timeout=6,
                              capture_output=True,check=True)
        result = json.loads(proc.stdout)
        require(result["completed"] and result["x_words"]==[expected[b],expected[a],expected[b]],
                "control mismatch")
    return {"observations":observations,"distinct":len(keys),"exact":True}


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=PROFILES)
    parser.add_argument("engine",type=Path)
    parser.add_argument("trace",type=Path)
    parser.add_argument("snapshot",type=Path)
    parser.add_argument("--control",choices=CONTROLS,default="single")
    parser.add_argument("--signals",type=Path,help="private archive of first-run scheduling traces")
    args = parser.parse_args()
    result = compare(args.profile,args.engine,args.trace,args.snapshot,args.control)
    if args.signals:
        result["signals"] = signals(args.profile,args.engine,args.signals)
    print(json.dumps(result))
