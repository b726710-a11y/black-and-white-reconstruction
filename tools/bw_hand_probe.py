"""Private paired camera and hand observations for BW interface modes 0 and 1."""
from pathlib import Path
import argparse
import json
import math
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bw_listener_probe import recording
from tools.bw_sea_dialogue_probe import read_pose
from tools.bw_shore_view_probe import invert,poly
from tools.bw_special_probe import saved_interface
from tools.resident_motion_probe import number
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require


def program(profile,*,index):
    require(profile=="bw120" and index in (638,639),"unexpected interface probe")
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append((op,mode,kind,value,len(code)+1))
    def sample(camera):
        for service in ((5,6,42) if camera else (42,)):
            emit(5,0,service)
            for _ in range(3):
                emit(3,3)
        emit(5,0,413)
        emit(3,1)
        if camera:
            emit(5,0,35)
            emit(3,6)
    def vector(v):
        for x in v:
            emit(2,2,bits(x))
            emit(23,3)
    emit(22,1)
    emit(25,1,0,1)
    for service in (30,120):
        emit(5,0,service)
        emit(3,1)
    emit(5,0,128)
    vector((1500.,70.,2090.))
    emit(5,0,1)
    vector((1530.,0.,2120.))
    emit(5,0,2)
    for t in range(2,113):
        if t==12:
            sample(True)
            emit(2,1,index-638)
            emit(5,2,63)
        if t==17:
            vector((1510.,61.,2100.))
            emit(2,2,bits(2.))
            emit(5,0,3)
        if t==44:
            for service in (129,31,121):
                emit(5,0,service)
        sample(t<44)
        if t!=112:
            emit(25,1,0,1)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    head=b'LHVM'+words(7,1)+b'test\0'+words(len(code))
    table=words(1,1,1)+b'HandLook\0probe.txt\0'+words(1,1,0,0,0,1,0)
    return head+b''.join(words(*r) for r in code)+table,len(code)+1


def samples(index,frames):
    require(list(frames)==list(range(2,113)), 'different interface timing')
    hand={}
    camera={}
    eye=(1500.,70.,2090.)
    target=(1530.,0.,2120.)
    end=(1510.,61.,2100.)
    def pop(*v):
        return [('POP',bits(x)) for x in v]
    arrivals=[]
    for t,row in frames.items():
        scene=t<44
        sample=row[-(11 if scene else 4):]
        if t==2:
            prefix=[('PUSH',1,6)]*2+pop(*reversed(eye))+pop(*reversed(target))
        elif t==12:
            prefix=sample+[('POP',index-638)]
        elif t==17:
            prefix=pop(2.,*reversed(end))
        else:
            prefix=[]
        require(row==prefix+sample and len(sample)==(11 if scene else 4),f'unexpected input at {t}')
        if scene:
            camera[t]=read_pose(sample[:6])
            require(sample[-1][0]=='PUSH' and sample[-1][2]==6 and sample[-1][1] in (0,1),
                    'invalid camera arrival')
            arrivals.append(sample[-1][1])
            sample=sample[6:-1]
        require(sample[-1]==('PUSH',3,1) and all(v[0]=='PUSH' and v[2]==3 for v in sample[:3]),
                'different hand state')
        point=tuple(number(v[1]) for v in sample[:3])
        require(all(math.isfinite(x) and abs(x)<=4096 for x in point),'invalid hand point')
        hand[t]=point
    require(all(arrivals[:15]) and not any(arrivals[15:33]) and all(arrivals[36:]),
            'unexpected camera arrival timing')
    paths=[poly(2.,a,b) for a,b in zip(eye,end)]
    elapsed=0
    for t,view in camera.items():
        if t==2:
            continue
        if t<=17 or t>=39:
            require(view==(eye if t<=17 else end)+target,'different stationary pose')
        else:
            ms=round(1000*invert(view[1],eye[1],end[1],2.))
            # A stalled render can leave successive VM updates with only
            # 16 ms of separation. Verify the per-sample clock and pose.
            require(0<=ms-elapsed<=200 and (ms>elapsed or ms==2000),'unexpected camera step')
            elapsed=ms
            predicted=tuple(path(ms/1000)[0] for path in paths)+target
            require(max(abs(x-y) for x,y in zip(view,predicted))<=.001,'different camera motion')
    # End the script camera at 44, then leave the cursor still. The
    # virtual client moves the cursor twice, after 60 and after 81.
    shift=math.dist(hand[44],hand[57])
    require((shift<.005 if index==638 else shift>5.),'unexpected motion before cursor input')
    require(math.dist(hand[57],hand[79])>4 and math.dist(hand[79],hand[108])>1,
            'missing cursor motion')
    return hand


def verify(engine,observed):
    reports=[]
    cases={}
    for index in (638,639):
        raw,_=program('bw120',index=index)
        folder=observed/f'sync{index}/bw120'
        require((folder/'marker.chl').read_bytes()==raw,'different hand program')
        save,frames,data=recording(engine,observed,index,raw)
        require(save['instructions']==1360 and save['ticks']>=112,'unexpected exit')
        saved_interface(data,index-638)
        hand=samples(index,frames)
        cases[index]=hand
        reports.append(dict(case=index,mode=index-638,observations=len(hand),
                            drift=math.dist(hand[44],hand[57]),
                            operations=sum(map(len,frames.values())),exit=save['ticks'],
                            instructions=save['instructions']))
    a,b=cases[638],cases[639]
    require(all(math.dist(a[t],b[t])<.005 for t in (12,17,43,44)) and
            math.dist(a[108],b[108])>1,'unexpected paired hand observations')
    return reports


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('engine',type=Path)
    parser.add_argument('observed',type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
