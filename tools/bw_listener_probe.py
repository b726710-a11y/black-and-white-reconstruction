"""Check BW listener walks at arrival and in flight using the local trace and literal route parameters."""
import argparse
import json
import math
import re
import shutil
import tempfile
from pathlib import Path
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from sdk.terrain import decode
from tools.bookmark_probe import checked_slot
from tools.check_live_session import client
from tools.bw_played_probe import program as dialogue
from tools.resident_probe import program as create
from tools.resident_motion_probe import inputs,number,fixed
from tools.property_probe import bits,snapshot
from tools.start_events import require,parse_frames


def parameters(zone,script):
    """Read only the scalar arguments of the two measured movement requests."""
    trace=json.loads(zone.read_bytes())
    require(trace["profile"]=="bw120" and trace["entry"]==510,"unexpected zone")
    origins,moves=inputs(trace)
    rates=[]
    for call,(status,args,out) in zip(trace["sys_attempts"],trace["sys_stacks"],strict=True):
        if call[-1]==22 and args[-3]==[1,11]:
            require(status=="returned" and args[-1][0]==2,"different initial rate")
            rates.append(number(args[-1][1]))
    require(len(rates)==3,"missing initial movement rates")
    require(0<script.stat().st_size<=32*1024*1024,"oversized route input")
    raw=script.read_bytes()
    require(raw[:8]==b"LHVM\x07\0\0\0" and len(raw)<=32*1024*1024,"wrong route input")
    cursor=12
    for _ in range(struct.unpack_from("<I",raw,8)[0]):
        cursor=raw.index(b"\0",cursor)+1
    def op(pc):
        return struct.unpack_from("<4I",raw,cursor+4+20*pc)
    def literal(pc):
        cmd=op(pc)
        require(cmd[:3]==(2,0,2),"expected a literal coordinate or rate")
        return number(cmd[3])
    orders=[]
    for pc,speed,delay in ((45627,.4,1.5),(45647,.5,1.)):
        actor=op(pc+1)
        require(actor[:3]==(2,1,2) and actor==op(pc+3)==op(pc+8) and
                op(pc)==op(pc+2)==(2,0,1,11) and op(pc+4)==(5,0,2,21) and
                op(pc+5)==(3,0,1,0) and op(pc+7)==(5,0,2,22),"different rate assignment")
        require(all(op(pc+j)==(23,0,3,0) for j in (10,12,14)) and
                op(pc+15)==(2,0,2,0) and op(pc+16)==(5,0,0,33) and
                op(pc+18)==(21,0,2,0) and op(pc+19)==(1,0,1,pc+17),"changed walk or wait")
        require(bits(literal(pc+6))==bits(speed) and literal(pc+17)==delay,"changed speed or wait")
        orders.append((literal(pc+6),tuple(literal(pc+j) for j in (9,11,13)),literal(pc+17)))
    require(op(45624)==op(45628) and op(45625)==(5,0,0,64) and
            op(45626)==(1,0,1,45624) and op(45648)[3]==op(45628)[3]+1,"different listeners")
    return dict(origins=origins,motion=moves,rates=rates,detail=((3,1),),samples=1),orders


def checkpoints(index):
    return ({0,2,4,6,*range(1,109,2),*range(76,110),112,115} if index==593 else set(range(25)))


