"""Check two synthetic BW camera changes against local, closed controls."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from sdk.terrain import decode
from tools.bw_boy_probe import table_offset,destination
from tools.bw_whale_probe import guides,trajectory,vector,check_exit
from tools.bookmark_probe import checked_slot
from tools.camera_flight_probe import scalar,single as f,basis,TOLERANCE
from tools.property_probe import bits,snapshot
from tools.resident_motion_probe import fixed
from tools.start_events import parse_frames,require


def body(root,n,digest):
    file=root/f'sync{n}'/'bw120/marker.chl'
    require(file.stat().st_size<=65536,'unexpected synthetic control size')
    raw=file.read_bytes()
    require(sha256(raw).hexdigest()==digest,'different synthetic prefix')
    at=table_offset(raw)
    count=struct.unpack_from('<I',raw,at-4)[0]
    return list(struct.iter_unpack('<5I',raw[at:at+count*20]))


def program(profile,*,index,observed):
    require(profile=="bw120" and index in (605,606),'unexpected control')
    prefix=body(observed,586,'423a68ce1e73cf350e4195e609d980ba658be4884529bcee5d4bbb4d48dc5a27')
    second=body(observed,602,'ff80f046301db188cf558bfbb7e8e610c30e2bdab5b4ebf84248029a1ccfe7c0')
    require(prefix[999][:4]==(5,0,0,4) and second[752][:4]==(5,0,0,445) and
            second[838][:4]==(5,0,0,177) and second[874][:4]==(5,0,0,17),'wrong interval')
    # Both sources are our own bounded autoruns. No game code is included.
    code=prefix[:1013]
    def emit(op,kind,value=0,mode=0):
        code.append((op,mode,kind,value,len(code)+1))
    def segment(start,end):
        for op,m,k,v,_ in second[start:end]:
            require(op not in (0,1,20,22,25,27),'not a straight-line block')
            emit(op,k,v,m)
    def view():
        for k in (5,6):
            emit(5,0,k)
            for _ in range(3):
                emit(3,3)
    def camera(service,object_id,v=None,seconds=None):
        emit(2,2,object_id,1)
        emit(5,0,23)
        if v is not None:
            for x in v:
                emit(2,2,bits(abs(x)))
                if x<0:
                    emit(7,2)
                emit(23,3)
            emit(4,3)
        if seconds is not None:
            emit(2,2,bits(seconds))
        emit(5,0,service)
        view()
    for tick in range(300,410):
        emit(25,1,0,1)
        if tick==351:
            segment(753,839)
        if tick>=370:
            view()
        if tick==372:
            segment(854,875)
            camera(1,6,(10,-3,10))
            camera(2,6,(2,-3,0))
            if index==605:
                camera(3,6,(10,-2,10),3.)
            else:
                camera(3,6,(50,18,10),6.)
        if tick==382:
            camera(4,3,(0,-8,0),5.)
        if tick==401:
            camera(3,7,None,3.)
    for op in (129,31,121):
        emit(5,0,op)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    n=7
    names=b''.join(f'o{i}\0'.encode() for i in range(1,n+1))
    head=b'LHVM'+words(7,n)+names+words(len(code))
    table=words(1,1,1)+b'ShoreView\0probe.txt\0'+words(1,n,0,0,0,1,0)
    return head+b''.join(words(*r) for r in code)+table,len(code)+1


def floor_height(terrain,px,pz):
    x,z=fixed(px),fixed(pz)
    i,j=x>>16,z>>16
    u,v=((x&65535)>>8)/256,((z&65535)>>8)/256
    parts=[terrain.get((10*m,10*n)) for m,n in ((i,j),(i+1,j),(i,j+1),(i+1,j+1))]
    if parts[0] is None: return 0.
    a,b,c,d=[s.altitude if s else 0 for s in parts]
    if parts[0].split:
        h=a+(b-a)*u+(c-a)*v if (x&65535)+(z&65535)<=65536 else d+(c-d)*(1-u)+(b-d)*(1-v)
    else:
        h=a+(b-a)*u+(d-b)*v if (x&65535)>=(z&65535) else a+(c-a)*v+(d-c)*u
    return f(h*f(.67))

def lifted(terrain,values):
    dy=max(0.,f(f(1+floor_height(terrain,values[0],values[2]))-values[1]))
    return tuple(f(v+dy) if j in (1,4) else v for j,v in enumerate(values))

def adjust(pair,offset):
    return tuple(f(v+d) for v,d in zip(pair,offset))

def params(paths,n):
    whale1=tuple(map(scalar,vector(paths[0][21])))
    whale2=tuple(map(scalar,vector(paths[1][50])))
    start=adjust(whale1,(10,-3,10))+adjust(whale1,(2,-3,0))
    point=adjust(whale1,(10,-2,10) if n==605 else (50,18,10))
    return start,point,whale2

def poly(d,start,end,velocity=0.):
    """Quartic position with a carried derivative and zero final speed and acceleration."""
    q,g,p=basis(d)
    w,y,z=f(f(d*g)-f(q*q)),f(f(q*d)-g),f(q-f(d*d))
    inv=f(1/f(f(f(q*w)+f(g*y))+f(p*z)))
    h=f(f(end-start)-f(velocity*d))
    c2=f(f(f(w*inv)*h)-f(f(f(f(g*q)-f(p*d))*inv)*velocity))
    c3=f(f(f(y*inv)*h)-f(f(f(p-f(q*q))*inv)*velocity))
    c4=f(f(f(z*inv)*h)-f(f(y*inv)*velocity))
    def sample(t):
        if t>=d:return end,0.
        if t<=0:return start,velocity
        t2,t3,t4=basis(t)
        speed=f(f(f(f(c2*t)+f(c3*t2))+f(c4*t3))+velocity)
        motion=f(f(f(t4*c4)+f(t3*c3))+f(t2*c2))
        return f(f(motion+f(velocity*t))+start),speed
    return sample

def invert(y,start,end,d):
    frac=(y-start)/(end-start)
    lo,hi=0.,1.
    for _ in range(52):
        x=(lo+hi)/2
        if x*x*(6-8*x+3*x*x)<frac:lo=x
        else:hi=x
    return (lo+hi)*.5*d

def clock_deltas(n,series,params,boy):
    start,first,last=params
    # Infer whole milliseconds from one coordinate only. For 605, the
    # focus height captures the camera clearance. After the second order,
    # use focus X so that all final camera coordinates remain independent.
    ticks={}
    for t in range(373,410):
        p=series[t]
        if t<=382:
            if n==605:
                value=invert(p[4],1.,0.,3.)
            else:
                value=invert(p[0],start[0],first[0],6.)
        else:
            value=invert(p[3],start[3],boy[0],5.)+ticks[382]/1000
        ticks[t]=round(value*1000)
    return {t:v-ticks.get(t-1,0) for t,v in ticks.items()}


def predict(n,terrain,series,paths,boy,keep):
    start,first,last=params(paths,n)
    delta=clock_deltas(n,series,(start,first,last),boy)
    require(all(0<dt<200 for dt in delta.values()),"unverified time step")
    eye=[poly(3. if n==605 else 6.,x,y) for x,y in zip(start[:3],first)]
    focus=[poly(5.,x,y) for x,y in zip(start[3:],boy)]
    t1=t2=0.
    records={}
    for t,dt in delta.items():
        t1=f(t1+f(dt/1000))
        if t>382:
            t2=f(t2+f(dt/1000))
        origin,velocity=zip(*(curve(t1) for curve in eye))
        target=tuple(curve(t2)[0] for curve in focus)
        p=lifted(terrain,origin+target)
        records[t]=tuple(a-b for a,b in zip(series[t],p))
        if t==401:
            # The next position starts from the raw sample. Applying
            # clearance here as well would change the next focus height.
            eye=[poly(3.,x,y,v if keep else 0.) for x,y,v in zip(origin,last,velocity)]
            t1=0.
    return delta,records


def observe(engine,world,observed,n):
    folder=observed/f'sync{n}/bw120'
    raw,_=program("bw120",index=n,observed=observed)
    require(raw==(folder/'marker.chl').read_bytes(),"changed shore control")
    with (folder/'first.log').open('rb') as stream:
        event,frames=parse_frames(stream,'bw120',batch_limit=112,frame_limit=146)
    save=snapshot("bw120",folder,engine,raw,"first")
    require(event["closed"] and save["state_roundtrip"] and save["program_prefix_matched"] and
            event["updates"]==save["ticks"] and not save["tasks"] and save["highest_task"]==1 and
            save["instructions"]==(2054 if n==605 else 2053) and max(frames)==409,"different exit state")
    age=save["ticks"]-351
    curves=guides(world/'bw120.edt')
    paths=[trajectory(p,age) for p in curves]
    data=checked_slot(folder,"first","bw120",player="_T_e_s_t")
    check_exit(data,paths,age)
    series={}
    for t in range(370,410):
        row=frames.get(t,[])[:6]
        require(len(row)==6 and all(item[0]=='PUSH' and item[2]==3 and math.isfinite(scalar(item[1]))
                for item in row),'missing camera read')
        series[t]=tuple(scalar(item[1]) for item in row)
    return save,frames,series,paths,tuple(map(bits,curves[0][1][1][0][0]))


def verify_case(engine,world,observed,terrain,n,clock):
    save,frames,series,paths,marker=observe(engine,world,observed,n)
    p=destination(world/'bw120.chl')
    point=vector((fixed(p[0]),fixed(p[2])))
    boy=adjust(tuple(map(scalar,point)),(0,-8,0))
    delta,records=predict(n,terrain,series,paths,boy,True)
    _,zero=predict(n,terrain,series,paths,boy,False)
    def worst(batch,first=373):
        return max(abs(v) for t,row in batch.items() if t>=first for v in row)
    def pop(*v):
        return [('POP',x) for x in v]
    def push(xyz):
        return [('PUSH',x,3) for x in xyz]
    def command(handle,xyz,offset,seconds=None):
        target=[bits(scalar(v)+d) for v,d in zip(xyz,offset)]
        delay=[] if seconds is None else pop(bits(seconds))
        return pop(handle)+push(xyz)+delay+pop(*reversed(target))
    first,second=vector(paths[0][21]),vector(paths[1][50])
    for t,pose in series.items():
        view=push(tuple(map(bits,pose)))
        row=list(view)
        if t==372:
            row+=pop(*reversed(tuple(map(bits,p))),3,4)+push(marker)+pop(*reversed(marker),3)
            row+=pop(0xffffffff,390,3,200,3)
            row+=command(6,first,(10,-3,10))+view+command(6,first,(2,-3,0))+view
            row+=command(6,first,(10,-2,10) if n==605 else (50,18,10),3. if n==605 else 6.)+view
        if t==382:
            row+=command(3,point,(0,-8,0),5.)+view
        if t==401:
            row+=command(7,second,(0,0,0),3.)+view
        require(frames[t]==row,f'changed view at {t}')
    require(worst(records)<=TOLERANCE,'different camera')
    require(worst(zero,402)>.001,'velocity unobservable')

    result=dict(case=n,instructions=save["instructions"],exit=save["ticks"],samples=len(records),
                peak_error=worst(records),reset_error=worst(zero,402))
    if clock:
        result.update(inferred_ms=delta,pose=series)
    return result


def verify(engine,world,observed,*,clock=False):
    terrain=decode((world/'bw120.lnd').read_bytes()).cells
    return [verify_case(engine,world,observed,terrain,n,clock) for n in (605,606)]


def verify_live(binary,world,data):
    """Replay the first control's measured interval on the four-line route."""
    import tempfile
    from tools.check_live_session import client
    peak=[0.0]*6
    with tempfile.TemporaryDirectory() as tmp,client(binary) as play:
        play("open","bw120",510,world,tmp)
        old,phase=0,50000
        for turn in (64,128,192,256,320,371):
            play("step",old,turn-old)
            old=turn
        for turn in range(372,402):
            phase+=data['inferred_ms'].get(turn,100)*1000-100000
            state=play("mix",turn-1,0,phase,0,0)["state"]
            require(state["turns"]==turn,"different native turn")
            if turn==372:
                continue
            actual=list(map(f,sum(state["camera_pose"],[])))
            require(len(actual)==6 and all(map(math.isfinite,actual)),"missing native camera")
            errors=[abs(a-b) for a,b in zip(actual,data["pose"][turn])]
            peak=list(map(max,peak,errors))
        require(max(peak)<=TOLERANCE,"different native camera")
    return dict(poses=29,components=174,peak=peak)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","world","observed"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--clock",action="store_true",help="include private poses and inferred milliseconds")
    parser.add_argument("--live",type=Path,help="check the native four-line route through turn 401")
    args=parser.parse_args()
    data=verify(args.engine,args.world,args.observed,clock=args.clock or bool(args.live))
    if args.live:
        data[0]["live"]=verify_live(args.live,args.world,data[0])
        if not args.clock:
            for record in data:
                del record["inferred_ms"],record["pose"]
    print(json.dumps(data))
