"""Private verification of listener relocation and the following two-axis camera cut."""
import argparse
import json
import tempfile
from pathlib import Path
import math
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from sdk.terrain import decode
from tools.bw_listener_probe import recording,read_records,parameters as original,predict,horizontal
from tools.bw_shore_view_probe import invert,poly
from tools.bw_whale_probe import guides,trajectory,check_exit
from tools.check_live_session import client
from tools.resident_motion_probe import fixed
from tools.bw_boy_probe import program as scene,table_offset
from tools.property_probe import bits
from tools.resident_motion_probe import number
from tools.start_events import require


def parameters(script):
    raw=script.read_bytes()
    at=table_offset(raw)
    def op(pc):
        return struct.unpack_from('<4I',raw,at+20*pc)
    def point(pc):
        result=[]
        for j in (pc,pc+2,pc+4):
            cmd=op(j)
            require(cmd[:3]==(2,0,2) and op(j+1)==(23,0,3,0) and
                    math.isfinite(number(cmd[3])),'unexpected vector literal')
            result.append(number(cmd[3]))
        return tuple(result)
    for pc,k in ((45781,340),(45792,24),(45800,24),(45809,33),(45818,33),(45825,1),
                 (45832,2),(45840,3),(45848,4),(45872,24)):
        require(op(pc)==(5,0,0,k),'unverified order')
    require(op(45776)==(2,0,1,4417) and op(45782)==(2,0,2,bits(2.5)) and
            op(45839)==op(45847)==op(45849)==(2,0,2,bits(1.8)) and
            op(45655)==op(45785)==op(45801) and op(45635)==op(45793)==op(45810)
            and op(45808)==op(45817)==(2,0,2,0),'unverified timing, residents or rate')
    return tuple(point(pc) for pc in (45786,45794,45802,45811,45819,45826,45833,45841))


def program(profile,*,index,zone,script):
    require(profile=="bw120" and index in (611,612),"unexpected landing control")
    args=parameters(script)
    raw,n=scene(profile,index=602,zone=zone,script=script)
    at=table_offset(raw)
    prefix=list(struct.iter_unpack('<5I',raw[at:at+(n-1)*20]))[:-4]
    cut=max(j for j,r in enumerate(prefix) if r[:4]==(5,0,0,17))
    detail=index==611
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append((op,mode,kind,value,len(code)+1))
    def ref(i):
        emit(2,2,i,1)
    def point(v):
        for x in v:
            emit(2,2,bits(x))
            emit(23,3)
    def drop():
        for _ in range(3):
            emit(3,3)
    def sample(full):
        for i in (2,1):
            ref(i)
            emit(5,0,23)
            drop()
            if full:
                for v in (2,7,11):
                    emit(2,1,v)
                    ref(i)
                    emit(5,2,21)
                    emit(3,1)
    def view():
        for service in (5,6):
            emit(5,0,service)
            drop()
    def wait(seconds,flag):
        retry=len(code)
        emit(2,2,bits(seconds))
        emit(21,2)
        emit(1,1,retry)
        emit(2,6,flag)
        emit(5,0,445)
    labels={}
    for pc,(op,m,k,v,_) in enumerate(prefix):
        labels[pc]=len(code)
        emit(op,k,labels[v] if op==1 else v,m)
        if pc==cut and not detail:
            for service in (30,120):
                emit(5,0,service)
                emit(3,1)
            emit(5,0,128)
    wait(2.5,1)
    sample(detail)
    for i,xyz in zip((2,1),args[:2]):
        ref(i)
        point(xyz)
        emit(5,0,24)
    sample(detail)
    for i,xyz in zip((2,1),args[2:4]):
        ref(i)
        point(xyz)
        emit(2,2,0)
        emit(5,0,33)
    sample(detail)
    if detail:
        wait(1.8,0)
        sample(True)
    else:
        view()
        for service,xyz in enumerate(args[4:],1):
            point(xyz)
            if service>2:
                emit(2,2,bits(1.8))
            emit(5,0,service)
            view()
        for age in range(1,22):
            emit(25,1,0,1)
            view()
            sample(age in (1,2,7,13,17,18,19,21))
        for service in (129,31,121):
            emit(5,0,service)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    head=raw[:at-4]+words(len(code))
    return head+b''.join(words(*r) for r in code)+raw[at+(n-1)*20:],len(code)+1