def program(profile,*,index,zone,script):
    require(index in (593,594,596) and profile=="bw120","unknown listener control")
    options,orders=parameters(zone,script)
    def body(result):
        raw,count=result
        require(raw[18:22]==words(count-1),"unexpected synthetic program")
        return raw[:18],list(struct.iter_unpack("<5I",raw[22:22+20*(count-1)]))[:-4],raw[22+20*(count-1):]
    head,code,table=body(create(profile,**options))
    _,source,_=body(dialogue(profile,speaker=True,guard=True,hold=156,post_wait=2,
                              second_wait=0,half_wait=True,short_wait=True,reply="guard"))
    # Reuse the measured synthetic walk and dialogue. Keep the detail request
    # at turn three. The first movement reading already consumes one yield.
    stop=max(i for i,row in enumerate(code) if row[:4]==(25,1,1,0))
    require(source[39][:4]==(5,0,0,349) and source[40][:4]==(25,1,1,0) and
            source[-3][:3]==(1,0,1) and source[-1][:4]==(5,0,0,445),"changed synthetic dialogue")
    code[stop:stop]=source[36:40]
    delta=len(code)-41
    for op,mode,kind,v,line in source[41:]:
        if op==1:
            require(v>=41,"jump into old synthetic prefix")
            v+=delta
        code.append((op,mode,kind,v,line))
    code=[(*row[:4],i+1) for i,row in enumerate(code)]
    def emit(op,kind,value=0,mode=0):
        code.append((op,mode,kind,value,len(code)+1))
    def actor(i):
        emit(2,2,i,1)
    def entry(i):
        emit(2,1,11)
        actor(i)
    def rate(i):
        entry(i)
        emit(5,2,21)
        emit(3,1)
    def sample(i):
        actor(i)
        emit(5,0,23)
        for _ in range(3):
            emit(3,3)
        rate(i)
    def wait(seconds,signal):
        retry=len(code)
        emit(2,2,bits(seconds))
        emit(21,2)
        emit(1,1,retry)
        emit(2,6,signal)
        emit(5,0,445)
    for i,(speed,target,delay) in enumerate(orders,1):
        # 593 and 596 use the original goals. Only 594 exchanges them.
        if index==594:
            target=orders[2-i][1]
        sample(i)
        entry(i)
        rate(i)
        emit(2,2,bits(speed))
        emit(5,2,22)
        sample(i)
        actor(i)
        for v in target:
            emit(2,2,bits(v))
            emit(23,3)
        emit(2,2,0)
        emit(5,0,33)
        sample(i)
        wait(delay,i-1)
    samples=checkpoints(index)
    for turn in range(max(samples)+1):
        if turn:
            emit(25,1,0,1)
        if turn in samples:
            sample(1)
            sample(2)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    return head+words(len(code))+b"".join(words(*op) for op in code)+table,len(code)+1


def horizontal(value):
    return number(bits(value*(10/65536)))


def height(terrain,x,z):
    # The listener paths stay inland. Check the same 8-bit fractions on
    # either diagonal, with triangle selection from all 16 fraction bits.
    i,j=x>>16,z>>16
    fx,fz=x&65535,z&65535
    u,v=(fx>>8)/256,(fz>>8)/256
    cells=[terrain[10*m,10*n] for m,n in ((i,j),(i+1,j),(i,j+1),(i+1,j+1))]
    a,b,c,d=[s.altitude if s.altitude>=4 else 0 for s in cells]
    if cells[0].split:
        h=a+(b-a)*u+(c-a)*v if fx+fz<=65536 else d+(c-d)*(1-u)+(b-d)*(1-v)
    else:
        h=a+(b-a)*u+(d-b)*v if fx>=fz else a+(c-a)*v+(d-c)*u
    return number(bits(h*number(bits(.67))))


def predict(terrain,options,i,rate,target):
    # Both goals are reached before the first heading refresh. These
    # controls cover only the negative X and Z quadrant.
    x,_,z=options["origins"][i-1]
    _,mx,mz,sy,_=options["motion"][i-1]
    x,z=fixed(x+mx),fixed(z+mz)
    tx,tz=map(fixed,(target[0],target[2]))
    require(x>tx and z>tz,"different route quadrant")
    stride=fixed(rate)
    ratio=256*min(x-tx,z-tz)//max(x-tx,z-tz)
    angle=int(math.atan(ratio/256)*1024/math.pi)
    if x-tx<z-tz:
        angle=512-angle
    dx,dz=[(-int(math.sin(j*math.pi/1024)*65536)*(stride>>4))>>12 for j in (512-angle,angle)]
    path=[(x,z,height(terrain,x,z))]
    for _ in range(126):
        x,z=x+dx,z+dz
        if (tx-x)**2+(tz-z)**2<=stride**2:
            path.append((tx,tz,target[1]))
            return path,(dx,dz),sy
        path.append((x,z,height(terrain,x,z)))
    raise ValueError("unverified listener length")


