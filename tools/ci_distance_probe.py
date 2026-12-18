"""CHL 8 planar distance controls with exact binary32 comparison."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import autorun,words
from tools.property_probe import bits


CASES={
    492:[((0.,8.,0.),(x,76.,z)) for x,z in (
        (0.,0.),(.00009,.00009),(.0001,0.),(.00011,0.),(.125,0.),(.5,0.),
        (.999,0.),(1.,0.),(1.001,0.),(2.,0.),(3.,4.),(4.,3.),(5.,12.),
        (7.,7.),(8.,0.),(16.,0.),(31.,32.),(60.25,8.5),(97.75,42.25),
        (255.,256.),(512.,0.),(1023.,1024.),(2048.,0.),(4096.,4096.))],
    493:[((3480.75-i*41.125,float(i),570.875+i*3.25),
          (140.25+i*32.5,120.-i,2181.5-i*75.125)) for i in range(24)],
    494:[((0.,61.,0.),(r,9.,z)) for r in (
        .125,.15,.175,.1999,.2,.225,.2499,.25,.275,.2999,.3,.325,.35,.36,.375,.4,
        .425,.45,.47,.48,.49,.495,.497,.498,.499,.4995,.4999,.5) for z in (0.,r)]
}


def program(number):
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    emit(25,1,0,2)
    for a,b in CASES[number]:
        for component in a+b:
            emit(2,2,bits(component))
            emit(23,3)
        emit(5,0,22)
        emit(3,2)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    return autorun(8,b"".join(code)),len(code)


def verify(engine,level,camera,terrain,observed):
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import stack_events
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames,require
    from tools.world_probe import run
    rows=[]
    for number,pairs in CASES.items():
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        require(raw==(folder/"marker.chl").read_bytes(),"different distance input")
        # Exactly six arguments and one typed result per pair, in one turn.
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci",batch_limit=7*len(pairs))
        saved=snapshot("ci",folder,engine,raw,"first")
        checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace")
        require(saved["ticks"]==event["updates"] and not saved["tasks"] and
                saved["highest_task"]==1 and saved["state_roundtrip"] and saved["program_prefix_matched"] and
                saved["instructions"]==state["instructions"],"different distance exit state")
        require(list(frames)==[2] and len(frames[2])==7*len(pairs) and
                stack_events(state)==frames,f"different distance bits {number}")
        rows.append([number,len(frames[2]),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=rows,
                exact_distances=sum(map(len,CASES.values())),resumed_from_save=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
