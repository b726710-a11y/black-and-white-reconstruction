"""Private BW post-film hand, gestures, visual time and camera controls."""
from pathlib import Path
import argparse
import json
import math
import struct
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bw_intro_probe import program as scene,arranged,parameters as anchor
from tools.bw_boy_probe import table_offset
from tools.bw_listener_probe import recording,read_records
from tools.bw_sea_dialogue_probe import read_pose
from tools.bw_shore_view_probe import poly
from tools.bw_whale_probe import single as f,vector as sea
from tools.check_live_session import client
from tools.property_probe import bits
from tools.resident_motion_probe import number,fixed
from tools.start_events import require
from sdk.markers import words


def parameters(script):
    raw=script.read_bytes()
    at=table_offset(raw)
    def op(pc):
        return struct.unpack_from('<4I',raw,at+20*pc)
    for pc,k in ((46280,1),(46296,2),(46298,326),(46300,326),(46315,24),(46322,20),(46324,17),
                 (46327,289),(46331,34),(46335,34),(46339,34),(46346,340),(46355,20),(46357,17),
                 (46359,326),(46373,1),(46388,3),(46398,2),(46402,4),(46408,20),(46410,17),
                 (46419,20),(46421,17)):
        require(op(pc)==(5,0,0,k),'unverified hand sequence')
    for pc,key in ((46297,4),(46299,5),(46318,399),(46341,4420),(46352,307),(46358,5),
                   (46405,397),(46416,340)):
        require(op(pc)==(2,0,1,key),'different hand or animation request')
    for pc,t in ((46325,12.),(46326,460.),(46347,1.8),(46387,20.),(46401,30.),(46411,2.)):
        require(op(pc)==(2,0,2,bits(t)),'different timing')
    for pc,item in ((46428,4421),(46443,4422),(46455,279),(46463,279),(46474,279),
                    (46497,397),(46506,398),(46519,418)):
        require(op(pc)==(2,0,1,item),'different closing request')
    for pc,item in ((46433,340),(46435,64),(46448,340),(46452,34),(46481,64),(46484,64),
                    (46487,5),(46488,34),(46490,5),(46491,34),(46493,5),(46494,34),(46516,34)):
        require(op(pc)==(5,0,0,item),'different hand exit sequence')
    def at_float(i):
        require(op(i)[:3]==(2,0,2) and 0<=number(op(i)[3])<=4096,'invalid literal')
        return number(op(i)[3])
    x=f(at_float(45039)-at_float(45044))
    z=f(at_float(45041)-at_float(45048))
    def point(p,signs=(1,1,1)):
        pos=[]
        for sign in signs:
            pos.append(sign*at_float(p))
            p+=1
            if sign<0:
                require(op(p)==(7,0,2,0),'different sign')
                p+=1
            require(op(p)==(23,0,3,0),'different vector')
            p+=1
        require(op(p)==(2,1,2,241) and op(p+2)==(2,1,2,242) and op(p+4)==(2,0,3,0) and
                op(p+5)==(29,0,1,0) and op(p+6)==(4,0,3,0),'different offset')
        return f(pos[0]+x),pos[1],f(pos[2]+z)
    return point(46267),point(46281,(-1,-1,1)),point(46302),point(46360),point(46374)