def read_records(data):
    # Check only these two closed forms. Do not bind moving residents for Continue.
    rows={}
    for match in re.finditer(rb"\x06\0\0\0\0\0\0\0....\0\0\0\0@",data,re.S):
        row=data[match.start()+17:match.start()+304]
        require(len(row)==287,"short resident")
        subtype={2198:1,2194:2,2195:3}.get(struct.unpack_from("<I",row,14)[0])
        require(subtype and subtype not in rows,"different resident inventory")
        rows[subtype]=row
    require(len(rows)==3,"missing resident")
    return rows


def check_record(row,index,tick,path,step,listener):
    def u(at):
        return struct.unpack_from("<I",row,at)[0]
    def pair(at):
        return u(at),u(at+4)
    moving=index!=593
    shift=int(moving)
    require(pair(63+shift)==path[-1][:2] and pair(147+shift)==(0,0) and
            u(126+shift)==261 and u(238+shift)==1 and u(8)==u(26)==0,"changed action target")
    action=u(183+shift)
    if moving:
        require(0<tick<len(path)-1 and pair(0)==path[tick][:2] and pair(18)==path[tick-1][:2]
                and (u(80),u(88))==tuple(v&0xffffffff for v in step) and
                u(100)==0xc80401 and u(104)==tick and action==(384 if listener==1 else 383),
                "different in-flight action")
    else:
        require(pair(0)==pair(18)==path[-1][:2] and u(99)==0xc80004 and
                u(103)==tick-len(path) and action==385,"different arrival")
    return action


def recording(engine,observed,index,source):
    folder=observed/f"sync{index}/bw120"
    with (folder/"first.log").open("rb") as stream:
        event,frames=parse_frames(stream,"bw120",frame_limit=122,batch_limit=110)
    save=snapshot("bw120",folder,engine,source,"first")
    require(event["closed"] and save["state_roundtrip"] and save["program_prefix_matched"] and
            event["updates"]==save["ticks"] and not save["tasks"] and save["highest_task"]==1,
            "different listener exit")
    data=checked_slot(folder,"first","bw120",player="_T_e_s_t")
    return save,frames,data


def compare_live(live,world,source,wanted,actions,instructions):
    # The published world stays untouched. Only the script is synthetic.
    with tempfile.TemporaryDirectory() as work:
        root=Path(work)
        path=root/"world"
        path.mkdir()
        for ext in ("txt","edt","lnd","bwmesh","camera"):
            name="bw120."+ext
            shutil.copyfile(world/name,path/name)
        (path/"bw120.chl").write_bytes(source)
        with client(live) as play:
            play("open","bw120","auto",path,root/"control.bwslot")
            turn=0
            for tick in sorted(wanted):
                while turn<tick:
                    step=min(64,tick-turn)
                    result=play("step",turn,step)
                    state=result["state"]
                    turn+=step
                    require(not state["stop"] and state["turns"]==turn,
                            f"different listener boundary at {turn}, stop={state['stop']}")
                residents={row["id"]:row for row in result["residents"]}
                for i,(position,moving) in wanted[tick].items():
                    row=residents[i]
                    require(row["subtype"]==(49 if i==1 else 53) and row["moving"]==moving and
                            list(map(bits,row["position"]))==list(map(bits,position)),"different native XYZ or movement")
            require(state["ended"] and state["instructions"]==instructions and
                    sorted(state["resident_routes"])==actions,"different native walk or instruction count")
            require(state["resident_animations"][-2:]==[[304,1,2,210,2],[308,1,1,207,1]] and
                    state["resident_played"][-19:]==[[t,1,1,207,int(t==326)] for t in range(308,327)],
                    "different native animation prefix")


