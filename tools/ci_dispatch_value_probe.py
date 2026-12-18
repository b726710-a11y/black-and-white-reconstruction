"""CI property 32 on a child task, using only our own transfer program."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.ci_dispatch_probe import program as transfer
from tools.property_probe import bits


CASES={483:(446,1.),484:(446,None),485:(446,0.),486:(447,1.),487:(447,0.)}


def program(number, *, movement=None, wait_near=False, pause=None, extra_yield=False):
    template,value=CASES[number]
    def body(code,emit,ref):
        begin=len(code)
        emit(22,1)
        if value is not None:
            emit(2,1,32)
            ref(2)
            emit(30,0,1,0)
            emit(30,0,1,0)
            emit(5,2,18)
            emit(3,1)
            emit(2,2,bits(value))
            emit(5,2,19)
        if movement is None:
            emit(2,1,32)
            ref(2)
            emit(5,0,18)
            emit(3,2)
        else:
            if movement:
                ref(2)
                ref(3)
                emit(5,0,20)
                emit(2,2,bits(0.))
                emit(5,0,30)
            check=len(code)
            for slot in (2,3):
                ref(slot)
                emit(5,0,20)
            emit(5,0,22)
            if wait_near:
                emit(2,2,bits(1.))
                emit(19,2)
                emit(2,2,bits(20.))
                emit(21,2)
                emit(13,1)
                emit(1,1,check)
            else:
                emit(3,2)
        if pause is not None:
            emit(2,2,bits(2.))
            emit(21,2)
            emit(1,1,len(code)-2)
        emit(25,1)
        skip=len(code)
        emit(20,1,0,2)
        code[begin]=words(22,1,1,len(code),begin+1)
        if pause in ("condition","sample"):
            ref(1)
            emit(2,2,bits(0.))
            emit(15,2)
            emit(1,1,len(code)+3,2)
            emit(2,1,7)
            emit(3,1)
            if pause=="sample":
                ref(4)
                emit(5,0,20)
                for _ in range(3):
                    emit(3,3)
        else:
            emit(2,1,7)
            emit(3,1)
        emit(27,1)
        code[skip]=words(20,2,1,len(code),skip+1)
    return transfer(template,child_body=body,extra_yield=extra_yield)


def verify(engine,level,camera,terrain,observed):
    import json
    import subprocess
    import tempfile
    from tools.ci_calls_probe import replay
    from tools.placement105_probe import inspect
    from tools.start_events import require

    results=[]
    for number,(template,value) in CASES.items():
        folder=observed/f"sync{number}"/"ci"
        state,world,frames=replay(engine,level,camera,terrain,folder,number,
                                  program(number)[0],(2,3),synchronous=0)
        end=6 if template==447 else 5
        order=[3,2,1] if template==447 else [3,1,2]
        releases=[(tick,old) for _,tick,old,new in state["sys_references"] if old and not new]
        require(releases==[(end,i) for i in order]+[(end+1,i) for i in (3,1,2)],
                f"different caller or release order {number}")
        calls=[(tick,service) for tick,task,_,_,service in state["sys_attempts"] if task==3]
        writes=[] if value is None else [(end,18),(end,19)]
        require(calls==[(4,214),(4,20),*writes,(end,18),(end,20)],"unexpected child operations")
        final=bits(1. if value is None else value)
        expected=[] if value is None else [[3,final]]
        require(state.get("placement105_property32",[])==expected,"incorrect property assignment")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            saved=inspect(engine,level,terrain,path,state["placement105_cells"],switches=True)
        require(saved["subtypes"]==[8] and saved["record_indices"]==[0] and
                saved["placement_positions"]==state["placement105_positions"],"different saved placement")
        other=folder/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20/SavedCreature0"
        with other.open("rb") as stream:
            result=subprocess.run([engine,"inspect-companion","ci","--transfer-value"],
                                  stdin=stream,stdout=subprocess.PIPE,timeout=5,check=True)
        companion=json.loads(result.stdout)
        require(not companion["world_loaded"] and not companion["executed"] and
                companion["property_bits"]["32"]==final and
                companion["transfer_child14_bits"]==(0 if final else bits(1.)),
                f"changed saved value or child {number}")
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,
                closed_companions=len(results),resumed_from_save=False,physical_effect_verified=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
