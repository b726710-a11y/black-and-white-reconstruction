"""Private CI controls for a highlighted position passed to another task."""
import argparse
import json
from pathlib import Path
import tempfile
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.property_probe import bits,snapshot
from tools.bookmark_probe import checked_slot
from tools.ci_prefix_probe import stack_events
from tools.highlight_probe import program as inventory
from tools.start_events import parse_frames,require
from tools.world_probe import run


CASES={406:((600.25,44.5,715.75),57,1),407:((612.,32.25,748.5),82,3)}


def program(number,*,after_return=False,retain=False):
    point,identifier,category=CASES[number]
    code=[]
    table=bytearray()
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def ref(i):
        emit(2,7,bits(float(i+retain)),2)
    for task in (1,2):
        start=len(code)
        slots=1 if task==1 else 4
        table+=f"Visit{task}\0probe.txt\0".encode()+words(task,int(retain),slots)
        table+=b"".join(f"local{i}\0".encode() for i in range(slots))
        table+=words(start,0 if task==1 else 3,task)
        emit(22,1)
        if task==1:
            emit(25,1,0,2)
            emit(2,1,1)
            emit(2,1)
            for coordinate in point:
                emit(2,2,bits(coordinate))
                emit(23,3)
            emit(5,0,24)
            emit(3,2,1+retain,2)
            ref(1)
            for arg in (identifier,category):
                emit(2,2,bits(float(arg)))
            emit(24,1,2)
            if after_return:
                emit(2,1)
                emit(2,1)
                ref(1)
                emit(5,0,20)
                emit(5,0,265)
                emit(3,2,1+retain,2)
        else:
            for i in range(1,4):
                emit(3,2,i+retain,2)
            emit(2,2)
            emit(3,2,4+retain,2)
            emit(25,1,0,2)
            emit(2,2)
            emit(2,7,bits(4.+retain))
            emit(32,7,0,2)
            emit(3,1)
            emit(2,1)
            emit(2,1)
            ref(1)
            emit(5,0,20)
            emit(5,0,265)
            emit(33,2,0,2)
            ref(4)
            for i in (2,3):
                ref(i)
                emit(23,1)
            emit(5,0,327)
            ref(4)
            emit(5,0,152)
            if retain:
                ref(4)
                emit(3,2,1,2)
        emit(25,1)
        emit(20,1,len(code)+2,2)
        code[start]=words(22,1,1,len(code),start+1)
        emit(27,1)
        emit(0,0,0,0)
    data=b"LHVM"+words(8,int(retain))+b"held\0"*retain+words(len(code))+b"".join(code)+words(1,1,2)+table
    data+=words(0,0)+bytes(4096)+words(1+retain,2,0)+b"Null variable\0"
    if retain:
        data+=words(2,0)+b"held\0"
    return data,len(code)


def verify(engine,level,camera,terrain,observed,*,world):
    def execute(raw,source):
        return run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                   "--import-highlights",source,"--session=0000,dialogue,empty-player,no-import,waits,trace")
    def rows(source):
        return sorted(execute(inventory(-1)[0],source)["highlights"],key=lambda row:row["saved_id"])
    before=rows(world)
    require(before and not any(item["scripted"] for item in before),"unexpected initial inventory")
    results=[]
    for number,(_,identifier,category) in CASES.items():
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        require(raw==(folder/"marker.chl").read_bytes(),"different authored program")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        state=execute(raw,world)
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==2 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],f"different exit state {number}")
        require(stack_events(state,release_after_call=True)==frames,f"different operations {number}")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(checked_slot(folder,"first","ci",player="_T_e_s_t"))
            saved=rows(path)
        require(saved[:-1]==before and saved[-1]["saved_id"]>before[-1]["saved_id"]
                and saved[-1]["scripted"] and saved[-1]["script_id"]==identifier and
                saved[-1]["category"]==category,f"different saved inventory {number}")
        # A session-local handle and a saved world ID belong to different namespaces.
        saved[-1]["saved_id"]=0
        actual=sorted(state["highlights"],key=lambda row:row["saved_id"] or 2**32)
        require(actual==saved,f"different highlight properties {number}")
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,
                initial_highlights=len(before),saved_additions=len(CASES),world_loaded=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--world",type=Path,required=True)
    print(json.dumps(verify(**vars(parser.parse_args()))))