def verify(engine,world,observed,zone,*,live=None):
    script=world/"bw120.chl"
    terrain=decode((world/"bw120.lnd").read_bytes()).cells
    opts,orders=parameters(zone,script)
    control,_=dialogue("bw120",speaker=True,guard=True,hold=156,post_wait=2,
                       second_wait=0,half_wait=True,short_wait=True,reply="guard")
    _,baseline,_=recording(engine,observed,592,control)
    require(max(baseline)==326 and baseline[326]==[("POP",1),("PUSH",1,6),("POP",1)],
            "missing positive listener result")
    def pop(*args):
        return [("POP",v) for v in args]
    def speed(i,r):
        return pop(i,11)+[("PUSH",bits(r),2)]
    def sample(i,pt,r):
        return pop(i)+[("PUSH",bits(v),3) for v in pt]+speed(i,r)
    reports=[]
    for index in (593,594,596):
        source,_=program("bw120",index=index,zone=zone,script=script)
        save,frames,data=recording(engine,observed,index,source)
        require(save["instructions"]==(2983 if index==593 else 1847),"different instruction count")
        rows=read_records(data)
        # A 1.5 s wait begins after the first command. Both commands
        # follow an animation. The next 1.0 s interval ends at turn 351.
        expected={t:row[:] for t,row in baseline.items() if t>=159}
        expected[341]=pop(0)
        expected[351]=pop(1)
        wanted={}
        actions=[]
        at_exit=[]
        for i,start in ((1,326),(2,341)):
            target=orders[2-i if index==594 else i-1][1]
            rate=orders[i-1][0]
            path,step,old_y=predict(terrain,opts,i,rate,target)
            def point(t):
                x,z,y=path[min(t,len(path)-1)]
                return horizontal(x),y,horizontal(z)
            x,_,z=point(0)
            old=x,old_y,z
            prior=horizontal(fixed(opts["rates"][i-1]))
            current=horizontal(fixed(rate))
            # The rate changes immediately. Only SYS33 re-samples the ground.
            expected[start]+=sample(i,old,prior)+speed(i,prior)+pop(bits(rate),i,11)+sample(i,old,current)
            expected[start]+=pop(0,*map(bits,target[::-1]),i)+sample(i,point(0),current)
            wanted[start-1]={i:(old,False)}
            # SYS23 reads the position during the dispatch. The client
            # is parked at the start of the next dispatch and has taken
            # one step unless this was the program's final turn.
            wanted[start]={i:(point(1),True)}
            samples=sorted(checkpoints(index))
            for t in samples:
                tick=351+t
                pt=point(tick-start)
                expected.setdefault(tick,[]).extend(sample(i,pt,current))
                parked=tick-start+int(t<samples[-1])
                wanted.setdefault(tick,{})[i]=(point(parked),parked<len(path)-1)
            action=check_record(rows[i],index,save["ticks"]-start,path,step,i)
            at_exit.append([start,i,action,0,0,min(save["ticks"]-start,len(path)-1)])
            actions.append([start,i,action,0,0,min(max(expected)-start,len(path)-1)])
        require({t:ops for t,ops in frames.items() if t>=159}==expected,"different orders, wakes or positions")
        if live:
            compare_live(live,world,source,wanted,actions,save["instructions"])
        reports.append(dict(case=index,last=max(expected),positions=6+2*len(checkpoints(index)),
                            rates=8+2*len(checkpoints(index)),instructions=save["instructions"],
                            exit=save["ticks"],exit_actions=at_exit))
    return dict(cases=reports,native=bool(live),collision_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","world","observed","zone"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--live",type=Path,help="also compare native motion, actions and script end")
    print(json.dumps(verify(**vars(parser.parse_args()))))
