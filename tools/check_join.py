"""Portable queue checks. No installed game, graphical host or Wine required."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import PROFILES,words
from tools.check_level import level_bytes
from tools.check_schedule import horizontal
from tools.join_probe import control,expected
from tools.property_probe import bits
from tools.schedule_probe import compare
from tools.start_events import require
from tools.world_probe import run


def check(engine,root,profile):
    version,_,query,_,_=PROFILES[profile]
    plain=version-7
    level=root/"nivel cu două apeluri.txt"
    level.write_bytes(level_bytes(profile))
    cases=[]
    def execute(raw,stop=None):
        state=run(engine,profile,raw,"probe-level","auto",level,"--session=0000,dialogue,waits",
                  status=3 if stop else 0)
        actual=state["stop"]["reason"] if state["stop"] else None
        require(actual==stop and not state["clock_advanced"],f"expected {stop}, observed {actual}")
        cases.append(state)
        return state
    for nested in (True,False):
        raw=control(profile,nested)
        state=execute(raw)
        events=[(t,i,horizontal(v)) for t,i,v in expected(nested)]
        compare(state,events,504 if nested else 196)
        require(state["calls"]==(8 if nested else 2) and state["dispatch_update"]==6 and
                state["async_starts"]==([3,2] if nested else [2,3]) and
                not state["blocked_calls"] and not state["queued_tasks"] and
                "root_waiting_for" not in state,"lost or stalled caller")
    def replace(old,new):
        before,after=words(*old),words(*new)
        require(before in raw and len(after)==len(before),"bad mutation")
        return raw.replace(before,after,1)
    for bad in ((2,plain,1,7),(2,plain,2,0x7f800000),(2,plain,2,0xff800000),
                (2,plain,2,0x7fc00000),(2,plain,4,0)):
        result=execute(replace((2,plain,2,bits(511.)),bad),"call_arguments")
        require(result["stack"]==[[4,1],list(bad[2:]),[2,bits(512.)]] and result["calls"]==0 and
                result["queued_tasks"]==2,"failed transfer consumed a value")
    for slot in (1,2,3):
        result=execute(replace((3,plain+1,2,slot),(3,plain+1,2,1+slot%3)),"call_parameter_slot")
        require(result["calls"]==0 and len(result["stack"])==3,"wrong slot consumed a value")
    # Replace the final argument with a POP. Both missing values must be noticed.
    pos=raw.index(words(24,plain,1,4))-20
    state=execute(raw[:pos]+words(3,plain,2,0)+raw[pos+16:],"call_arity")
    require(state["stack"]==[[4,1]] and not state["calls"],"wrong arity consumed a value")
    execute(replace((24,plain,1,4),(24,plain,1,1)),"child_target")
    # An unbound SYS in the first child may not release either waiting parent.
    pos=raw.index(words(5,plain,0,query),raw.index(words(3,plain+1,2,3)))
    state=execute(raw[:pos]+words(5,plain,0,291)+raw[pos+16:],"unbound_sys")
    require(state["blocked_calls"]==[[1,4],[2,5]] and state["root_waiting_for"]==4 and
            state["active_task"]==4 and state["queued_tasks"]==2 and
            state["dispatch_update"]==2 and state["calls"]==2,"pending callers lost")
    return dict(profile=profile,probes=len(cases),sha256=sha256(json.dumps(
        cases,sort_keys=True,separators=(",",":")).encode()).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",type=Path)
    engine=parser.parse_args().engine.resolve()
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps([check(engine,Path(work),p) for p in PROFILES]))
