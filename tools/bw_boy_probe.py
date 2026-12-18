"""Synthetic BW 1.20 controls for a late redirection, facing and camera."""
import argparse
import json
import re
import shutil
import tempfile
from pathlib import Path
import math
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.bw_whale_probe import program as whales
from tools.bw_whale_probe import guides,single,trajectory,vector,check_exit
from tools.bookmark_probe import checked_slot
from tools.check_live_session import client
from tools.property_probe import snapshot
from tools.resident_motion_probe import fixed
from tools.start_events import parse_frames
from tools.world_probe import run
from tools.bw_redirect_probe import operands,program as redirect
from tools.bw_departure_probe import case
from tools.property_probe import bits
from tools.resident_motion_probe import number
from tools.start_events import require


DETAIL={1,2,3,7,10,19,21,29,30,45,65,75,95}


def table_offset(raw):
    require(raw[:8]==b'LHVM\x07\0\0\0' and len(raw)<=32*1024*1024,'unexpected script')
    at=12
    for _ in range(struct.unpack_from('<I',raw,8)[0]):
        at=raw.index(b'\0',at)+1
    return at+4


def destination(script):
    raw=script.read_bytes()
    at=table_offset(raw)
    def op(pc):
        return struct.unpack_from('<4I',raw,at+20*pc)
    for pc,k in ((45705,24),(45708,23),(45709,34),(45716,20),(45718,17),
                 (45729,1),(45740,2),(45752,3),(45767,4),(45774,3),(45781,340)):
        require(op(pc)==(5,0,0,k),'unexpected command sequence')
    require(all(op(45525)==op(pc) for pc in (45698,45706,45710,45756))
            and op(45707)==op(45671) and op(45712)==(2,0,1,390)
            and op(45714)==(7,0,2,0) and op(45717)==(2,0,1,200),'different action')
    result=[]
    for pc in (45699,45701,45703):
        cmd=op(pc)
        require(cmd[:3]==(2,0,2) and op(pc+1)==(23,0,3,0),'expected coordinate')
        result.append(number(cmd[3]))
    require(all(math.isfinite(v) for v in result),'invalid coordinate')
    return tuple(result)


def through(pair,service):
    raw,n=pair
    at=table_offset(raw)
    require(raw[at-4:at]==words(n-1),'unexpected control table')
    code=list(struct.iter_unpack('<5I',raw[at:at+20*(n-1)]))
    last=max(i for i,row in enumerate(code) if row[:4]==(5,0,0,service))
    return code[:last+1]


def program(profile,*,index,zone=None,script=None):
    require(profile=="bw120" and index in (601,602),"unexpected shore control")
    shore=destination(script)
    first,second,reset,target=operands(script)
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append((op,mode,kind,value,len(code)+1))
    def ref(i):
        emit(2,2,i,1)
    def point(v):
        for x in v:
            emit(2,2,bits(abs(x)))
            if x<0:
                emit(7,2)
            emit(23,3)
    def read(v):
        emit(2,1,v)
        ref(3)
        emit(5,2,21)
        emit(3,1)
    def write(speed):
        emit(2,1,11)
        ref(3)
        read(11)
        emit(2,2,bits(speed))
        emit(5,2,22)
    def walk():
        ref(3)
        point(target)
        emit(2,2,0)
        emit(5,0,33)
    def request(action):
        ref(3)
        emit(2,1,action)
        emit(5,0,68)
    def relocate(v):
        ref(3)
        point(v)
        emit(5,0,24)
    def discard():
        for _ in range(3):
            emit(3,3)
    def position(detail=False):
        ref(3)
        emit(5,0,23)
        discard()
        if detail:
            for v in (2,7,11):
                read(v)
    def camera(service,object_id,v=None,seconds=None):
        ref(object_id)
        emit(5,0,23)
        if v is not None:
            point(v)
            emit(4,3)
        if seconds is not None:
            emit(2,2,bits(seconds))
        emit(5,0,service)
    def view():
        for k in (5,6):
            emit(5,0,k)
            discard()
    def wait(seconds,signal):
        retry=len(code)
        emit(2,2,bits(seconds))
        emit(21,2)
        emit(1,1,retry)
        emit(2,6,signal)
        emit(5,0,445)
    detail=index==601
    if detail:
        opts=case(552,zone,script)
        opts['departure']=(*opts['departure'][:4],True,True)
        code=through(redirect(profile,rate=second,position=reset,target=target,**opts),33)
        for _ in range(73):
            emit(25,1,0,1)
        emit(2,1,1)
        emit(2,1,0)
        emit(2,1,221)
        emit(5,0,82)
        emit(5,0,27)
        emit(3,2,4,1)
        position(True)
    else:
        prefix=through(whales(profile,index=600,zone=zone,script=script),445)
        labels={}
        signals=0
        for pc,(op,m,k,v,_) in enumerate(prefix):
            labels[pc]=len(code)
            if op==1:
                v=labels[v]
            emit(op,k,v,m)
            if op==5 and v==445:
                signals+=1
                if signals==1:
                    write(first)
                    walk()
                    request(379)
                if signals==3:
                    write(second)
                    relocate(reset)
                    request(351)
                    walk()
        require(signals==9,'unexpected signal count')
    relocate(shore)
    if detail:
        position(True)
    ref(3)
    ref(4)
    emit(5,0,23)
    emit(5,0,34)
    if detail:
        position(True)
    ref(3)
    emit(2,4,3,1)
    emit(2,1,390)
    emit(2,2,bits(1.))
    emit(7,2)
    emit(23,1)
    emit(5,0,20)
    emit(2,1,200)
    emit(5,0,17)
    if detail:
        for age in range(96):
            if age:
                emit(25,1,0,1)
            position(age==0 or age in DETAIL)
            ref(3)
            emit(5,0,64)
            emit(3,6)
    else:
        position()
        camera(1,6,(10,-3,10))
        camera(2,6,(2,-3,0))
        view()
        camera(3,6,(10,-2,10),3.)
        view()
        wait(1.,1)
        view()
        camera(4,3,(0,-8,0),5.)
        view()
        wait(1.9,0)
        view()
        camera(3,7,None,3.)
        view()
        position()
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    n=4 if detail else 7
    names=b''.join(f'o{i}\0'.encode() for i in range(1,n+1))
    head=b'LHVM'+words(7,n)+names+words(len(code))
    table=words(1,1,1)+b'Shore\0probe.txt\0'+words(1,n,0,0,0,1,0)
    return head+b''.join(words(*r) for r in code)+table,len(code)+1


