"""Independent, local-only town lookup experiment. Never bundle generated programs."""
import argparse
import json
from pathlib import Path
import re
import math
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import PROFILES, autorun, words
from sdk.profile import WORLDS
from tools.property_probe import bits
from tools.start_events import parse_frames, require


def read_rows(profile, path):
    with path.open("rb") as f:
        data = f.read((2<<20)+1)
    require(len(data)<=2<<20 and b"\0" not in data,"invalid level size or encoding")
    lines = [line.strip() for line in data.splitlines()]
    require([line.lower() for line in lines if line.upper().startswith(b"LOAD_LANDSCAPE")] ==
            [b'load_landscape("'+WORLDS[profile][1].lower().encode("ascii")+b'")'],
            "level does not match profile")
    rows = {}
    for line in lines:
        if not line.upper().startswith(b"CREATE_TOWN("):
            continue
        m = re.fullmatch(rb'CREATE_TOWN\(([0-9]{1,5}), "([0-9.]{1,12}),([0-9.]{1,12})", "[A-Z_]+", [0-9]+, "[A-Z_]+"\)',line)
        require(m,"unsupported town record")
        key = int(m[1])
        x,z = float(m[2]),float(m[3])
        require(key not in rows and 0<=x<5120 and 0<=z<5120,"invalid town")
        rows[key] = (x,z)
    require(0<len(rows)<=10,"town control expects 1 to 10 centers")
    return rows


def queries(rows, *, select=False):
    for y in (0.,1000.):
        for x,z in rows.values():
            yield x,y,z,10.
    yield 1.,0.,1.,1.
    if select:
        # Choose an unambiguous off-centre pair before any host observations.
        for x,z in rows.values():
            distances = sorted((x+120-a)**2+(z-b)**2 for a,b in rows.values())
            if x+120<=4096 and math.isclose(distances[0],120**2) and (len(rows)==1 or distances[1]>310**2):
                yield x+120,125.,z,10.
                yield x+120,125.,z,300.
                return
        raise ValueError("no unambiguous off-centre pair")


def buildings(level):
    with level.open("rb") as f:
        body = f.read((2<<20)+1)
    require(len(body)<=2<<20,"level exceeds probe budget")
    points = [(float(a),float(b)) for a,b in
              re.findall(rb'^CREATE_ABODE\([0-9]+, "([0-9.]+),([0-9.]+)"',body,re.M)]
    require(len(points)>=2,"two building centers required")
    for x,z in points[:2]:
        require(0<=x<=3900 and 0<=z<=4096,"unsupported building center")
        for offset in (0.,0.875,1.25,2.,4.,8.,12.,16.,32.,100.):
            yield x+offset,0.,z
    yield 1.,0.,1.


def features(level):
    with level.open("rb") as f:
        body = f.read((2<<20)+1)
    require(len(body)<=2<<20,"level exceeds probe budget")
    for kind in (b"ANIMATED_STATIC", b"NEW_FEATURE"):
        points = re.findall(rb'^CREATE_'+kind+rb'\("([0-9.]+),([0-9.]+)"',body,re.M)
        require(0<len(points)<=2048,"unsupported feature count")
        for a,b in points[:10]:
            yield float(a),0.,float(b)
    yield 1.,0.,1.


def positions(level,profile):
    for x,z in [(512.,512.),*list(read_rows(profile,level).values())[:3]]:
        for requested_y in (0.,18.,127.25):
            yield x,requested_y,z


