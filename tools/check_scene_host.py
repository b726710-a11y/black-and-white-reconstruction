"""Verify isolated scene probes against closed private test copies."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools import day_probe,flock_probe,resident_probe
from tools.bookmark_probe import checked_slot
from tools.property_probe import bits,snapshot
from tools.start_events import parse_frames,parse,require
from tools.world_probe import run


def inspect(engine,level,raw):
    with tempfile.TemporaryDirectory() as work:
        path=Path(work)/"slot.sav"
        path.write_bytes(raw)
        proc=subprocess.run([engine,"inspect-scene","bw120",level,path],input=b"",
                            capture_output=True,check=True,timeout=8)
        report=json.loads(proc.stdout)
        require(not report["executed"] and report["profile"]=="bw120" and not report["world_loaded"]
                and not report["mobile_checked"] and path.read_bytes()==raw,"inspection scope mismatch")
        return report


def group(states,alternate,frames,reader):
    events=[]
    commands=[]
    expected=[]
    for i,inner in enumerate((2,1,1) if alternate else (1,2,2)):
        x,z=614.25+i*45,745.5+i*30
        events.extend([("POP",bits(z)),("POP",bits(18.75)),("POP",bits(x)),("PUSH",i+1,4),
                       ("POP",0),("POP",bits(inner+2)),("POP",bits(inner)),("POP",i+1)])
        commands.append([i+1,inner,inner+2,0])
        def unit(v):
            return int(struct.unpack("<f",struct.pack("<f",v/10*65536))[0])
        expected.append([unit(x),unit(z),bits(18.75),inner,inner+2,0])
    require(frames=={2:events} and reader["flock_commands"]==reader["flock_settings"]==commands,
            "different group control order")
    for state in states:
        require(state["empty_flocks"]==expected[::-1],"group record or setting mismatch")


def properties(states,alternate,frames,reader,*,delayed=False,origins=None):
    tick=3 if delayed else 2
    stream=iter(frames[tick])
    def pop(value):
        require(next(stream,None)==("POP",value),"property argument mismatch")
    for i,kind in enumerate((53,49,52) if delayed else (49,53,52)):
        x,y,z=origins[i] if origins else (540.25+15*i,17.5,655.25 if delayed else 650.75)
        for v in (bits(z),bits(y),bits(x),kind,4):
            pop(v)
        require(next(stream,None)==("PUSH",i+1,4),"resident handle mismatch")
        pop(i+1)
    keys=[[3,16],[3,8],[1,8],[2,8]]
    expected=[]
    initial=[]
    for (i,key),value in zip(keys,(6.,1.,.75,.875) if alternate else (8.,.7,.9,1.)):
        pop(i)
        pop(key)
        pushed=next(stream,None)
        require(pushed and pushed[0]=="PUSH" and pushed[2]==2,"missing initial property")
        initial.append(pushed[1])
        for arg in (bits(value),i,key,i,key):
            pop(arg)
        require(next(stream,None)==("PUSH",bits(value),2),"immediate readback mismatch")
        expected.append([i,key,bits(value)])
    after=[event for i,k,v in expected for event in (("POP",i),("POP",k),("PUSH",v,2))]
    require(next(stream,None) is None and list(frames)==[tick,tick+1] and frames[tick+1]==after,
            "different next-update values")
    require(reader["resident_writes"]==expected and reader["resident_reads"]==expected*2
            and reader["discarded_initial_reads"]==keys,"native property mismatch")
    return initial


def time_of_day(states,alternate,frames,reader):
    writes=reader["day_requests"]
    reads=reader["day_reads"]
    require(len(writes)==7 and len(reads)==10 and reader["day_running"]==int(alternate),
            "different time control count")
    pairs=[e for x,y in zip(writes,reads) for e in (("POP",x),("PUSH",y,2))]
    require(frames=={2:pairs+[("POP",int(alternate)),("PUSH",reads[7],2)],
                     3:[("PUSH",reads[8],2)],4:[("PUSH",reads[9],2)]},"different time readings")
    for state in states:
        require(state["day_running"]==int(alternate),"saved time switch mismatch")
        if not alternate:
            require(state["day_internal"]==reader["day_internal"] and state["day_reading"]==reads[-1],
                    "stopped clock advanced")


def verify(engine,level,editor,terrain,observed):
    args=("auto",level,editor,terrain,"--session=0000,dialogue")
    profile="bw120"
    cases=[]
    initials=[]
    controls=[("flock",24,flock_probe,group),("resident",26,resident_probe,properties),
              ("day",28,day_probe,time_of_day)]
    for name,base,module,validate in controls:
        for alt in (False,True):
            number=base+int(alt)
            folder=observed/(name+str(number))/profile
            data,count=module.program(profile,alt)
            with (folder/"first.log").open("rb") as stream:
                start,frames=parse_frames(stream,profile)
            reader=run(engine,profile,data,"probe-scene",*args)
            require(reader["instructions"]==count,"different native instruction count")
            states=[]
            total=0
            for label in (("first","second") if number in (25,28) else ("first",)):
                event=start
                if label=="second":
                    with (folder/"second.log").open("rb") as stream:
                        event=parse(stream,profile,resume=True)
                    require(event["resumed"] and event["closed"] and
                            event["save_updates"]==event["exit_updates"]==[event["updates"]]
                            and event["_identity"]==start["_identity"],"resumed profile mismatch")
                total+=event["updates"]
                snap=snapshot(profile,folder,engine,data,label)
                require(snap["state_roundtrip"] and snap["program_prefix_matched"] and
                        snap["instructions"]==count and snap["ticks"]==total and not snap["tasks"]
                        and snap["highest_task"]==1,"script exit mismatch")
                states.append(inspect(engine,level,checked_slot(folder,label)))
            initial=validate(states,alt,frames,reader)
            if initial:
                initials.append(initial)
            cases.append(dict(control=name,alternate=alt,first=start["updates"],total=total,
                              instructions=count,closed_copies=len(states)))
    require(initials[0][1]!=initials[1][1],"expected separate scale observations")
    return dict(profile=profile,host="Wine",native="probe-scene",cases=cases,world_loaded=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","editor","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
