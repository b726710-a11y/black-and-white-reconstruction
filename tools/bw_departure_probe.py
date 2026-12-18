"""Cross-check a second BW walk against closed local controls and their full stack logs."""
import argparse
import json
from pathlib import Path
import struct
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.property_probe import snapshot
from tools.resident_motion_probe import compare,inputs,number
from tools.resident_probe import program
from tools.resident_resume_probe import inspect
from tools.start_events import parse_frames,require
from tools.world_probe import run


def case(index,zone=None,script=None):
    if index==552:
        starts,moves=inputs(json.loads(zone.read_bytes()))
        raw=script.read_bytes()
        require(raw[:8]==b"LHVM\x07\0\0\0" and len(raw)<=32*1024*1024,"wrong route input")
        cursor=12
        for _ in range(struct.unpack_from("<I",raw,8)[0]):
            cursor=raw.index(b"\0",cursor)+1
        def scalar(pc):
            op,mode,kind,word,_=struct.unpack_from("<5I",raw,cursor+4+20*pc)
            require((op,mode,kind)==(2,0,2),"expected a literal coordinate or rate")
            return number(word)
        origin=starts[2]
        motion=moves[2]
        samples=set(range(1,551,7))|{2,3,126,127,128,254,255,381,382,508,509,*range(515,521),550}
        order=(264,tuple(scalar(i) for i in (45440,45442,45444)),scalar(45437),samples,False,False)
    else:
        require(index in (551,553,554,555,556),"unknown control")
        origin=(570.25,17.5,650.75)
        motion=(3,3.,4.,0. if index==551 else 17.5,0.)
        order=(37,(579.25 if index<555 else 618.25,0.,650.75),.3,range(1,36),index!=551,index in (554,556))
    return dict(origins=((540.25,17.5,650.75),(555.25,17.5,650.75),origin),
                motion=(motion,),samples=1,rates=(.19999,),departure=order)


def moving_record(raw,positions,alternate,tick):
    # Narrow control for an in-progress second route. Do not turn the
    # read-only stationary inspector into a loader for moving residents.
    import re
    rows=[]
    for match in re.finditer(rb"\x06\0\0\0\0\0\0\0....\0\0\0\0@",raw,re.S):
        start=match.start()+17
        row=raw[start:start+287]
        if len(row)==287 and struct.unpack_from("<I",row,14)[0]==2195:
            rows.append(row)
    require(len(rows)==1,"missing moving speaker")
    row=rows[0]
    def u(at):
        return struct.unpack_from("<I",row,at)[0]
    steps={t:(x,z) for t,h,x,z,_ in positions if h==3}
    require(tick in steps and tick-1 in steps,"no matching step")
    dest=(4051763,4264755)
    require((u(0),u(4))==steps[tick] and (u(18),u(22))==steps[tick-1] and u(8)==0 and
            (u(64),u(68))==dest and u(100)==1025 and u(104)==tick-40 and u(127)==261 and
            u(239)==1 and u(184)==(379 if alternate else 427) and
            (u(148),u(152))==(dest if alternate else (0,0)),"different in-flight action")
    require((u(80),u(88))==tuple((b-a)&0xffffffff for a,b in zip(steps[tick-1],steps[tick])),
            "step did not match the recorded displacement")
    return u(184)


def verify(engine,world,observed,zone):
    level=world/"bw120.txt"
    results=[]
    with tempfile.TemporaryDirectory() as work:
        for i in range(551,557):
            options=case(i,zone,world/"bw120.chl")
            folder=observed/f"sync{i}"/"bw120"
            raw,_=program("bw120",**options)
            require(raw==(folder/"marker.chl").read_bytes(),"changed control")
            state=run(engine,"bw120",raw,"probe-scene","auto",level,world/"bw120.edt",world/"bw120.lnd",
                      "--session=0000,dialogue,trace")
            with (folder/"first.log").open("rb") as stream:
                event,frames=parse_frames(stream,"bw120",frame_limit=146,batch_limit=110)
            save=snapshot("bw120",folder,engine,raw,"first")
            require(save["ticks"]==event["updates"] and not save["tasks"] and
                    save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                    save["instructions"]==state["instructions"],"different exit state")
            readings=compare(state,frames,options)
            data=checked_slot(folder,"first","bw120",player="_T_e_s_t")
            if i>=555:
                # The original world keeps walking after the last script
                # instruction. Extend only the prediction, not the capture.
                turns=save["ticks"]-40
                require(35<turns<100,"exit outside the controlled walk")
                delay,target,rate,samples,extra,request=options["departure"]
                options["departure"]=(delay,target,rate,set(samples)|{turns},extra,request)
                longer,_=program("bw120",**options)
                predicted=run(engine,"bw120",longer,"probe-scene","auto",level,world/"bw120.edt",
                              world/"bw120.lnd","--session=0000,dialogue,trace")["resident_motion"]
                require(predicted[:len(state["resident_motion"])]==state["resident_motion"],
                        "extra observation changed path")
                action=moving_record(data,predicted,i==556,save["ticks"])
            else:
                slot=Path(work)/f"sat {i}.sav"
                slot.write_bytes(data)
                records,actions=inspect(engine,level,slot,actions=True)
                t,h,x,z=state["resident_arrivals"][-1]
                identity,kind,ax,az,_,_,elapsed=records[-1]
                require(len(state["resident_arrivals"])==2 and h==3 and kind==52 and
                        (ax,az)==(x,z) and save["ticks"]-t==elapsed+1,"different arrival")
                action=actions[identity]
            start,handle,code,dx,dz,elapsed=state["resident_routes"][0]
            require(code==action and handle==3 and start==(267 if i==552 else 40) and
                    (dx,dz)=={554:(3796172,4264755),556:(4051763,4264755)}.get(i,(0,0)) and
                    elapsed==(521 if i==552 else 24 if i<555 else 35),
                    "wrong motion phase, action or copied destination")
            results.append([i,readings,action,sum(r[2]==21 for r in state["resident_rates"])])
    return dict(cases=results,positions=sum(r[1] for r in results),rate_reads=sum(r[3] for r in results),
                moving_exits=2,collision_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","world","observed","zone"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
