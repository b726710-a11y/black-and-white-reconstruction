"""Independent CI tests for relative marker positions and object lifetime."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.bookmark_probe import checked_slot
from tools.ci_prefix_probe import stack_events
from tools.world_probe import run
from tools.property_probe import bits,snapshot
from tools.start_events import parse_frames,require

# Compare the raw single-precision words, including reads of newly created
# markers. No coordinate tolerance or rounding of the observed log.
CASES={
    307: ((512.,20.,640.),(552.,20.,640.),((45.,90.),(80.,180.),(39.,0.))),
    308: ((645.5,19.,701.25),(710.25,19.,768.5),((40.,45.),(57.,90.),(73.,135.))),
    309: ((730.75,28.,681.),(672.,20.,628.25),((10.,0.),(49.,90.),(61.,180.))),
    310: ((700.,16.,610.),(680.,21.,731.25),((49.,0.),(49.,180.))),
    311: ((666.,18.,750.),(720.5,20.,670.75),((36.,90.),(40.,45.))),
    312: ((500.,18.75,630.),(500.,22.25,610.),((10.,0.),(20.,90.),(30.,180.))),
    313: ((500.,21.,660.),(500.,21.,710.),((15.,0.),(20.,90.),(35.,180.))),
    314: ((500.,18.5,617.5),(500.,20.5,612.5),((10.,90.),(30.,0.),(40.,180.))),
}


ARRAYS={
    474: ((514.,22.,625.),(581.,22.,625.),40.),
    475: ((610.25,28.,655.5),(635.5,23.,723.),24.),
    476: ((582.,26.,635.),(601.5,19.5,679.),32.),
}
ANGLES=(0.,15.,30.,45.,60.,90.,135.,180.,-95.,-90.,95.,25.,50.,75.)
FULL_TURN=(315.,225.,270.,360.,0.,45.,90.,135.,180.,225.,270.,315.,360.,-95.)


def program(number,*,place=None):
    large=number in ARRAYS
    if large:
        origin,target,radius=ARRAYS[number]
        angles=FULL_TURN if number==476 else ANGLES
        commands=[(None if i<8 else float(2*i+1),angle) for i,angle in enumerate(angles)]
    else:
        origin,target,commands=CASES[number]
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def read(slot):
        emit(2,7,bits(float(slot)),2)
        emit(5,0,20)
    emit(22,1)
    emit(25,1,0,2)
    array=large or len(commands)==2
    order=(5,6,7) if number==310 else (7,5,6)
    if large:
        radius_slot=33 if place else 19
        emit(2,2,bits(radius))
        emit(3,2,radius_slot,2)
        order=tuple(range(5,19))
        if number==475:
            order=order[::-1]
        samples=range(5,19)
        continuations=13
    elif array:
        samples=(6,5,7)
        continuations=2
    else:
        order=(5,3,4)
        samples=(3,5,4)
        continuations=0
    for slot in (1,2,*order):
        emit(2,2,bits(float(slot-5)) if array and slot>=5 else 0)
        emit(2,7,bits(float(5 if array and slot>=5 else slot)))
        emit(32,7,0,2)
        emit(3,1)
        emit(2,1,1)
        emit(2,1)
        if slot<3:
            for value in (origin if slot==1 else target):
                emit(2,2,bits(value))
                emit(23,3)
        elif array and not large and slot==5:
            read(2)
        else:
            read(1)
            read(2)
            index=slot-5 if large else (slot-6 if array else (slot-5)%3)
            distance,angle=commands[index]
            if distance is None:
                emit(2,7,bits(float(radius_slot)),2)
            else:
                emit(2,2,bits(distance))
            emit(2,2,bits(abs(angle)))
            if angle<0:
                emit(7,2)
            emit(5,0,130)
        emit(5,0,24)
        emit(33,2,0,2)
    if place:
        require(large,"indexed placement needs the full marker array")
        place(code,emit)
    else:
        emit(25,1,0,2)
        for slot in samples:
            read(slot)
            for _ in range(3):
                emit(3,3)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    names=[f"g{i}\0".encode() for i in range(4)]
    raw=b"LHVM"+words(8,4)+b"".join(names)+words(len(code))+b"".join(code)
    names_local=b"result\0"+b"LHVMA\0"*continuations
    if place:
        names_local+=b"objects\0"+b"LHVMA\0"*continuations
    if large:
        names_local+=b"radius\0"
    if place:
        names_local+=b"cursor\0"
    raw+=words(1,1,1)+b"Measure\0probe.txt\0"+words(1,4,names_local.count(b"\0"))
    raw+=names_local+words(0,0,1,0)
    raw+=words(0)+bytes(4096)+words(5,2,0)+b"Null variable\0"
    for name in names:
        raw+=words(2,0)+name
    return raw,len(code)


def check_offsets(state,world,*,large=False):
    offsets={handle:words(x,z,y) for handle,x,z,y in state["marker_offsets"]}
    require(len(offsets)==len(state["marker_offsets"])==(16 if large else 5),"unexpected marker rows")
    globals_=[handle for _,handle in state["object_globals"]]
    require(len(globals_)==len(set(globals_)) and len(globals_) in ((2,) if large else (2,4)),
            "unexpected retained markers")
    for handle in globals_:
        require(handle in offsets,"missing offset")
        key=offsets[handle]
        at=world.find(key)
        require(at>=17 and world[at-17:at-13]==words(124) and world.find(key,at+1)==-1,
                "missing or ambiguous global marker or different terrain offset")
    return len(globals_)


def verify(engine,level,camera,terrain,observed,*,arrays=False):
    results=[]
    retained=0
    for number in (ARRAYS if arrays else CASES):
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        with (folder/"first.log").open("rb") as stream:
            # Two initial creations with a retained reference (7 each).
            # Each derived point adds two reads, SYS 130, creation and retain.
            if arrays:
                event,frames=parse_frames(stream,"ci",batch_limit=2*7+len(ANGLES)*(2*4+11+7))
            else:
                event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        world=checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace,markers")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],f"different exit state {number}")
        expected=len(ANGLES) if arrays else len(CASES[number][2])
        require(sum(call[-1]==130 for call in state["sys_attempts"])==expected and
                stack_events(state)==frames,f"different operands, return, reference or turn {number}")
        retained+=check_offsets(state,world,large=arrays)
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,retained_offsets=retained,full_world=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--arrays",action="store_true",help="compare forward and reverse writes to 14 local slots")
    print(json.dumps(verify(**vars(parser.parse_args()))))