def context(engine,world,zone):
    # Evaluate the previous, uninterrupted walk independently to get the
    # last two integer cells and height just before the new command.
    script=world/'bw120.chl'
    p=destination(script)
    first,second,reset,target=operands(script)
    opts=case(552,zone,script)
    opts['departure']=(*opts['departure'][:4],True,True)
    prior,_=redirect("bw120",rate=second,position=reset,target=target,**opts)
    state=run(engine,"bw120",prior,"probe-scene","auto",world/"bw120.txt",world/"bw120.edt",
              world/"bw120.lnd","--session=0000,dialogue,trace")
    cells={t:(x,z,y) for t,obj,x,z,y in state["resident_motion"] if obj==3}
    require(not state["stop"] and 371 in cells and 372 in cells,"missing prior route")
    before=vector(cells[372][:2])
    def pair(v):
        return fixed(v[0]),fixed(v[2])
    goal=pair(target)
    dx,dz=(a-b for a,b in zip(goal,pair(reset)))
    ratio=256*min(abs(dx),abs(dz))//max(abs(dx),abs(dz))
    angle=int(math.atan(ratio/256)*1024/math.pi)
    if abs(dx)<abs(dz):
        angle=512-angle
    if dx<0:
        angle=1024-angle
    if dz<0:
        angle=(2048-angle)%2048
    curves=guides(world/'bw120.edt')
    marker=curves[0][1][1][0][0]
    point=vector(pair(p))
    x,_,z=map(number,point)
    yaw=single(math.atan2(marker[2]-z,marker[0]-x))
    if yaw<0:
        yaw=single(yaw+single(2*math.pi))
    degrees=single(single(yaw/single(2*math.pi))*360)
    direction=tuple(a-b for a,b in zip(pair(marker),pair(p)))
    return dict(raw=tuple(map(bits,p)),point=point,cell=pair(p),goal=goal,curves=curves,
                marker=tuple(map(bits,marker)),yaw=yaw,heading=int(single(yaw*single(1024/math.pi)))&2047,
                before=(before[0],cells[372][2],before[2]),rate=fixed(second),direction=direction,
                old=bits(angle*360/2048),new=bits(degrees),
                velocity=tuple((a-b)&0xffffffff for a,b in zip(cells[372][:2],cells[371][:2])))


def saved_actor(data,context,index):
    # Check only the measured form. The saved walk and old destination
    # survive even though property 7 now reports a stationary actor.
    rows=[]
    for match in re.finditer(rb"\x06\0\0\0\0\0\0\0....\0\0\0\0@",data,re.S):
        row=data[match.start()+17:match.start()+304]
        if len(row)==287 and struct.unpack_from("<I",row,14)[0]==2195:
            rows.append(row)
    require(len(rows)==1,"missing or duplicate shore actor")
    def word(at):
        return struct.unpack_from("<I",rows[0],at)[0]
    def pair(at):
        return word(at),word(at+4)
    require(pair(0)==pair(18)==context['cell'] and word(8)==word(26)==0 and
            pair(64)==pair(148)==context['goal'] and word(184)==383 and
            word(42)==bits(context['yaw']) and word(56)&0xffff==context['heading'] and
            word(54)&0xffff==context['rate'] and (word(80),word(88))==context['velocity'] and
            word(100)==0x4c817 and word(127)==261 and word(239)==1 and
            word(279)==390 and word(176)==(0 if index==601 else 407),"different shore actor at exit")
    repeats=struct.unpack_from("<i",rows[0],283)[0]
    require(repeats<0,"missing negative animation counter")
    return repeats,word(104)


