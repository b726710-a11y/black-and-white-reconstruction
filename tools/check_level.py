"""Black-box, offline checks for the native entry and initial level index."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import PROFILES, autorun, words
from sdk.profile import WORLDS
from tools import influence_probe, object_probe, time_scope, town_probe
from tools.start_events import require
from tools.property_probe import bits


def level_bytes(profile):
    return ('LOAD_LANDSCAPE("'+WORLDS[profile][1]+'")\r\n'
            'CREATE_TOWN(7, "640.50,640.25", "FREE", 0, "SAMPLE")\r\n'
            'CREATE_TOWN(0, "1320.50,700.75", "FREE", 1, "SAMPLE")\r\n'
            'CREATE_ABODE(7, "704.25,686.50", "FIR", 0, 1000, 0, 0)\r\n'
            'CREATE_ABODE(0, "1390.25,770.50", "OAK", 0, 1000, 0, 0)\r\n'
            'CREATE_NEW_FEATURE("4321.25,851.75", "Example 1", 0, 500, 0)\r\n'
            'CREATE_ANIMATED_STATIC("380.50,650.75", "Example 2", 0, 500)\r\n').encode("ascii")


def check(engine, root, profile):
    results = []
    level = root/("măsurători cu spații "+profile+".txt")
    data = level_bytes(profile)
    level.write_bytes(data)
    version = PROFILES[profile][0]
    plain = version-7
    flags = "--session=0000,dialogue"

    def run(raw,*options,stop=None,error=None):
        p = subprocess.run([engine,"probe-level",profile,"auto",level,*options],input=raw,
                           capture_output=True,timeout=10)
        require(p.returncode==(2 if error else 3 if stop else 0),p.stderr.decode("utf8","replace")[:320])
        if error:
            require(error.encode() in p.stderr and not p.stdout,"wrong level diagnostic")
            results.append(error)
            return
        model=json.loads(p.stdout)
        require(model["profile"]==profile and not model["clock_advanced"] and not model["world_loaded"],
                "unexpected execution scope")
        require(model["completed"]==(stop is None) and
                (model["stop"]["reason"] if model["stop"] else None)==stop,"wrong stop")
        results.append(model)
        return model

    for pauses,signal in object_probe.CONTROLS.values():
        raw,n=object_probe.program(profile,yields=pauses,signal=signal)
        state=run(raw)
        width=5 if signal else 1
        require(state["instructions"]==n-width+len(pauses)*width and
                state["handler_steps"]==width*len(pauses),"handler count differs")
    main,n=town_probe.program(profile,level,select=True)
    state=run(main)
    require(state["town_ids"]==[7,0,7,0,None,None,7] and state["instructions"]==n and
            state["player1_virtual_requests"]==[False,True,False],"wrong radius, flags or town key")
    policy,n=town_probe.program(profile,level,services=True)
    run(policy,stop="session_policy_required")
    run(policy,"--session=0000",stop="dialogue_host_required")
    for settings in ("0000","1011"):
        state=run(policy,"--session="+settings+",dialogue")
        require(state["session_queries"]==[x=="1" for x in settings] and not state["dialogue_owner"]
                and state["dialogue_events"]==["begin","repeat","end","begin","end"]
                and state["instructions"]==n,"dialogue policy or release failed")
    raw,n=town_probe.program(profile,level,height=True)
    state=run(raw)
    require(state["position_words"][1::3]==[bits(0),bits(18),bits(127.25)]*3
            and state["instructions"]==n,"incorrect marker y")
    # Retain exact centers only. Off-center lookups are separate refusal tests.
    def search(kind,x,z,exclude=0):
        seq=[(2,1,kind),(2,1,5000)]
        for value in (x,2.,z):
            seq.extend([(2,2,bits(value)),(23,3,0)])
        seq.extend([(2,6,exclude),(5,0,26 if version==7 else 23),(3,2,0)])
        return [words(op,plain,t,arg,1) for op,t,arg in seq]
    def script(seq):
        return autorun(version,b"".join(seq)+words(0,0,0,0,1))
    found=search(2,705.,686.5)
    raw=script(found+search(3,4321.25,851.75)+search(3,380.5,650.75))
    state=run(raw)
    require(state["abode_towns"]==[7] and state["feature_rows"]==[1,2],"wrong scene row")
    for kind,x,z,exclude,reason in (
            (2,708.,686.5,0,"unverified_abode_extent"),(3,380.25,650.75,0,"unverified_feature_extent"),
            (3,380.5,650.75,1,"unsupported_exclusion"),(4,380.5,650.75,0,"unsupported_search_type")):
        state=run(script(search(kind,x,z,exclude)),stop=reason)
        require(len(state["stack"])==6 and not state["feature_rows"],"failed request consumed inputs")
    dialogue,camera=((120,30) if version==7 else (114,27))
    sequence=[]
    for op in (dialogue,camera,camera):
        sequence.extend([words(5,plain,0,op,1),words(3,plain,1,0,1)])
    end=words(5,plain,0,dialogue+1,1)
    release=words(5,plain,0,camera+1,1)
    run(script(sequence+[end]),flags,stop="camera_still_owned")
    state=run(script(sequence+[release,end]),flags)
    require(not state["camera_owner"] and not state["dialogue_owner"]
            and state["camera_events"]==["acquire","busy","release"],"camera ownership changed")
    speed = 128 if version == 7 else 122
    own = words(5,plain,0,speed,1)
    run(script([own]),flags,stop="speed_camera_required")
    run(script(sequence+[own,release]),flags,stop="speed_still_owned")
    run(script(sequence+[own,own]),flags,stop="speed_already_owned")
    run(script(sequence+[words(5,plain,0,speed+1,1)]),flags,stop="speed_not_owned")
    timed,n = time_scope.program(profile)
    run(timed,flags,stop="scheduler_required")
    state = run(timed,flags+",waits")
    require(state["wait_updates"] == [4,5,5] and state["instructions"] == n+56
            and state["speed_events"] == ["begin","end"] and not state["speed_owner"]
            and state["position_words"] == [v for z in time_scope.DEPTHS for v in (bits(512.)-1,0,bits(z))],
            "wait sequence, coordinate swap or scope changed")
    bad_wait = timed.replace(words(2,plain,2,bits(.5)),words(2,plain,2,bits(3.)),1)
    run(bad_wait,flags+",waits",stop="wait_duration")
    run(script([words(29,plain,1,0,1)]),stop="coordinate_swap")
    for raw in (0, bits(1.), 0x80000000):
        state=run(script([words(2,plain,2,raw,1),words(7,plain,2,0,2),
                          words(5,plain,0,400,3)]),stop="unbound_sys")
        require(state["stack"]==[[2,raw^0x80000000]],"unary minus lost its sign bit")
    create=PROFILES[profile][4]
    zone=60 if version==7 else 57
    marker=[words(2,plain,1,n,1) for n in (1,0)]
    for coord in (512.,0.,512.):
        marker.extend([words(2,plain,2,bits(coord),1),words(23,plain,3,0,1)])
    marker.append(words(5,plain,0,create,1))
    for radius,anti,stop in ((30.,0,None),(30.,1,"influence_options"),(0.,0,"influence_radius")):
        body=marker+[words(2,plain,2,bits(radius),1),words(2,plain,1,0,1),words(2,plain,1,anti,1),
                     words(5,plain,0,zone,1),words(3,plain,2,0,1)]
        state=run(script(body),stop=stop)
        if stop:
            require(len(state["stack"])==4 and not state.get("influence_bindings"),"partial binding")
        else:
            require(state["influence_bindings"]==[dict(handle=2,marker=1,radius_bits=bits(radius))],
                    "marker and influence handles differ")
    program, _ = influence_probe.program(profile)
    run(program,stop="influence_world_required")
    saved = root/("așteptare "+profile+".sav")
    for timer in (72,182):
        saved.write_bytes(influence_probe.fixture(profile,timer))
        p=subprocess.run([engine,"probe-wake",profile,"1",saved],input=program,capture_output=True,timeout=8)
        require(p.returncode==3 and saved.read_bytes()==influence_probe.fixture(profile,timer),
                "wake probe failed or changed the snapshot")
        state=json.loads(p.stdout)
        require(state["profile"]==profile and not state["scheduler_advanced"] and not state["world_loaded"]
                and (state["wake_updates"],state["stop"]["reason"],state["instructions"]) ==
                ((110,"unbound_sys",448) if timer==72 else (0,"wake_timer",0)),"wake result changed")
        results.append(state)
    # A branch selects the only valid path for NOT(false) AND (true OR false).
    boolean=[words(op,plain,kind,value,1) for op,kind,value in
             ((2,6,0),(11,1,0),(2,6,1),(2,6,0),(13,1,0),(12,1,0))]
    branch=[words(1,plain+1,1,8,1),words(20,plain+1,1,9,1),words(5,plain,0,400,1)]
    run(script(boolean+branch))
    boolean[0]=words(2,plain,6,1,1)
    run(script(boolean+branch),stop="unbound_sys")
    boolean[0]=words(2,plain,1,1,1)
    run(script(boolean+branch),stop="boolean_operand")
    require(level.read_bytes()==data,"reader changed the level")
    for corrupt,field in (
        (level_bytes("ci" if version==7 else "bw120"),"terrain_line"),
        (data+b'CREATE_TOWN(7, "0,0", "A", 0, "B")',"town_id"),
        (data.replace(b"ABODE(7",b"ABODE(5"),"abode_town"),
        (data.replace(b"4321.25",b"5120"),"level_line"),
        (data+b"\0","level_stream"),
        (b"a"*((2<<20)+1),"level_bytes"),
    ):
        level.write_bytes(corrupt)
        run(main,error=field)
        require(level.read_bytes()==corrupt,"reader modified an invalid input")
    level.write_bytes(data+b'CREATE_TOWN(9, "642,640", "A", 0, "B")')
    run(main,stop="ambiguous_town")
    level.write_bytes(data+b'CREATE_ABODE(0, "705,686.5", "B", 0, 1000, 0, 0)')
    run(script(found),stop="ambiguous_abode")
    digest=sha256(json.dumps(results,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return {"profile":profile,"probes":len(results),"results_sha256":digest}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="level-") as directory:
        print(json.dumps([check(args.engine.resolve(strict=True),Path(directory),pr) for pr in PROFILES]))
