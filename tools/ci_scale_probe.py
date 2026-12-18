"""CI placement from an indexed marker, with independent object switches."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.property_probe import bits
from tools.relative_probe import program as markers
from sdk.markers import words

CASES={477:(476,(1,0,0)),478:(476,()),479:(475,(0,1,1)),480:(475,(1,0,0))}


def program(number):
    source,settings=CASES[number]
    def loop(code,emit):
        cursor=bits(34.)
        def at(base):
            emit(2,7,cursor,2)
            emit(2,2,bits(float(base)))
            emit(4,2)
            emit(34,7,0,2)
        start=len(code)+1
        emit(22,1)
        emit(2,7,cursor,2)
        emit(2,2,bits(14.))
        emit(19,2)
        branch=len(code)
        emit(1,1,0,2)
        emit(2,7,cursor,2)
        emit(2,7,bits(19.))
        emit(32,7,0,2)
        emit(3,1)
        emit(2,2,bits(0.))
        emit(2,2,bits(1.))
        emit(2,1,8)
        emit(2,1,59)
        at(5)
        emit(5,0,20)
        emit(5,0,245)
        emit(33,2,0,2)
        for setting,value in zip((291,162,161),settings):
            emit(2,6,value)
            at(19)
            emit(5,0,setting)
        emit(2,2)
        emit(2,7,cursor)
        emit(32,7,0,2)
        emit(2,2,bits(1.))
        emit(4,2)
        emit(33,2,0,2)
        emit(20,1,start)
        code[branch]=words(1,2,1,len(code),branch+1)
        emit(25,1)
        emit(20,1,len(code)+2,2)
        code[start-1]=words(22,1,1,len(code),start)
        emit(27,1)
    return markers(source,place=loop)


def verify(engine,level,camera,terrain,observed):
    import json
    import subprocess
    import tempfile
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import stack_events
    from tools.placement_probe import coordinate_file
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames,require
    from tools.world_probe import run

    results=[]
    by_source={}
    records=misses=0
    for number,(source,settings) in CASES.items():
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(number)
        with (folder/"first.log").open("rb") as stream:
            # At most 378 operations for the markers plus the first
            # position read, placement, retain and three two-word settings.
            event,frames=parse_frames(stream,"ci",batch_limit=378+4+8+1+3*2)
        save=snapshot("ci",folder,engine,raw,"first")
        world=checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace,markers")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                state["completed"] and state["loop_updates"]==14 and save["instructions"]==state["instructions"],
                f"different script exit {number}")
        require(stack_events(state,release_after_yield=True)==frames and
                [a[0] for a in state["sys_attempts"] if a[-1]==245]==list(range(2,16)),
                f"different placement, release or timing {number}")
        attempts=state["scaled_attempts"]
        refs=[row[:3] for row in attempts]
        require(len(attempts)==14 and by_source.setdefault(source,refs)==refs,
                f"switches changed identity or cell {number}")
        cells=[(x,z) for handle,x,z,_ in attempts if handle]
        missing=[(x,z) for handle,x,z,_ in attempts if not handle]
        require(len(cells)==len(set(cells)) and missing==([cells[3]] if source==476 else []),
                f"unexpected repeated cell {number}")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            result=subprocess.run([engine,"inspect-placements","ci",level,terrain,path,"--layout=254"],
                                  input=coordinate_file(cells),stdout=subprocess.PIPE,timeout=5,check=True)
            require(path.read_bytes()==world,"world changed during inspection")
        closed=json.loads(result.stdout)
        require(not closed["executed"] and not closed["world_loaded"] and closed["record_tag"]==254 and
                [r[1:] for r in closed["scaled_rows"]]==[r[1:] for r in attempts if r[0]] and
                len({r[0] for r in closed["scaled_rows"]})==len(cells) and
                all(r[-1]==(240 if settings==(1,0,0) else 128) for r in closed["scaled_rows"]),
                f"closed position, identity or setting mismatch {number}")
        records+=len(cells)
        misses+=len(missing)
        results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,closed_records=records,
                null_results=misses,rendered=False,full_world=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
