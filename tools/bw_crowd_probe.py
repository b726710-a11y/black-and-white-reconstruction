"""Measure the BW starting-town selections in two closed, local test worlds."""
import argparse
import io
import json
from pathlib import Path
import re
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk import session, slots
from sdk.markers import words
from sdk.terrain import decode
from tools.bookmark_probe import checked_slot
from tools.bw_boy_probe import table_offset
from tools.bw_listener_probe import height, horizontal
from tools.bw_whale_probe import single
from tools.property_probe import bits, snapshot
from tools.resident_motion_probe import fixed, number
from tools.start_events import parse_frames, require
from tools.town_probe import read_rows


def parameters(script):
    """Check the two lookup contexts before deriving their local coordinates."""
    data=slots.read(script,32 << 20)
    require(len(data)>=12 and data[:8]==b"LHVM\x07\0\0\0" and
            100<=struct.unpack_from("<I",data,8)[0]<=4096,"unexpected BW script")
    at=table_offset(data)
    require(at+46603*20<=len(data) and struct.unpack_from("<I",data,at-4)[0]>=46603,
            "incomplete starting-town script")
    def op(pc):
        return struct.unpack_from("<4I",data,at+pc*20)
    def literal(pc):
        code=op(pc)
        require(code[:3]==(2,0,2) and 0<=number(code[3])<=4096,"unexpected town coordinate")
        return number(code[3])
    require([op(k) for k in (22848,22849,22854,22855,22856,22857,22858,22859)]==[
        (2,0,1,9),(2,0,1,5000),(2,0,3,0),(29,0,1,0),(2,0,2,bits(50)),(2,0,6,0),
        (5,0,0,51),(3,1,2,100)],"different initial town assignment")
    require([op(k) for k in (44788,44789,44796,44797)]==[
        (2,0,1,1),(2,0,1,0),(5,0,0,27),(3,1,2,179)] and
        all(op(k)==(23,0,3,0) for k in (22851,22853,44791,44793,44795)),"different marker")
    require([op(k) for k in range(46528,46533)]==[
        (2,1,2,179),(5,0,0,23),(5,0,0,36),(3,1,2,237),(2,1,2,237)],"different group")
    require([literal(k) for k in (46533,46534,46535)]==[5.,10.,0.] and
            op(46536)==(5,0,0,56) and literal(46547)==12.,"different group settings")
    for pc,c,flag in ((46543,100,1),(46582,100,1),(46602,237,0)):
        require([op(k) for k in range(pc-4,pc+1)]==[
            (2,0,1,4),(2,0,1,5000),(2,1,2,c),(2,0,6,flag),(5,0,0,55)],"different lookup")
    require([op(k) for k in (46550,46551,46552)]==[
        (2,1,2,181),(2,1,2,179),(5,0,0,23)],"different placement")
    for pc in (46553,46558):
        require([op(k) for k in range(pc,pc+5)]==[
            (2,0,2,bits(8)),(7,0,2,0),(2,0,2,bits(8)),(5,0,0,28),(23,0,3,0)],"different offset")
    require([op(k) for k in range(46563,46572)]==[
        (2,0,3,0),(29,0,1,0),(4,0,3,0),(5,0,0,24),(2,1,2,181),(2,1,2,237),
        (2,0,6,0),(5,0,0,37),(3,0,4,0)],"different attachment")
    return (literal(22850),0.,literal(22852)),tuple(literal(k) for k in (44790,44792,44794))


