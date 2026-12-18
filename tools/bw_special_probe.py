"""Private BW post-film trail and camera controls, 636 and 637."""
from pathlib import Path
import argparse
import json
import math
import struct
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.bw_listener_probe import recording
from tools.bw_intro_probe import program as scene,arranged,compare_stack,stored,parameters
from tools.bw_sea_dialogue_probe import read_pose
from tools.bw_shore_view_probe import invert,poly
from tools.bw_whale_probe import guides,single as f
from tools.check_live_session import client
from tools.bw_boy_probe import table_offset
from tools.property_probe import bits
from tools.resident_motion_probe import number
from tools.start_events import require


def special_parameters(script):
    raw=script.read_bytes()
    at=table_offset(raw)
    def op(pc):
        return struct.unpack_from('<4I',raw,at+20*pc)
    for pc,k in ((46149,0),(46151,1),(46156,2)):
        require(op(pc)==(2,0,1,k) and op(pc+1)==(5,0,0,326),'different effect order')
    for pc,t in ((46153,4.5),(46191,.5),(46204,1.)):
        require(op(pc)==(2,0,2,bits(t)) and op(pc+1)==(21,0,2,0) and op(pc+2)==(1,0,1,pc),
                'different effect timing')
    for pc,k in ((46164,1),(46181,3),(46188,2),(46190,63),(46203,4),(46213,43)):
        require(op(pc)==(5,0,2 if k==63 else 0,k),'unverified camera order')
    require(op(46189)==(2,0,1,1) and op(46180)==(2,0,2,bits(20.)) and op(46202)==(2,0,2,bits(4.5)) and
            op(46179)==(4,0,3,0),'different motion arguments')
    def vector(start,signs):
        v=[]
        for sign in signs:
            row=op(start)
            require(row[:3]==(2,0,2) and 0<=number(row[3])<=8000,'unexpected coordinate')
            v.append(sign*number(row[3]))
            start+=1
            if sign<0:
                require(op(start)==(7,0,2,0),'unexpected coordinate sign')
                start+=1
            require(op(start)==(23,0,3,0),'expected a coordinate conversion')
            start+=1
        return tuple(v)
    plus=(1,1,1)
    eye=vector(46158,plus)
    require(eye==vector(46165,plus),'different eye origin')
    return eye,vector(46171,(1,-1,-1)),vector(46182,plus),vector(46194,(-1,-1,1))


def program(profile,*,index,zone,script):
    require(index in (636,637) and profile=='bw120','unsupported effect control')
    eye,delta,focus,target=special_parameters(script)
    raw,n=scene(profile,index=629,zone=zone,script=script)
    at=table_offset(raw)
    old=list(struct.iter_unpack('<5I',raw[at:at+(n-1)*20]))
    code=old[:1+max(j for j,r in enumerate(old) if r[:4]==(5,0,0,17))]
    def emit(op,kind,value=0,mode=0):
        code.append((op,mode,kind,value,len(code)+1))
    def call(key,service=326):
        emit(2,1,key)
        emit(5,0,service)
        if service==327:
            emit(3,6)
    def view():
        for k in (5,6):
            emit(5,0,k)
            for _ in range(3):
                emit(3,3)
    def sample():
        for i in range(3):
            call(i,327)
        emit(5,0,243)
        emit(3,6)
        view()
        for i in (3,2,1):
            emit(2,2,i,1)
            emit(5,0,23)
            for _ in range(3):
                emit(3,3)
            emit(2,1,2)
            emit(2,2,i,1)
            emit(5,2,21)
            emit(3,1)
    def wait(t):
        retry=len(code)
        emit(2,2,bits(t))
        emit(21,2)
        emit(1,1,retry)
        emit(2,6,1)
        emit(5,0,445)
    def vector(point):
        for v in point:
            emit(2,2,bits(abs(v)))
            if v<0:
                emit(7,2)
            emit(23,3)
    call(0)
    call(1)
    view()
    for i in range(3):
        call(i,327)
    wait(4.5)
    sample()
    if index==637:
        call(2)
        sample()
        vector(eye)
        emit(5,0,1)
        vector(eye)
        vector(delta)
        emit(4,3)
        emit(2,2,bits(20.))
        emit(5,0,3)
        vector(focus)
        emit(5,0,2)
        emit(2,1,1)
        emit(5,2,63)
        view()
        wait(.5)
        sample()
        vector(target)
        emit(2,2,bits(4.5))
        emit(5,0,4)
        view()
        wait(1.)
        sample()
    for t in range(1,7):
        emit(25,1,0,1)
        sample()
    for service in (129,31,121):
        emit(5,0,service)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    return raw[:at-4]+words(len(code))+b''.join(words(*r) for r in code)+raw[at+(n-1)*20:],len(code)+1


