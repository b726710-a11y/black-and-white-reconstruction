"""Private BW post-film sound requests and second camera cut."""
from pathlib import Path
import argparse
import json
import struct
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from sdk.play_audio import intro_sounds
from tools.bw_listener_probe import recording
from tools.bw_sea_dialogue_probe import read_pose
from tools.bw_shore_view_probe import poly
from tools.bw_special_probe import special_parameters,saved_interface
from tools.bw_whale_probe import single as f
from tools.check_live_session import client
from tools.bw_boy_probe import table_offset
from tools.property_probe import bits
from tools.resident_motion_probe import number
from tools.start_events import require


def parameters(script):
    first=special_parameters(script)
    raw=script.read_bytes()
    at=table_offset(raw)
    def op(pc):
        return struct.unpack_from('<4I',raw,at+pc*20)
    for pc,cue in ((46207,101),(46257,152)):
        require(op(pc)==(2,0,1,cue) and op(pc+1)==(2,0,1,5) and
                all(op(pc+j)==(2,0,3,0) for j in (2,3,4)) and
                op(pc+5)==(2,0,6,0) and op(pc+6)==(5,0,0,43),'different sound request')
    for pc,k in ((46223,1),(46238,3),(46245,2),(46253,4)):
        require(op(pc)==(5,0,0,k),'different second camera')
    for pc,value in ((46214,2.),(46254,.9),(46264,3.1)):
        require(op(pc)==(2,0,2,bits(value)) and op(pc+1)==(21,0,2,0) and op(pc+2)==(1,0,1,pc),
                'different sound timing')
    require(op(46237)==(2,0,2,bits(10.)) and op(46252)==(2,0,2,bits(4.)) and
            op(46236)==(4,0,3,0),'different motion duration')
    def vector(start):
        v=[]
        for i in range(start,start+6,2):
            row=op(i)
            require(row[:3]==(2,0,2) and 0<=number(row[3])<=8000 and
                    op(i+1)==(23,0,3,0),'unexpected coordinate')
            v.append(number(row[3]))
        return tuple(v)
    require(vector(46217)==vector(46224),'different eye origin')
    return first,(vector(46217),vector(46230),vector(46239),vector(46246))


def program(profile,*,index,script):
    require(profile=="bw120" and index in (648,649),"unexpected sound probe")
    first,second=parameters(script)
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append((op,mode,kind,value,len(code)+1))
    def vector(point):
        for v in point:
            emit(2,2,bits(abs(v)))
            if v<0:
                emit(7,2)
            emit(23,3)
    def follow(target,seconds):
        vector(target)
        emit(2,2,bits(seconds))
        emit(5,0,4)
    def setup(anchors,seconds):
        eye,offset,focus,_=anchors
        vector(eye)
        emit(5,0,1)
        vector(eye)
        vector(offset)
        emit(4,3)
        emit(2,2,bits(seconds))
        emit(5,0,3)
        vector(focus)
        emit(5,0,2)
    def playing():
        for cue in (101,152):
            emit(2,1,cue)
            emit(2,1,5)
            emit(5,0,450)
            emit(3,6)
    def sample():
        playing()
        for service in (5,6):
            emit(5,0,service)
            for _ in range(3):
                emit(3,3)
    def pause(seconds):
        sample()
        if index==648:
            retry=len(code)
            emit(2,2,bits(seconds))
            emit(21,2)
            emit(1,1,retry)
        else:
            for _ in range(round(10*seconds)):
                emit(25,1,0,1)
                sample()
        emit(2,6,1)
        emit(5,0,445)
    def sound(cue):
        playing()
        emit(2,1,cue)
        emit(2,1,5)
        for _ in range(3):
            emit(2,3)
        emit(2,6,0)
        emit(5,0,43)
    emit(22,1)
    emit(25,1,0,1)
    for service in (30,120):
        emit(5,0,service)
        emit(3,1)
    emit(5,0,128)
    setup(first,20.)
    emit(2,1,1)
    emit(5,2,63)
    pause(.5)
    follow(first[3],4.5)
    pause(1.)
    sound(101)
    pause(2.)
    setup(second,10.)
    follow(second[3],4.)
    pause(.9)
    sound(152)
    pause(3.1)
    sample()
    for _ in range(5):
        emit(25,1,0,1)
        sample()
    for service in (129,31,121):
        emit(5,0,service)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    head=b'LHVM'+words(7,1)+b'test\0'+words(len(code))
    table=words(1,1,1)+b'OverlappingAudio\0probe.txt\0'+words(1,1,0,0,0,1,0)
    return head+b''.join(words(*r) for r in code)+table,len(code)+1


def view(second):
    eye,delta,focus,target=second
    curves=[poly(10.,x,f(x+y)) for x,y in zip(eye,delta)]+[poly(4.,x,y) for x,y in zip(focus,target)]
    def predict(ms):
        q=f(ms/1000)
        coords=tuple(path(q)[0] for path in curves)
        lift=max(0.,f(1.-coords[1]))
        return tuple(f(x+lift) if j in (1,4) else x for j,x in enumerate(coords))
    return predict


