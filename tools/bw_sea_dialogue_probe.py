"""Private dialogue and camera continuation tests for the owner-supplied BW world."""
from pathlib import Path
import argparse
import json
import tempfile
import math
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.bw_listener_probe import recording,read_records
from tools.bw_shore_view_probe import invert,poly
from tools.bw_whale_probe import guides,trajectory,single as f,check_exit
from tools.check_live_session import client
from tools.bw_boy_probe import table_offset
from tools.bw_facing_probe import layout, parameters as earlier,program as scene
from tools.property_probe import bits
from tools.resident_motion_probe import number
from tools.start_events import require


def parameters(script):
    raw=script.read_bytes()
    at=table_offset(raw)
    def op(pc):
        return struct.unpack_from('<4I',raw,at+20*pc)
    for pc,k in ((45996,340),(46007,3),(46009,23),(46011,4),(46017,458),(46026,340),
                 (46032,458),(46041,340),(46046,241),(46049,458),(46052,243)):
        require(op(pc)==(5,0,0,k),'unverified control sequence')
    for pc,text,extra in ((45775,4417,0),(45964,4415,0),(45990,4416,1),(46020,4418,0),(46035,4419,0)):
        require(op(pc)==(2,0,6,extra) and op(pc+1)==(2,0,1,text) and
                all(op(j)==(2,0,3,0) for j in range(pc+2,pc+5)) and
                op(pc+5)==(2,0,6,0),'unexpected line')
    for pc,seconds in ((45987,1.5),(45997,2),(46006,15),(46010,12),(46012,2),(46027,1),(46045,4)):
        require(op(pc)==(2,0,2,bits(seconds)),'unexpected timing')
    require(op(46008)==op(45655) and all(op(j)==(2,0,2,0) for j in range(46042,46045)),
            'different target or color')
    xyz=[]
    for pc in (46000,46002,46004):
        require(op(pc)[:3]==(2,0,2) and math.isfinite(number(op(pc)[3])) and
                op(pc+1)==(23,0,3,0),'unexpected viewpoint literal')
        xyz.append(number(op(pc)[3]))
    return tuple(xyz)


def samples():
    return (set(range(475,481)) | {485,488,489,490,498,503} | set(range(507,521)) | set(range(524,657,6)) |
            {528,529,530,539,540,548,549,550,553,554,555,627,628,629,630,631,
             656,657,658,659,660,661,663,665})


def program(profile,*,index,zone,script):
    require(index in (620,621) and profile=='bw120','unsupported dialogue control')
    voiced=index==620
    target=parameters(script)
    _,vectors=earlier(script)
    raw,n=scene(profile,index=614,zone=zone,script=script)
    at=table_offset(raw)
    prefix=list(struct.iter_unpack('<5I',raw[at:at+(n-1)*20]))
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append((op,mode,kind,value,len(code)+1))
    def point(v):
        for x in v:
            emit(2,2,bits(x))
            emit(23,3)
    def view():
        for k in (5,6):
            emit(5,0,k)
            for _ in range(3):
                emit(3,3)
    def wait(seconds):
        retry=len(code)
        emit(2,2,bits(seconds))
        emit(21,2)
        emit(1,1,retry)
    def say(text,extra=0):
        emit(2,6,extra)
        emit(2,1,text)
        for _ in range(3):
            emit(2,3)
        emit(2,6)
        emit(5,0,340)
    def status(text,extra=0):
        emit(2,6,extra)
        emit(2,1,text)
        emit(5,0,458)
    def done(text):
        retry=len(code)
        status(text)
        emit(11,1)
        emit(1,1,retry)
    def last(service):
        return max(j for j,r in enumerate(prefix) if r[:4]==(5,0,0,service))
    def rows(start,end):
        for op,mode,kind,value,_ in prefix[start:end]:
            require(op!=1,'unexpected loop in straight-line section')
            emit(op,kind,value,mode)
    def second_motion():
        point(target)
        emit(2,2,bits(15.))
        emit(5,0,3)
        view()
        emit(2,2,2,1)
        emit(5,0,23)
        emit(2,2,bits(12.))
        emit(5,0,4)
        view()
    # Use the same guards, actors, animation and scene binding as control 614.
    # Omit redundant measurements to leave room for frequent status reads.
    cut=last(445)-4
    require(prefix[cut][:4]==(2,0,2,bits(2.5)),'unexpected first wait')
    code.extend(prefix[:cut])
    if voiced:
        say(4417)
    wait(2.5)
    shots=[j for j,r in enumerate(prefix) if r[:4]==(5,0,0,4)]
    require(len(shots)==3,'unexpected camera track')
    rows(cut+3,shots[1]+9)
    for _ in range(18):
        emit(25,1,0,1)
    end=max(j for j,r in enumerate(prefix[:last(17)]) if r[:4]==(5,0,0,17))
    start=max(j for j,r in enumerate(prefix[:end]) if r[:4]==(25,1,1,0))
    rows(start+1,end+1)
    wait(.2)
    rows(last(17)-7,last(17)+1)
    wait(2.8)
    view()
    for service,xyz in enumerate(vectors[:2],1):
        point(xyz)
        emit(5,0,service)
        view()
    if voiced:
        done(4417)
        say(4415)
    for service,xyz in enumerate(vectors[2:],3):
        point(xyz)
        emit(2,2,bits(8.))
        emit(5,0,service)
        view()
    if voiced:
        wait(1.5)
        say(4416,1)
        wait(2.)
        view()
        second_motion()
        wait(2.)
        done(4415)
        say(4418)
        wait(1.)
        done(4418)
        say(4419)
        for v in (0.,0.,0.,4.):
            emit(2,2,bits(v))
        emit(5,0,241)
        done(4419)
        retry=len(code)
        emit(5,0,243)
        emit(1,1,retry)
        view()
    else:
        for tick in range(475,666):
            emit(25,1,0,1)
            if tick in samples():
                view()
            if tick==509:
                second_motion()
    for service in (129,31,121):
        emit(5,0,service)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    return raw[:at-4]+words(len(code))+b''.join(words(*r) for r in code)+raw[at+(n-1)*20:],len(code)+1