def trail(focus,ms):
    direction=tuple(map(f,(-.697104156,-.167304993,-.697104156)))
    distance=f(ms*f(.45))
    center=tuple(f(f(p-f(4000*v))+f(distance*v)) for p,v in zip(focus,direction))
    eye=tuple(f(f(c-f(150*v))+b) for c,v,b in zip(center,direction,(0,30,0)))
    return direction,center,eye


def saved_interface(data,mode):
    # The BW game save writes the camera feature mask and both automatic
    # pitch parameters consecutively. Mode 1 sets bit 3, then enables bit
    # 6 for auto pitch. Test this separately from hand/cursor movement.
    normal=struct.pack('<Iff',0x1bf,math.pi/6,75.)
    limited=struct.pack('<Iff',0x48,math.pi/7,15.)
    require(data.count(normal)==1-mode and data.count(limited)==mode,
            'unexpected saved camera controls')


def timeline(index,frames,script,actors,prior):
    stages=[578,623,*([628,638] if index==637 else [])]
    stages+=list(range(stages[-1]+1,stages[-1]+7))
    require([t for t in frames if t>=578]==stages,'unexpected camera timeline')
    def pop(*v):
        return [('POP',x) for x in v]
    def push(point):
        return [('PUSH',bits(x),3) for x in point]
    def compare(t,row):
        require(frames[t]==row,f'different stack at {t}')
    one=[('PUSH',1,6)]
    query=sum((pop(i)+one for i in range(3)),[])
    # The six values observed before both effects may vary with the
    # renderer clock. In this dispatch the second reading must equal them.
    before=frames[578][1:7]
    read_pose(before)
    start=prior[578][:75]
    start[1:7]=before
    compare(578,start+pop(0,1)+before+query)
    actor_row=[]
    for i in (3,2,1):
        a=actors[i]
        actor_row+=pop(i)+[('PUSH',v,3) for v in a['position']]+pop(i,2)+[('PUSH',bits(a['degrees']),2)]
    def sample(view):
        return query+one+push(view)+actor_row
    focus=parameters(script)
    direction=trail(focus,0)[0]
    times={}
    for t in stages[1:]:
        if index==637 and t>623:
            break
        j=7+int(t==623)
        view=read_pose(frames[t][j:j+6])
        # Estimate only the clock from X. The other five coordinates are
        # independent checks. Compare every component as a binary32 number.
        ms=round(((view[0]-focus[0])/direction[0]+4150)/.45)
        require(abs(ms-(t-578)*100)<=50,'post-film clock drift')
        expected=trail(focus,ms)[2]+focus
        row=(pop(1) if t==623 else [])+sample(expected)
        if index==637:
            eye,delta,far,target=special_parameters(script)
            moving=tuple(f(a+b) for a,b in zip(eye,delta))
            def point(v):
                return pop(*map(bits,reversed(v)))
            row+=pop(2)+sample(expected)+point(eye)+pop(bits(20.))+point(moving)+point(far)+pop(1)+push(expected)
        compare(t,row)
        times[t]=ms
    if index==636:
        return times,0.
    # This control continues beyond the native stop at SYS63. Measure its
    # camera independently of any claim about player hand input.
    first=[poly(20.,a,b) for a,b in zip(eye,moving)]
    second=[poly(4.5,a,b) for a,b in zip(far,target)]
    peak=0.
    for t in stages[2:]:
        j=7+int(t in (628,638))
        view=read_pose(frames[t][j:j+6])
        ms=round(1000*invert(view[1],eye[1],moving[1],20.))
        if t==628:
            delay=ms
        require(abs(ms-(t-623)*100)<=40,'different post-override clock')
        # Both curves share a clock. Reconstructing elapsed time directly
        # instead of accumulating frame times can change the last bits.
        expected=tuple(path(f(ms/1000))[0] for path in first)+tuple(
            path(f((ms-delay)/1000))[0] for path in second)
        error=max(abs(a-b) for a,b in zip(view,expected))
        require(error<=.001,f'different camera after release at {t}')
        peak=max(peak,error)
        row=(pop(1) if t in (628,638) else [])+sample(view)
        if t==628:
            row+=pop(bits(4.5))+point(target)+push(view)
        compare(t,row)
    return times,peak


