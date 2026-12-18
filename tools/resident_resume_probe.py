"""Check BW 1.20 resident clocks, bindings and property reads after Continue."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.property_probe import snapshot
from tools.resident_probe import program
from tools.start_events import parse_frames,require
from tools.world_probe import run


def inspect(engine,level,world,*,actions=False):
    before=world.read_bytes()
    proc=subprocess.run([engine,"inspect-residents","bw120",level,world],
                        input=b"",capture_output=True,check=True,timeout=8)
    info=json.loads(proc.stdout)
    require(before==world.read_bytes() and info["profile"]=="bw120" and
            not info["executed"] and not info["world_loaded"],"different inspection scope")
    rows=info["resident_records"]
    require(len(rows)==3 and len({r[0] for r in rows})==3,"unexpected resident inventory")
    if actions:
        return sorted(rows),dict(info["resident_actions"])
    return sorted(rows)


def verify(engine,level,camera,terrain,observed):
    cases=[]
    with tempfile.TemporaryDirectory(prefix="closed-residents-") as work:
        for i in (0,1):
            folder=observed/f"sync{192+i}"/"bw120"
            raw,_=program("bw120",bool(i),delayed=bool(i),wait=62)
            worlds=[]
            saves=[]
            ticks=0
            for label in ("first","second"):
                path=Path(work)/f"sat închis {i} {label}.sav"
                path.write_bytes(checked_slot(folder,label,"bw120",player="_T_e_s_t"))
                with (folder/(label+".log")).open("rb") as stream:
                    event,frames=parse_frames(stream,"bw120",resume=label=="second")
                if label=="first":
                    first=event
                    initial=path
                else:
                    require(event["resumed"] and event["_identity"]==first["_identity"],
                            "different test profile or missing restore")
                ticks+=event["updates"]
                save=snapshot("bw120",folder,engine,raw,label)
                require(save["ticks"]==ticks and save["state_roundtrip"] and
                        save["program_prefix_matched"] and save["highest_task"]==1,
                        "unexpected saved program or clock")
                saves.append(save)
                worlds.append(inspect(engine,level,path))
            before,after=saves
            require(len(before["tasks"])==1 and not after["tasks"],"unexpected task progression")
            for old,new in zip(*worlds,strict=True):
                require(old[:-1]==new[:-1] and new[-1]-old[-1]==event["updates"],
                        "missing binding or different saved properties after Continue")
            script=Path(work)/"script.sav"
            with (folder/"first.sav").open("rb") as stream:
                data=stream.read((16<<20)+1)
            require(len(data)<=16<<20 and sha256(data).hexdigest()==
                    (folder/"first.sha256").read_text("ascii"),"script changed after inspection")
            script.write_bytes(data)
            state=run(engine,"bw120",raw,"resume-residents",level,camera,terrain,initial,script)
            require(script.read_bytes()==data and inspect(engine,level,initial)==worlds[0],
                    "input changed during continuation")
            task=before["tasks"][0]
            require(state["snapshot_ticks"]==before["ticks"] and state["task"]==task["id"] and
                    state["saved_pc"]==task["pc"] and state["snapshot_instructions"]==before["instructions"] and
                    state["instructions"]==after["instructions"]-before["instructions"]==62 and
                    state["handler_steps"]==state["script_updates"]==22 and
                    not state["clock_advanced"] and not state["scheduler_advanced"] and
                    not state["resident_writes"] and not state["discarded_initial_reads"],
                    "incorrect resume point, scope or instruction count")
            require(sorted(r[1:] for r in state["resident_bindings"])==worlds[0],
                    "script mapped to other world records")
            actual=[]
            for handle,key,bits in state["resident_reads"]:
                actual.extend([("POP",handle),("POP",key),("PUSH",bits,2)])
            require(len(actual)==12 and frames=={state["script_updates"]:actual},
                    "different post-restore operands, values, order or time")
            if i:
                wrong=Path(work)/"sat închis 0 first.sav"
                p=subprocess.run([engine,"resume-residents","bw120",level,camera,terrain,wrong,script],
                                 input=raw,capture_output=True,timeout=8)
                require(p.returncode==2 and not p.stdout and b"cause=resident_match" in p.stderr,
                        "accepted another run's world or unrelated failure")
            cases.append(dict(start=before["ticks"],end=ticks,reads=4,update=state["script_updates"],
                              instructions=state["instructions"]))
    return dict(profile="bw120",cases=cases,stable_residents=6,mixed_pair_rejected=True,world_loaded=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
