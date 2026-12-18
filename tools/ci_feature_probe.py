"""Independent CHL 8 class 3/68 placement and music attachment controls."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.property_probe import bits


POINTS=((-144.25,0.,835.625),(634.251,18.75,734.425),(-1.125,7.25,318.875),
        (777.5,53.,740.))
CASES={367:((0,1),None),368:((1,0),2),369:((2,3),1),370:((3,2),None)}


def program(number,*,angles=None):
    order,attached=CASES[number] if angles is None else ((1,3),None)
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def read(slot):
        emit(2,7,bits(float(slot)),2)
    def sample():
        for slot in (1,2):
            for service in (213,214,249,20):
                read(slot)
                emit(5,0,service)
                if service==20:
                    for _ in range(3):
                        emit(3,3)
                else:
                    emit(3,1)
    emit(22,1)
    emit(25,1,0,2)
    for slot,index in enumerate(order,1):
        emit(2,2)
        emit(2,7,bits(float(slot)))
        emit(32,7,0,2)
        emit(3,1)
        emit(2,1,3)
        emit(2,1,68 if angles is None else 70)
        for value in POINTS[index]:
            emit(2,2,bits(abs(value)))
            if value<0:
                emit(7,2)
            emit(23,3)
        emit(5,0,24)
        emit(33,2,0,2)
        if angles and angles[slot-1] is not None:
            emit(2,1,2)
            read(slot)
            emit(30,0,1,0)
            emit(30,0,1,0)
            emit(5,2,18)
            emit(3,1)
            emit(2,2,bits(angles[slot-1]))
            emit(5,2,19)
        if slot==attached:
            emit(2,1,85)
            read(slot)
            emit(5,0,43)
    def values():
        if angles is not None:
            for slot in (1,2):
                emit(2,1,2)
                read(slot)
                emit(5,0,18)
                emit(3,2)
        sample()
    values()
    emit(25,1,0,2)
    values()
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    data=b"LHVM"+words(8,0,len(code))+b"".join(code)
    data+=words(1,1,1)+b"Measure\0probe.txt\0"+words(1,0,2)
    data+=b"east\0west\0"+words(0,0,1,0)
    data+=words(0)+bytes(4096)+words(1,2,0)+b"Null variable\0"
    return data,len(code)


def verify(engine,level,camera,terrain,observed,*,angles=None):
    import json
    import subprocess
    import tempfile
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import stack_events
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames,require
    from tools.world_probe import run
    results=[]
    cases=CASES if angles is None else {n:((1,3),None) for n in angles}
    for number,(order,attached) in cases.items():
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number,angles=None if angles is None else angles[number])
        require((folder/"marker.chl").read_bytes()==raw,"different authored program")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        world=checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],f"different exit state {number}")
        require(stack_events(state)==frames and
                state.get("feature_music")==([2,85,attached] if attached else None),
                f"different coordinates, handle or attachment command {number}")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            result=subprocess.run([engine,"inspect-feature-cells","ci",level,path],
                                  timeout=8,capture_output=True)
            require(not result.returncode and path.read_bytes()==world,result.stderr[:200])
            info=json.loads(result.stdout)
        saved=info["feature_cells"]
        created=state["feature_cells"]
        disk=info["feature_angles"]
        rotations=dict(state.get("feature_angles",[]))
        require([v[0] for v in disk]==[r[0] for r in saved] and
                [v[1] for v in disk]==[rotations.get(r[0],0) for r in created],
                f"different saved angles {number}")
        require(not info["world_loaded"] and not info["executed"] and
                len(saved)==len(created)==len(order) and
                [r[1:] for r in saved]==[r[1:] for r in created] and
                [bool(r[1]>>31) for r in saved]==[POINTS[i][0]<0 for i in order],
                f"different close-time cells or order {number}")
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    if angles is not None:
        return dict(profile="ci",case_operations_instructions=results,
                    closed_angles=8,position_responses=16,rotation_writes=5,full_world=False)
    return dict(profile="ci",case_operations_instructions=results,
                closed_cells=8,position_responses=16,attachment_commands=2,
                music_playback_verified=False,full_world=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