def compare_live(live,world,measured,views=None):
    focus=parameters(world/'bw120.chl')
    def assert_effect(data,turn,ms,driver):
        state=data['state']
        event=state['intro_effect']
        direction,center,eye=trail(focus,ms)
        require(state['turns']==turn and state['film_frame']==1601 and
                event['tick']==580 and event['driver']==driver and event['elapsed_ms']==ms and
                tuple(map(bits,event['position']))==tuple(map(bits,center)) and
                tuple(map(bits,event['direction']))==tuple(map(bits,direction)) and
                tuple(map(bits,event['focus']))==tuple(map(bits,focus)),'different effect timeline')
        if ms and turn<=625:
            require(tuple(map(bits,sum(state['camera_pose'],[])))==tuple(map(bits,eye+focus)),
                    'different native override')
        return state
    def finish(play):
        assert_effect(play('step',602,22),624,4350,1)
        final=play('shot',624,0,50000+1000*(measured-4500))
        state=assert_effect(final,625,measured,0)
        require(state['camera_durations_ms']==[20000,0],'different release request')
        if not views:
            require(state['tick']==625 and state['pc']==46190 and state['operand']==63 and
                    state['stop']=='intro_interface_unverified' and state['instructions']==84395 and
                    state['script']==185,'unexpected handoff after trail')
        else:
            require(not state['stop'] and state['intro_interface']==dict(tick=625,mode=1,
                    camera_mask=72,auto_pitch=[.448798954,15],max_hand_distance=75),
                    'unexpected interface request')
        return final
    def after(play):
        eye,delta,_,_=special_parameters(world/'bw120.chl')
        commands=0
        # The command at 625 releases the driver. Compare the first two
        # observed poses after release at their independently inferred times.
        for turn,view in views.items():
            ms=round(1000*invert(view[1],eye[1],eye[1]+delta[1],20.))
            phase=50000+1000*(measured+ms-(turn-580)*100)
            begin=630 if commands else 625
            for n in range(begin,turn):
                result=play('shot',n,0,phase)
            state=assert_effect(result,turn,measured+ms,0)
            require(state['intro_interface']['tick']==625 and state['camera_durations_ms']==[20000,4500] and
                    state['shore_camera'][1]==13 and
                    max(abs(a-b) for a,b in zip(sum(state['camera_pose'],[]),view))<.001,
                    'different camera after release')
            commands+=1
        require(state['script']==185 and state['tick']==640 and state['pc']==46213 and
                state['instructions']==86382 and state['operand']==43 and state['stop']=='cue_context',
                'unexpected next sound request')
        return result
    with tempfile.TemporaryDirectory() as work:
        args=('bw120',510,world,Path(work)/'trail.bwslot')
        with client(live) as play:
            play('open',*args)
            n=0
            while n<579:
                data=play('step',n,min(64,579-n))
                state=data['state']
                require(not state['ended'] and state['turns']>n,'premature stop')
                n=state['turns']
            old=play('shot',579,0,50000)['state']
            require(old['intro']['pending'] and 'intro_effect' not in old,'premature effect')
            play('intro',580,1600)
            first=assert_effect(play('intro',580,1601),580,0,1)
            require(first['camera_pose']==old['camera_pose'] and not first['stop'],'early camera switch')
            assert_effect(play('shot',580,0,50000),581,100,1)
            assert_effect(play('step',581,21),602,2150,1)
            saved=play('save')
            result=finish(play)
        with client(live) as play:
            require(play('open',*args)==saved and finish(play)==result,'different camera after resume')
            saved=play('save')
        with client(live) as play:
            require(play('open',*args)==saved,'release resume changed state')
            if views:
                result=after(play)
                saved=play('save')
        if views:
            with client(live) as play:
                require(play('open',*args)==saved,'terminal resume changed state')
        return dict(start=580,release=625,pc=result['state']['pc'],instructions=result['state']['instructions'])


def verify(engine,world,observed,zone,*,live=None,interface=False):
    require(live or not interface,'--interface requires --live')
    script=world/'bw120.chl'
    paths=guides(world/'bw120.edt')
    actors=arranged(script)[0]
    raw,_=scene('bw120',index=629,zone=zone,script=script)
    _,prior,baseline=recording(engine,observed,629,raw)
    saved_interface(baseline,0)
    compare_stack(629,prior,script,actors)
    reports=[]
    for index,count in ((636,3621),(637,3890)):
        raw,_=program('bw120',index=index,zone=zone,script=script)
        folder=observed/f'sync{index}/bw120'
        require((folder/'marker.chl').read_bytes()==raw,'different effect program')
        save,frames,data=recording(engine,observed,index,raw)
        require(save['instructions']==count and save['ticks']>=max(frames),'different exit')
        times,error=timeline(index,frames,script,actors,prior)
        stored(629,data,paths,actors)
        saved_interface(data,int(index==637))
        reports.append(dict(case=index,start=578,exit=save['ticks'],instructions=count,
                            operations=sum(len(row) for t,row in frames.items() if t>=578),
                            inferred_ms=times,post_release_error=error))
    if live:
        views={t+2:read_pose(frames[t][8:14]) for t in (628,638)} if interface else None
        reports[-1]['live']=compare_live(live,world,times[623],views)
    return reports


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('engine','world','observed','zone'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--live',type=Path,help='also compare native entry 510 with the effect bound')
    parser.add_argument('--interface',action='store_true',help='continue past SYS63 through the next cue request')
    print(json.dumps(verify(**vars(parser.parse_args()))))