def program(profile,*,index,script,zone):
    if index==654:
        return clock_program(profile,index=index,script=script)
    require(profile=="bw120" and index in (650,651,655,656,657),"unexpected hand stage probe")
    eye,target,boy,near,move=parameters(script)
    actors=arranged(script)[0]
    raw,n=scene(profile,index=629,zone=zone,script=script)
    at=table_offset(raw)
    old=list(struct.iter_unpack('<5I',raw[at:at+(n-1)*20]))
    code=old[:32]
    require(all(code[11+10*j][:4]==(3,1,2,j+1) for j in range(3)),'different creation prefix')
    def emit(op,kind,value=0,mode=0):
        code.append((op,mode,kind,value,len(code)+1))
    def ref(i):
        emit(2,2,i,1)
    def vector(v):
        for x in v:
            emit(2,2,bits(abs(x)))
            if x<0:
                emit(7,2)
            emit(23,3)
    def clip(i,value,loop=True):
        ref(i)
        emit(2,4,i,1)
        emit(2,1,value)
        emit(2,2,bits(1.))
        if loop:
            emit(7,2)
        emit(23,1)
        emit(5,0,20)
        emit(2,1,200)
        emit(5,0,17)
    def key(value):
        emit(2,1,value)
        emit(5,0,326)
    def say(text):
        emit(2,6)
        emit(2,1,text)
        for _ in range(3):
            emit(2,3)
        emit(2,6)
        emit(5,0,340)
    def read():
        for s in (5,6):
            emit(5,0,s)
            for _ in range(3):
                emit(3,3)
        for k in (4,5,13):
            emit(2,1,k)
            emit(5,0,327)
            emit(3,6)
        for i in (3,2,1):
            ref(i)
            emit(5,0,23)
            for _ in range(3):
                emit(3,3)
            emit(2,1,2)
            ref(i)
            emit(5,2,21)
            emit(3,1)
            ref(i)
            emit(5,0,64)
            emit(3,6)
        emit(5,0,113)
        emit(3,2)
        if index in (651,655,656,657):
            emit(2,6)
            emit(2,1,4422 if index in (656,657) and t>=87 else 4421 if index in (656,657) and t>=51 else 4420)
            emit(5,0,458)
            emit(3,6)
    for service in (30,120):
        emit(5,0,service)
        emit(3,1)
    emit(5,0,128)
    for t in range(3,{655:113,656:125,657:135}.get(index,68)):
        emit(25,1,0,1)
        if t==3:
            for i in (3,2,1):
                ref(i)
                vector(tuple(map(number,actors[i]['raw'])))
                emit(5,0,24)
                clip(i,390 if i==3 else 336-i)
        if t==8:
            vector(eye)
            emit(5,0,1)
            vector(target)
            emit(5,0,2)
            key(4)
            key(5)
            ref(3)
            vector(boy)
            emit(5,0,24)
            clip(3,399)
            if index in (651,655,656,657):
                emit(2,2,bits(12.))
                emit(2,2,bits(460.))
                emit(5,0,289)
            for i,j in ((3,1),(2,3),(1,3)):
                ref(i)
                ref(j)
                emit(5,0,23)
                emit(5,0,34)
            if index in (651,655,656,657):
                say(4420)
        if t==26 and index in (651,655,656,657):
            clip(3,307,False)
            key(5)
            vector(near)
            emit(5,0,1)
            vector(move)
            emit(2,2,bits(20.))
            emit(5,0,3)
            ref(2)
            emit(5,0,23)
            vector((0.,1.,0.))
            emit(4,3)
            emit(5,0,2)
            ref(2)
            emit(5,0,23)
            emit(2,2,bits(30.))
            emit(5,0,4)
            clip(1,397,False)
        if t==46 and index in (651,655,656,657):
            clip(2,340,False)
        if t==51 and index in (656,657):
            say(4421)
        if t==87 and index in (656,657):
            say(4422)
            ref(3)
            ref(1)
            emit(5,0,23)
            emit(5,0,34)
            clip(3,279,False)
            clip(1,279,False)
        if t==90 and index in (656,657):
            clip(2,279,False)
        if (t==123 and index==656) or (t==133 and index==657):
            for i in (2,1,3):
                ref(i)
                emit(5,0,5)
                emit(5,0,34)
            clip(2,397)
            clip(1,398)
            ref(2)
            ref(3)
            emit(5,0,23)
            emit(5,0,34)
            clip(3,418)
        if t>=6 and not (index in (656,657) and t in (6,7,10,12,14,16)) and not (index==657 and 29<=t<=43):
            read()
    for service in (129,31,121):
        emit(5,0,service)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    return raw[:at-4]+words(len(code))+b''.join(words(*r) for r in code)+raw[at+(n-1)*20:],len(code)+1


def clock_program(profile,*,index,script):
    require(profile=="bw120" and index==654,"unexpected time probe")
    raw=script.read_bytes()
    at=table_offset(raw)
    def op(pc):
        return struct.unpack_from('<4I',raw,at+20*pc)
    for pc,k in ((45166,112),(45168,288),(46327,289)):
        require(op(pc)==(5,0,0,k),'unverified visual time order')
    for pc,v in ((45165,7.3),(46325,12.),(46326,460.)):
        require(op(pc)==(2,0,2,bits(v)),'unverified visual time literal')
    require(op(45167)==(2,0,6,0),'different clock policy')
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append((op,mode,kind,value,len(code)+1))
    def read():
        emit(5,0,113)
        emit(3,2)
    emit(22,1)
    emit(25,1,0,1)
    emit(2,2,bits(7.3))
    emit(5,0,112)
    emit(2,6)
    emit(5,0,288)
    for service in (30,120):
        emit(5,0,service)
        emit(3,1)
    emit(5,0,128)
    for t in range(2,79):
        if t==8:
            read()
            emit(2,2,bits(12.))
            emit(2,2,bits(460.))
            emit(5,0,289)
        read()
        if t!=78:
            emit(25,1,0,1)
    for service in (129,31,121):
        emit(5,0,service)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    head=b'LHVM'+words(7,1)+b'test\0'+words(len(code))
    table=words(1,1,1)+b'ClockLook\0probe.txt\0'+words(1,1,0,0,0,1,0)
    return head+b''.join(words(*r) for r in code)+table,len(code)+1


