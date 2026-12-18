"""Private controls for the BW sequence request and release of temporary objects."""
from pathlib import Path
import argparse
import json
import re
import tempfile
import math
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.bw_listener_probe import recording,read_records
from tools.bw_facing_probe import layout
from tools.bw_sea_dialogue_probe import parameters as camera_target,read_pose
from tools.bw_whale_probe import guides,trajectory,single as f,vector as sea,check_exit
from tools.check_live_session import client
from tools.resident_motion_probe import fixed
from tools.bw_boy_probe import table_offset
from tools.bw_facing_probe import parameters as earlier
from tools.bw_sea_dialogue_probe import program as scene
from tools.property_probe import bits
from tools.resident_motion_probe import number
from tools.start_events import require


def parameters(script):
    raw=script.read_bytes()
    at=table_offset(raw)
    def op(pc):
        return struct.unpack_from('<4I',raw,at+20*pc)
    for pc,k in ((46056,203),(46059,48),(46063,48),(46072,24),(46079,20),(46081,17),
                 (46097,24),(46100,23),(46101,34),(46108,20),(46110,17),(46113,23),(46114,34),
                 (46135,24),(46138,23),(46139,34),(46146,20),(46148,17),(46150,326),(46152,326)):
        require(op(pc)==(5,0,0,k),'unverified order')
    for pc,i in ((46057,228),(46061,229)):
        require(op(pc)==(2,1,2,i) and op(pc+1)==(2,0,1,0) and op(pc+3)==(23,1,2,i),
                'different release command')
    require(op(46054)==(2,0,6,1) and op(46055)==(2,0,1,1) and
            op(46153)==(2,0,2,bits(4.5)),'different sequence request or wait')
    for pc,clip in ((46075,390),(46104,334),(46142,335)):
        require(op(pc)==(2,0,1,clip) and op(pc+1)==(2,0,2,bits(1.)) and op(pc+2)==(7,0,2,0),
                'different repeating animation')
    def scalar(pc):
        require(op(pc)[:3]==(2,0,2) and math.isfinite(number(op(pc)[3])),'unexpected literal')
        return number(op(pc)[3])
    prior,_=earlier(script)
    require(tuple(scalar(pc) for pc in (46116,46117,46120,46122,46123,46125,46089,46091))==prior[4:],
            'changed listener expressions')
    return tuple(scalar(pc) for pc in (46066,46068,46070))


def program(profile,*,index,zone,script):
    require(index in (628,629) and profile=='bw120','unsupported sequence control')
    point=parameters(script)
    raw,n=scene(profile,index=620,zone=zone,script=script)
    at=table_offset(raw)
    prefix=list(struct.iter_unpack('<5I',raw[at:at+(n-1)*20]))
    code=prefix[:-7]
    require(code[-10][:4]==(5,0,0,243) and prefix[-7][:4]==(5,0,0,129),'unexpected fade control')
    def emit(op,kind,value=0,mode=0):
        code.append((op,mode,kind,value,len(code)+1))
    def ref(i):
        emit(2,2,i,1)
    def xyz():
        for _ in range(3):
            emit(3,3)
    def view():
        for s in (5,6):
            emit(5,0,s)
            xyz()
    def valid(i):
        ref(i)
        emit(5,0,256)
        emit(3,6)
    def fading():
        emit(5,0,243)
        emit(3,6)
    def focus(i,j):
        ref(i)
        ref(j)
        emit(5,0,23)
        emit(5,0,34)
    def clip(i,value):
        ref(i)
        emit(2,4,i,1)
        emit(2,1,value)
        emit(2,2,bits(1.))
        emit(7,2)
        emit(23,1)
        emit(5,0,20)
        emit(2,1,200)
        emit(5,0,17)
    def actors(full):
        for i in (3,2,1):
            ref(i)
            emit(5,0,23)
            xyz()
            for prop in ((2,7,11) if full else (2,)):
                emit(2,1,prop)
                ref(i)
                emit(5,2,21)
                emit(3,1)
            ref(i)
            emit(5,0,64)
            emit(3,6)
    valid(6)
    valid(7)
    emit(2,6,1)
    emit(2,1,1)
    emit(5,0,203)
    fading()
    if index==628:
        view()
        valid(6)
        valid(7)
        actors(True)
        for t in range(1,47):
            emit(25,1,0,1)
            if t in (1,2,10,20,40,41,45,46):
                fading()
                view()
                valid(6)
                valid(7)
    else:
        for i in (6,7):
            ref(i)
            emit(2,1,0)
            emit(5,0,48)
            emit(23,2,i,1)
            valid(i)
        ref(3)
        for v in point:
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,24)
        clip(3,390)
        # Reuse only the two arithmetic expressions of the synthetic
        # placement test. The next requests reverse their order.
        end=max(j for j,r in enumerate(prefix) if r[:4]==(5,0,0,24))
        mid=max(j for j,r in enumerate(prefix[:end]) if r[:4]==(5,0,0,24))
        start=max(j for j,r in enumerate(prefix[:mid]) if r[:4]==(2,1,2,1))
        for i,lo,hi in ((2,mid+1,end+1),(1,start,mid+1)):
            require(prefix[lo][:4]==(2,1,2,i),'different actor')
            for op,mode,kind,value,_ in prefix[lo:hi]:
                require(op in (2,4,5,6,7,23,29),'different literal expression')
                emit(op,kind,value,mode)
            focus(i,3)
            clip(i,336-i)
            if i==2:
                focus(3,2)
        actors(False)
        retry=len(code)
        emit(2,2,bits(4.5))
        emit(21,2)
        emit(1,1,retry)
        emit(2,6,1)
        emit(5,0,445)
        fading()
        view()
        actors(True)
        for t in range(1,4):
            emit(25,1,0,1)
            fading()
            view()
            actors(True)
    for service in (129,31,121):
        emit(5,0,service)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    return raw[:at-4]+words(len(code))+b''.join(words(*r) for r in code)+raw[at+(n-1)*20:],len(code)+1


