"""Private paired listener orientation and next camera commands."""
from pathlib import Path
import argparse
import json
import tempfile
import math
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from sdk.terrain import decode
from tools.bw_boy_probe import destination
from tools.bw_landing_probe import routes,vector
from tools.bw_listener_probe import recording,read_records,horizontal
from tools.bw_shore_view_probe import invert,poly
from tools.bw_whale_probe import guides,trajectory,check_exit,single as f,vector as sea
from tools.check_live_session import client
from tools.resident_motion_probe import fixed
from tools.bw_boy_probe import table_offset
from tools.bw_landing_probe import program as scene
from tools.property_probe import bits
from tools.resident_motion_probe import number
from tools.start_events import require


def parameters(script):
    raw=script.read_bytes()
    at=table_offset(raw)
    def op(pc):
        return struct.unpack_from('<4I',raw,at+20*pc)
    def scalar(pc):
        cmd=op(pc)
        require(cmd[:3]==(2,0,2) and math.isfinite(number(cmd[3])),'unexpected literal')
        return number(cmd[3])
    for pc,k in ((45872,24),(45888,24),(45892,34),(45896,34),(45907,1),(45918,2),
                 (45922,3),(45928,20),(45930,17),(45939,20),(45941,17),(45951,1),(45958,2),
                 (45961,458),(45970,340),(45978,3),(45986,4)):
        require(op(pc)==(5,0,0,k),'unverified sequence')
    require(op(45870)==op(45886)==(29,0,1,0) and op(45925)==(2,0,1,334) and
            op(45936)==(2,0,1,335) and scalar(45926)==scalar(45937)==4 and
            scalar(45931)==number(bits(.2)) and scalar(45942)==number(bits(2.8)) and
            scalar(45977)==scalar(45985)==8,'different expression or timing')
    a=tuple(scalar(pc) for pc in (45039,45041,45044,45048,45853,45854,45857,45859,45860,45862,45880,45882))
    vectors=[tuple(scalar(pc+d) for d in (0,2,4)) for pc in (45945,45952,45971,45979)]
    return a,vectors


