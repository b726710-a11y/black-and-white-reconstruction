"""Check the exact extent of the CI shoreline change on a private pair of traces."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.ci_prefix_probe import stack_events
from tools.placement_probe import coordinate_file,program
from tools.property_probe import snapshot
from tools.start_events import parse_frames,require
from tools.world_probe import run


def trace(path):
    with path.open("rb") as stream:
        raw=stream.read((8<<20)+1)
    require(len(raw)<=8<<20,"trace too large")
    state=json.loads(raw)
    require(state["profile"]=="ci" and state["stop"]["reason"]=="random_state_required",
            "expected the independent CI stop")
    return state


def positions(old,new):
    require(set(old)==set(new) and
            [k for k in old if old[k]!=new[k]]==["placement_positions"],"unexpected trace changes")
    before=old["placement_positions"]
    after=new["placement_positions"]
    require(len(before)==len(after)==11 and all(len(a)==len(b)==3 and a[::2]==b[::2]
            for a,b in zip(before,after,strict=True)),"changed cell or number of placements")
    rows=[i for i,(a,b) in enumerate(zip(before,after,strict=True)) if a!=b]
    require(rows==[3,4,5],"unexpected height changes")
    return rows


def verify(engine,level,camera,terrain,observed,previous,current):
    before,after=trace(previous),trace(current)
    rows=positions(before,after)
    def as_float(value):
        return struct.unpack("<f",struct.pack("<I",value))[0]
    points=[]
    for call,(status,args,_) in zip(before["sys_attempts"],before["sys_stacks"],strict=True):
        if call[-1]==24 and args[-5:-3]==[[1,8],[1,7]]:
            require(status=="returned" and [v[0] for v in args[-3:]]==[3,3,3],"bad CREATE input")
            points.append(tuple(as_float(v) for _,v in args[-3:]))
    require(len(points)==11,"incomplete input batch")
    folder=observed/"sync335/ci"
    raw,_=program(1,entries=points)
    require((folder/"marker.chl").read_bytes()==raw,"different authored program")
    with (folder/"first.log").open("rb") as stream:
        event,frames=parse_frames(stream,"ci")
    save=snapshot("ci",folder,engine,raw,"first")
    world=checked_slot(folder,"first","ci",player="_T_e_s_t")
    state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
              "--session=0000,dialogue,empty-player,no-import,waits,trace")
    require(save["ticks"]==event["updates"] and not save["tasks"] and
            save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
            save["instructions"]==state["instructions"],"different exit state")
    require(stack_events(state)==frames and
            state["placement_cells"]==after["placement_cells"] and
            state["placement_positions"]==after["placement_positions"],"different control or trace")
    with tempfile.TemporaryDirectory() as work:
        path=Path(work)/"20.sav"
        path.write_bytes(world)
        saved=subprocess.run([engine,"inspect-placements","ci",level,terrain,path],
                             input=coordinate_file(state["placement_cells"]),timeout=8,stdout=subprocess.PIPE,check=True)
    require(json.loads(saved.stdout)["placement_positions"]==state["placement_positions"],
            "different saved placement")
    return dict(profile="ci",zero_based_corrected_rows=rows,verified_positions=len(points),
                stack_operations=sum(map(len,frames.values())),full_world=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed","previous","current"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
