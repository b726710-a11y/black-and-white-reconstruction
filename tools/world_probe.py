"""Paired town and camera controls on original scripts in isolated laboratory profiles."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sdk.markers import PROFILES, autorun, words
from sdk.profile import world_header
from tools.property_probe import bits, snapshot, verify_snapshot
from tools.start_events import parse_frames, require
from tools.town_probe import read_rows

POSITION = (-145.25, 82.75, 629.125)
FOCUS = (241.5, 37.25, 910.875)
POSITION_2 = (887.875, 254.25, 622.625)
FOCUS_2 = (735., 0., 440.)
DESIRE = 6


def program(profile, level, mode):
    version = PROFILES[profile][0]
    plain = version - 7
    town, get, set_boost = (51, 234, 341) if version == 7 else (48, 227, 334)
    dialogue, camera, speed = (120, 30, 128) if version == 7 else (114, 27, 122)
    code = []

    def emit(op, kind, value=0, flags=plain):
        code.append(words(op, flags, kind, value, len(code) + 1))

    def point(p):
        for v in p:
            emit(2, 2, bits(v))
            emit(23, 3)

    def visit(row, change=None, slot=DESIRE):
        x,z = row
        emit(2, 1, 9)
        emit(2, 1, 5000)
        point((x, 0., z))
        emit(2, 2, bits(10.))
        emit(2, 6)
        emit(5, 0, town)
        emit(2, 1, slot)
        if change is not None:
            emit(2, 2, bits(change))
            emit(5, 0, set_boost)
        else:
            emit(5, 0, get)
            emit(3, 2)

    def sample():
        for op in (5, 6):
            emit(5, 0, op)
            for _ in range(3):
                emit(3, 3)

    emit(22, 1)
    emit(25, 1, 0, plain + 1)
    if mode == "town":
        rows = list(read_rows(profile,level).values())
        require(len(rows) >= 2, "two distinct municipalities required")
        def compare():
            for row in rows[:2]:
                visit(row)
        compare()
        visit(rows[0], .25)
        compare()
        emit(25, 1, 0, plain+1)
        compare()
        visit(rows[0], 1.)
        compare()
        start = len(code)
        emit(2, 2, bits(24.))
        emit(21, 2)
        emit(1, 1, start)
        compare()
        visit(rows[0], -1.)
        compare()
    elif mode in ("slots", "apply"):
        rows = list(read_rows(profile,level).values())
        require(len(rows) >= 2, "two distinct municipalities required")
        def all_slots():
            if mode=="apply":
                return
            for row in rows[:2]:
                for slot in (5, 6, 8):
                    visit(row, slot=slot)
        all_slots()
        for slot, amount in ((6, -1.), (5, -1.), (8, -.2)):
            visit(rows[0], amount, slot)
        all_slots()
        emit(25, 1, 0, plain+1)
        all_slots()
        for slot, amount in ((5, -.5), (6, .75), (8, .375)):
            visit(rows[0], amount, slot)
        all_slots()
    elif mode == "camera":
        for op in (dialogue, camera):
            emit(5, 0, op)
            emit(3, 1)
        emit(5, 0, speed)
        sample()
        for pos, look in ((POSITION, FOCUS), (POSITION_2, FOCUS_2)):
            point(pos)
            emit(5, 0, 1)
            point(look)
            emit(5, 0, 2)
            sample()
            emit(25, 1, 0, plain+1)
            sample()
        emit(5, 0, speed+1)
        emit(5, 0, camera+1)
        emit(5, 0, dialogue+1)
    elif mode!="inspect":
        raise ValueError("unknown control")
    emit(25, 1)
    emit(20, 1, len(code)+2, plain+1)
    code[0] = words(22, plain, 1, len(code), 1)
    emit(27, 1)
    emit(0, 0, 0, 0)
    return autorun(version,b"".join(code)),len(code)


def decode_visits(frame, rows, slots, changes):
    stream = iter(frame)
    readings = []

    def take(*op):
        require(next(stream,None)==op, "wrong argument, stack type or order")

    def visit(row, slot, change=None):
        x,z = rows[row]
        for value in (0,bits(10.),bits(z),0,bits(x),5000,9):
            take("POP",value)
        pushed = next(stream,None)
        require(pushed and pushed[0]=="PUSH" and pushed[2]==4 and pushed[1], "expected town handle")
        if change is not None:
            take("POP",bits(change))
        take("POP",slot)
        take("POP",pushed[1])
        if change is None:
            r = next(stream,None)
            require(r and r[0]=="PUSH" and r[2]==2, "expected float desire")
            readings.append(r[1])

    for phase in (0,1):
        for row in (0,1):
            for slot in slots:
                visit(row,slot)
        if phase==0:
            for slot,value in changes:
                visit(0,slot,value)
    require(next(stream,None) is None, "additional stack activity")
    return readings


def run(engine, profile, source, op, *args, status=0):
    p = subprocess.run([engine,op,profile,*args],input=source,capture_output=True,timeout=10)
    require(p.returncode==status, f"{op} status {p.returncode}, expected {status}: {p.stderr[-300:]!r}")
    result = json.loads(p.stdout)
    require(result["profile"]==profile and result["completed"]==(status==0)
            and not result["world_loaded"],"unexpected execution scope")
    return result


def verify(profile,engine,level,directory,work):
    rows = read_rows(profile,level)
    target = next(iter(rows))
    positions = list(rows.values())
    paths, saves, frames, worlds = {}, {}, {}, {}
    sources = {}
    for mode in ("town","camera","slots"):
        base = directory/mode/profile
        source, count = program(profile,level,mode)
        sources[mode] = source
        for label in (("first","second") if mode=="town" else ("first",)):
            key = mode if label=="first" else "after"
            with (base/(label+".log")).open("rb") as stream:
                event,frames[key] = parse_frames(stream,profile,resume=label=="second")
            state = snapshot(profile,base,engine,source,label)
            require(state["profile"]==profile and state["program_prefix_matched"] and
                    state["state_roundtrip"] and state["highest_task"]==1, "wrong task or program")
            require(state["ticks"]==event["updates"]+(saves["town"]["ticks"] if label=="second" else 0),
                    "trace and saved time differ")
            if mode!="town":
                verify_snapshot(profile,base,engine,source,event,count+(2 if mode=="camera" else 1),1)
            saves[key]=state
            slot = base/(label+"-tree")
            if profile=="ci":
                slot /= "CreatureIsle"
            slot /= "Profiles/_M_e_a_s_u_r_e/Saved Games/20"
            paths[key] = work/(key+".sav")
            with (slot/"20.sav").open("rb") as stream:
                raw = stream.read((16<<20)+1)
            require(0<len(raw)<=16<<20, "world size")
            with (slot/"SaveGame.inf").open("rb") as stream:
                world_header(profile,20,stream.read(261),raw)
            with (slot/"Script_20.sav").open("rb") as stream:
                script=stream.read((16<<20)+1)
            require(len(script)<=16<<20 and sha256(script).hexdigest()==(base/(label+".sha256")).read_text(),
                    "world and script must be from the same copied slot")
            if key=="town":
                (work/"Script.sav").write_bytes(script)
            paths[key].write_bytes(raw)
            inspection = run(engine,profile,program(profile,level,"inspect")[0],
                             "probe-world","auto",level,paths[key])
            worlds[key] = {(i,s):(v,b) for i,s,v,b in inspection["town_desires"]}
            require(set(worlds[key])=={(i,s) for i in rows for s in (5,6,8)},"different town inventory")

    require(list(frames["town"])==[2,3] and len(frames["after"])==1,"unexpected town timing")
    reads = []
    for frame,amount in zip([*frames["town"].values(),*frames["after"].values()],(.25,1.,-1.)):
        reads.extend(decode_visits(frame,positions,(6,),[(6,amount)]))
    require(worlds["camera"][target,6][1]==0 and worlds["town"][target,6][1]==bits(1.)
            and worlds["after"][target,6][1]==bits(-1.),"missing persisted change")
    task = saves["town"]["tasks"]
    require(len(task)==1 and task[0]["id"]==1 and task[0]["timer"]==saves["town"]["ticks"]+1
            and not saves["after"]["tasks"],"wrong saved cursor")
    source = sources["town"]
    full = run(engine,profile,source,"probe-world","auto",level,paths["camera"])
    resumed = run(engine,profile,source,"probe-world","1",level,paths["town"],work/"Script.sav")
    require(full["desire_reads"]==reads and resumed["desire_reads"]==reads[-4:] and
            resumed["wake_updates"]==next(iter(frames["after"])) and
            resumed["instructions"]+saves["town"]["instructions"]==saves["after"]["instructions"]
            ==full["instructions"],"different native reads, resume timing or instruction total")
    for result in (full,resumed):
        require({i:(base,boost) for i,s,base,boost in result["town_desires"] if s==6}==
                {i:worlds["after"][i,6] for i in rows},"slot 6 mismatch after resume")

    require(list(frames["slots"])==[2,3], "multi-field timing")
    amounts = (((6,-1.),(5,-1.),(8,-.2)),((5,-.5),(6,.75),(8,.375)))
    for frame, writes in zip(frames["slots"].values(),amounts):
        v=decode_visits(frame,positions,(5,6,8),writes)
        require(v[3:6]==v[9:12] and v[:3]!=v[6:9],"missing change or changed control")
    applied=run(engine,profile,program(profile,level,"apply")[0],"probe-world","auto",level,paths["camera"])
    require(applied["boost_changes"]==[[target,k,bits(v)] for group in amounts for k,v in group]
            and all(worlds["slots"][i,s][1]==b for i,s,_,b in applied["town_desires"]),
            "written boosts differ from host world")

    # Supply only the two first vectors. All later reads are independent witnesses.
    samples=frames["camera"]
    require(list(samples)==[2,3,4] and samples[2][:2]==[("PUSH",1,6)]*2,"camera not acquired")
    initial=[item[1] for item in samples[2][2:8]]
    pose=work/"pose.bin"
    pose.write_bytes(struct.pack("<6I",*initial))
    cam=run(engine,profile,sources["camera"],"probe-camera","auto",pose)
    returned=iter(cam["camera_reads"])
    commands=iter(cam["camera_commands"])
    for tick in (2,3,4):
        expected=[] if tick!=2 else [("PUSH",1,6)]*2
        expected.extend(("PUSH",next(returned,None),3) for _ in range(6))
        if tick!=4:
            for op in (1,2):
                call=next(commands,None)
                require(call and call[0]==op,"unexpected camera operation")
                expected.extend(("POP",x) for x in reversed(call[1:]))
            expected.extend(("PUSH",next(returned,None),3) for _ in range(6))
        require(samples[tick]==expected,"camera read, command or update order differs")
    require(next(returned,None) is None and next(commands,None) is None
            and cam["instructions"]==saves["camera"]["instructions"] and cam["camera_pending"]==[0,0],
            "camera counters differ")
    return dict(profile=profile,towns=len(rows),worlds=len(paths),boost_writes=6,reads=len(reads),
                resumed_reads=4,wake_updates=resumed["wake_updates"],instructions=full["instructions"],
                camera_supplied=6,camera_verified=24,camera_instructions=cam["instructions"],
                full_world=False,rendered=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=PROFILES)
    for name in ("engine","level","directory"):
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(verify(**vars(args),work=Path(work))))
