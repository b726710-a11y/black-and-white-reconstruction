"""Check isolated saved CHL cursors. No game, scheduler, or world advancement."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.slots import read, require


def verify(engine, profile, source, save):
    program=read(source,16<<20)
    raw=read(save,16<<20)
    with tempfile.TemporaryDirectory(prefix="task-") as work:
        path=Path(work)/"snapshot.sav"
        path.write_bytes(raw)

        def invoke(action, *args):
            proc=subprocess.run([engine,action,profile,*args,path],input=program,
                                timeout=8,capture_output=True)
            require(proc.returncode in ((0,3) if action=="probe-task" else (0,)),
                    proc.stderr[:240].decode("utf8","replace"))
            if action=="rebuild-save":
                return proc.stdout
            state=json.loads(proc.stdout)
            require(state["profile"]==profile,"profile changed")
            if action=="probe-task":
                require(state["completed"]==(proc.returncode==0),"completion disagrees with status")
            return state

        report=invoke("inspect-save")
        require(report["state_roundtrip"] and invoke("rebuild-save")==raw,"reconstruction differs")
        tasks=report["tasks"]
        require(0<len(tasks)<=128,"select a snapshot with 1 to 128 tasks for this batch")
        counts=Counter()
        steps=active=0
        for item in tasks:
            r=invoke("probe-task",str(item["id"]))
            require(r["entry"]==item["script"] and r["task"]==item["id"] and
                    r["saved_pc"]==item["pc"] and r["snapshot_ticks"]==report["ticks"] and
                    r["snapshot_instructions"]==report["instructions"] and
                    r["waiting_for"]==item["wait"] and not r["world_loaded"] and
                    not r["scheduler_advanced"],"cursor or scheduling changed")
            reason="end" if r["completed"] else r["stop"]["reason"]
            if item["wait"]:
                require(reason=="waiting_for_task" and not r["instructions"] and
                        r["stop"]["pc"]==item["pc"],"suspended caller re-entered")
            if not r["completed"]:
                require(r["stop"]["script"]==item["script"],"left the selected task")
            counts[reason]+=1
            steps+=r["instructions"]
            active+=int(r["instructions"]>0)
        require(path.read_bytes()==raw and read(save,16<<20)==raw and read(source,16<<20)==program,
                "input changed during cursor check")
    return dict(profile=profile,tasks=len(tasks),nonempty_paths=active,isolated_steps=steps,
                outcomes=dict(sorted(counts.items())),world_loaded=False,scheduler_advanced=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",type=Path)
    parser.add_argument("profile",choices=("bw120","ci"))
    parser.add_argument("source",type=Path)
    parser.add_argument("save",type=Path)
    args=parser.parse_args()
    print(json.dumps(verify(**vars(args))))
