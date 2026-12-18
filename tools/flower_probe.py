"""Authored CI flower controls. Compare closed, private test slots with a fresh process."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.bookmark_probe import checked_slot
from tools.placement105_probe import program,samples
from tools.property_probe import snapshot
from tools.start_events import parse,parse_frames,require
from tools.world_probe import run


def controls():
    return (
        (0,[2],None),
        (2,[2,0,1,2,2],None),
        (3,[1,2,2,0,0,2,1],samples(1)+[samples(1)[0],(634.25+10.042*6,40.5,734.125+3.99*6)]),
        (1,[0,1,2,2,2],[(1738.7003173828125,55.,734.125),(634.25,32.,734.125),
                         (634.25,0.,734.125),(880.25,68.,800.),(881.125,120.,802.25)]),
    )


def source(case):
    variant,subtypes,points=controls()[case]
    return program(variant,points,kind=48,subtypes=subtypes,read_types=variant in (1,2))


def scene(engine,raw,level,camera,terrain,*extra,status=0):
    return run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,*extra,
               "--session=0000,dialogue,empty-player,no-import,waits",status=status)


def inspect(engine,level,terrain,save):
    result=subprocess.run([engine,"inspect-flowers","ci",level,terrain,save],check=True,
                          capture_output=True,timeout=10)
    report=json.loads(result.stdout)
    require(report["record_tag"]==266 and not report["executed"] and not report["world_loaded"],
            "incorrect inspection scope")
    return sorted(report["flowers"],key=lambda item:item["id"])


def verify(engine,level,camera,terrain,observed):
    cases=[]
    # This map is evidence for one set of test slots, not a file-format rule.
    info_by_subtype={}
    for i,(variant,subtypes,points) in enumerate(controls()):
        folder=observed/f"sync{136+i}"/"ci"
        raw,n=source(i)
        require(raw==(folder/"marker.chl").read_bytes(),"different author program")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        state=scene(engine,raw,level,camera,terrain)
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and
                save["instructions"]==n+len(frames)-1==state["instructions"],"different exit state")
        created=state["flowers"]
        require([v["subtype"] for v in created]==subtypes,"wrong subtype or instance count")
        for tag,key in ((1,"flower_queries"),(3,"position_words"),(6,"valid_reads")):
            values=[op[1] for line in frames.values() for op in line if op[0]=="PUSH" and op[2]==tag]
            require(values==state.get(key,[]),"different result for "+key)
        with tempfile.TemporaryDirectory() as work:
            world=Path(work)/"20.sav"
            world.write_bytes(checked_slot(folder,"first","ci",player="_T_e_s_t"))
            saved=inspect(engine,level,terrain,world)
            require(len(saved)==len(created),"missing or additional saved object")
            for obj,row in zip(created,saved):
                for key in ("cell","position","life_bits","scale_bits","angle_bits"):
                    require(row[key]==obj[key],"different saved "+key)
                require(info_by_subtype.setdefault(obj["subtype"],row["info_id"])==row["info_id"],
                        "info mapping changed in the measured slots")
            if variant==3:
                with (folder/"second.log").open("rb") as stream:
                    resumed=parse(stream,"ci",resume=True)
                again=snapshot("ci",folder,engine,raw,"second")
                delta=again["ticks"]-save["ticks"]
                require(delta>0 and resumed["updates"]==delta and resumed["exit_updates"][-1:]==[delta]
                        and again["state_roundtrip"] and again["program_prefix_matched"] and
                        again["instructions"]==save["instructions"] and not again["tasks"],
                        "unexpected script restart")
                world.write_bytes(checked_slot(folder,"second","ci",player="_T_e_s_t"))
                require(inspect(engine,level,terrain,world)==saved,"objects changed during restart")
                joined=scene(engine,source(0)[0],level,camera,terrain,"--import-flowers",world)
                require(sorted(joined["flowers"][:-1],key=lambda item:item["id"])==saved and
                        joined["flowers"][-1]["id"]>saved[-1]["id"],"new creation lost an imported ID")
        cases.append(dict(objects=len(saved),released=variant==3,restored=variant==3,
                          instructions=state["instructions"]))
    require(len(set(info_by_subtype.values()))==3,"subtypes collapsed in save")
    return dict(profile="ci",cases=cases,full_world=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