def day_model(start,elapsed):
    script=(0.,3.5,7.5,8.,8.5,12.)
    dawn=f(f(.083)*12)
    next_hour=f(dawn+f(f(.07)*12))
    width=f(f(next_hour-dawn)*.25)
    sky=(0.,f(dawn-width),f(dawn+width),f(next_hour-width),f(next_hour+width),12.)
    def interpolate(hour,a,b):
        i=1
        while i<5 and hour>=a[i]:
            i+=1
        factor=f(f(hour-a[i-1])/f(a[i]-a[i-1]))
        return f(b[i-1]+f(factor*f(b[i]-b[i-1])))
    clock=interpolate(f(start),script,sky)
    step=f(f(f(12.-clock)/460.)*f(.1))
    for _ in range(elapsed):
        clock=min(12.,f(clock+step))
    return clock,interpolate(clock,sky,script)


def orientation(origin,target):
    dx,dz=(f(number(target[k])-number(origin[k])) for k in (0,2))
    yaw=f(math.atan2(dz,dx))
    if yaw<0:
        yaw=f(yaw+f(2*math.pi))
    return yaw,f(f(yaw/f(2*math.pi))*360),int(f(yaw*f(1024/f(math.pi)))) & 2047


def closeup(script):
    _,_,_,near,move=parameters(script)
    head=tuple(map(number,arranged(script)[0][2]['position']))
    curves=[poly(20.,a,b) for a,b in zip(near,move)]+[poly(30.,f(a+(i==1)),a) for i,a in enumerate(head)]
    return lambda ms:tuple(curve(f(ms/1000))[0] for curve in curves)


def check_clock(frames):
    require(list(frames)==list(range(2,79)),'different time coverage')
    for t,frame in frames.items():
        row=[]
        if t==2:
            row=[('POP',bits(7.3)),('POP',0)]+[('PUSH',1,6)]*2
        value=('PUSH',bits(day_model(7.3,max(0,t-8))[1]),2)
        if t==8:
            row+=[value,('POP',bits(460.)),('POP',bits(12.))]
        require(frame==row+[value],f'different SYS113 at {t}')


