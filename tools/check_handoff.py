"""Synthetic CHL 8 controls for task argument lifetime and queue order."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools import building_probe, handoff_probe as handoff
from tools.check_level import level_bytes
from tools.check_schedule import horizontal
from tools.check_world import editor,landscape
from tools.property_probe import bits
from tools.start_events import require
from tools.town_probe import read_rows
from tools.world_probe import run


def snapshot(data,tasks,count,*,gate=12,name=b"slot",live=0,highest=None,pending=False):
    # Entirely generated. The CHL 8 save replaces the initializer table.
    init=words(2,2,0)+b"slot\0"+words(2,0)+b"gate\0"
    require(data.endswith(init),"unexpected test program")
    stack=words(1,1,0,2,bits(.5)) if pending else words(0,0,0)
    return (data[:-len(init)]+stack+words(3,2,0)+b"Null variable\0"+words(4,gate)+b"gate\0"+
            words(2,0)+name+b"\0"+words(live,25,0,tasks if highest is None else highest,tasks,count))


def check(engine,root):
    level=root/"nivel cu localități.txt"
    camera=root/"privire.edt"
    ground=root/"teren.lnd"
    save=root/"stare de test.sav"
    level.write_bytes(level_bytes("ci"))
    camera.write_bytes(editor("ci"))
    ground.write_bytes(landscape())
    flags="--session=0000,dialogue,empty-player,no-import,waits"
    cases=[]

    def execute(raw,stop=None):
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,ground,flags,status=3 if stop else 0)
        actual=state["stop"]["reason"] if state["stop"] else None
        require(actual==stop and state["completed"]==(stop is None) and not state["clock_advanced"],
                f"expected {stop}, observed {actual}")
        cases.append(state)
        return state

    def inspect(raw,image,cause=None):
        save.write_bytes(image)
        cmd=[engine,"inspect-save","ci",save]
        p=subprocess.run(cmd,input=raw,capture_output=True,timeout=6)
        if cause:
            require(p.returncode==2 and not p.stdout and cause.encode() in p.stderr,
                    f"unexpected save diagnostic for {cause}")
            cases.append(cause)
        else:
            require(p.returncode==0,"read failed")
            state=json.loads(p.stdout)
            require(state["state_roundtrip"] and state["globals"]==3 and not state["executed"] and
                    not state["tasks"],"guard state")
            rebuilt=subprocess.run([engine,"rebuild-save","ci",save],input=raw,timeout=6,
                                   stdout=subprocess.PIPE,check=True)
            require(rebuilt.stdout==image,"reconstruction differs")
            cases.append(state)
        require(save.read_bytes()==image,"input was modified")

    towns=list(read_rows("ci",level).items())
    for reverse in (False,True):
        ids,rows=zip(*(towns[::-1] if reverse else towns))
        for followers,total,join in [(0,408,None),(5,563,None),(7,625,None),(5,595,1),(5,581,0)]:
            data=handoff.source(rows,followers,join)
            events=[(t,v//10,horizontal(v)) for t,row in handoff.batches(followers,join).items()
                    for v in row if v]
            handoff.check_state(execute(data),list(ids),events,followers,total,join)
            inspect(data,snapshot(data,8+followers+(join is not None),total))

    for options,cause in [
            (dict(gate=0),"saved_global_name"),(dict(name=b"wrong"),"saved_globals"),
            (dict(live=1),"paired_globals_tasks"),(dict(highest=13),"highest_task"),
            (dict(pending=True),"stack_count")]:
        inspect(data,snapshot(data,14,581,**options),cause)
    # First child must receive a real town. Replacing the input with a
    # marker, a scalar or a null lookup must fail before starting it.
    target=words(24,2,1,8)
    pos=data.index(target)
    require(data[pos-20:pos-4]==words(2,2,7,bits(2.)),"missing producer")
    for value in (words(2,2,7,bits(1.)),words(2,1,2,bits(2.))):
        state=execute(data[:pos-20]+value+data[pos-4:],"start_town_required")
        require(state["async_starts"]==[2,3,5,6,7] and state["queued_tasks"]==4 and
                len(state["stack"])==1,"argument consumed on error")
    execute(handoff.source([(1.,1.),rows[1]],0),"start_town_required")
    execute(handoff.source(rows,8),"start_scope")
    for old,new,cause in [
            (target,words(24,2,1,4),"child_target"),
            (target,words(24,2,1,5),"child_target"),
            (target,words(24,2,1,9),"start_target"),
            (words(24,2,1,10),words(24,2,1,9),"child_target"),
            (words(24,1,1,14),words(24,1,1,4),"child_target"),
            (words(24,1,1,14),words(24,1,1,8),"child_target")]:
        require(data.count(old)==1,"ambiguous test instruction")
        execute(data.replace(old,new,1),cause)
    bind=words(3,2,2,2)
    where=data.index(bind,data.index(words(24,1,1,14)))
    where=data.index(bind,where+len(bind))
    execute(data[:where]+words(3,2,2,1)+data[where+16:],"start_parameter_slot")
    # Interrupt the existing sibling while the root is blocked. Inspect
    # the queue without claiming either call has completed.
    final_signal=data.index(words(2,1,2,bits(543.)))
    query=words(5,1,0,18)
    position=data.index(query,final_signal)
    stopped=execute(data[:position]+words(5,1,0,291)+data[position+16:],"unbound_sys")
    require(stopped["root_waiting_for"]==14 and stopped["active_task"]==4 and
            stopped["dispatch_update"]==6 and stopped["queued_tasks"]==10 and
            stopped["stop"]["operand"]==291 and stopped["calls"]==2,"lost suspended root")
    for reverse in (False,True):
        points=building_probe.samples(level,reverse)
        data,n=building_probe.program(points)
        state=execute(data)
        centers=[bits(704.25),bits(1390.25)][::(-1 if reverse else 1)]
        require(state["instructions"]==n+2 and state["valid_reads"]==[1]*6 and
                state["x_words"]==[centers[k-1] for turn in range(3)
                                    for k in building_probe.order(2,turn)],"building identity changed")
    execute(building_probe.program([points[0],(1.,0.,1.)])[0],"unverified_abode_extent")
    execute(building_probe.program([points[0],(704.25,161.,686.5)])[0],"unverified_abode_height")
    # A second write to the same slot was never observed.
    execute(data.replace(words(2,1,7,bits(2.)),words(2,1,7,bits(1.)),1),"reference_marker_required")
    return dict(profile="ci",probes=len(cases),sha256=sha256(json.dumps(
        cases,sort_keys=True,separators=(",",":")).encode()).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",type=Path)
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(check(parser.parse_args().engine.resolve(),Path(work))))