def program(profile,*,index,zone,script):
    require(index in (613,614) and profile=='bw120','unsupported listener control')
    full=index==613
    args,vectors=parameters(script)
    raw,n=scene(profile,index=index-2,zone=zone,script=script)
    at=table_offset(raw)
    code=list(struct.iter_unpack('<5I',raw[at:at+(n-1)*20]))
    if full:
        code=code[:-4]
    else:
        yields=[j for j,r in enumerate(code) if j>1128 and r[:4]==(25,1,1,0)]
        require(len(yields)==21,'unexpected measurements')
        code=code[:yields[17]+1]
    def emit(op,kind,value=0,mode=0):
        code.append((op,mode,kind,value,len(code)+1))
    def ref(i):
        emit(2,2,i,1)
    def scalar(v):
        emit(2,2,bits(abs(v)))
        if v<0:
            emit(7,2)
    def point(v):
        for x in v:
            scalar(x)
            emit(23,3)
    def discard():
        for _ in range(3):
            emit(3,3)
    def view():
        for s in (5,6):
            emit(5,0,s)
            discard()
    def camera(service,obj=None,offset=None,seconds=None):
        if obj:
            ref(obj)
            emit(5,0,23)
        if offset is not None:
            point(offset)
            if obj:
                emit(4,3)
        if seconds:
            scalar(seconds)
        emit(5,0,service)
        view()
    def whales():
        for i in (6,7):
            ref(i)
            emit(5,0,256)
            emit(3,6)
            ref(i)
            emit(5,0,23)
            discard()
    def sample(detail):
        for i in (1,2):
            ref(i)
            emit(5,0,23)
            discard()
            if detail:
                for v in (2,7,11):
                    emit(2,1,v)
                    ref(i)
                    emit(5,2,21)
                    emit(3,1)
    def played(i):
        ref(i)
        emit(5,0,64)
        emit(3,6)
    def wait(seconds,flag):
        retry=len(code)
        scalar(seconds)
        emit(21,2)
        emit(1,1,retry)
        emit(2,6,flag)
        emit(5,0,445)
    def animation(i,clip):
        ref(i)
        emit(2,4,i,1)
        emit(2,1,clip)
        scalar(4.)
        emit(23,1)
        emit(5,0,20)
        emit(2,1,200)
        emit(5,0,17)
    if not full:
        view()
        whales()
        sample(False)
    x,z,base_x,base_z,x1,d1,y1,z1,d2,d3,d4,d5=args
    ref(1)
    scalar(x1)
    scalar(d1)
    emit(4,2)
    emit(23,3)
    point((y1,))
    scalar(z1)
    scalar(d2)
    emit(6,2)
    scalar(d3)
    emit(4,2)
    emit(23,3)
    for a,b in ((x,base_x),(z,base_z)):
        scalar(a)
        scalar(b)
        emit(6,2)
        emit(23,3)
    emit(2,3,0)
    emit(29,1)
    emit(4,3)
    emit(5,0,24)
    ref(2)
    point((x,0.,z,d4,-d5))
    emit(2,3,0)
    emit(29,1)
    emit(4,3)
    emit(5,0,24)
    sample(full)
    for i in (2,1):
        ref(i)
        ref(3)
        emit(5,0,23)
        emit(5,0,34)
    if full:
        sample(True)
    else:
        camera(1,6,(0,-1,0))
        camera(2,3,(0,-2,0))
        camera(3,3,None,5.)
    animation(2,334)
    if full:
        wait(.2,1)
        sample(True)
        played(2)
        animation(1,335)
        played(1)
        wait(2.8,0)
        sample(True)
        played(2)
        played(1)
        whales()
    else:
        for tick in range(445,491):
            emit(25,1,0,1)
            view()
            whales()
            sample(False)
            if tick==446:
                animation(1,335)
            played(2)
            if tick>=446:
                played(1)
            if tick==474:
                for s,v in enumerate(vectors,1):
                    camera(s,None,v,8. if s>2 else None)
        for service in (129,31,121):
            emit(5,0,service)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    return raw[:at-4]+words(len(code))+b''.join(words(*r) for r in code)+raw[at+(n-1)*20:],len(code)+1


def layout(script):
    (x,z,base_x,base_z,x1,d1,y1,z1,d2,d3,d4,d5),cams=parameters(script)
    a=f(f(x1+d1)+f(x-base_x)),y1,f(f(f(z1-d2)+d3)+f(z-base_z))
    b=f(x+d4),0.,f(z-d5)
    boy=destination(script)
    goal=sea((fixed(boy[0]),fixed(boy[2])))
    actors={}
    for i,xyz in enumerate((a,b),1):
        cell=fixed(xyz[0]),fixed(xyz[2])
        location=sea(cell)
        dx,dz=(f(number(goal[j])-number(location[j])) for j in (0,2))
        yaw=f(math.atan2(dz,dx))
        if yaw<0:
            yaw=f(yaw+f(2*math.pi))
        actors[i]=dict(raw=tuple(map(bits,xyz)),cell=cell,position=location,yaw=yaw,
                       bearing=int(yaw*1024/math.pi),degrees=f(f(yaw/f(2*math.pi))*360))
    return actors,goal,cams


def stored(data,actors,paths):
    records=read_records(data)
    for i,item in actors.items():
        def u(at):
            return struct.unpack_from('<I',records[i],at)[0]
        def pair(at):
            return u(at),u(at+4)
        require(pair(0)==pair(18)==item['cell'] and u(8)==u(26)==0 and
                pair(64)==paths[i]['path'][-1][:2] and u(42)==bits(item['yaw']) and
                u(56)&65535==item['bearing'] and u(54)&65535==paths[i]['rate'] and
                u(100)==0x4c817 and u(184)==385-i and u(279)==336-i and 0<u(283)<=4,
                'different saved listener state')