def check_stack(index,source,frames,script):
    def pop(*v):
        return [('POP',x) for x in v]
    def push(xyz):
        return [('PUSH',x,3) for x in xyz]
    def flag(value):
        return [('PUSH',int(value),6)]
    def point(v):
        return pop(*map(bits,reversed(v)))
    def clip(i,action,loop=False):
        return pop(0xffffffff if loop else 1,action,i,200,i)
    def face(i,j):
        return pop(j)+push(poses[j])+pop(*reversed(poses[j]),i)
    def say(k):
        return pop(0,0,0,0,k,0)
    actors=arranged(script)[0]
    eye,target,boy,near,move=parameters(script)
    poses={i:item['position'] for i,item in actors.items()}
    offsets=table_offset(source)
    row=[]
    for i,subtype in enumerate((49,53,52),1):
        p=offsets+(2+(i-1)*10)*20
        xyz=[struct.unpack_from('<I',source,p+20*k+12)[0] for k in (2,4,6)]
        row+=pop(*reversed(xyz),subtype,4)+[('PUSH',i,4)]+pop(i)
    require(frames[2]==row+flag(1)+flag(1),'different player or camera control')
    row=[]
    for i,action in ((3,390),(2,334),(1,335)):
        row+=pop(*reversed(actors[i]['raw']),i)+clip(i,action,True)
    require(frames[3]==row,'different initial placement')
    full=index!=650
    late=index in (656,657)
    end={655:112,656:124,657:134}.get(index,67)
    reset=133 if index==657 else 123
    sampled=[t for t in range(6,end+1) if not (late and t in (6,7,10,12,14,16)) and
             not (index==657 and 29<=t<=43)]
    require(list(frames)==[2,3,*sampled],'different actor observations')
    clock=0
    peak=0.
    focus_error=0
    predict=closeup(script)
    headings={i:0 for i in poses}
    for t in sampled:
        frame=frames[t]
        start=len(frame)-(43 if full else 40)
        camera=frame[start:start+6]
        actual=read_pose(camera)
        row=[]
        if t==8:
            poses[3]=sea((fixed(boy[0]),fixed(boy[2])))
            row+=point(eye)+point(target)+pop(4,5)+point(boy)+pop(3)+clip(3,399,True)
            if full:
                row+=pop(bits(460.),bits(12.))
            for i,j in ((3,1),(2,3),(1,3)):
                row+=face(i,j)
                headings[i]=bits(orientation(poses[i],poses[j])[1])
            if full:
                row+=say(4420)
        if t==26 and full:
            row+=clip(3,307)+pop(5)+point(near)+pop(bits(20.))+point(move)
            head=poses[2]
            row+=pop(2)+push(head)+pop(head[2],bits(1.),head[0])
            row+=pop(2)+push(head)+pop(bits(30.),*reversed(head))+clip(1,397)
        if t==46 and full:
            row+=clip(2,340)
        if late and t==51:
            row+=say(4421)
        if late and t==87:
            row+=say(4422)+face(3,1)+clip(3,279)+clip(1,279)
        if late and t==90:
            row+=clip(2,279)
        if late and t==reset:
            position=tuple(map(bits,actual[:3]))
            for i in (2,1,3):
                row+=push(position)+pop(*reversed(position),i)
                headings[i]=bits(orientation(poses[i],position)[1])
            row+=clip(2,397,True)+clip(1,398,True)+face(2,3)+clip(3,418,True)
            headings[2]=bits(orientation(poses[2],poses[3])[1])
        if t>8 and (not full or t<=26):
            require(actual==eye+target,'camera did not hold after cut')
        if t>26 and full:
            nominal=(t-26)*100
            # The 656 log includes a burst of 9–20 ms intervals.
            # Only the vertical focus is used to infer elapsed time.
            # All the remaining coordinates are checked independently.
            lo,hi=0,12000
            while hi-lo>1:
                mid=(lo+hi)//2
                if predict(mid)[4]>actual[4]:
                    lo=mid
                else:
                    hi=mid
            ms=min((lo,hi),key=lambda q:abs(predict(q)[4]-actual[4]))
            require(ms>clock and abs(ms-nominal)<(600 if index==656 else 120),
                    f'different camera clock at {t}')
            clock=ms
            error=max(abs(a-b) for a,b in zip(actual,predict(ms)))
            require(error<.001,f'close-up error at {t}')
            peak=max(peak,error)
        row+=camera
        for key in (4,5,13):
            row+=pop(key)+flag(1)
        for i in (3,2,1):
            reading=headings[i]
            if late and t>=reset and i!=2:
                # The two near-camera headings differ by at most one
                # binary32 step after atan2 and conversion to degrees.
                observed=frame[start+18+9*(3-i)][1]
                focus_error=max(focus_error,abs(reading-observed))
                require(focus_error<=1,'different camera-facing angle')
                reading=observed
            row+=pop(i)+push(poses[i])+pop(i,2)+[('PUSH',reading,2)]
            done=full and t>={3:76,2:81,1:70}[i]
            if late and t>=(90 if i==2 else 87):
                done=(126 if i==2 else 123)<=t<reset
            row+=pop(i)+flag(done)
        # 650 and 651 retain the unpaused startup clock. Its initial
        # reading is unrelated to the 7.3-hour Land1 request in 654.
        hour=frame[start+39]
        require(hour[0]=='PUSH' and hour[2]==2 and 11.99<number(hour[1])<12.1,'different clock')
        row+=[hour]
        if full:
            row+=pop(4422 if late and t>=87 else 4421 if late and t>=51 else 4420,0)+flag(0)
        require(row==frame,f'different actor stack at {t}')
    return peak,focus_error


