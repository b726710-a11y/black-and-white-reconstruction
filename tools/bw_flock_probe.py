"""Private checks for the BW welcome group, town query and displacement draws."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk import slots
from sdk.markers import words
from sdk.terrain import decode
from tools.bw_crowd_probe import parameters,residents,ground
from tools.bw_boy_probe import table_offset
from tools.bw_listener_probe import horizontal
from tools.bw_whale_probe import single as f
from tools.bookmark_probe import checked_slot
from tools.check_live_session import client
from tools.property_probe import bits,snapshot
from tools.resident_motion_probe import number,fixed
from tools.start_events import parse_frames,require


def program(profile,*,index,script):
    require(profile=="bw120" and index in (662,667,668),"unrecognized BW crowd probe")
    town,mark=parameters(script)
    source=script.read_bytes()
    base=table_offset(source)
    def op(pc):
        return struct.unpack_from('<4I',source,base+pc*20)
    for pc in (46537,46576):
        require(op(pc)==(2,1,2,181) and op(pc+1)==(3,0,1,0) and op(pc+7)==(3,1,2,181),
                "different actor replacement")
    require(op(46588)==(2,1,2,237) and op(46595)==(5,0,0,34),"different flock focus")
    for pc in (46589,46591,46593):
        require(op(pc)[:3]==(2,0,2) and op(pc+1)==(23,0,3,0) and 0<number(op(pc)[3])<=4096,
                "different flock target")
    code=[]
    def emit(k,t,a=0,m=0):
        code.append((k,m,t,a,len(code)+1))
    def ref(i):
        emit(2,2,i,1)
    def store(i):
        emit(3,2,i,1)
    def sys(k):
        emit(5,0,k)
    def point(v):
        for x in v:
            emit(2,2,bits(x))
            emit(23,3)
    def coords(i):
        ref(i)
        sys(23)
        for _ in range(3):
            emit(3,3)
    def size(i):
        ref(i)
        sys(40)
        emit(3,2)
    def lookup(slot,container,exclude):
        ref(slot)
        emit(3,1)
        emit(2,1,4)
        emit(2,1,5000)
        ref(container)
        emit(2,6,exclude)
        sys(55)
        store(slot)
    def offset():
        if index!=668:
            emit(2,2,bits(8.))
            emit(7,2)
            emit(2,2,bits(8.))
            sys(28)
        else:
            # Read the full range in a second process. Convert it back
            # before applying the movement, preserving the draw count.
            emit(2,2,0)
            emit(2,2,bits(65534.))
            sys(28)
            for x,kind in ((17.,8),(1./65535.,8),(8.,6)):
                emit(2,2,bits(x))
                emit(kind,2)
            # The VM casts an integer to float as unsigned. Convert
            # only the magnitude and apply the sign to the float.
            store(7)
            ref(7)
            emit(2,2)
            emit(19,2)
            positive=len(code)
            emit(1,1,0,1)
            ref(7)
            emit(7,2)
            emit(23,1)
            emit(23,2)
            emit(7,2)
            done=len(code)
            emit(20,1,0,1)
            code[positive]=(1,1,1,len(code),positive+1)
            ref(7)
            emit(23,1)
            emit(23,2)
            code[done]=(20,1,1,len(code),done+1)
        emit(23,3)
    emit(22,1)
    emit(25,1,0,1)
    emit(2,1,9)
    emit(2,1,5000)
    point(town)
    emit(2,2,bits(50.))
    emit(2,6)
    sys(51)
    store(1)
    emit(2,1,1)
    emit(2,1)
    point(mark)
    sys(27)
    store(2)
    ref(2)
    sys(23)
    sys(36)
    store(3)
    ref(3)
    for radius in (5.,10.,0.):
        emit(2,2,bits(radius))
    sys(56)
    if index in (667,668):
        lookup(4,1,1)
        guard=len(code)
        emit(22,1)
        first=len(code)
        ref(6)
        emit(2,2,bits(12.))
        emit(19,2)
        leave=len(code)
        emit(1,1,0,1)
        ref(4)
        ref(2)
        sys(23)
        offset()
        offset()
        emit(2,3)
        emit(29,1)
        emit(4,3)
        sys(24)
        ref(4)
        ref(3)
        emit(2,6)
        sys(37)
        emit(3,4)
        ref(6)
        emit(2,2,bits(1.))
        emit(4,2)
        store(6)
        lookup(4,1,1)
        emit(20,1,first)
        code[leave]=(1,1,1,len(code),leave+1)
        emit(25,1)
        emit(20,1,len(code)+2,1)
        code[guard]=(22,0,1,len(code),guard+1)
        emit(27,1)
    else:
        for j in range(13):
            lookup(4,1,1)
            ref(4)
            emit(23,4)
            sys(256)
            skip=len(code)
            emit(1,1,0,1)
            coords(4)
            ref(4)
            sys(221)
            emit(3,1)
            if j<12:
                ref(4)
                ref(2)
                sys(23)
                offset()
                offset()
                emit(2,3)
                emit(29,1)
                emit(4,3)
                sys(24)
                ref(4)
                ref(3)
                emit(2,6)
                sys(37)
                emit(3,4)
                coords(4)
                size(3)
            code[skip]=(1,1,1,len(code),skip+1)
    ref(3)
    point(tuple(number(op(k)[3]) for k in (46589,46591,46593)))
    sys(34)
    size(3)
    size(1)
    lookup(5,3,0)
    ref(5)
    emit(23,4)
    sys(256)
    emit(3,6)
    coords(5)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    n=7 if index==668 else 6 if index==667 else 5
    names=b''.join(f"r{i}\0".encode()for i in range(n))
    head=b'LHVM'+words(7,n)+names+words(len(code))
    table=words(1,1,1)+b"CrowdOrder\0probe.txt\0"+words(1,n,0,0,0,1,0)
    return head+b''.join(words(*r) for r in code)+table,len(code)+1


def recording(index,script,observed,engine):
    folder=slots.direct(observed/f'sync{index}'/'bw120')
    raw=slots.read(folder/'marker.chl',64<<10)
    if index==663:
        # This archived experiment cast signed values through an unsigned
        # type. Only its 24 wide draw results are relevant. Never regenerate
        # it or use its movement records to validate any placement.
        require(hashlib.sha256(raw).hexdigest()=='995da9860a01d766c4d52aac00f5795951123988cd382f98b496cd010ea3babb',
                'different wide-draw archive')
    else:
        expected,_=program('bw120',index=index,script=script)
        require(raw==expected,'different welcome control')
    save=snapshot('bw120',folder,engine,raw,'first')
    require(save['program_prefix_matched'] and save['state_roundtrip'] and
            not save['tasks'] and save['highest_task']==1,'different control exit')
    checked_slot(folder,'first','bw120',player='_T_e_s_t')
    with io.BytesIO(slots.read(folder/'first.log',4<<20)) as log:
        event,frames=parse_frames(log,'bw120',batch_limit=600,frame_limit=16)
    require(save['ticks']==event['updates'],'different update count')
    result=dict(case=index,exit=save['ticks'],instructions=save['instructions'],
                operations=sum(map(len,frames.values())))
    return result,frames


def displacement(roll):
    # Signed truncation after scaling in binary32. The two middle bins
    # either side of zero both produce zero.
    return int(f(f(f(roll*17)*f(1/65535.))-8.))


def wide_values(frames):
    values=[]
    for frame in frames.values():
        for j in range(len(frame)-2):
            if frame[j:j+2]!=[('POP',bits(65534.)),('POP',0)]:
                continue
            kind,v,t=frame[j+2]
            value=number(v)
            require(kind=='PUSH' and t==2 and 0<=value<65535 and value.is_integer(),'invalid wide draw')
            values.append(int(value))
    require(len(values)==24,'missing wide draws')
    return values


def initial_generator(values):
    def advance(word):
        u=(word*9377+9439)&0xffffffff
        return (u>>13)|((u&8191)<<19)
    # This first result belongs to a single update of a small test script.
    # It cannot identify the world generator at the corresponding scene.
    candidates=[x for x in range(values[0],1<<32,65535)
                if advance(x)%65535==values[1] and advance(advance(x))%65535==values[2]]
    require(len(candidates)==1,'ambiguous consecutive draws')
    state=candidates[0]
    for value in values:
        require(state%65535==value,'nonconsecutive test draw')
        state=advance(state)
    return candidates[0]


def verify_stack(index,script,level,cells,frames,wide):
    town,marker=parameters(script)
    rows=residents(level,town,cells)
    def pop(*args):
        return [('POP',x)for x in args]
    def push(x,t):
        return [('PUSH',x,t)]
    def store(i):
        return push(i,4)+pop(i)
    def position(i,p):
        return pop(i)+[('PUSH',v,3)for v in p]
    def size(i,n):
        return pop(i)+push(bits(float(n)),2)
    point=bits(horizontal(fixed(marker[0]))),bits(marker[1]),bits(horizontal(fixed(marker[2])))
    start=pop(0,bits(50.),*map(bits,reversed(town)),5000,9)+store(1)
    start+=pop(*map(bits,reversed(marker)),0,1)+store(2)
    start+=position(2,point)+pop(*reversed(point))+store(3)+pop(0,bits(10.),bits(5.),3)
    wanted={2:start}
    def query(i):
        return pop(1,1,5000,4)+store(i)+(pop(i-1) if i>4 else [])
    loop=index in (667,668)
    if loop:
        start+=query(4)
    for j in range(13):
        i=4+j
        if not loop:
            _,role,*coords=rows[j]
            start+=query(i)+pop(i)+push(1,6)+position(i,coords)+pop(i)+push(role,1)
        if j==12:
            break
        row=wanted.setdefault(2+j if loop else 2,[])
        row+=position(2,point)
        pair=[displacement(w) for w in wide[2*j:2*j+2]]
        for k,x in enumerate(pair):
            if index==668:
                row+=pop(bits(65534.),0)+push(bits(wide[2*j+k]),2)
            else:
                row+=pop(bits(8.),bits(-8.))+push(bits(float(x)),2)
        x,z=[f(number(point[k])+m) for k,m in zip((0,2),pair)]
        row+=pop(bits(z),point[1],bits(x),i)+pop(0,3,i)+push(3,4)
        after=ground(cells,x,z,placed=True)
        if loop:
            row+=query(i+1)
        else:
            row+=position(i,after)+size(3,j+1)
    source=script.read_bytes()
    base=table_offset(source)
    goal=[struct.unpack_from('<I',source,base+20*pc+12)[0] for pc in (46589,46591,46593)]
    last=wanted.setdefault(14 if loop else 2,[])
    last+=pop(*reversed(goal),3)+size(3,12)+size(1,44)+pop(0,3,5000,4)+store(15)
    last+=pop(15)+push(1,6)+position(15,after)
    require(wanted==frames,'different welcome stack or timing')


def play_until_group(play,world,slot,active):
    play('open','bw120',510,world,slot)
    turn=0
    def advance(stop):
        nonlocal turn
        while turn<stop:
            data=play('step',turn,min(64,stop-turn))
            s=data['state']
            require(s['turns']>turn and (s['turns']==stop or not s['ended']),'early stop')
            turn=s['turns']
        return data
    advance(580)
    play('intro',580,1601)
    advance(700)
    if active:
        # Simulated 22050 Hz mixer positions for the two current lines.
        for t in range(701,780):
            cursor=0 if t in (743,779) else 2205*(t-(700 if t<743 else 743))
            play('mix',t-1,0,0,cursor,0)
            turn=t
    return advance(815 if active else 804)


def check_live(live,world,previous=None):
    records=[]
    _,origin=parameters(world/'bw120.chl')
    center=bits(horizontal(fixed(origin[0]))),bits(origin[1]),bits(horizontal(fixed(origin[2])))
    def check(data,active):
        s=data['state']
        t=815 if active else 804
        require(s['tick']==s['turns']==t and s['script']==185 and s['pc']==46556 and
                s['operand']==28 and s['stop']=='random_state_required' and
                s['instructions']==(109793 if active else 108304),'unexpected first displacement boundary')
        welcome=s['welcome']
        require(welcome['tick']==t and welcome['town']==0 and welcome['group']>0 and
                welcome['selected']==1+welcome['group'] and welcome['members']==0 and
                tuple(map(bits,welcome['center']))==center and welcome['radii']==[5,10,0],
                'different town or invitation')
        require(not any(r['id']==welcome['selected'] for r in data['residents']),
                'reservation appeared before a placement')
    with tempfile.TemporaryDirectory() as work:
        for active in (False,True):
            slot=Path(work)/f'welcome-{int(active)}.bwslot'
            args=('bw120',510,world,slot)
            with client(live) as play:
                data=play_until_group(play,world,slot,active)
                check(data,active)
                saved=play('save')
            with client(live) as play:
                require(play('open',*args)==saved,'changed welcome reservation on resume')
            s=data['state']
            records.append(dict(turn=s['turns'],instructions=s['instructions'],voice=active))
        if previous:
            slot=Path(work)/'upgrade.bwslot'
            with client(previous) as play:
                old=play_until_group(play,world,slot,False)['state']
                require(old['stop']=='flock_setting' and old['pc']==46536 and old['instructions']==108284,
                        'unexpected previous terminal')
                play('save')
            original=slot.read_bytes()
            with client(live) as play:
                data=play('open','bw120',510,world,slot)
                check(data,False)
                require(data['dirty'] and slot.read_bytes()==original,'premature migration write')
                saved=play('save')
                require(slot.with_suffix('.bwslot.previous').read_bytes()==original,'lost old terminal')
            with client(live) as play:
                require(play('open','bw120',510,world,slot)==saved,'different upgraded entry')
            records.append(dict(upgrade=True))
    return records


def verify(engine,world,observed,*,live=None,previous=None):
    script=world/'bw120.chl'
    level=world/'bw120.txt'
    terrain=world/'bw120.lnd'
    cells=decode(slots.read(terrain,32<<20)).cells
    a,base=recording(662,script,observed,engine)
    b,broad=recording(663,script,observed,engine)
    wide=wide_values(broad)
    initial_generator(wide)
    verify_stack(662,script,level,cells,base,wide)
    require(a['instructions']==688 and b['instructions']==856 and
            a['operations']==b['operations']==531,'different draw control')
    b.update(checked_draws=24,checked_placements=False)
    c,loop=recording(667,script,observed,engine)
    d,control=recording(668,script,observed,engine)
    # One pair belongs to each update. Intervening world activity may
    # consume additional draws, so there is no cross-turn seed inference.
    pairs=wide_values(control)
    verify_stack(667,script,level,cells,loop,pairs)
    verify_stack(668,script,level,cells,control,pairs)
    require(c['exit']==d['exit']==33 and c['instructions']==575 and d['instructions']==923 and
            c['operations']==d['operations']==355,'different loop timing')
    results=[a,b,c,d]
    if live:
        results.append(dict(live=check_live(live,world,previous)))
    return results


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('engine','world','observed'):
        parser.add_argument(key,type=Path)
    parser.add_argument("--live",type=Path)
    parser.add_argument("--previous",type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