def compare(index,frames,actors,goal,cams,old,paths,whales):
    full=index==613
    require([k for k in frames if k>=444]==([444,446,474] if full else list(range(444,491))),
            'different turn sequence')
    def pop(*v):
        return [('POP',x) for x in v]
    def push(xyz):
        return [('PUSH',x,3) for x in xyz]
    def played(i):
        return pop(i)+[('PUSH',0,6)]
    def fishes(t):
        result=[]
        for i,path in enumerate(whales,6):
            result+=pop(i)+[('PUSH',1,6)]+pop(i)+push(sea(path[t-351]))
        return result
    def sample(stage):
        result=[]
        for i in ((2,1) if full and not stage else (1,2)):
            p=paths[i]
            loc=actors[i]['position'] if stage else vector(p['path'][18])
            result+=pop(i)+push(loc)
            if full:
                angle=actors[i]['degrees'] if stage==2 else p['new']*360/2048
                result+=pop(i,2)+[('PUSH' if stage==2 else 'ANGLE',bits(angle),2)]
                result+=pop(i,7)+[('PUSH',int(stage==0),6)]
                result+=pop(i,11)+[('PUSH',bits(horizontal(p['rate'])),2)]
        return result
    eye=push(map(bits,old[6]+old[7]))
    row=(pop(0) if full else eye+fishes(444))+sample(0)
    for i in (1,2):
        row+=pop(*reversed(actors[i]['raw']),i)
    row+=sample(1)
    for i in (2,1):
        row+=pop(3)+push(goal)+pop(*reversed(goal),i)
    first=sea(whales[0][93])
    if full:
        row+=sample(2)
    else:
        row+=pop(6)+push(first)+pop(first[2],bits(-1.),first[0])+eye
        row+=pop(3)+push(goal)+pop(goal[2],bits(-2.),goal[0])+eye
        row+=pop(3)+push(goal)+pop(bits(5.),*reversed(goal))+eye
    expected={444:row+pop(4,334,2,200,2)}
    clock={}
    if full:
        expected[446]=pop(1)+sample(2)+played(2)+pop(4,335,1,200,1)+played(1)
        expected[474]=pop(0)+sample(2)+played(2)+played(1)+fishes(474)
    else:
        start=(number(first[0]),-1.,number(first[2]),number(goal[0]),-2.,number(goal[2]))
        end=tuple(map(number,goal))+start[3:]
        for lo,hi,d,a,b in ((444,475,5.,start,end),(474,491,8.,cams[0]+cams[1],cams[2]+cams[3])):
            ms=0
            elapsed=0.
            for t in range(lo+1,hi):
                pose=frames[t][:6]
                require(len(pose)==6 and all(item[0]=='PUSH' and item[2]==3 and
                        math.isfinite(number(item[1])) for item in pose),'missing camera reading')
                # Infer milliseconds from focus height. Check both camera vectors
                # independently against the script and the raw whale trajectory.
                time=invert(number(pose[4][1]),1.+a[4]-a[1],1.+b[4]-b[1],d)
                now=round(1000*time)
                clock[t]=now-ms
                elapsed=f(elapsed+f((now-ms)/1000))
                ms=now
                raw=[poly(d,x,y)(elapsed)[0] for x,y in zip(a,b)]
                lift=f(1.-raw[1])
                projected=[f(v+lift) if j in (1,4) else v for j,v in enumerate(raw)]
                require(0<clock[t]<200 and all(abs(x-number(y[1]))<.0005
                        for x,y in zip(projected,pose)),'different view')
                row=pose+fishes(t)+sample(2)
                if t==446:
                    row+=pop(4,335,1,200,1)
                row+=played(2)
                if t>=446:
                    row+=played(1)
                if t==474:
                    for s,v in enumerate(cams,1):
                        if s>2:
                            row+=pop(bits(8.))
                        row+=pop(*reversed(tuple(map(bits,v))))+pose
                expected[t]=row
    for t,row in expected.items():
        require(len(row)==len(frames[t]),f'different stack length at {t}')
        for j,(a,b) in enumerate(zip(row,frames[t])):
            if a[0]=='ANGLE':
                require(b[0]=='PUSH' and b[2]==2 and abs(a[1]-b[1])<=1,'different prior angle')
            else:
                require(a==b,f'different stack entry at {t}/{j}')
    return clock


