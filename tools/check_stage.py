"""Generated CHL 8 requests, compound saves and nested cooperative tasks."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools import request_probe,schedule_probe,radius_probe
from tools.check_level import level_bytes
from tools.check_schedule import horizontal
from tools.check_world import editor,landscape
from tools.property_probe import bits
from tools.start_events import require
from tools.world_probe import run


def replace_word(data,pos,value):
    return data[:pos]+words(value)+data[pos+4:]


def example(first=(),second=(),stage=13):
    """Make independent numeric tables, without a real profile or source file."""
    payload=bytearray(5978+4*(len(first)+len(second)))
    def put(pos,*values):
        payload[pos:pos+len(values)*4]=words(*values)
    put(0,50)
    put(41,7)
    pos=87
    for table in (0,1):
        put(pos,40)
        pos+=4
        key=0
        for index in range(40):
            count=2 if not table and index<18 else 1
            put(pos,index%2,index if table else bits(.25),0,0,count)
            pos+=20
            for _ in range(count):
                put(pos,0,0,0 if table else key)
                pos+=12
                key+=1
    put(pos,337)
    put(4619,44)
    put(5211,len(first),*first,len(second),*second,1,0,0,stage,19)
    put(len(payload)-723,bits(.5))
    put(len(payload)-709,bits(.25))
    put(len(payload)-661,1,0,1,240,240,240)
    put(len(payload)-4,bits(.75))
    return bytes(payload)


def check(engine,root):
    level=root/"nivel inițial.txt"
    camera=root/"privire.edt"
    ground=root/"teren.lnd"
    save=root/"copie sigură.sav"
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

    def cli(data,action,*args,cause=None,profile="ci"):
        proc=subprocess.run([engine,action,profile,*args],input=data,timeout=6,capture_output=True)
        if cause:
            require(proc.returncode==2 and not proc.stdout and cause.encode() in proc.stderr,
                    f"missing {cause} for {action}")
            cases.append(cause)
        else:
            require(proc.returncode==0,f"{action} failed")
            cases.append(sha256(proc.stdout).hexdigest())
            return proc.stdout
    for first,second,stage in [((),(),0),((4,),(),12),((3,1,5,4),(22,21,14),13)]:
        raw=example(first,second,stage)
        state=json.loads(cli(raw,"inspect-companion"))
        require(state==dict(profile="ci",executed=False,world_loaded=False,stage=stage,
                elapsed=19,active_rows=20,nonzero_rows=40,tail_flags=[1,0,1],
                action_lists=[list(first),list(second)],
                property_bits={"1":bits(.75),"32":bits(.5),"35":bits(.25)}),"misread companion")
    raw=example()
    cli(raw,"inspect-companion",profile="bw120",cause="companion_profile")
    for damaged,cause in [
            (raw[:-1],"size"),(raw+b"extra","size"),(raw+bytes(4),"extent"),
            (replace_word(raw,0,51),"version"),(replace_word(raw,41,0),"name_units"),
            (replace_word(raw,87,41),"rows"),(replace_word(raw,91,2),"flag"),
            (replace_word(raw,95,0x7f800000),"row_value"),(replace_word(raw,107,0xffffffff),"children"),
            (replace_word(raw,131,0),"duplicate"),(replace_word(raw,1595,1),"index"),
            (replace_word(raw,2871,0),"section"),(replace_word(raw,5211,5),"actions"),
            (example((3,3)),"action"),(example((),(0,)),"action"),
            (example(stage=9),"stage"),(replace_word(raw,5317,3),"tail"),
            (replace_word(raw,5329,0),"suffix"),(replace_word(raw,5974,0x7fc00000),"scalar")]:
        cli(damaged,"inspect-companion",cause="companion_"+cause)

    # A permutation keeps the two groups interleaved. The grouping and
    # per-group order must survive without importing a slot into the scene.
    actions=tuple((g,i,1,1.) for g,i in ((1,21),(0,3),(0,1),(1,22),(0,5),(1,14),(0,4)))
    fields=((35,0.),(4,0.),(1,1.),(32,1.))
    def request(**options):
        inputs=dict(assign=True,late=True,setting=True,stage=13)
        inputs.update(options)
        return request_probe.program("ci",**inputs)[0]
    for released in (False,True):
        ticks=10 if released else 5
        raw=request(actions=actions,properties=fields,plain_key=True,release=released,ticks=ticks)
        state=execute(raw)
        require(state["fallback_stage"]==13 and state["stage_tail_flags"]==[1]*3 and
                state["action_lists"]==[[3,1,5,4],[21,22,14]] and
                state["plain_key20"]==bits(1.) and state["fallback_lookups"]==[1]*ticks and
                state["key20_reads"]==[bits(1.)+27*i*released for i in range(ticks)] and
                state["stage_writes"]==[[k,bits(v)] for k,v in fields] and
                state["stage_reads"]==[[k,bits(v)-(1302*i if released and k==32 else 0)]
                                       for i in range(ticks) for k,v in fields] and
                state.get("released_handle",0)==int(released),"control readings")
        if released:
            require(state["external_dispatch_replayed"] is False,"unexpected host replay")
    require(execute(request(stage=12))["fallback_stage"]==12,"changed stage")
    for options,cause in [
            (dict(setting=False),"stage_context"),(dict(assign=False,setting=False),"stage_context"),
            (dict(stage=0),"stage_unverified"),(dict(stage=99),"stage_unverified"),
            (dict(stage=12,actions=actions),"action_context"),
            (dict(actions=((0,1,1,.5),)),"action_value"),
            (dict(actions=((0,1,0,1.),)),"action_value"),
            (dict(actions=((2,1,1,1.),)),"action_unverified"),
            (dict(actions=actions[:2]*2),"action_unverified"),
            (dict(actions=actions,properties=((4,1.),)),"stage_value"),
            (dict(actions=actions,properties=((1,.5),)),"stage_value"),
            (dict(release=True),"release_context"),
            (dict(actions=actions,properties=((35,1.),)+fields[1:],plain_key=True,release=True),
             "release_settings"),
            (dict(actions=actions,properties=fields,plain_key=True,release=True,ticks=11),
             "fallback_age_unverified")]:
        execute(request(**options),cause)

    # A short completed CHL 8 program with an invented pending float stack.
    # No live task, object binding or proprietary file is required.
    data,n=request_probe.program("ci",assign=True,late=True,setting=True,stage=12)
    prefix=data[:-41]
    suffix=(words(2,2,0)+b"Null variable\0"+words(4,1)+b"result\0"+
            words(0,42,0,1,1,n+7))
    for count in (1,7):
        values=b"".join(words(2,bits(.25+i)) for i in range(count))
        image=prefix+words(count,count,0)+values+suffix
        save.write_bytes(image)
        state=json.loads(cli(data,"inspect-save",save))
        require(state["pending_global_floats"]==count and state["state_roundtrip"] and
                not state["executed"] and not state["tasks"],"wrong global stack")
        require(cli(data,"rebuild-save",save)==image and save.read_bytes()==image,"changed stack")
        cli(data,"probe-task","1",save,cause="stack_count")
    for head,cause in [(words(8,8,0),"stack_count"),(words(7,7,1),"stack_history"),
                       (words(7,6,0),"stack_count"),(words(7,7,0,4),"stack_type")]:
        save.write_bytes(prefix+head+values+suffix)
        cli(data,"inspect-save",save,cause=cause)
    for gated,call,overlap,total in [(False,False,False,324),(True,False,False,293),
                                     (True,True,False,325),(True,True,True,353)]:
        data,_=schedule_probe.program("ci",delay=True,gated=gated,call=call,spawn=3,overlap=overlap)
        state=execute(data)
        batches=schedule_probe.child_signals(gated,call,overlap)
        schedule_probe.compare(state,[(t,v//10,horizontal(v)) for t,row in batches.items()
                                      for v in row if v],total)
        require(not state["queued_tasks"] and state["async_starts"]==[2,3]+
                [i+int(call) for i in (4,5,6)],"child still running or started out of order")
    execute(schedule_probe.program("ci",delay=True,spawn=4)[0],"start_scope")
    points=radius_probe.isolated(level)
    for mode in (0,1,2):
        state=execute(radius_probe.program("ci",points,mode,read_x=bool(mode))[0])
        require(state["nearby_abode_rows"]==[1,2]*3+[0]*6,"radius order")
        if mode:
            require(state["x_words"]==[bits(x) for x,_ in points]*3+[0]*6,"abode X")
        else:
            require(state["valid_reads"]==[1]*6+[0]*6,"validity by radius")
    execute(radius_probe.program("ci",[(706.25,686.50)])[0],"search_boundary")
    def scenery(x,kind):
        return f'CREATE_MOBILE_STATIC("{x},512.0", {kind}, 0, 0, 0, 0, 1)\r\n'.encode()
    base=level.read_bytes()
    center=b'CREATE_TOWN_CENTRE(7, "900.0,700.0", "SAMPLE", -20, 0, 0)\r\n'
    level.write_bytes(base+center)
    centers=radius_probe.isolated(level,0)
    for mode in (0,1):
        state=execute(radius_probe.program("ci",centers,mode,kind=0,read_x=True)[0])
        require(state["abode_towns"]==[7,7,0]*3 and
                state["x_words"]==[bits(x) for x,_ in centers]*3,"point lookup")
    execute(radius_probe.program("ci",[(904.,700.)],kind=0)[0],"unverified_abode_extent")
    level.write_bytes(base+center*2)
    execute(radius_probe.program("ci",centers,kind=0)[0],"ambiguous_abode")
    projection=execute(radius_probe.program("ci",centers,kind=0,read_x=True)[0])
    require(projection["x_words"]==[bits(x) for x,_ in centers]*3,"coincident X")
    level.write_bytes(base)
    for array in (False,True):
        raw,n=schedule_probe.scalars("ci",array,reset=True)
        state=execute(raw)
        require(state["instructions"]==n+1==467 and state["x_words"]==
                [horizontal((11*i)%19 if i%2 else 0) for i in range(19)],"reset through reference")
        changed=raw.replace(words(2,1,2,0,140),words(2,1,2,bits(.5),140),1)
        require(raw!=changed,"missing zero immediate")
        execute(changed,"reference_scalar_required")
    for kind in (30,34):
        raw=radius_probe.program("ci",[(512.,512.)],kind=kind,read_x=True)[0]
        execute(raw,"near_static_scope")
        level.write_bytes(base+scenery(512.,kind)+scenery(535.,kind)+scenery(512.,64-kind))
        state=execute(raw)
        # Truncation to 16.16 after dividing 512 by 10 falls one binary32
        # step below the original center. 535 divides exactly.
        require(state["nearby_mobile_rows"]==[1,1,1,0,2] and
                state["x_words"]==[bits(511.999969482421875)]*3+[0,bits(535.)],
                "nearby scenery or subtype")
        level.write_bytes(base+scenery(512.,kind)+scenery(515.,kind))
        execute(raw,"ambiguous_nearby")
        level.write_bytes(base)
    return dict(profile="ci",probes=len(cases),sha256=sha256(json.dumps(cases,sort_keys=True).encode()).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",type=Path)
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(check(parser.parse_args().engine.resolve(),Path(work))))