def arranged(script):
    point=parameters(script)
    actors,goal,cams=layout(script)
    cell=fixed(point[0]),fixed(point[2])
    actors[3]=dict(cell=cell,position=sea(cell),raw=tuple(map(bits,point)))
    for i,j in ((2,3),(3,2),(1,3)):
        dx,dz=(f(number(actors[j]['position'][k])-number(actors[i]['position'][k])) for k in (0,2))
        yaw=f(math.atan2(dz,dx))
        if yaw<0:
            yaw=f(yaw+f(2*math.pi))
        actors[i].update(target=j,yaw=yaw,bearing=int(yaw*1024/math.pi),
                         degrees=f(f(yaw/f(2*math.pi))*360))
    return actors,cams


def compare_live(live,world,actors):
    with tempfile.TemporaryDirectory() as work,client(live) as play:
        play('open','bw120',510,world,Path(work)/'test.bwslot')
        n=0
        while n<580:
            before=play('step',n,min(64,580-n))
            state=before['state']
            require(not state['ended'] and state['turns']>n,'early stop')
            n=state['turns']
        require(state['intro']==dict(tick=580,id=1,pending=True) and state['pc']==46057 and
                state['tick']==state['turns']==580 and state['intro_music']==[8,54] and
                state['instructions']==78372 and [w['track'] for w in state['whales']]==[21,20],
                'different video request')
        play('step',580,1,error='BW intro is playing.')
        play('intro',579,12,error='Stale turn.')
        play('intro',580,1602,error='Invalid BW intro position.')
        require(play('state')==before,'invalid requests changed the pause')
        for frame in (1,800,1600):
            mid=play('intro',580,frame)
            require(mid['state']['tick']==mid['state']['turns']==580 and
                    mid['state']['instructions']==78372 and mid['state']['intro']['pending'] and
                    mid['state']['film_frame']==frame and mid['state']['camera_pose']==state['camera_pose'],
                    'world advanced during video')
        play('intro',580,1599,error='Invalid BW intro position.')
        saved=play('save')
        final=play('intro',580,1601)
        require(play('load')==saved and play('intro',580,1601)==final,'changed on movie resume')
        play('intro',580,1601,error='No pending BW intro.')
        require(play('state')==final,'duplicate confirmation changed state')
        end=final['state']
        require(end['film_frame']==1601 and end['intro']==dict(tick=580,id=1,pending=False) and not end.get('whales') and
                not final.get('fade_opacity') and end['turns']==580,'different post-video state')
        if end['stop']:
            require(end['pc']==46150 and end['operand']==326 and end['tick']==580 and
                    end['instructions']==78465,'unexpected post-video boundary')
        residents={a['id']:a for a in final['residents']}
        for i,item in actors.items():
            resident=residents[52+i]
            require(not resident['moving'] and tuple(map(bits,resident['position']))==item['position'],
                    'different native arrangement')
        for i,entry in zip((2,3,1),end['resident_focus'][-3:]):
            item=actors[i]
            require(entry[:4]==[580,18,52+i,52+item['target']] and
                    bits(entry[4])==bits(item['yaw']) and entry[5:]==[item['bearing'],0],
                    'different native focus')
        require(end['resident_animations'][-3:]==[[580,18,55,390,4294967295],
                [580,18,54,334,4294967295],[580,18,53,335,4294967295]],'different native loops')
        complete=play('save')
        require(play('load')==complete,'confirmation lost on resume')
        return dict(tick=580,video_frames=1601,pc=end['pc'],operand=end['operand'],
                    instructions=end['instructions'])