def program(profile,*,index,script):
    """Keep each selected handle in both controls. In the second one attach the first twelve."""
    require(profile=="bw120" and index in (660,661),"unknown starting-town probe")
    town,marker=parameters(script)
    code=[]
    def emit(op,t,arg=0,mode=0):
        code.append((op,mode,t,arg,len(code)+1))
    def ref(i):
        emit(2,2,i,1)
    def store(i):
        emit(3,2,i,1)
    def call(k):
        emit(5,0,k)
    def vector(pos):
        for v in pos:
            emit(2,2,bits(v))
            emit(23,3)
    def position(i):
        ref(i)
        call(23)
        for _ in range(3):
            emit(3,3)
    def size(i):
        ref(i)
        call(40)
        emit(3,2)
    def lookup(slot,container=1,subtype=5000,exclude=1):
        emit(2,1,4)
        emit(2,1,subtype)
        ref(container)
        emit(2,6,exclude)
        call(55)
        store(slot)
    def valid(i):
        ref(i)
        emit(23,4)
        call(256)
    def read(i):
        valid(i)
        skip=len(code)
        emit(1,1,0,1)
        position(i)
        ref(i)
        call(221)
        emit(3,1)
        emit(2,1,16)
        ref(i)
        emit(5,2,21)
        emit(3,1)
        if index==661 and i<16:
            ref(i)
            ref(2)
            call(23)
            for _ in range(2):
                emit(2,2,bits(8))
                emit(7,2)
                emit(2,2,bits(8))
                call(28)
                emit(23,3)
            emit(2,3)
            emit(29,1)
            emit(4,3)
            call(24)
            ref(i)
            ref(3)
            emit(2,6)
            call(37)
            emit(3,4)
            position(i)
        code[skip]=(1,1,1,len(code),skip+1)
    emit(22,1)
    emit(25,1,0,1)
    emit(2,1,9)
    emit(2,1,5000)
    vector(town)
    emit(2,2,bits(50))
    emit(2,6)
    call(51)
    store(1)
    emit(2,1,1)
    emit(2,1)
    vector(marker)
    call(27)
    store(2)
    ref(2)
    call(23)
    call(36)
    store(3)
    ref(3)
    for x in (5,10,0):
        emit(2,2,bits(x))
    call(56)
    for slot in range(4,17):
        lookup(slot)
        read(slot)
    size(3)
    size(1)
    lookup(17,exclude=0)
    lookup(18,container=3,exclude=0)
    lookup(19,container=3,exclude=1)
    lookup(20,subtype=0)
    for slot in range(17,21):
        valid(slot)
        emit(3,6)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    n=20
    names=b"".join(f"k{i}\0".encode() for i in range(n))
    header=b"LHVM"+words(7,n)+names+words(len(code))
    table=words(1,1,1)+b"Neighbors\0probe.txt\0"+words(1,n,0,0,0,1,0)
    return header+b"".join(words(*row) for row in code)+table,len(code)+1


def ground(cells,x,z,*,placed=False):
    # Text declarations and SYS24 round at different points before truncation.
    def initial(value):
        return int(single(single(value)*65536 / 10))
    fn=fixed if placed else initial
    i,j=fn(x),fn(z)
    try:
        y=height(cells,i,j)
    except KeyError as error:
        raise ValueError("outside the measured terrain") from error
    return bits(horizontal(i)),bits(y),bits(horizontal(j))


def residents(level,town,cells):
    """Match measured positions to the adult declarations in the first town."""
    data=slots.read(level,2<<20)
    origin=read_rows("bw120",level).get(0)
    require(origin and tuple(map(bits,origin))==(bits(town[0]),bits(town[2])),"different first town")
    count=0
    adults=[]
    active=False
    for line in data.splitlines():
        line=line.strip()
        if line.startswith(b"CREATE_TOWN("):
            if active:
                break
            require(line.startswith(b"CREATE_TOWN(0,") and line.endswith(b'"NORSE")'),
                    "different first settlement")
            active=True
        if not active or not line.startswith(b"CREATE_VILLAGER"):
            continue
        match=re.fullmatch(rb'CREATE_VILLAGER_POS\("([0-9.]{1,12}),([0-9.]{1,12})", '
                           rb'"([0-9.]{1,12}),([0-9.]{1,12})", "NORSE_(FORESTER|HOUSEWIFE)", ([0-9]{1,3})\)',line)
        require(match and count<44,"unexpected starting resident")
        count+=1
        dx,dz,x,z=map(float,match.groups()[:4])
        require(all(0<v<4096 for v in (dx,dz,x,z)),"unmeasured resident position")
        if int(match[6])>=13:
            role=50 if match[5]==b"FORESTER" else 49
            adults.append((count,role,*ground(cells,x,z)))
    require(count==44 and len(adults)==25,"different starting population")
    # This is the order observed for the two controls. The last inhabitant
    # did not stay in the last dwelling. Do not infer this for another map.
    reverse=adults[::-1]
    observed=reverse[1:13]+reverse[:1]
    require(all(sum(other[1:]==r[1:] for other in adults)==1 for r in observed),
            "ambiguous starting resident")
    return observed


