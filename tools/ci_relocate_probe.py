"""Measure CI resident relocation, offset and targeting on authored paths."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.ci_resident_probe import program as create,bits
from tools.start_events import require


DESTINATIONS=((630.625,0.,737.125),(648.51,0.,739.375),(719.375,0.,806.5))
TARGETS=((633.,0.,747.75),(642.,0.,738.625),(716.125,0.,810.75))
KINDS=(83,78,78)
CASES={377:((1,2,3),(),False),378:((1,2,3),(13.,10.5,11.25),False),
       379:((1,2,3),(13.,10.5,11.25),True),380:((3,1,2),(11.,12.25,8.),True)}


def program(number):
    order,heights,focus=CASES[number]
    def commands(emit,sample):
        def read(slot):
            emit(2,7,bits(float(slot)),2)
        def vector(slot,position,service):
            read(slot)
            for value in position:
                emit(2,2,bits(value))
                emit(23,3)
            emit(5,0,service)
        sample()
        for index,slot in enumerate(order):
            vector(slot,DESTINATIONS[index],21)
            if heights:
                emit(2,1,26)
                read(slot)
                emit(30,0,1,0)
                emit(30,0,1,0)
                emit(5,2,18)
                emit(3,1)
                emit(2,2,bits(heights[index]))
                emit(5,2,19)
                if focus:
                    vector(slot,TARGETS[index],31)
        if heights:
            for slot in order:
                emit(2,1,26)
                read(slot)
                emit(5,0,18)
                emit(3,2)
    return create(number,residents=KINDS,commands=commands)


def verify(engine,level,camera,terrain,observed):
    import json
    import math
    import struct
    import subprocess
    import tempfile
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import stack_events
    from tools.ci_focus_probe import MAX_EFFECT_ERROR
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames
    from tools.world_probe import run
    def number(word):
        return struct.unpack("<f",struct.pack("<I",word))[0]
    results=[]
    saved={}
    requested={}
    for n,(order,lifts,focused) in CASES.items():
        folder=observed/f"sync{n}"/"ci"
        raw,_=program(n)
        require((folder/"marker.chl").read_bytes()==raw,"different authored program")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        world=checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],f"different exit state {n}")
        require(stack_events(state)==frames,f"different move, lift or position {n}")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            result=subprocess.run([engine,"inspect-relocated","ci",level,path],
                                  timeout=8,capture_output=True)
            require(not result.returncode and path.read_bytes()==world,result.stderr[:200])
            info=json.loads(result.stdout)
        rows=sorted(info["moving_residents"])
        offsets=dict(info["resident_offsets"])
        commands=state["island_moves"]
        targets=state.get("island_focus",[])
        require(not info["world_loaded"] and not info["executed"] and
                len(rows)==len(offsets)==len(commands)==3 and
                [r[1] for r in rows]==list(KINDS) and all(r[-1] for r in rows) and
                [c[:2] for c in commands]==[[2,slot] for slot in order] and
                [c[4] for c in commands]==[bits(v) for v in lifts or (0.,)*3] and
                all(done for _,_,_,done in info["resident_destinations"]),f"unexpected resident set {n}")
        for _,handle,x,z,lift in commands:
            row=rows[handle-1]
            require(row[2:4]==[x,z] and offsets[row[0]]==lift,f"wrong saved origin or height {n}")
        require([t[:-1] for t in targets]==([[2,slot,*map(bits,point)]
                for slot,point in zip(order,TARGETS,strict=True)] if focused else []),
                f"wrong direction command {n}")
        saved[n]=info
        requested[n]={rows[t[1]-1][0]:number(t[-1]) for t in targets}
        results.append([n,sum(map(len,frames.values())),state["instructions"]])
    for key in ("moving_residents","resident_destinations","resident_headings"):
        require(saved[377][key]==saved[378][key],"lift changed horizontal movement")
    before=dict(saved[378]["resident_headings"])
    after=dict(saved[379]["resident_headings"])
    require(before.keys()==after.keys()==requested[379].keys(),"unpaired direction")
    errors=[abs(math.remainder(number(after[k])-number(before[k])-requested[379][k],math.tau))
            for k in before]
    return dict(profile="ci",case_operations_instructions=results,
                moves=12,writes=9,position_responses=36,closed_cells=12,
                heading_pairs=len(errors),heading_limit=MAX_EFFECT_ERROR,
                headings_outside=sum(e>MAX_EFFECT_ERROR for e in errors),
                autonomous_motion=False,full_world=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