def routes(terrain,zone,script):
    options,orders=original(zone,script)
    args=parameters(script)
    paths={}
    for i,(rate,target,_) in enumerate(orders,1):
        previous,_,_=predict(terrain,options,i,rate,target)
        age=100 if i==1 else 85
        x,y,z=args[2-i]
        route=dict(origins=[(x,y,z)]*2,motion=[(i,0,0,y,0)]*2)
        new,delta,_=predict(terrain,route,i,rate,args[4-i])
        def heading(path):
            dx,dz=(a-b for a,b in zip(path[0][:2],path[-1][:2]))
            require(dx>0 and dz>0,"unexpected walking quadrant")
            ratio=256*min(dx,dz)//max(dx,dz)
            angle=int(math.atan(ratio/256)*1024/math.pi)
            return 1024+(512-angle if dx<dz else angle)
        paths[i]=dict(before=previous[age],old=heading(previous),new=heading(new),
                      rate=fixed(rate),path=new,delta=delta)
    return args,paths


def vector(cell):
    x,z,y=cell
    return tuple(map(bits,(horizontal(x),y,horizontal(z))))


def stored(rows,age,paths):
    for i in (1,2):
        spec=paths[i]
        path=spec['path']
        def u(at):
            return struct.unpack_from('<I',rows[i],at)[0]
        def pair(at):
            return u(at),u(at+4)
        require(0<age<len(path)-1 and pair(0)==path[age][:2] and pair(18)==path[age-1][:2] and
                pair(64)==path[-1][:2] and pair(148)==(0,0) and u(8)==u(26)==0 and
                u(127)==261 and u(239)==1 and u(54)&65535==spec['rate'] and
                u(56)&65535==spec['new'] and u(100)==0x40401 and u(104)==age and
                (u(80),u(88))==tuple(v&0xffffffff for v in spec['delta']) and
                u(184)==(384 if i==1 else 383) and u(279)==(207 if i==1 else 210),
                'different landing record')


def compare(index,frames,args,paths):
    details=index==611
    turns=[426,444] if details else list(range(426,448))
    require([t for t in frames if t>=426]==turns,"unexpected landing timeline")
    def pop(*v):
        return [('POP',x) for x in v]
    def push(xyz):
        return [('PUSH',x,3) for x in xyz]
    def sample(full,at,stage):
        result=[]
        for i in (2,1):
            p=paths[i]
            point=p['before'] if not stage else p['path'][at]
            result+=pop(i)+push(vector(point))
            if full:
                angle=p['new' if stage==2 else 'old']
                result+=pop(i,2)+[('ANGLE',bits(angle*360/2048),2)]
                result+=pop(i,7)+[('PUSH',int(not stage or at>0),6)]
                result+=pop(i,11)+[('PUSH',bits(horizontal(p['rate'])),2)]
        return result
    row=pop(1)+sample(details,0,0)
    for stage in range(2):
        for j in (0,1):
            xyz=tuple(map(bits,args[2*stage+j]))
            row+=(pop(0) if stage else [])+pop(*reversed(xyz),2-j)
        row+=sample(details,0,stage+1)
    if not details:
        pose=frames[426][len(row):len(row)+6]
        require(len(pose)==6 and all(item[0]=='PUSH' and item[2]==3 and math.isfinite(number(item[1]))
                for item in pose),"missing camera read")
        row+=pose
        for service,xyz in enumerate(args[4:],1):
            if service>2:
                row+=pop(bits(1.8))
            row+=pop(*reversed(tuple(map(bits,xyz))))+pose
    expected={426:row}
    clock=[]
    if details:
        expected[444]=pop(0)+sample(True,18,2)
    else:
        start,focus,end,final=args[4:]
        require(focus==final and start[::2]==end[::2] and start[1]-end[1]==1.,
                'different two-axis camera command')
        curve=poly(number(bits(1.8)),start[1],end[1])
        for age in range(1,22):
            tick=426+age
            eye=frames[tick][:6]
            require(len(eye)==6 and eye[1][0]=='PUSH' and eye[1][2]==3,'missing camera height')
            y=number(eye[1][1])
            # Only Y changes. Its inferred time is an observation, not an
            # independent timing source or a replacement for the live clock.
            ms=round(invert(y,start[1],end[1],1.8)*1000)
            require(math.isfinite(y) and abs(y-curve(ms/1000)[0])<=.000005 and
                    (age<18 and (not clock or ms>clock[-1]) or age>=18 and y==end[1]),
                    'different camera cut')
            clock.append(ms)
            expected[tick]=push(tuple(map(bits,(start[0],y,start[2],*focus))))+sample(
                age in (1,2,7,13,17,18,19,21),age,2)
    for tick,row in expected.items():
        actual=frames[tick]
        require(len(row)==len(actual),f'different stack size at {tick}')
        for event,reading in zip(row,actual):
            if event[0]=='ANGLE':
                require(reading[0]=='PUSH' and reading[2]==2 and abs(event[1]-reading[1])<=1,
                        'different discrete bearing')
            else:
                require(event==reading,f'different stack operation at {tick}')
    return clock