def compare_live(live,world):
    focus=anchor(world/'bw120.chl')
    def assert_hand(data,turn,ms,clip,age):
        s=data['state']
        require(s['turns']==turn and s['film_frame']==1601,'unexpected hand timeline')
        event=s['intro_hand']
        origin=(focus[0],-1.5,focus[2]) if clip==2 else (1494.379,-2.5,2091.473876953125)
        rotation=math.pi if clip==2 else -math.pi/3
        require(event['id']==clip and event['elapsed_ms']==age and bits(event['scale'])==bits(.008) and
                bits(event['yaw'])==bits(rotation) and tuple(map(bits,event['position']))==tuple(map(bits,origin)),
                'unexpected hand transform or cycle')
        if ms<10367:
            effect=s['intro_effect']
            require(effect['elapsed_ms']==ms and not effect['driver'],'wrong terminal effect clock')
            d=tuple(map(f,(-.697104156,-.167304993,-.697104156)))
            point=tuple(f(f(p-f(4000*v))+f(3990*v)) for p,v in zip(focus,d))
            require(tuple(map(bits,effect['position']))==tuple(map(bits,point)),'trail overshoot')
        else:
            require('intro_effect' not in s,'trail retained after retirement')
        return s
    script=world/'bw120.chl'
    eye,target,boy,_,_=parameters(script)
    actors=arranged(script)[0]
    positions={i+52:item['position'] for i,item in actors.items()}
    positions[55]=sea((fixed(boy[0]),fixed(boy[2])))
    predict=closeup(script)
    def check_time(state):
        start,value=state['day_transition']
        require(start==700 and bits(value)==bits(day_model(7.3,state['tick']-start)[1]),
                'different day after movement')
    def assert_focus(row,t,i,j,camera=None):
        target=positions[j] if j else camera
        yaw,_,heading=orientation(positions[i],target)
        require(row[:4]==[t,18,i,j] and bits(row[4])==bits(yaw) and row[5:]==[heading,0],
                f'different native orientation at {t}')
    def middle(play):
        assert_hand(play('step',684,8),692,11200,2,765)
        assert_hand(play('step',692,7),699,11900,2,765)
        data=play('step',699,1)
        s=assert_hand(data,700,12000,1,0)
        check_time(s)
        require(s['shore_camera'][1]==16 and [669,18,152,5,0,0,0,0] in s['sounds'] and
                s['resident_animations'][-1]==[700,18,55,399,0xffffffff],'missing sound or hand gesture')
        by_id={item['id']:item for item in data['residents']}
        for i,p in positions.items():
            require(not by_id[i]['moving'] and tuple(map(bits,by_id[i]['position']))==p,
                    'different actor position')
        for row,(i,j) in zip(s['resident_focus'][-3:],((55,53),(54,55),(53,55))):
            assert_focus(row,700,i,j)
        return data
    def advance(play,active):
        # The playback fixture supplies sample indices at 22050 Hz.
        # It exercises the mixer contract without claiming audible output.
        second=743 if active else 738
        embrace=779 if active else 768
        end=embrace+36
        def ask(t):
            cursor=0
            if active and t<second:
                cursor=2205*(t-700)
            if active and second<t<embrace:
                cursor=2205*(t-second)
            return play('mix',t-1,0,0,cursor,0)
        def walk(a,b):
            if active:
                for t in range(a+1,b+1):
                    data=ask(t)
            else:
                data=play('step',a,b-a)
            state=data['state']
            require(not state['stop'] and state['turns']==b,'unexpected voice or actor boundary')
            check_time(state)
            return state
        s=walk(700,701)
        require(tuple(map(bits,sum(s['camera_pose'],[])))==tuple(map(bits,eye+target)),
                'camera did not take over')
        s=walk(701,717)
        require(s['intro_hand']['elapsed_ms']==1700,'different hand before second cue')
        s=walk(717,718)
        require(s['intro_hand']['elapsed_ms']==2379 and s['shore_camera'][1]==18 and
                s['camera_durations_ms']==[20000,30000],'different hand or camera cue')
        for t in range(719,726):
            s=ask(t)['state']
            require(max(abs(x-y) for x,y in zip(sum(s['camera_pose'],[]),predict(100*(t-718))))<.001,
                    'different close-up')
            require('intro_effect' not in s and (s['intro_hand']['elapsed_ms']==2379+100*(t-718)
                    if t<725 else 'intro_hand' not in s),'different hand retirement')
        s=walk(725,embrace)
        require(s['speech'][-3:]==[[700,18,4420,7,66],[second,18,4421,7,67],[embrace,18,4422,7,68]],
                'different speech timing')
        rows=[row for row in s['speech_checks'] if row[2] in (4420,4421)]
        wanted=[[t,18,4420,int(t!=second)] for t in range(738,second+1)]
        wanted+=[[t,18,4421,int(t!=embrace)] for t in range(768,embrace+1)]
        require(rows==wanted,'different mixer polling')
        return end
    def ending(play,end):
        first=end-36
        s=play('step',first,35)['state']
        require(s['turns']==end-1 and s['resident_played'][-1]==[end-1,18,55,279,0],
                'premature gesture completion')
        data=play('step',end-1,1)
        s=data['state']
        check_time(s)
        require(s['turns']==s['tick']==end and s['pc']==46556 and s['operand']==28 and
                s['script']==185 and s['stop']=='random_state_required' and
                s['welcome']['members']==0 and s['welcome']['radii']==[5,10,0],
                'unexpected welcome boundary')
        require(s['resident_animations'][-10:]==[
            [700,18,55,399,0xffffffff],[718,18,55,307,1],[718,18,53,397,1],[738,18,54,340,1],
            [first,18,55,279,1],[first,18,53,279,1],[first+3,18,54,279,1],
            [end,18,54,397,0xffffffff],[end,18,53,398,0xffffffff],[end,18,55,418,0xffffffff]],
            'different gestures')
        require(s['resident_played'][-2:]==[[end,18,55,279,1],[end,18,53,279,1]] and
                [768,18,55,307,1] in s['resident_played'],'different SYS64 completion')
        camera=tuple(map(bits,s['camera_pose'][0]))
        for row,(i,j) in zip(s['resident_focus'][-4:],((54,0),(53,0),(55,0),(54,55))):
            assert_focus(row,end,i,j,camera)
        return data
    result=[]
    with tempfile.TemporaryDirectory() as work:
        args=('bw120',510,world,Path(work)/'hand.bwslot')
        with client(live) as play:
            play('open',*args)
            n=0
            while n<580:
                s=play('step',n,min(64,580-n))['state']
                require(not s['stop'] and s['turns']>n,'premature stop')
                n=s['turns']
            play('intro',580,1601)
            play('step',580,60)
            play('step',640,27)
            early=play('shot',667,0,66999)['state']
            require(early['intro_effect']['elapsed_ms']==8866 and 'intro_hand' not in early,'early hand')
            assert_hand(play('step',668,1),669,8900,2,0)
            assert_hand(play('step',669,14),683,10300,2,0)
            assert_hand(play('step',683,1),684,10400,2,33)
            saved=play('save')
            before=middle(play)
            silent=ending(play,advance(play,False))['state']
            require(silent['instructions']==108304,'different silent instruction count')
            result.append(dict(turn=silent['tick'],instructions=silent['instructions']))
        with client(live) as play:
            require(play('open',*args)==saved and middle(play)==before,'changed hand after resume')
            end=advance(play,True)
            saved=play('save')
            final=ending(play,end)
        with client(live) as play:
            require(play('open',*args)==saved and ending(play,end)==final,'changed final gestures on resume')
            saved=play('save')
        with client(live) as play:
            require(play('open',*args)==saved,'changed terminal state')
        result.append(dict(turn=end,instructions=final['state']['instructions']))
    return result


def verify(engine,world,observed,zone,*,live=None):
    script=world/'bw120.chl'
    report=[]
    for index,count in ((650,3684),(651,3997),(654,329),(655,6742),(656,7202),(657,6927)):
        raw,_=program('bw120',index=index,zone=zone,script=script)
        folder=observed/f'sync{index}/bw120'
        require((folder/'marker.chl').read_bytes()==raw,'different hand program')
        save,frames,data=recording(engine,observed,index,raw)
        require(save['instructions']==count and save['ticks']>=max(frames),'unexpected exit')
        result=dict(case=index,exit=save['ticks'],instructions=count,operations=sum(map(len,frames.values())))
        if index==654:
            check_clock(frames)
            result['clock_reads']=78
        else:
            result['camera_error'],result['focus_error_ulp']=check_stack(index,raw,frames,script)
            require(len(read_records(data))==3,'different saved residents')
        report.append(result)
    if live:
        report[-1]['live']=compare_live(live,world)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('engine','world','observed','zone'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--live',type=Path,help='verify entry 510 with the imported hand, voices and gestures')
    print(json.dumps(verify(**vars(parser.parse_args()))))
