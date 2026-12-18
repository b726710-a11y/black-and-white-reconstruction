"""Compare live SYS23 vectors, motion and closed BW saves without bundling the level."""
import argparse
import json
from pathlib import Path
import struct
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.check_scene_host import properties
from tools.property_probe import bits,snapshot
from tools.resident_probe import program
from tools.resident_resume_probe import inspect
from tools.start_events import parse_frames,require
from tools.world_probe import run


def number(word):
    return struct.unpack("<f",struct.pack("<I",word))[0]


def fixed(v):
    return int(number(bits(number(bits(v))*number(bits(65536/10)))))


def inputs(trace):
    # Extract three destinations from a private execution. Do not copy
    # script instructions, coordinates or private output into the fixture.
    starts={}
    origins=[]
    moves=[]
    for call,(status,args,out) in zip(trace["sys_attempts"],trace["sys_stacks"],strict=True):
        if call[-1]==27 and args[0]==[1,4] and status=="returned":
            starts[out[-1][1]]=(args[1][1],tuple(number(v) for t,v in args[2:] if t==3))
        if call[-1]==33:
            require(status=="returned" and args[0][1] in starts and args[4]==[2,0],
                    "missing measured move")
            kind,origin=starts[args[0][1]]
            require(kind==(49,53,52)[len(moves)],"different resident order")
            origins.append(origin)
            x,y,z=(number(v) for t,v in args[1:4] if t==3)
            moves.append((len(origins),x-origin[0],z-origin[2],y,0.))
            if len(moves)==3:
                return origins,moves
    raise ValueError("the supplied zone report lacks three moves")


def cases(trace):
    starts,moves=inputs(trace)
    origins=(starts[0],(555.25,17.5,650.75),(570.25,17.5,650.75))
    first=moves[0]
    return {
        197:dict(motion=((1,4.,0.,17.5,0.),)),
        198:dict(motion=((2,-3.25,0.,17.5,0.),)),
        199:dict(motion=((1,-2.5,0.,0.,0.),(2,0.,-3.5,0.,0.),(3,3.,0.,17.5,0.))),
        200:dict(alternate=True,motion=((1,0.,2.375,0.,0.),(2,3.71875,0.,17.5,0.),(3,-2.,0.,0.,0.))),
        201:dict(motion=((1,3.,4.,0.,0.),(2,-3.,-4.,0.,0.),(3,-3.,3.,17.5,0.)),samples=32),
        202:dict(motion=((1,1.5,2.25,17.5,0.),(2,2.5,-1.75,0.,0.),(3,-2.125,-2.75,0.,0.)),samples=24),
        203:dict(origins=origins,motion=(first,),samples=45,interval=4),
        204:dict(origins=origins,motion=(first,(2,15.,-23.,0.,0.),(3,24.,18.,0.,0.)),samples=51,interval=3),
        205:dict(motion=((1,3.,4.,0.,0.),(2,-3.,-4.,0.,0.),(3,-3.,3.,17.5,0.)),samples=32,rates=(.20001,.2,.19999)),
        206:dict(motion=((1,1.5,2.25,17.5,0.),(2,2.5,-1.75,0.,0.),(3,-2.125,-2.75,0.,0.)),samples=32,rates=(.15,.275,.3125)),
        207:dict(origins=starts,motion=moves,samples=54,interval=3,rates=(.20001,.2,.19999)),
    }


def compare(state,frames,options):
    properties([],options.get("alternate",False),{2:frames[2],3:frames[3][:12]},state,
               origins=options.get("origins"))
    loop={}
    readings=0
    for call,transition in zip(state["sys_attempts"],state["sys_stacks"],strict=True):
        tick,_,_,_,op=call
        status,before,after=transition
        if tick<3 or (op not in (23,33,68) and not
                      (op in (21,22) and before[-(2 if op==21 else 3)]==[1,11])):
            continue
        require(status=="returned","incomplete action")
        arity={21:2,22:3,23:1,33:5,68:2}[op]
        prefix=len(before)-arity
        require(prefix>=0 and before[:prefix]==after[:prefix],"unrelated operands changed")
        loop.setdefault(tick,[]).extend(("POP",x) for _,x in reversed(before[prefix:]))
        loop[tick].extend(("PUSH",x,t) for t,x in after[prefix:])
        readings+=int(op==23)
    require(loop=={3:frames[3][12:],**{k:v for k,v in frames.items() if k>3}} and
            min(frames)==2 and len(frames)==len(loop)+1,"position, argument, type or timing mismatch")
    return readings


def verify(engine,level,camera,terrain,observed,zone_report):
    trace=json.loads(zone_report.read_bytes())
    require(trace["profile"]=="bw120" and trace["entry"]==510,"wrong private report")
    totals=[]
    rates=0
    with tempfile.TemporaryDirectory(prefix="closed-moves-") as work:
        for i,options in cases(trace).items():
            folder=observed/f"sync{i}"/"bw120"
            raw,_=program("bw120",**options)
            state=run(engine,"bw120",raw,"probe-scene","auto",level,camera,terrain,
                      "--session=0000,dialogue,trace")
            with (folder/"first.log").open("rb") as stream:
                event,frames=parse_frames(stream,"bw120")
            save=snapshot("bw120",folder,engine,raw,"first")
            require(save["ticks"]==event["updates"] and not save["tasks"] and
                    save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                    save["instructions"]==state["instructions"],"different exit state")
            readings=compare(state,frames,options)
            rates+=sum(row[2]==21 for row in state["resident_rates"])
            world=Path(work)/f"sat final {i}.sav"
            world.write_bytes(checked_slot(folder,"first","bw120",player="_T_e_s_t"))
            records,actions=inspect(engine,level,world,actions=True)
            arrived={h:(x,z) for _,h,x,z in state["resident_arrivals"]}
            require(len(arrived)==len(state["resident_arrivals"])==len(options["motion"]),
                    "duplicate or missing arrival")
            for h,(identifier,kind,x,z,scale,_,_) in enumerate(records,1):
                expected=arrived.get(h,(fixed(540.25+15*(h-1)),fixed(650.75)))
                require((x,z)==expected and kind==(49,53,52)[h-1] and
                        actions[identifier]==(385 if h in arrived else 0xfffffffe) and
                        [h,8,scale] in state["resident_writes"],"different closed resident")
            totals.append([i,readings,len(arrived)])
    return dict(profile="bw120",cases=totals,positions=sum(row[1] for row in totals),
                arrivals=sum(row[2] for row in totals),rate_reads=rates,collision_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed","zone_report"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
