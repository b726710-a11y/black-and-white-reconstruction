"""Replay BW camera commands with a measured presentation clock and compare the other axes."""
import argparse
import json
from pathlib import Path
import struct
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.property_probe import snapshot
from tools.world_probe import run
from sdk.markers import autorun,words
from tools.property_probe import bits
from tools.start_events import require
from tools.world_probe import POSITION,POSITION_2,FOCUS,FOCUS_2


def program(profile,duration,samples,*,interval=1,compact=False,route=None):
    require(profile=="bw120" and 1<=duration<=24 and 1<=samples<=50 and
            1<=interval<=6 and interval*samples<=265,"camera budget")
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append(words(op,mode,kind,value,len(code)+1))
    def sample():
        for op in (5,6):
            emit(5,0,op)
            for _ in range(3):
                emit(3,3)
    emit(22,1)
    emit(25,1,0,1)
    for service in (30,120):
        emit(5,0,service)
        emit(3,1)
    emit(5,0,128)
    full=(POSITION,FOCUS,POSITION_2,FOCUS_2)
    near=((540.,20.,650.),(552.,15.,653.),(568.,15.,674.),(565.,10.,665.))
    for i,vector in enumerate(route or (near if compact else full),1):
        if i==3:
            sample()
        for v in vector:
            emit(2,2,bits(v))
            emit(23,3)
        if i>2:
            emit(2,2,bits(float(duration)))
        emit(5,0,i)
    sample()
    for _ in range(samples):
        for _ in range(interval):
            emit(25,1,0,1)
        sample()
    for service in (129,31,121):
        emit(5,0,service)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=words(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    return autorun(7,b"".join(code)),len(code)

TOLERANCE=0.0005
CONTROLS=((2,34,1,False),(2,34,1,False),(24,44,6,False),(24,44,6,True))
HOLDOUT=((-115.125,174.75,640.25),(712.25,85.,480.5),
         (951.375,94.25,759.875),(297.5,23.,818.125))
NEW_CONTROLS={375:(2,36,1),376:(24,44,6)}
VALIDATION=((86.5,162.25,835.75),(691.125,22.75,512.375),
            (964.875,73.75,615.25),(341.875,47.5,874.625))
BLIND_CONTROLS={383:(2,38,1),384:(24,44,6)}


def new_program(number):
    if number in BLIND_CONTROLS:
        seconds,count,gap=BLIND_CONTROLS[number]
        return program("bw120",seconds,count,interval=gap,route=VALIDATION)
    seconds,count,gap=NEW_CONTROLS[number]
    return program("bw120",seconds,count,interval=gap,route=HOLDOUT)


def scalar(word):
    return struct.unpack("<f",struct.pack("<I",word))[0]


def single(x):
    return scalar(bits(x))

def basis(s):
    h=single(s*s)*0.5
    return h, single(single(h*s)*single(1/3)), single(single(h*h)*single(1/6))

def derivatives(D):
    # Solve terminal acceleration = terminal speed = zero, displacement = 1.
    h,j,k=basis(D)
    A=single(single(D*j)-single(h*h))
    B=single(single(h*D)-j)
    C=single(h-single(D*D))
    inv=single(1/single(single(single(h*A)+single(j*B))+single(k*C)))
    return tuple(single(x*inv) for x in (A,B,C))

def trajectory(D,start,end):
    delta=single(end-start)
    a,b,c=(single(k*delta) for k in derivatives(D))
    def sample(s):
        if s<=0:return start
        if s>=D:return end
        h,j,k=basis(s)
        return single(start+single(single(h*a)+single(single(j*b)+single(k*c))))
    return sample

def infer_x(x,start,end,D):
    if x==end:return float(D),0
    if x==start:return 0.,0
    if not start<x<end: raise ValueError('expected increasing position X')
    ratio=(x-start)/(end-start)
    lo,hi=0.,1.
    for _ in range(48):
        u=(lo+hi)/2
        if u*u*(6-8*u+3*u*u)<ratio:lo=u
        else:hi=u
    center=bits((lo+hi)*.5*D)
    position=trajectory(D,start,end)
    # Search around the rounded inverse using X alone. The lower neighbour
    # wins ties. A match does not imply a unique clock reading.
    for radius in range(65):
        for off in ((0,) if not radius else (-radius,radius)):
            if not 0 < center+off < bits(D):continue
            s=scalar(center+off)
            if position(s)==x:
                return s,off
    raise ValueError('no matching binary32 clock nearby')


def elapsed(x,start,end,duration):
    # Estimate elapsed time solely from camera X. This coordinate is excluded
    # from independent validation. No timing data goes into a game save.
    require(start<=x<=end,"camera outside the segment")
    if x==end:
        return duration
    ratio=(x-start)/(end-start)
    lo,hi=0.,1.
    for _ in range(48):
        t=(lo+hi)/2
        if t*t*(6-8*t+3*t*t)<ratio:
            lo=t
        else:
            hi=t
    return round(lo*duration)


def verify(engine,level,camera,terrain,observed,*,holdout=False,milliseconds=False,blind=False):
    from tools.start_events import parse_frames
    results=[]
    controls=enumerate(CONTROLS,208)
    if holdout or blind:
        selected=BLIND_CONTROLS if blind else NEW_CONTROLS
        controls=((n,(*row,False)) for n,row in selected.items())
    for i,(seconds,samples,interval,compact) in controls:
        folder=observed/f"sync{i}"/"bw120"
        raw,_=new_program(i) if holdout or blind else program("bw120",seconds,samples,interval=interval,compact=compact)
        require((folder/"marker.chl").read_bytes()==raw,"different authored camera program")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"bw120")
        checked_slot(folder,"first","bw120",player="_T_e_s_t")
        save=snapshot("bw120",folder,engine,raw,"first")
        require(list(frames)==[2+j*interval for j in range(samples+1)],"camera sample turns differ")
        start,end=(540.,568.) if compact else (POSITION[0],POSITION_2[0])
        if holdout:
            start,end=HOLDOUT[0][0],HOLDOUT[2][0]
        if blind:
            start,end=VALIDATION[0][0],VALIDATION[2][0]
        times={}
        max_radius=0
        for tick,values in list(frames.items())[1:]:
            require(len(values)==6 and all(item[0]=="PUSH" and item[2]==3 for item in values),
                    "missing camera vector")
            x=scalar(values[0][1])
            if milliseconds:
                times[tick-2]=elapsed(x,start,end,seconds*1000)
            else:
                time,offset=infer_x(x,start,end,seconds)
                times[tick-2]=bits(time)
                max_radius=max(max_radius,abs(offset))
        with tempfile.TemporaryDirectory(prefix="camera-") as work:
            clock=Path(work)/"timp estimat.tsv"
            pose=Path(work)/"camera.bin"
            initial=[item[1] for item in frames[2] if item[0]=="PUSH" and item[2]==3]
            require(len(initial)==12 and initial[:6]==initial[6:],"unexpected initial camera reads")
            pose.write_bytes(struct.pack("<6I",*initial[:6]))
            clock.write_text(("" if milliseconds else "seconds-bits\n")+"".join(f"{step}\t{ms}\n" for step,ms in times.items()),encoding="ascii")
            state=run(engine,"bw120",raw,"probe-scene","auto",level,camera,terrain,
                      "--camera-time",clock,pose,"--session=0000,dialogue,trace")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],"different exit state")
        require(state["camera_motion_finished"] and state["camera_clock_samples"]==samples and
                [m[:3] for m in state["camera_moves"]]==[[2,op,seconds*1000] for op in (3,4)],
                "missing paired transition")
        setup=[]
        for call,(status,before,after) in zip(state["sys_attempts"],state["sys_stacks"],strict=True):
            require(status=="returned","incomplete action")
            if call[0]==2:
                setup.extend(("POP",x) for _,x in reversed(before))
                setup.extend(("PUSH",x,t) for t,x in after)
        require(setup==frames[2],"different initial camera or setup")
        readings=state["camera_reads"][12:]
        require(len(readings)==6*samples,"missing observed camera samples")
        errors=[]
        finished=0
        for j,(step,ms) in enumerate(times.items()):
            actual=readings[6*j:6*j+6]
            original=[item[1] for item in frames[step+2]]
            if ms==(seconds*1000 if milliseconds else bits(seconds)):
                require(actual==original,"inexact final pose")
                finished=finished or step+2
            errors.extend((abs(scalar(actual[a])-scalar(original[a])),step+2,a)
                          for a in range(1,6))
        require(finished,"missing final sample")
        results.append(dict(control=i,max_radius=max_radius,first_final_sample=finished,axes=len(errors),
                            maximum=max(errors)[0],outside=[e for e in errors if e[0]>TOLERANCE]))
    return dict(profile="bw120",host_clock_verified=False,calibration="camera_x",milliseconds=milliseconds,
                tolerance=TOLERANCE,results=results,passed=all(not r["outside"] for r in results))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--milliseconds",action="store_true")
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--holdout",action="store_true")
    group.add_argument("--blind",action="store_true")
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    report=verify(**vars(parser.parse_args()))
    print(json.dumps(report))
    sys.exit(0 if report["passed"] else 1)