def check(index,frames,anchors):
    first,second=anchors
    def pop(*v):
        return [('POP',x) for x in v]
    def point(v):
        return pop(*map(bits,reversed(v)))
    def request(params,seconds):
        eye,offset,focus,_=params
        return point(eye)+pop(bits(seconds))+point(tuple(f(a+b) for a,b in zip(eye,offset)))+point(focus)
    # The isolated, muted reference session reports false even after the
    # play command. Observe these requests without asserting audio output.
    playing=sum((pop(5,cue)+[('PUSH',0,6)] for cue in (101,152)),[])
    def sound(cue):
        return playing+pop(0,0,0,0,5,cue)
    # The first wait includes the synthetic startup yield. The second
    # program instead samples each individual update without that offset.
    move=6 if index==648 else 7
    cut=move+30
    commands={move:pop(bits(4.5))+point(first[3]),
              move+10:sound(101),cut:request(second,10.)+pop(bits(4.))+point(second[3]),
              cut+9:sound(152),cut+40:[]}
    times=[2,*commands,*range(cut+41,cut+46)] if index==648 else list(range(2,cut+46))
    require(list(frames)==times,'different sound timing')
    predict=view(second)
    errors=[]
    clock=0
    for t,row in frames.items():
        pose=read_pose(row[-6:])
        item=playing+row[-6:]
        prefix=[]
        if t==2:
            prefix=[('PUSH',1,6)]*2+request(first,20.)+pop(1)
        elif t in commands:
            prefix=(item if index==649 else [])+pop(1)+commands[t]
        require(row==prefix+item,f'different stack at {t}')
        if t<=cut:
            continue
        # Infer the clock using one vertical coordinate. Near the end of
        # the focus curve the eye has better resolution.
        nominal=(t-cut)*100
        axis=4 if nominal<3800 else 1
        ms=min(range(max(1,nominal-120),nominal+121),
               key=lambda k:abs(predict(k)[axis]-pose[axis]))
        error=max(abs(x-y) for x,y in zip(pose,predict(ms)))
        require(ms>clock and error<.001,f'different post-cut camera at {t}')
        clock=ms
        errors.append(error)
    return max(errors)


def compare_live(live,world,predict):
    results=[]
    for phase in (0,90000):
        with tempfile.TemporaryDirectory() as work:
            args=('bw120',510,world,Path(work)/'sound.bwslot')
            with client(live) as play:
                play('open',*args)
                n=0
                while n<579:
                    s=play('step',n,min(64,579-n))['state']
                    require(not s['stop'] and s['turns']>n,'early stop')
                    n=s['turns']
                play('shot',579,0,phase)
                play('intro',580,1601)
                s=play('step',580,60)['state']
                first=[640,18,101,5,0,0,0,0]
                second=[669,18,152,5,0,0,0,0]
                require(not s['stop'] and s['sounds'].count(first)==1,'first sound missing')
                s=play('step',640,20)['state']
                require(not s['stop'] and s['shore_camera'][1]==15 and
                        s['camera_durations_ms']==[10000,4000],'second cut missing')
                for t in range(661,669):
                    s=play('step',t-1,1)['state']
                    actual=sum(s['camera_pose'],[])
                    require(not s['stop'] and max(abs(x-y) for x,y in
                            zip(actual,predict(100*(t-660))))<.001,'different camera near sea level')
                saved=play('save')
            with client(live) as play:
                require(play('open',*args)==saved,'changed state on sound resume')
                s=play('step',668,2)['state']
                tick=670 if phase else 669
                require(s['stop']=='intro_hand_model_required' and s['turns']==s['tick']==tick and
                        s['intro_effect']['elapsed_ms']==(tick-580)*100-phase//1000 and
                        s['sounds'].count(first)==1 and s['sounds'].count(second)==int(bool(phase)),
                        'different effect boundary')
                saved=play('save')
            with client(live) as play:
                require(play('open',*args)==saved,'terminal resume changed state')
            results.append(dict(stop=tick,instructions=s['instructions'],phase=phase,second=bool(phase)))
    return results


def verify(engine,world,observed,*,audio=None,live=None):
    script=world/'bw120.chl'
    anchors=parameters(script)
    report=[]
    for index,count in ((648,631),(649,1670)):
        raw,_=program('bw120',index=index,script=script)
        folder=observed/f'sync{index}/bw120'
        require((folder/'marker.chl').read_bytes()==raw,'different sound program')
        save,frames,data=recording(engine,observed,index,raw)
        require(save['instructions']==count and save['ticks']>=max(frames),'unexpected exit')
        saved_interface(data,1)
        error=check(index,frames,anchors)
        report.append(dict(case=index,exit=save['ticks'],instructions=count,
                           operations=sum(map(len,frames.values())),camera_error=error))
    if audio:
        files=intro_sounds(audio)
        require(set(files)=={101,152},'incomplete sound import')
        for cue,pcm in files.items():
            require((world/'audio'/f'{cue}.wav').read_bytes()==pcm,'different prepared PCM')
        report[-1]['samples']={k:(len(v)-44)//2 for k,v in files.items()}
    if live:
        report[-1]['live']=compare_live(live,world,view(anchors[1]))
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('engine','world','observed'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--live',type=Path,help='also verify entry 510 with both sounds and no hand model')
    parser.add_argument('--audio',type=Path,help='also compare the prepared cues with the source Audio folder')
    print(json.dumps(verify(**vars(parser.parse_args()))))