def read(folder):
    with (folder/'first.log').open('rb') as stream:
        return parse_frames(stream,'bw120',batch_limit=110,frame_limit=146)


def expected(index,observed,frames,c,paths):
    # Reuse the already checked independent prefixes. 602 interleaves
    # just the two movement commands with the listener and path control.
    prior=read(observed/'sync583/bw120')[1]
    if index==601:
        rows={t:row for t,row in prior.items() if t<299}
        rows[299]=prior[299][:-7]
    else:
        prefix=read(observed/'sync600/bw120')[1]
        rows={t:row for t,row in prefix.items() if t<372}
        rows[267]=rows[267]+prior[267][4:10]+prior[267][17:24]
        rows[299]=rows[299]+prior[299][7:13]+prior[299][20:24]+prior[299][31:33]+prior[299][40:45]
    def pop(*v):
        return [('POP',x) for x in v]
    def push(v):
        return [('PUSH',x,3) for x in v]
    def sample(xyz,angle,moving):
        return (pop(3)+push(xyz)+pop(3,2)+[('PUSH',angle,2)]+pop(3,7)+[('PUSH',moving,6)]
                +pop(3,11)+[('PUSH',bits(c['rate']*10/65536),2)])
    marker=c['marker']
    point=c['point']
    after=sample(point,c['new'],0)
    if index==601:
        row=pop(221)+push(marker)+pop(*reversed(marker),0,1)+[('PUSH',4,4)]+pop(4)
        row+=sample(c['before'],c['old'],1)
    else:
        row=pop(0)
    row+=pop(*reversed(c['raw']),3)
    if index==601:
        row+=sample(point,c['old'],0)
    row+=pop(4)+push(marker)+pop(*reversed(marker),3)
    if index==601:
        row+=after
    row+=pop(0xffffffff,390,3,200,3)
    if index==601:
        for age in range(96):
            item=after if age in DETAIL or not age else pop(3)+push(point)
            rows[372+age]=(row if not age else [])+item+pop(3)+[('PUSH',0,6)]
        return rows
    # This independent control has no camera ownership. Readbacks stay
    # stable across each command. Allow slight focus-height drift between
    # updates. These reads do not measure a controlled camera trajectory.
    def command(handle,xyz,offset,seconds=None):
        target=[bits(number(v)+d) for v,d in zip(xyz,offset)]
        delay=[] if seconds is None else pop(bits(seconds))
        return pop(handle)+push(xyz)+delay+pop(*reversed(target))
    initial=None
    def view(t,at):
        nonlocal initial
        part=frames.get(t,[])[at:at+6]
        require(len(part)==6 and all(item[0]=='PUSH' and item[2]==3 and math.isfinite(number(item[1]))
                for item in part),'missing camera read')
        if initial is None:
            initial=part
        require(part[:4]==initial[:4] and part[5]==initial[5] and
                abs(number(part[4][1])-number(initial[4][1]))<.000003,'unexpected camera change')
        return part
    first=vector(paths[0][21])
    second=vector(paths[1][50])
    row+=pop(3)+push(point)+command(6,first,(10,-3,10))+command(6,first,(2,-3,0))
    pose=view(372,len(row))
    rows[372]=row+pose+command(6,first,(10,-2,10),3.)+pose
    pose=view(382,1)
    rows[382]=pop(1)+pose+command(3,point,(0,-8,0),5.)+pose
    pose=view(401,1)
    rows[401]=pop(0)+pose+command(7,second,(0,0,0),3.)+pose+pop(3)+push(point)
    return rows


