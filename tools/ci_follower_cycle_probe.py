"""Compare one and two complete groups of CI follower waits."""
import argparse
import json
from pathlib import Path
import sys,struct
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.ci_clock_probe import closed,relative_wait
from tools.property_probe import bits
from tools.start_events import parse_host_frames,require


def repeated_wait(cycles):
    """Repeat the synthetic three-wait body under an independent local counter."""
    require(type(cycles) is int and cycles in (1,2),"unknown cycle count")
    raw,size=relative_wait()
    head=b"LHVM"+words(8,3)+b"result\0item\0point\0"
    require(raw.startswith(head+words(size)),"changed watch control")
    body=len(head)+4
    code=[op[:4] for op in struct.iter_unpack("<5I",raw[body:body+20*size])]
    tail=raw[body+20*size:]
    entry=b"Watch1\0probe.txt\0"+words(1,3,1)+b"flag\0"
    require(tail.count(entry)==1,"missing watch")
    other=b"Watch1\0probe.txt\0"+words(1,3,2)+b"flag\0counter\0"
    start=struct.unpack_from("<I",tail,tail.index(entry)+len(entry))[0]
    tail=tail.replace(entry,other)
    loop=start+3
    stop=max(i for i,op in enumerate(code) if op[0]==21)+2
    require(code[loop:loop+4]==[(2,1,2,0),(2,1,2,0),(14,1,2,0),(1,2,1,stop)] and
            code[stop]==(25,1,1,0),"changed watch body")
    counter=(2,2,7,bits(5.))
    one=(2,1,2,bits(1.))
    # A backward jump after every three waits, then a final validity
    # read to expose the next update separately from the third wake.
    extra=[counter,one,(4,1,2,0),(3,2,2,5),(20,1,1,loop),
           (2,2,7,bits(1.)),(5,1,0,249),(3,1,1,0)]
    for i,(op,mode,kind,value) in enumerate(code):
        if op in (1,20,22) and value>=stop:
            code[i]=(op,mode,kind,value+len(extra))
    code[loop:loop+4]=[counter,(2,1,2,bits(float(cycles))),(19,1,2,0),(1,2,1,stop+5)]
    code[stop:stop]=extra
    return head+words(len(code))+b"".join(words(*op,i+1) for i,op in enumerate(code))+tail,len(code)


def compare(base,frames,cycles,executed):
    # The slow sibling retains its reference in all three controls.
    require(type(cycles) is int and cycles in (1,2) and
            [tick for tick in base if tick>=14]==[14,15,16,43] and len(base[14])==30 and
            base[14][11:16]==[("POP",1),("PUSH",1,6),("POP",1),("PUSH",0,6),("POP",1)] and
            base[15]==[("POP",0),("PUSH",0,6)] and
            base[16]==[("POP",3),("PUSH",1,6),("POP",3),("PUSH",0,6)] and
            base[43]==[("POP",3)],"different observer control")
    expected=dict(base)
    if cycles==2:
        expected.update({18:base[14][11:],19:base[15],20:base[16]})
    last=14+4*cycles
    expected[last]=base[14][11:13]
    # The first backward jump adds an increment and jump, two handlers,
    # four guard instructions and the final check. Another complete loop
    # visits 60 body instructions, skips 11, retries three sleeps (+15),
    # increments and jumps (+5), then re-enters both handlers (+2).
    count=593+5+2+4+3+(cycles-1)*(60-11+15+5+2)
    require(frames==expected and executed==count,"different repeated read, retry, release or count")
    return last


def verify(engine,observed):
    baseline,executed=closed(engine,observed,595,relative_wait()[0],12)
    require(executed["instructions"]==593 and sum(map(len,baseline.values()))==211,"different baseline")
    def external(number):
        with (observed/f"sync{number}/ci/first.log").open("rb") as stream:
            return parse_host_frames(stream)[2]
    host=external(595)
    require([t for t,_ in host]==[6,7,13,14,15,16,17],"different host times")
    reports=[]
    for number,cycles in ((658,1),(659,2)):
        data,size=repeated_wait(cycles)
        frames,save=closed(engine,observed,number,data,12)
        require(size==426 and external(number)==host and save["ticks"]==63 and
                save["globals"]==4 and save.get("pending_global_floats")==7,"different source or host")
        last=compare(baseline,frames,cycles,save["instructions"])
        reports.append([number,sum(map(len,frames.values())),save["instructions"],last])
    return dict(profile="ci",cases_operations_instructions_last=reports,release_update=43,
                later_cycles_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",type=Path)
    parser.add_argument("observed",type=Path)
    opts=parser.parse_args()
    print(json.dumps(verify(opts.engine.resolve(),opts.observed)))