def inspect(index,events,town,marker,rows,cells):
    """Account for each host stack call, including reference gains after assignment."""
    require(index in (660,661) and len(rows)==13,"unexpected crowd control")
    attach=index==661
    stream=iter(events)
    def take(*wanted):
        require(next(stream,None)==wanted,"unexpected crowd event or reference")
    def pop(*args):
        for arg in args:
            take("POP",arg)
    def push(value,kind):
        take("PUSH",value,kind)
    def read(kind):
        row=next(stream,None)
        require(row and len(row)==3 and row[0]=="PUSH" and row[2]==kind,"missing numeric read")
        return number(row[1])
    def stored(i):
        push(i,4)
        if i:
            pop(i)
    def position(i,coords):
        pop(i)
        for word in coords:
            push(word,3)
    def lookup(i,container=1,exclude=1,subtype=5000):
        pop(exclude,container,subtype,4)
        stored(i)
    def valid(i):
        pop(i)
        push(int(bool(i)),6)
    pop(0,bits(50),*map(bits,reversed(town)),5000,9)
    stored(1)
    pop(*map(bits,reversed(marker)),0,1)
    stored(2)
    point=bits(horizontal(fixed(marker[0]))),bits(marker[1]),bits(horizontal(fixed(marker[2])))
    position(2,point)
    pop(*reversed(point))
    stored(3)
    pop(0,bits(10),bits(5),3)
    selected=[]
    for i,(ordinal,role,*coords) in enumerate(rows,4):
        lookup(i)
        valid(i)
        position(i,coords)
        pop(i)
        push(role,1)
        pop(i,16)
        age=read(2)
        require(18<=age<=100 and age.is_integer(),"invalid measured age")
        selected.append((ordinal,role,int(age),*coords))
        if attach and i<16:
            position(2,point)
            offsets=[]
            for _ in range(2):
                pop(bits(8),bits(-8))
                offset=read(2)
                require(-8<=offset<=8 and offset.is_integer(),"invalid crowd displacement")
                offsets.append(offset)
            x,z=[single(number(point[k])+delta) for k,delta in zip((0,2),offsets,strict=True)]
            pop(bits(z),point[1],bits(x),i)
            pop(0,3,i)
            push(3,4)
            position(i,ground(cells,x,z,placed=True))
    pop(3)
    push(bits(12 if attach else 0),2)
    pop(1)
    push(bits(44),2)
    # A non-excluding town search reuses the first handle. In the group
    # only a non-excluding search can retrieve the last attached member.
    member=15 if attach else 0
    lookup(4,exclude=0)
    lookup(member,container=3,exclude=0)
    lookup(0,container=3)
    lookup(0,subtype=0)
    for i in (4,member,0,0):
        valid(i)
    require(next(stream,None) is None,"trailing crowd event")
    return selected


def recording(script,observed,engine,index):
    source,count=program("bw120",index=index,script=script)
    folder=slots.direct(observed/f"sync{index}"/"bw120")
    state=snapshot("bw120",folder,engine,source,"first")
    require(state["profile"]=="bw120" and state["executed"] is False and
            state["program_prefix_matched"] and state["state_roundtrip"] and
            not state["tasks"] and state["highest_task"]==1 and state["globals"]==21 and
            state["instructions"]==count-1,"incomplete crowd exit")
    checked_slot(folder,"first","bw120",player="_T_e_s_t")
    with io.BytesIO(slots.read(folder/"first.log",4<<20)) as log:
        event,frames=parse_frames(log,"bw120",batch_limit=600,frame_limit=2)
    require(event["updates"]==state["ticks"] and set(frames)=={2},"different crowd update")
    return frames[2]


def calibration(script,level,observed,engine,terrain):
    """An initial-state observation, independent of the later camera and random draws."""
    town,marker=parameters(script)
    cells=decode(slots.read(terrain,32<<20)).cells
    rows=residents(level,town,cells)
    first,second=[inspect(i,recording(script,observed,engine,i),town,marker,rows,cells)
                  for i in (660,661)]
    require(first==second,"different town order, position or age")
    return b"".join(("\t".join(map(str,row))+"\n").encode("ascii") for row in first)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("engine","world","observed"):
        parser.add_argument(key,type=Path)
    parser.add_argument("--output",type=Path,help="new private TSV for the two measured controls")
    args=parser.parse_args(argv)
    world=slots.direct(args.world)
    data=calibration(world/"bw120.chl",world/"bw120.txt",args.observed,args.engine,world/"bw120.lnd")
    if args.output:
        dest=slots.direct(args.output.parent)/args.output.name
        require(not dest.is_relative_to(world) and not dest.is_relative_to(slots.direct(args.observed)),
                "choose a destination outside the inputs")
        session._write(dest,data,new=True)
    print(json.dumps(dict(profile="bw120",controls=[660,661],turn=2,selections=13,members=12)))


if __name__=="__main__":
    main()