def program(profile, level, *, select=False, controls=False, services=False, scene=False, height=False):
    version, prop, query, _, _ = PROFILES[profile]
    plain = version-7
    code = []
    def emit(op,kind,value=0,mode=plain):
        code.append(words(op,mode,kind,value,len(code)+1))

    emit(22,1)
    emit(25,1,0,plain+1)
    if height:
        for point in positions(level,profile):
            emit(2,1,1)
            emit(2,1)
            for v in point:
                emit(2,2,bits(v))
                emit(23,3)
            emit(5,0,PROFILES[profile][4])
            emit(5,0,PROFILES[profile][3])
            for _ in range(3):
                emit(3,3)
    elif scene:
        read_rows(profile,level)
        for point in features(level):
            emit(2,1,3)
            emit(2,1,5000)
            for v in point:
                emit(2,2,bits(v))
                emit(23,3)
            emit(2,6)
            emit(5,0,26 if version==7 else 23)
            emit(3,2)
        start = 120 if version==7 else 114
        camera = 30 if version==7 else 27
        for request in (start,camera,camera):
            emit(5,0,request)
            emit(3,1)
        emit(5,0,camera+1)
        emit(5,0,start+1)
    elif services:
        for offset in range(4):
            emit(5,0,(460 if version==7 else 452)+offset)
            emit(3,1)
        start = 120 if version==7 else 114
        for n in (2,1):
            for _ in range(n):
                emit(5,0,start)
                emit(3,1)
            emit(5,0,start+1)
    elif controls:
        read_rows(profile,level)
        emit(5,0,460 if version==7 else 452)
        emit(3,1)
        for point in buildings(level):
            emit(2,1,2)
            emit(2,1,5000)
            for v in point:
                emit(2,2,bits(v))
                emit(23,3)
            emit(2,6)
            emit(5,0,26 if version==7 else 23)
            emit(3,2)
    elif select:
        for enabled in (0,1,0):
            emit(2,6,enabled)
            emit(2,2,bits(1.))
            emit(5,0,254 if version==7 else 247)
    for x,y,z,radius in (() if controls or services or scene or height else queries(read_rows(profile,level),select=select)):
        if not select:
            emit(2,1,prop)
        emit(2,1,9)
        emit(2,1,5000)
        for v in (x,y,z):
            emit(2,2,bits(v))
            emit(23,3)
        emit(2,2,bits(radius))
        emit(2,6)
        emit(5,0,51 if version==7 else 48)
        if not select:
            emit(5,0,query)
        emit(3,2)
    emit(25,1)
    emit(20,1,len(code)+2,plain+1)
    code[0] = words(22,plain,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    return autorun(version,b"".join(code)),len(code)

def validate(profile, level, mode, directory, engine):
    """Match the closed exit state, actual argument order and observed result tags."""
    from tools.property_probe import verify_snapshot
    select = mode=="select"
    source,count = program(profile,level,select=select,controls=mode=="buildings",services=mode=="policy",
                           scene=mode=="scene",height=mode=="height")
    with (directory/"first.log").open("rb") as stream:
        event,frames = parse_frames(stream,profile)
    require(list(frames)==[2],"unexpected host updates")
    verify_snapshot(profile,directory,engine,source,event,count,1)
    stream = iter(frames[2])

    def pop(expected):
        require(next(stream,None)==("POP",expected),"wrong argument or order")

    def push(tag):
        op = next(stream,None)
        require(op and op[0]=="PUSH" and op[2]==tag,"incorrect return type")
        return op[1]

    result = {"profile":profile,"control":mode,"saved_instructions":count}
    if mode in ("buildings","scene"):
        partial = subprocess.run([engine,"probe-level",profile,"auto",level,"--session=0000,dialogue"],
                                 input=source,capture_output=True,timeout=8)
        require(partial.returncode==3,"unverified spatial extent must stop the probe")
        model = json.loads(partial.stdout)
        expected = "unverified_feature_extent" if mode=="scene" else "unverified_abode_extent"
        require(not model["completed"] and model["stop"]["reason"]==expected
                and len(model["stack"])==6,"wrong stop or consumed search parameters")
    if mode=="height":
        observed = []
        for x,y,z in positions(level,profile):
            for value in (bits(z),bits(y),bits(x),0,1):
                pop(value)
            handle = push(4)
            require(handle,"missing marker")
            pop(handle)
            observed.extend(push(3) for _ in range(3))
        model = json.loads(subprocess.run([engine,"probe-level",profile,"auto",level],
                           input=source,capture_output=True,check=True,timeout=8).stdout)
        require(model["completed"] and model["position_words"]==observed
                and model["instructions"]==count,"marker position or count differs")
        result.update(native_instructions=count,exact_coordinate_words=len(observed))
    elif mode=="scene":
        hits = []
        for x,y,z in features(level):
            for value in (0,bits(z),bits(y),bits(x),5000,3):
                pop(value)
            hits.append(bool(push(4)))
        require(all(hits[:-1]) and not hits[-1],"unexpected feature lookup")
        require(len(model["feature_rows"])==len(hits)-1,"incomplete feature centers")
        require([push(6) for _ in range(3)]==[1,1,0],"unexpected dialogue or camera state")
        result.update(features_observed=sum(hits),camera=["acquire","busy"],
                      native_feature_centers=len(model["feature_rows"]),native_stop=expected)
    elif mode=="policy":
        values = [push(6) for _ in range(7)]
        require(all(v in (0,1) for v in values),"invalid boolean")
        result["policy"] = values[:4]
        result["dialogue"] = values[4:]
        model = json.loads(subprocess.run([engine,"probe-level",profile,"auto",level,"--session=0000,dialogue"],
                           input=source,capture_output=True,check=True,timeout=8).stdout)
        require(model["completed"] and model["session_queries"]==values[:4]
                and model["dialogue_events"]==["begin","repeat","end","begin","end"]
                and not model["dialogue_owner"] and values[4:]==[1,1,1]
                and model["instructions"]==count,"initial policy or dialogue protocol changed")
        result["native_instructions"] = model["instructions"]
    elif mode=="buildings":
        require(push(6)==0,"unexpected initial policy")
        hits = []
        for x,y,z in buildings(level):
            for value in (0,bits(z),bits(y),bits(x),5000,2):
                pop(value)
            hits.append(bool(push(4)))
        require(all(hits[i] for i in (0,1,10,11)) and not hits[-1],"unexpected building control")
        require(len(model["abode_towns"])==2 and model["stop"]["pc"]==35,
                "expected two native hits before first uncertain offset")
        result.update(building_requests=len(hits),hits=sum(hits),native_prefix_hits=2,native_stop=expected)
    else:
        if select:
            for flag in (0,1,0):
                pop(bits(1.))
                pop(flag)
        rows = read_rows(profile,level)
        ids = []
        handles = set()
        for x,y,z,radius in queries(rows,select=select):
            for value in (0,bits(radius),bits(z),bits(y),bits(x),5000,9):
                pop(value)
            handle = push(4)
            match = [key for key,(a,b) in rows.items() if math.hypot(x-a,z-b)<radius]
            require(len(match)<=1 and bool(handle)==bool(match),"unexpected town selection")
            if handle:
                require(handle not in handles,"reused transient handle")
                handles.add(handle)
            ids.append(match[0] if match else None)
            if not select:
                pop(handle)
                pop(PROFILES[profile][1])
                require(push(2)==0,"unexpected X result on non-marker")
        result.update(queries=len(ids),non_null=len(handles))
        if select:
            model = json.loads(subprocess.run([engine,"probe-level",profile,"auto",level],
                               input=source,capture_output=True,check=True,timeout=8).stdout)
            require(model["completed"] and model["towns_indexed"]==len(rows)
                    and model["town_ids"]==ids and model["instructions"]==count
                    and model["player1_virtual_requests"]==[False,True,False],
                    "independent town lookup disagrees with host presence or local index")
            result["native_instructions"] = model["instructions"]
    require(next(stream,None) is None,"extra operations")
    return result

if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=PROFILES)
    parser.add_argument("level",type=Path)
    parser.add_argument("mode",choices=("towns","select","buildings","policy","scene","height"))
    parser.add_argument("observation",type=Path)
    parser.add_argument("engine",type=Path)
    options = parser.parse_args()
    print(json.dumps(validate(options.profile,options.level,options.mode,options.observation,options.engine)))
