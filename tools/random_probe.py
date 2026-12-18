"""Check CI SYS25 against four separately closed slots with one calibrated clock."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.bookmark_probe import checked_slot
from tools.flower_probe import scene
from tools.property_probe import bits,snapshot
from tools.start_events import parse_frames,require

SMALL=((3,3),(0,1),(4,7),(2,9),(20,45),(160,180))*2
WIDE=((0,65534),)*12
OTHER=((7,19),(11,11),(140,160),(0,1),(1,3),(10,310))*2


def program(intervals=SMALL,turns=12):
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    for i in range(turns):
        emit(25,1,0,2)
        for low,high in intervals:
            emit(2,2)
            emit(2,7,bits(1.))
            emit(32,7,0,2)
            emit(3,1)
            emit(2,2,bits(float(low)))
            emit(2,2,bits(float(high)))
            emit(5,0,25)
            emit(33,2,0,2)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    data=b"LHVM"+words(8,1)+b"sample\0"+words(len(code))+b"".join(code)
    data+=words(1,1,1)+b"Measure\0probe.txt\0"+words(1,1,0,0,0,1,0)
    data+=words(0)+bytes(4096)+words(2,2,0)+b"Null variable\0"+words(2,0)+b"sample\0"
    return data,len(code)


def verify(engine,level,camera,terrain,observed,plan):
    counts=[]
    final=[]
    for number,intervals in enumerate((SMALL,SMALL,WIDE,OTHER),163):
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(intervals)
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=scene(engine,raw,level,camera,terrain,"--draw-state",plan)
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],"different exit state")
        actual={}
        for tick,low,high,result in state["random_draws"]:
            actual.setdefault(tick,[]).extend([("POP",bits(float(high))),("POP",bits(float(low))),
                                               ("PUSH",bits(float(result)),2)])
        require(actual==frames and list(actual)==list(range(2,14)) and
                len(state["random_draws"])==144 and state["draw_rows_used"]==12,
                "different draw, operand, order or update")
        counts.append(save["instructions"])
        final.append(state["random_state"])
    require(len(set(final))==1,"different final states")
    return dict(profile="ci",instructions=counts,calibration=144,independent_draws=432,
                world_random_clock_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed","plan"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