def variants(source):
    """Change one input of 601, preserving the previous synthetic route."""
    at=table_offset(source)
    n=struct.unpack_from('<I',source,at-4)[0]
    def pc(j):
        return struct.unpack_from('<4I',source,at+j*20)
    def last(service):
        return max(j for j in range(n) if pc(j)==(5,0,0,service))
    def change(j,op):
        b=bytearray(source)
        struct.pack_into('<4I',b,at+20*j,*op)
        return bytes(b)
    pos,play,query,marker=map(last,(24,20,64,82))
    for j,value,reason in ((pos-7,1,'unbound_sys'),(pos-4,bits(1.),'resident_reposition_height'),
                           (marker-1,230,'resident_shore_marker'),(play-4,389,'resident_animation_sequence'),
                           (play-3,bits(2.),'resident_animation_sequence')):
        yield change(j,(*pc(j)[:3],value)),372,reason
    yield change(play-6,(25,1,1,0)),372,'resident_shore_sequence'
    # Delay only the final query to the first unsupported age.
    offset=at+20*(query-1)
    extra=bytearray(source[:offset]+words(25,1,1,0,query)+source[offset:])
    for field in (at-4,at+12,at+(n-2)*20+12):
        struct.pack_into('<I',extra,field,struct.unpack_from('<I',extra,field)[0]+1)
    yield bytes(extra),468,'resident_loop_unverified'


def compare_live(live,world,source,index,c,*,negative=False):
    with tempfile.TemporaryDirectory() as work,client(live) as play:
        out=Path(work)
        target=out/'world'
        target.mkdir()
        for ext in ('txt','edt','lnd','bwmesh','camera'):
            name='bw120.'+ext
            shutil.copyfile(world/name,target/name)
        def run_case(raw):
            (target/'bw120.chl').write_bytes(raw)
            play('open','bw120','auto',target,out/'scenario.bwslot')
            for n in range(0,512,64):
                data=play("step",n,64)
                if data['state']['ended']:
                    return data['state'],data['residents']
            raise ValueError("unbounded native probe")
        state,residents=run_case(source)
        actor=next(r for r in residents if r['id']==3)
        require(not actor['moving'] and tuple(map(bits,actor['position']))==c['point'] and
                actor['walk']==[*c['direction'],73*c['rate']] and actor['restarted_at']==299 and
                state['resident_routes'][-1]==[299,3,383,*c['goal'],73],"different native shore actor")
        tick,task,mover,mark,yaw,heading,moving=state['resident_focus'][-1]
        require((tick,task,mover,mark,moving)==(372,1,3,4,0) and bits(yaw)==bits(c['yaw']) and
                heading==c['heading'] and state['resident_animations'][-1]==[372,1,3,390,0xffffffff],
                "different native bearing or animation")
        if index==601:
            require(state['turns']==467 and not state['stop'] and state['instructions']==2210 and
                    state['resident_played']==[[t,1,3,390,0] for t in range(372,468)],
                    "different native animation reads")
        else:
            require(state['turns']==372 and state['stop']=='camera_control_required' and
                    state['operand']==1 and state['instructions']==1615,
                    "changed native boundary without camera ownership")
        refused=0
        if negative and index==601:
            for raw,tick,reason in variants(source):
                failed,_=run_case(raw)
                require(failed['turns']==tick and failed['stop']==reason,
                        f"expected {reason}, got {failed['stop']}")
                refused+=1
        return dict(native_end=state['turns'],native_stop=state['stop'],refused=refused)


def verify(engine,world,observed,zone,*,live=None,negative=False):
    require(not negative or live,"--negative requires --live")
    c=context(engine,world,zone)
    cases=[]
    for index,last,count in ((601,467,2210),(602,401,1837)):
        folder=observed/f'sync{index}/bw120'
        source,_=program("bw120",index=index,zone=zone,script=world/'bw120.chl')
        require(source==(folder/'marker.chl').read_bytes(),"changed synthetic program")
        event,frames=read(folder)
        save=snapshot("bw120",folder,engine,source,"first")
        require(event["closed"] and save["state_roundtrip"] and save["program_prefix_matched"] and
                event["updates"]==save["ticks"] and not save["tasks"] and save["highest_task"]==1 and
                save["instructions"]==count and max(frames)==last and save['ticks']>=last,
                "different exit state")
        paths=[]
        data=checked_slot(folder,"first","bw120",player="_T_e_s_t")
        if index==602:
            age=save['ticks']-351
            paths=[trajectory(pair,age) for pair in c['curves']]
            check_exit(data,paths,age)
        expected_rows=expected(index,observed,frames,c,paths)
        require(expected_rows==frames,"different shore commands, observations or timing")
        repeats,elapsed=saved_actor(data,c,index)
        result=dict(case=index,issued=372,last=last,exit=save['ticks'],instructions=count,
                    stack_operations=sum(map(len,frames.values())),counter=repeats,elapsed=elapsed)
        if live:
            result.update(compare_live(live,world,source,index,c,negative=negative))
        cases.append(result)
    return dict(cases=cases,stationary_queries=96,camera_commands=[372,382,401])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","world","observed","zone"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--live",type=Path,help="also compare native actors")
    parser.add_argument("--negative",action="store_true",help="also reject seven synthetic mutations")
    print(json.dumps(verify(**vars(parser.parse_args()))))
