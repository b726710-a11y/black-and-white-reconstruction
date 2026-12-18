"""Independent scene controls using explicit local camera exclusion files."""
import argparse
import json
import re
import struct
import subprocess
import tempfile
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import autorun,words
from tools.start_events import require


def program(profile,names):
    require(profile=="bw120" and 1<=len(names)<=4,"zone control scope")
    code=[]
    data=bytearray(b"probe\0")
    def emit(op,kind,value=0,mode=0):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    for name in names:
        require(re.fullmatch(r"[a-zA-Z0-9_]{1,63}\.[eE][xX][cC]",name),"invalid zone name")
        emit(25,1,0,1)
        emit(2,1,len(data))
        emit(5,0,142)
        data+=name.encode("ascii")+b"\0"
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=words(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    return autorun(7,b"".join(code))[:-4]+words(len(data))+data,len(code)+len(names)-1


def verify(engine,level,editor,terrain,observed,first,second,requested):
    from tools.bookmark_probe import checked_slot
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames,parse
    from tools.world_probe import run
    profile="bw120"
    args=("auto",level,editor,terrain)
    flags="--session=0000,dialogue"
    paths=[first,second]
    require(first.name.lower()==requested.lower(),"requested first zone must match explicit input")
    names=[requested,second.name]
    samples=[]
    with tempfile.TemporaryDirectory() as work:
        for i,path in enumerate(paths):
            base=observed/("zone22" if i==0 else "zone23")/profile
            data,count=program(profile,names[:i+1])
            with (base/"first.log").open("rb") as stream:
                start,frames=parse_frames(stream,profile)
            expected={2:[("POP",6)]}
            if i:
                expected[3]=[("POP",7+len(requested))]
            require(frames==expected,"zone offsets or timing differ")
            with path.open("rb") as stream:
                zone=stream.read(12373)
            require(120<=len(zone)<=12372,"zone byte budget")
            points=struct.unpack_from("<I",zone,72)[0]
            require(len(zone)==84+points*12,"zone size")
            state=words(1,1)+zone[56:-8]
            values=list(struct.unpack("<%dI"%(len(state)//4),state))
            initial=run(engine,profile,data,"probe-zone",*args,*paths[:i+1],flags)
            require(initial["instructions"]==count and initial["zone_words"]==values and
                    initial["zone_counts"]==[s["points"] for s in samples]+[points]
                    and not initial["zone_restored"],"initial zone command differs")
            total=0
            for label in (("first","second") if i else ("first",)):
                event=start
                if label=="second":
                    with (base/"second.log").open("rb") as stream:
                        event=parse(stream,profile,resume=True)
                    require(event["resumed"] and event["closed"] and
                            event["save_updates"]==event["exit_updates"]==[event["updates"]]
                            and event["_identity"]==start["_identity"],"resumed profile mismatch")
                total+=event["updates"]
                snap=snapshot(profile,base,engine,data,label)
                require(snap["state_roundtrip"] and snap["program_prefix_matched"] and
                        snap["instructions"]==count and snap["ticks"]==total and
                        not snap["tasks"] and snap["highest_task"]==1,"script exit mismatch")
                raw=checked_slot(base,label)
                require(raw.count(words(1)+state+words(0,40))==1,"zone missing from world copy")
                copy=Path(work)/"copy.sav"
                copy.write_bytes(raw)
                proc=subprocess.run([engine,"inspect-scene",profile,level,copy],input=b"",
                                    capture_output=True,check=True,timeout=8)
                recovered=json.loads(proc.stdout)
                require(recovered["profile"]==profile and not recovered["executed"] and
                        not recovered["world_loaded"] and not recovered["mobile_checked"] and
                        recovered["zone_words"]==values and copy.read_bytes()==raw,
                        "reader did not independently recover all zone words")
            samples.append(dict(points=points,instructions=count,ticks=total,
                                first_ticks=start["updates"],cold_restart=bool(i)))
    return dict(profile=profile,host="Wine",native="probe-zone",cases=samples,world_loaded=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","editor","terrain","observed","first","second"):
        parser.add_argument(name,type=Path)
    parser.add_argument("requested",help="spelling of the first filename used in the test program")
    print(json.dumps(verify(**vars(parser.parse_args()))))