def compare_live(live,world,args,paths,clock):
    """Compare the real entry with inferred frame phases and a disposable slot."""
    require((world/'audio/speech/7-63.wav').is_file(),"prepare the fifth voice first")
    with tempfile.TemporaryDirectory() as work,client(live) as play:
        play("open","bw120",510,world,Path(work)/'test.bwslot')
        current=0
        while current<425:
            n=min(64,425-current)
            before=play("step",current,n)
            current+=n
            require(before["state"]["turns"]==current and not before["state"]["stop"],
                    "earlier landing boundary")
        def compare(result,at):
            actors={item['id']:item for item in result['residents']}
            rows=result['state']['resident_routes']
            for i,spec in paths.items():
                actor=actors[52+i]
                point=spec['before'] if not at else spec['path'][at]
                require(actor['moving'] and tuple(map(bits,actor['position']))==vector(point),
                        'different native listener position')
                if at:
                    require(actor['walk']==[*spec['delta'],at*spec['rate']] and
                            [426,52+i,385-i,0,0,at] in rows,'different native listener step')
            require(not actors[55]['moving'],"unexpected speaker movement")
        compare(before,0)
        first=play("shot",425,0,50000)
        require(first['state']['shore_camera']==[372,5] and
                first['state']['camera_durations_ms']==[1800,1800],"missing paired camera")
        compare(first,1)
        def advance(start,end):
            for age in range(start,end+1):
                phase=50000+(clock[age-1]-100*age)*1000
                result=play("shot",425+age,0,phase)
                state=result['state']
                require(state['turns']==426+age and (not state['stop'] or age==18),
                        "different native cut timing")
                # An advancing session shows the next resident positions.
                # Camera readback is still the previous completed sample.
                if age<18:
                    compare(result,age+1)
                elif state['stop']:
                    require(state['pc']==45872 and state['operand']==24,"unexpected next boundary")
                    compare(result,18)
                eye,focus=state['camera_pose']
                y=poly(number(bits(1.8)),args[4][1],args[6][1])(clock[age-1]/1000)[0]
                require(tuple(map(bits,eye[::2]))==tuple(map(bits,args[4][::2])) and
                        tuple(map(bits,focus))==tuple(map(bits,args[5])) and abs(eye[1]-y)<.00001,
                        "different native camera sample")
            return result
        advance(1,9)
        saved=play('save')
        result=advance(10,18)
        require(play('load')==saved and advance(10,18)==result,'changed landing on resume')
        return dict(through=444,resumed=435,readings=18)


def verify(engine,world,observed,zone,*,live=None):
    terrain=decode((world/'bw120.lnd').read_bytes()).cells
    args,paths=routes(terrain,zone,world/'bw120.chl')
    curves=guides(world/'bw120.edt')
    reports=[]
    for index,count in ((611,2189),(612,2696)):
        raw,_=program("bw120",index=index,zone=zone,script=world/'bw120.chl')
        folder=observed/f'sync{index}/bw120'
        require(raw==(folder/'marker.chl').read_bytes(),'changed landing control')
        save,frames,data=recording(engine,observed,index,raw)
        clock=compare(index,frames,args,paths)
        require(save['instructions']==count and save['ticks']>=max(frames),'different landing exit')
        age=save['ticks']-351
        check_exit(data,[trajectory(p,age) for p in curves],age)
        stored(read_records(data),save['ticks']-426,paths)
        reports.append(dict(case=index,issued=426,last=max(frames),exit=save['ticks'],instructions=count,
                            operations=sum(len(v) for t,v in frames.items() if t>=426),cameras=len(clock)))
    if live:
        reports[-1].update(compare_live(live,world,args,paths,clock))
    return reports


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","world","observed","zone"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--live",type=Path,help="also compare native entry 510 with five-line world")
    print(json.dumps(verify(**vars(parser.parse_args()))))