def compare_live(live,world,actors,whales,frames,clock):
    with tempfile.TemporaryDirectory() as work,client(live) as play:
        play('open','bw120',510,world,Path(work)/'test.bwslot')
        n=0
        while n<443:
            result=play('step',n,min(64,443-n))
            n=result['state']['turns']
            require(not result['state']['ended'],'premature stop')
        def check(t):
            phase=50000+1000*sum(ms-100 for j,ms in clock.items() if j<=t)
            data=play('shot',t-1,0,phase)
            state=data['state']
            require(state['turns']==t and (not state['stop'] or
                    (t,state['pc']) in ((474,45970),(489,45996),(489,45998))),
                    'different native boundary')
            poses=state['camera_pose']
            require(all(abs(v-number(w[1]))<.0005 for v,w in zip(poses[0]+poses[1],frames[t][:6])),
                    f'different native view at {t}')
            residents={a['id']:a for a in data['residents']}
            require(state['resident_routes'][:2]==[[426,53,384,0,0,18],[426,54,383,0,0,18]],
                    'changed routes')
            for i,item in actors.items():
                actor=residents[i+52]
                entry=state['resident_focus'][-i]
                require(not actor['moving'] and tuple(map(bits,actor['position']))==item['position']
                        and entry[:4]==[444,18,i+52,55] and bits(entry[4])==bits(item['yaw']) and
                        entry[5:]==[item['bearing'],0],'different native resident')
                if t>=448-2*i:
                    require([448-2*i,18,52+i,336-i,4] in state['resident_animations'],'missing clip')
            age=t-351+int(not state['stop'])
            require(len(state['whales'])==2 and all(w['elapsed']==age and
                    tuple(map(bits,w['position']))==sea(path[age]) for w,path in zip(state['whales'],whales)),
                    f'different native whale at {t}')
            return data
        for t in range(444,466):
            check(t)
        saved=play('save')
        def finish():
            for t in range(466,490):
                data=check(t)
                if data['state']['stop']:
                    break
            return data
        final=finish()
        require(play('load')==saved and finish()==final,'different resumed camera')
        return dict(through=final['state']['turns'],resumed=465)


def verify(engine,world,observed,zone,*,live=None):
    script=world/'bw120.chl'
    terrain=decode((world/'bw120.lnd').read_bytes()).cells
    old,paths=routes(terrain,zone,script)
    actors,goal,cams=layout(script)
    whales=[trajectory(p,139) for p in guides(world/'bw120.edt')]
    reports=[]
    for index,count in ((613,2548),(614,4696)):
        raw,_=program('bw120',index=index,zone=zone,script=script)
        folder=observed/f'sync{index}/bw120'
        require((folder/'marker.chl').read_bytes()==raw,'different control program')
        save,frames,data=recording(engine,observed,index,raw)
        require(save['instructions']==count and save['ticks']>=490,'different exit')
        stored(data,actors,paths)
        check_exit(data,whales,139)
        clock=compare(index,frames,actors,goal,cams,old,paths,whales)
        reports.append(dict(case=index,issued=444,last=max(frames),exit=save['ticks'],instructions=count,
                            operations=sum(len(v) for t,v in frames.items() if t>=444),cameras=len(clock)))
    if live:
        reports[-1].update(compare_live(live,world,actors,whales,frames,clock))
    return reports


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('engine','world','observed','zone'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--live',type=Path,help='also compare native entry 510 with five or more lines')
    print(json.dumps(verify(**vars(parser.parse_args()))))
