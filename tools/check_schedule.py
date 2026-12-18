"""Offline scheduler regression checks with original synthetic data only."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools import bindings_probe, schedule_probe
from tools.check_level import level_bytes
from tools.check_world import editor, landscape, world
from tools.property_probe import bits
from tools.start_events import require
from tools.world_probe import run


def horizontal(n):
    def f32(x):
        return struct.unpack("<f",struct.pack("<f",x))[0]
    return bits(int(f32((500.+n)*f32(6553.6)))*10./65536.)


def check(engine,root):
    level=root/"nivel cu spații.txt"
    camera=root/"privire.edt"
    ground=root/"teren.lnd"
    scene=root/"lume.sav"
    save=root/"stare copiată.sav"
    flags="--session=0000,dialogue"
    level.write_bytes(level_bytes("ci"))
    camera.write_bytes(editor("ci"))
    ground.write_bytes(landscape())
    scene.write_bytes(world("ci"))
    checks=[]

    def execute(raw,action="probe-level",args=None,stop=None):
        args=args or ("auto",level,flags+",waits")
        state=run(engine,"ci",raw,action,*args,status=3 if stop else 0)
        require(not state["clock_advanced"] and (state["stop"]["reason"] if state["stop"] else None)==stop,
                "unexpected stop or clock")
        checks.append(state)
        return state

    def rejection(raw,image,cause):
        save.write_bytes(image)
        p=subprocess.run([engine,"inspect-save","ci",save],input=raw,timeout=5,capture_output=True)
        require(p.returncode==2 and not p.stdout and cause.encode() in p.stderr and save.read_bytes()==image,
                "unexpected snapshot rejection")
        checks.append(cause)

    for delay,long,gated,call,count,last in [
            (False,False,False,False,233,7),(True,False,False,False,231,7),
            (True,True,False,False,575,92),(True,False,True,False,200,7),(True,False,True,True,232,9)]:
        data,_=schedule_probe.program("ci",long,delay,gated=gated,call=call)
        state=execute(data)
        expected=[(k,v//10,horizontal(v)) for k,values in schedule_probe.signals(long,gated,call).items()
                  for v in values if v]
        schedule_probe.compare(state,expected,count)
        require(state["wait_updates"]==[88 if long else 3-int(delay)] and
                state["guard_retries"]==4*int(gated) and state["async_starts"]==[2,3] and
                state["dispatch_update"]==last and not state["queued_tasks"] and
                state.get("valid_reads",[])==([0,0,0,0,1] if gated else []),"queue state")
    args=("auto",level,camera,ground,flags+",empty-player,no-import")
    execute(data,"probe-scene",args,stop="scheduler_required")
    direct=execute(data,"probe-scene",(*args[:-1],args[-1]+",waits"))
    require(direct["x_dispatch"]==state["x_dispatch"] and direct["instructions"]==232,"scene contract")
    execute(data.replace(words(2,1,2,bits(.3)),words(2,1,2,bits(.4)),1),stop="wait_duration")
    execute(data.replace(words(21,1,2,0),words(21,1,2,1),1),stop="wait_sequence")
    unmeasured=schedule_probe.program("ci",True)[0]
    execute(unmeasured,stop="wait_duration")
    raw7=schedule_probe.program("bw120")[0]
    level.write_bytes(level_bytes("bw120"))
    result=run(engine,"bw120",raw7,"probe-level","auto",level,flags+",waits",status=3)
    require(result["stop"]["reason"]=="wait_context","CHL 7 must stay distinct")
    checks.append(result)
    level.write_bytes(level_bytes("ci"))

    def variable(kind,value,name):
        return words(kind,value)+name+b"\0"
    tail=variable(2,0,b"slot")
    image=data[:-30]+words(0,0,0,3)+variable(2,0,b"Null variable")+variable(4,3,b"gate")+tail
    footer=words(0,42,0,4,4,232)
    save.write_bytes(image+footer)
    rebuilt=subprocess.run([engine,"rebuild-save","ci",save],input=data,timeout=5,capture_output=True,check=True)
    require(rebuilt.stdout==image+footer==save.read_bytes(),"extra reserved slot lost")
    checks.append("quiescent")
    rejection(data,image.replace(b"slot",b"fake")+footer,"saved_globals")
    rejection(data,image.replace(b"gate\0"+tail,b"mark\0"+tail)+footer,"saved_global_name")
    rejection(data,image+words(1)+footer[4:],"paired_globals_tasks")

    raw,_=schedule_probe.program("ci",True,True)
    def pending(ticks=42,timer=43):
        return (raw[:-17]+words(0,0,0,1)+tail+words(1,0,2,99,0,0,0,1,timer,2,1)+
                bytes([0,0,255,255])+words(0,81,83,1,129,ticks,0,3,3,350))
    save.write_bytes(pending())
    restored=execute(raw,"probe-world",("2",level,scene,save))
    schedule_probe.compare(restored,[(49,2,horizontal(21)),(50,2,horizontal(22))],225)
    require(restored["wake_updates"]==49 and restored["snapshot_instructions"]+225==575 and
            save.read_bytes()==pending(),"cold resume")
    for image in (pending(timer=44),pending(ticks=91,timer=92)):
        save.write_bytes(image)
        execute(raw,"probe-world",("2",level,scene,save),stop="wake_duration")
        require(save.read_bytes()==image,"modified original")

    timers=bindings_probe.program("ci",timers=True)[0]
    state=execute(timers,"probe-scene",args)
    require(state["instructions"]==101 and state["timer_reads"]==[0]*6+[0,bits(.1)]*3 and
            state["valid_reads"]==[1]*6 and state["object_globals"]==[[1,2],[2,3],[3,1]],"timer offsets")
    execute(timers.replace(words(2,1,2,0,7),words(2,1,2,bits(1.),7),1),
            "probe-scene",args,stop="unsupported_duration")
    for array in (False,True):
        raw,_=schedule_probe.scalars("ci",array)
        state=execute(raw)
        require(state["instructions"]==407 and state["x_words"]==[horizontal((11*i)%19) for i in range(19)],
                "permuted readback")
    for offset in (-1.,1.5,19.,float("nan")):
        execute(raw.replace(words(2,1,2,0,3),words(2,1,2,bits(offset),3),1),stop="reference_index")
    execute(raw.replace(b"LHVMA",b"other"),stop="reference_index")
    execute(raw.replace(words(2,1,7,bits(2.)),words(2,1,7,bits(3.)),1),stop="reference_index")
    execute(raw.replace(words(2,1,1,0,7),words(2,1,1,19,7),1),stop="reference_scalar_required")
    loop,_=schedule_probe.loop("ci")
    state=execute(loop)
    schedule_probe.compare(state,[(20,1,horizontal(i)) for i in range(18)],719)
    require(state["loop_updates"]==18 and state["handler_steps"]==37,"nested handler accounting")
    execute(loop.replace(words(27,1,1,0,33),words(27,1,1,1,33)),stop="handler_context")
    execute(loop.replace(words(20,1,1,7),words(20,1,1,8)),stop="loop_jump")
    execute(loop.replace(words(2,1,2,bits(1.)),words(2,1,2,bits(2.)),1),stop="loop_scalar_required")
    return dict(probes=len(checks),sha256=sha256(json.dumps(checks,sort_keys=True).encode()).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",type=Path)
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(check(parser.parse_args().engine.resolve(),Path(work))))