def initial(script,paths):
    actors,goal,cams=layout(script)
    mark=paths[0][1][1][0][0]
    x,_,z=map(number,goal)
    yaw=f(math.atan2(mark[2]-z,mark[0]-x))
    if yaw<0:
        yaw=f(yaw+f(2*math.pi))
    actors[3]=dict(position=goal,yaw=yaw,degrees=f(f(yaw/f(2*math.pi))*360),
                   bearing=int(yaw*1024/math.pi))
    return actors


def compare_stack(index,frames,script,actors):
    def pop(*v):
        return [('POP',x) for x in v]
    def push(xyz):
        return [('PUSH',x,3) for x in xyz]
    def flag(value):
        return [('PUSH',value,6)]
    def valid(i,value):
        return pop(i)+flag(value)
    def sample(full):
        row=[]
        for i in (3,2,1):
            item=actors[i]
            row+=pop(i)+push(item['position'])
            row+=pop(i,2)+[('PUSH',bits(item['degrees']),2)]
            if full:
                rate=bits(fixed(number(bits((3+i)/10)))*(10/65536))
                row+=pop(i,7)+flag(0)+pop(i,11)+[('PUSH',rate,2)]
            row+=pop(i)+flag(int(index==628 and i!=3))
        return row
    first=frames[578][1:7]
    read_pose(first)
    last=push(map(bits,camera_target(script)))+push(actors[2]['position'])
    verified=valid(6,1)+valid(7,1)
    row=flag(1)+first+verified+pop(1,1)+flag(1)
    wanted={}
    if index==628:
        wanted[578]=row+first+verified+sample(True)
        for t in (579,580,588,598,618,619,623,624):
            wanted[t]=flag(1)+last+verified
    else:
        def position(i):
            return pop(*reversed(actors[i]['raw']),i)
        def focus(i):
            j=actors[i]['target']
            point=actors[j]['position']
            return pop(j)+push(point)+pop(*reversed(point),i)
        def clip(i):
            return pop(4294967295,390 if i==3 else 336-i,i,200,i)
        for i in (6,7):
            # Deletion consumes mode and handle. Clearing the local also
            # releases its old handle, then SYS256 reads a null reference.
            row+=pop(0,i,i)+valid(0,0)
        row+=position(3)+clip(3)+position(2)+focus(2)+clip(2)+focus(3)
        row+=position(1)+focus(1)+clip(1)
        wanted[578]=row+sample(False)
        for t in range(623,627):
            wanted[t]=(pop(1) if t==623 else [])+flag(1)+last+sample(True)
    require([t for t in frames if t>=578]==list(wanted),'different sequence timing')
    for t,row in wanted.items():
        require(len(frames[t])==len(row),f'different stack size at {t}')
        for j,(a,b) in enumerate(zip(frames[t],row)):
            require(a==b,f'different observation at {t}/{j}')


def stored(index,data,paths,actors):
    if index==628:
        check_exit(data,[trajectory(p,139) for p in paths],139)
    else:
        # The same two records isolated by bw_whale_probe are absent here.
        for marker in re.finditer(rb"\x97\0\0\0\0\0\0\0....\0\0\0\0",data,re.S):
            row=data[marker.start()+17:marker.start()+59]
            require(len(row)!=42 or struct.unpack_from('<I',row,14)[0]!=1946,
                    'a deleted guide is still present in the save')
    rows=read_records(data)
    for i,actor in actors.items():
        def u(at):
            return struct.unpack_from('<I',rows[i],at)[0]
        cell=(u(0),u(4))
        require(cell==(u(18),u(22)) and u(8)==u(26)==0 and sea(cell)==actor['position'] and
                u(42)==bits(actor['yaw']) and u(56)&65535==actor['bearing'] and
                u(184)==(383 if i==3 else 385) and u(279)==(390 if i==3 else 336-i) and
                (u(283)>=2**31 if index==629 or i==3 else u(283)==0),
                'different saved actor pose or loop')


def verify(engine,world,observed,zone,*,live=None):
    script=world/'bw120.chl'
    paths=guides(world/'bw120.edt')
    reports=[]
    for index,count in ((628,3273),(629,3588)):
        raw,_=program('bw120',index=index,zone=zone,script=script)
        folder=observed/f'sync{index}/bw120'
        require((folder/'marker.chl').read_bytes()==raw,'different control program')
        save,frames,data=recording(engine,observed,index,raw)
        require(save['instructions']==count and save['ticks']>=max(frames),'different exit')
        actors=initial(script,paths) if index==628 else arranged(script)[0]
        compare_stack(index,frames,script,actors)
        stored(index,data,paths,actors)
        reports.append(dict(case=index,request=578,last=max(frames),exit=save['ticks'],instructions=count,
                            operations=sum(len(row) for t,row in frames.items() if t>=578)))
    if live:
        reports[-1]['live']=compare_live(live,world,actors)
    return reports


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('engine','world','observed','zone'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--live',type=Path,help='also compare native entry 510 with the optional film bound')
    print(json.dumps(verify(**vars(parser.parse_args()))))