def read_pose(row):
    require(len(row)==6 and all(item[0]=='PUSH' and item[2]==3 and math.isfinite(number(item[1]))
                                for item in row),'missing camera reading')
    return tuple(number(item[1]) for item in row)


def verify_stack(index,frames,actors,cams,target):
    # The control uses 18 uninstrumented yields after the preceding
    # successful SLEEP. Its 0.2 s has already elapsed at 444. In the actual
    # scene the 1.8 s SLEEP succeeds at 444 and the second clip starts at
    # 446, as verified independently by the 613 control.
    def pop(*xs):
        return [('POP',x) for x in xs]
    def flag(value):
        return [('PUSH',value,6)]
    def say(text,extra=0):
        return pop(0,0,0,0,text,extra)
    def done(text):
        return pop(text,0)+flag(0)
    require(frames[444][-10:]==pop(4,334,2,200,2,4,335,1,200,1),'different control clock')
    require([t for t in frames if 444<t<472]==[],'unexpected activity before cut')
    first=frames[472][:6]
    read_pose(first)
    expected={472:first[:]}
    for service,xyz in enumerate(cams,1):
        if service==3 and index==620:
            expected[472]+=done(4417)+say(4415)
        if service>2:
            expected[472]+=pop(bits(8.))
        expected[472]+=pop(*reversed(tuple(map(bits,xyz))))+first
    pose=frames[507][:6]
    resident=actors[2]['position']
    expected[507]=(pose+pop(bits(15.),*reversed(tuple(map(bits,target))))+pose+pop(2)+
                   [('PUSH',x,3) for x in resident]+pop(bits(12.),*reversed(resident))+pose)
    views={507:read_pose(pose)}
    if index==620:
        require(frames[401][-6:]==say(4417),'different earlier line')
        expected[487]=say(4416,1)
        expected[527]=done(4415)+say(4418)
        expected[537]=done(4418)+say(4419)+pop(bits(4.),0,0,0)+done(4419)+flag(0)
        for t in range(538,578):
            expected[t]=flag(0)
        views[578]=read_pose(frames[578][1:])
        expected[578]=flag(1)+frames[578][1:]
    else:
        for t in sorted(samples()):
            tick=t-2
            if tick!=507:
                views[tick]=read_pose(frames[tick])
                expected[tick]=frames[tick]
    require({t:v for t,v in frames.items() if t>=472}==expected,'different dialogue or camera sequence')
    return views


def camera(views,cams,target):
    a=cams[0]+cams[1]
    b=cams[2]+cams[3]
    tracks=[poly(8.,x,y) for x,y in zip(a,b)]
    def project(values):
        lift=max(0.,f(1.-values[1]))
        return tuple(f(x+lift) if j in (1,4) else x for j,x in enumerate(values))
    def predict(ms):
        return project([curve(f(ms/1000))[0] for curve in tracks])
    peak=0.
    skew={}
    for tick in sorted(views):
        reading=views[tick]
        if tick<=507:
            ms=round(1000*invert(reading[4],1.+a[4]-a[1],1.+b[4]-b[1],8.))
            skew[tick]=ms-100*(tick-472)
        else:
            # Infer only from vertical movement, within 30 ms of the
            # nominal dispatch time. Missing steps have no log sample.
            nominal=(tick-507)*100
            ms=min(range(nominal-30,nominal+31),
                   key=lambda j:(abs(predict(j)[1]-reading[1]),abs(j-nominal)))
            skew[tick]=skew[507]+ms-nominal
        actual=predict(ms)
        # Reconstructing elapsed time directly in seconds can differ by
        # several float units from 150 individually accumulated intervals.
        error=max(abs(x-y) for x,y in zip(reading,actual))
        require(abs(skew[tick])<=35 and error<=.001,f'different trajectory at {tick}')
        peak=max(peak,error)
        if tick==507:
            raw,speed=zip(*(curve(f(ms/1000)) for curve in tracks))
            tracks=[poly(15. if i<3 else 12.,x,y,v)
                    for i,(x,y,v) in enumerate(zip(raw,target,speed))]
    if 663 in views:
        require(views[663]==views[661]==views[659]==target,'moving final pose')
    return skew,peak


