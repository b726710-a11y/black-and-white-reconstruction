"""Private CI controls for influence display and per-resident detail requests."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.ci_resident_probe import program as residents
from tools.property_probe import bits
from tools.ci_resident_probe import verify as check_residents
from tools.start_events import require
from tools.world_probe import run


CASES={395:((83,78,36),(32,31)),396:((78,36,83),(31,32))}


def program(number):
    kinds,keys=CASES[number]
    def controls(emit,sample):
        for service in (114,27):
            emit(5,0,service)
            emit(3,1)
        emit(5,0,122)
        emit(2,6,1)
        emit(5,0,29)
        for turn,key in enumerate(keys):
            emit(2,1,key)
            emit(5,0,319)
            for slot in (3,1,2):
                emit(2,6,1-turn)
                emit(2,7,bits(float(slot)),2)
                emit(5,0,283)
            if turn==0:
                sample()
        emit(2,6,0)
        emit(5,0,29)
        for service in (123,28,115):
            emit(5,0,service)
    return residents(number,residents=kinds,commands=controls)


def verify(engine,level,camera,terrain,observed):
    report=check_residents(engine,level,camera,terrain,observed,cases=CASES,source=program)
    for number,(kinds,keys) in CASES.items():
        state=run(engine,"ci",program(number)[0],"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace")
        requests=[[2,29,1],[2,319,keys[0]],[2,319,keys[1]],[2,29,0]]
        detail=[[2,slot,kinds[slot-1],flag] for flag in (1,0) for slot in (3,1,2)]
        require(state["influence_visible"]==int(keys[-1]==31) and
                state["presentation_commands"]==requests and state["widescreen"]==0 and
                state["detail_commands"]==detail and
                state["resident_detail"]==[[1,0],[2,0],[3,0]],f"different final presentation {number}")
        require([row[-1] for row in state["sys_attempts"] if row[-1] not in (20,24)]==
                [114,27,122,29,319,283,283,283,319,283,283,283,29,123,28,115],
                f"different call order {number}")
    return dict(report,detail_requests=12,influence_requests=4,rendering_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
