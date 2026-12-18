"""Generate and resume an expansion profile without an installation or game data."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools import request_probe,help_probe
from tools.check_level import level_bytes
from tools.check_world import editor,landscape,world
from tools.property_probe import bits
from tools.start_events import require
from tools.world_probe import run


def check(engine,root):
    level=root/"nivel inițial.txt"
    camera=root/"privire.edt"
    ground=root/"teren.lnd"
    scene=root/"lume.sav"
    save=root/"script de reluat.sav"
    level.write_bytes(level_bytes("ci"))
    camera.write_bytes(editor("ci"))
    ground.write_bytes(landscape())
    flags="--session=0000,dialogue,empty-player,no-import,waits"
    results=[]

    def execute(raw,stop=None):
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,ground,flags,status=3 if stop else 0)
        require(not state["clock_advanced"] and (state["stop"]["reason"] if state["stop"] else None)==stop,
                "unexpected stop or clock")
        results.append(state)
        return state

    for variant in range(7):
        assign=int(variant not in (0,2))
        setting=variant>=5
        raw,n=request_probe.program("ci",variant in (2,3,6),assign,late=variant>=4,setting=setting)
        state=execute(raw)
        require(state["object_globals"]==[[1,1]] and state["fallback_handle"]==1 and
                state["assigned_handle"]==assign and state["fallback_lookups"]==[assign]*5 and
                state["valid_reads"]==[0,0]+[1,assign]*5 and state["instructions"]==n+7,
                "creation and assignment must be independent")
        if setting:
            require(state["discarded_key20"] and state["written_key20"]==bits(1.) and
                    state["key20_reads"]==[bits(1.)]*5,"unexpected property")
    execute(raw.replace(words(30,0,0,1,41),words(30,0,0,2,41)),"duplicate_sequence")
    execute(raw.replace(words(2,1,2,bits(1.),44),words(2,1,2,bits(.5),44)),"fallback_value")
    execute(raw.replace(words(3,1,1,0,43),words(3,1,2,0,43)),"fallback_initial_required")
    execute(request_probe.program("ci",ticks=6)[0],"fallback_age_unverified")

    def inspect(image,cause=None):
        scene.write_bytes(image)
        p=subprocess.run([engine,"inspect-scene","ci",level,scene],input=b"",capture_output=True,timeout=6)
        require(scene.read_bytes()==image,"modified original")
        if cause:
            require(p.returncode==2 and not p.stdout and cause.encode() in p.stderr,"unexpected error")
            results.append(cause)
            return
        require(p.returncode==0,"inspection failed")
        state=json.loads(p.stdout)
        require(not state["world_loaded"] and not state["executed"],"inspection scope")
        results.append(state)
        return state["help_enabled"]

    base=world("ci")
    tag=words(0xff7fffff,3,1,1,2,1)
    def image(value):
        return base+bytes(32)+tag+words(value,0,0,0,1024)+bytes(97336-20)

    for value in (0,1):
        fresh,n=help_probe.program("ci",value)
        desired=[value,1-value,value]
        state=execute(fresh)
        require(state["help_commands"]==desired and state["help_reads"]==[x for x in desired for _ in range(2)]
                and state["instructions"]==n+3,"switch order")
        require(inspect(image(value))==value,"wrong saved switch")
        data,n=help_probe.program("ci",value,restart=True)
        # One suspended script, no variables or references to host objects.
        snapshot=(data[:-17]+words(0,0,0,1,2,0)+b"slot\0"+words(1,0,1,23,0,0,0,1,43,1,1)+
                  bytes([0,0,255,255])+words(0,0,0,1,n-2,42,0,1,1,178))
        save.write_bytes(snapshot)
        model=run(engine,"ci",data,"probe-world","1",level,scene,save)
        require(model["wake_updates"]==139 and model["restored_help"]==value and
                model["instructions"]==561 and model["snapshot_instructions"]==178 and
                model["help_reads"]==[value] and not model["help_commands"] and
                scene.read_bytes()==image(value) and save.read_bytes()==snapshot,"invalid resume")
        results.append(model)
    require(inspect(base) is None and inspect(image(0)[:-1]) is None,"missing record must remain unknown")
    stopped=run(engine,"ci",data,"probe-world","1",level,scene,save,status=3)
    require(stopped["stop"]["reason"]=="help_initial_required","invented help state")
    results.append(stopped)
    inspect(image(0).replace(tag,tag*2),"help_record")
    inspect(image(2),"help_value")
    return dict(profile="ci",probes=len(results),sha256=sha256(json.dumps(results,sort_keys=True).encode()).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",type=Path)
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(check(parser.parse_args().engine.resolve(),Path(work))))