def compare_live(live,world,views,skew,*,active):
    # Feed the trial's inferred phases into the actual entry, never into
    # the world files. Also exercise a later mixer release using 35 nonzero
    # PCM cursor samples followed by zero (completion).
    with tempfile.TemporaryDirectory() as work,client(live) as play:
        play('open','bw120',510,world,Path(work)/'test.bwslot')
        n=0
        while n<473:
            data=play('step',n,min(64,473-n))
            n=data['state']['turns']
            require(not data['state']['ended'],'premature stop')
        play("shot",473,0,50000)
        def check(t):
            offset=skew.get(t-2,skew[507] if t>509 else 0)
            cursor=2205*(t-529) if active and 529<t<565 else 0
            data=play('mix',t-1,0,50000+1000*offset,cursor,0)
            state=data['state']
            require(state['turns']==t and (not state['stop'] or
                    (t==end and state['pc']==46056 and state['operand']==203)),
                    f'different native dialogue boundary at {t}')
            if t-2 in views:
                eye,focus=state['camera_pose']
                require(all(abs(x-y)<.0015 for x,y in zip(eye+focus,views[t-2])),
                        f'different native view at {t}')
            if t>=509:
                require(state['camera_durations_ms']==[15000,12000] and state['shore_camera']==[372,11],
                        'missing paired redirection')
            opacity=min(1.,max(0.,(state['tick']-start)/40.))
            require(abs(data.get('fade_opacity',0.)-opacity)<.000001,'different black overlay')
            return data
        start=565 if active else 539
        end=start+41
        for t in range(475,start+11):
            check(t)
        saved=play('save')
        def finish():
            for t in range(start+11,end+1):
                data=check(t)
            return data
        final=finish()
        require(play('load')==saved and finish()==final,'changed on resume during darkening')
        state=final['state']
        require(state['speech'][-4:]==[[474,18,4415,7,61],[489,18,4416,7,62],
                [529,18,4418,7,64],[start,18,4419,7,65]],'different native lines')
        queries=[[529,18,4415,0]]+[[t,18,4418,1] for t in range(539,start)]
        queries+=[[start,18,4418,0],[start,18,4419,0]]
        require(state['speech_checks'][-len(queries):]==queries,'different native voice status')
        return dict(cursor=active,fade=start,through=end,resumed=start+10,
                    native_instructions=state['instructions'],observations=sum(t<=end-2 for t in views))


def verify(engine,world,observed,zone,*,live=None):
    script=world/'bw120.chl'
    actors,_,cams=layout(script)
    target=parameters(script)
    whales=[trajectory(p,139) for p in guides(world/'bw120.edt')]
    reports=[]
    for index,count in ((620,2968),(621,3429)):
        raw,_=program('bw120',index=index,zone=zone,script=script)
        folder=observed/f'sync{index}/bw120'
        require((folder/'marker.chl').read_bytes()==raw,'different control program')
        save,frames,data=recording(engine,observed,index,raw)
        require(save['instructions']==count and save['ticks']>=665,'different exit')
        check_exit(data,whales,139)
        rows=read_records(data)
        for i in (1,2):
            def u(at):
                return struct.unpack_from('<I',rows[i],at)[0]
            require((u(0),u(4))==(u(18),u(22))==actors[i]['cell'] and
                    u(8)==u(26)==0 and u(184)==385 and u(279)==336-i and u(283)==0,
                    'different listener after the remaining animation loops')
        views=verify_stack(index,frames,actors,cams,target)
        skew,peak=camera(views,cams,target+tuple(map(number,actors[2]['position'])))
        row=dict(case=index,cut=472,redirect=507,last=max(frames),exit=save['ticks'],
                 instructions=count,readings=len(views),worst=peak)
        if live:
            row.update(compare_live(live,world,views,skew,active=index==621))
        reports.append(row)
    return reports


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('engine','world','observed','zone'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--live',type=Path,help='also compare native entry 510 with at least nine lines')
    print(json.dumps(verify(**vars(parser.parse_args()))))
