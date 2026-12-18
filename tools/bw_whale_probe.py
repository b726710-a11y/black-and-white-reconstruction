"""Compare two BW 1.20 whale paths with private, closed synthetic controls."""
import argparse
import bisect
import json
import math
import re
import shutil
import tempfile
from pathlib import Path
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.bw_listener_probe import program as listeners
from tools.bookmark_probe import checked_slot
from tools.check_live_session import client
from tools.property_probe import bits,snapshot
from tools.resident_motion_probe import number,fixed
from tools.start_events import require,parse_frames


def program(profile,*,index,zone=None,script=None):
    require(profile=="bw120" and index in (599,600),"unexpected mobile path control")
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append((op,mode,kind,value,len(code)+1))
    def ref(i):
        emit(2,2,i,1)
    def store(i):
        emit(3,2,i,1)
    def position(i):
        ref(i)
        emit(5,0,23)
        for _ in range(3):
            emit(3,3)
    def sample(i,detail):
        if detail:
            for service in (220,221,256):
                ref(i)
                emit(5,0,service)
                emit(3,1)
            for prop in (7,8):
                emit(2,1,prop)
                ref(i)
                emit(5,2,21)
                emit(3,1)
        position(i)
        ref(i)
        emit(5,0,179)
        emit(3,1)
    if index==599:
        actor=1
        emit(22,1)
        emit(25,1,0,1)
    else:
        actor=4
        raw,count=listeners(profile,index=596,zone=zone,script=script)
        require(raw[18:22]==words(count-1),"unexpected listener header")
        prefix=list(struct.iter_unpack("<5I",raw[22:22+20*(count-1)]))
        last=max(i for i,row in enumerate(prefix) if row[:4]==(5,0,0,445))
        require(prefix[last-4][:4]==(2,0,2,bits(1.)) and prefix[last-2][:4]==(1,0,1,last-4)
                and prefix[last-1][:4]==(2,0,6,1),"missing final listener interval")
        code=prefix[:last+1]
    for i,focus in enumerate((221,230),actor):
        emit(2,1,1)
        emit(2,1,0)
        emit(2,1,focus)
        emit(5,0,82)
        emit(5,0,27)
        store(i)
    for i in (actor,actor+1):
        emit(2,1,26)
        emit(2,1,5000)
        ref(i)
        emit(5,0,23)
        emit(5,0,27)
        store(i+2)
    for i in (actor+2,actor+3):
        sample(i,True)
    for i,path in enumerate((21,20),actor+2):
        ref(i)
        emit(2,6,1)
        emit(2,1,path)
        emit(2,2,0)
        emit(2,2,bits(1.))
        emit(5,0,177)
    for i in (actor+2,actor+3):
        position(i)
    if index==600:
        retry=len(code)
        emit(2,2,bits(2.1))
        emit(21,2)
        emit(1,1,retry)
        emit(2,6,0)
        emit(5,0,445)
    for age in (range(1,97) if index==599 else range(21,26)):
        if index==599 or age!=21:
            emit(25,1,0,1)
        for i in (actor+2,actor+3):
            sample(i,age in (1,21,25,96))
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    n=actor+3
    names=b"".join(f"o{i}\0".encode() for i in range(1,n+1))
    head=b"LHVM"+words(7,n)+names+words(len(code))
    table=words(1,1,1)+b"PathCheck\0probe.txt\0"+words(1,n,0,0,0,1,0)
    return head+b"".join(words(*row) for row in code)+table,len(code)+1


def single(value):
    return number(bits(value))


def guides(editor):
    require(editor.stat().st_size==150536,"wrong BW editor length")
    raw=editor.read_bytes()
    require(raw.startswith(b"LiOnHeAdEDITOR\0"),"invalid editor header")
    def word(offset):
        return struct.unpack_from("<I",raw,offset)[0]
    segments={}
    at=8
    while at<len(raw):
        require(len(raw)-at>=36,"short editor directory")
        key=raw[at:at+32].split(b"\0")[0]
        size=word(at+32)
        at+=36
        require(size<=len(raw)-at,"truncated editor segment")
        if key in (b"Track20",b"Track21"):
            require(key not in segments,"duplicate track")
            segments[key]=at
        at+=size
    result=[]
    for track in (21,20):
        base=segments[f"Track{track}".encode()]
        n=30-track
        width=36+44*n
        require(word(base-4)==4+2*width and not word(base),"wrong track extent")
        pair=[]
        for start in (base+4,base+4+width):
            require(word(start)==(99<<16)+width and word(start+4)==n,"unknown guide")
            values=struct.unpack_from(f"<{11*n}f",raw,start+36)
            require(all(math.isfinite(x) and abs(x)<=4096 for x in values[:9*n]) and
                    values[10*n:]==(10.,)*n,"wrong controls or speed")
            def xyz(i):
                return values[3*i:3*i+3]
            curves=[(xyz(i),xyz(n+2*i),xyz(n+2*i+1),xyz(i+1)) for i in range(n-1)]
            times=values[9*n:10*n]
            require(times[0]==0 and all(0<=a<b<20000 for a,b in zip(times,times[1:]))
                    and int(times[-1])==word(start+16),"different guide duration")
            pair.append((times,curves))
        result.append(pair)
    return result


def cubic(points,t,focus=False):
    a=single(1-t)
    aa,tt=single(a*a),single(t*t)
    factors=(single(a*aa),single(3*single(aa*t)),single(3*single(a*tt)),single(t*tt))
    coords=[]
    for axis,values in enumerate(zip(*points)):
        order=(2,1,3,0) if focus and not axis else (3,2,1,0)
        value=0.
        for i in order:
            value=single(value+single(values[i]*factors[i]))
        coords.append(value)
    return coords


def length(a,b):
    x,y,z=[single(single(x-y)**2) for x,y in zip(a,b)]
    return single(math.sqrt(single(single(z+y)+x)))


def trajectory(pair,through):
    """Use the position guide's measured timing for the focus coordinates."""
    (times,position),(_,focus)=pair
    samples=[]
    require(1<=through<=139 and times[-1]>9500,"unmeasured duration")
    previous=-1
    for age in range(through+1):
        ms=100*max(0,age-1)
        if ms>times[-1]:
            samples.append(samples[-1])
            continue
        k=max(0,bisect.bisect_left(times,ms)-1)
        if k!=previous:
            points=[cubic(position[k],single(i*single(1/127))) for i in range(128)]
            arc=[0.]
            for a,b in zip(points,points[1:]):
                arc.append(single(arc[-1]+length(a,b)))
            require(arc[-1]>0,"empty track segment")
            weights=[single(single(v*127)/arc[-1]) for v in arc[:-1]]+[1.]
            previous=k
        duration=single(single(times[k+1]-times[k])*single(.001))
        elapsed=single(single(ms-times[k])*single(.001))
        d=length(position[k][-1],position[k][0])
        acceleration=single(2*single(d-single(duration*10))/single(duration*duration))
        ratio=single(single(single(single(acceleration*elapsed)*.5+10)*elapsed)/d)
        index=int(single(127*ratio))
        require(0<=index<127,"unknown path interval")
        a,b=weights[index:index+2]
        weight=single(single(b-ratio)/single(b-a))
        t=single(single(single(1-weight)*b)+single(weight*a))
        x,_,z=cubic(focus[k],t,True)
        samples.append((fixed(x),fixed(z)))
    return samples


def vector(cell):
    x,z=cell
    return bits(x*(10/65536)),0,bits(z*(10/65536))


def check_exit(data,paths,age):
    # The two observed saved whales store current and previous map cells.
    # This is an exit check only and does not deserialize a live object.
    found=[]
    for match in re.finditer(rb"\x97\0\0\0\0\0\0\0....\0\0\0\0",data,re.S):
        row=data[match.start()+17:match.start()+59]
        if len(row)!=42 or struct.unpack_from("<I",row,14)[0]!=1946:
            continue
        def at(pos):
            return struct.unpack_from("<I",row,pos)[0]
        require(at(8)==at(26)==0 and at(38)==bits(2.),"different stored altitude or scale")
        found.append((at(30),(at(0),at(4)),(at(18),at(22))))
    found.sort()
    require(len(found)==2 and found[0][0]+1==found[1][0] and
            all((now,prior)==(path[age],path[age-1])
                for (_,now,prior),path in zip(found,paths)),"different whale positions at exit")


def expected(index,curves,paths):
    issue,first=(2,1) if index==599 else (351,4)
    def pop(*args):
        return [("POP",x) for x in args]
    def push(xyz):
        return [("PUSH",v,3) for v in xyz]
    def location(i,age):
        return pop(first+2+i)+push(vector(paths[i][age]))
    def sample(i,age):
        ref=first+2+i
        row=[]
        if age in (0,1,21,25,96):
            for value,kind in ((20,1),(24,1),(1,6)):
                row+=pop(ref)+[("PUSH",value,kind)]
            row+=pop(ref,7)+[("PUSH",int(age>1),6)]+pop(ref,8)+[("PUSH",bits(2.),2)]
        return row+location(i,age)+pop(ref)+[("PUSH",bits(1.),2)]
    markers=[tuple(map(bits,pair[1][1][0][0])) for pair in curves]
    row=pop(1) if index==600 else []
    for i,focus in enumerate((221,230)):
        row+=pop(focus)+push(markers[i])+pop(*reversed(markers[i]),0,1)
        row+=[("PUSH",first+i,4)]+pop(first+i)
    for i in range(2):
        row+=pop(first+i)+push(markers[i])+pop(*reversed(markers[i]),5000,26)
        row+=[("PUSH",first+2+i,4)]+pop(first+2+i)
    row+=sample(0,0)+sample(1,0)
    for i in range(2):
        row+=pop(bits(1.),0,21-i,1,first+2+i)
    rows={issue:row+location(0,0)+location(1,0)}
    for age in (range(1,97) if index==599 else range(21,26)):
        wake=pop(0) if index==600 and age==21 else []
        rows[issue+age]=wake+sample(0,age)+sample(1,age)
    return rows


def compare_live(live,world,source,rows,paths,count):
    with tempfile.TemporaryDirectory() as work:
        root=Path(work)
        path=root/"world"
        path.mkdir()
        for ext in ("txt","edt","lnd","bwmesh","camera"):
            name="bw120."+ext
            shutil.copyfile(world/name,path/name)
        (path/"bw120.chl").write_bytes(source)
        issue=min(rows)
        first=3 if issue==2 else 6
        with client(live) as play:
            play("open","bw120","auto",path,root/"control.bwslot")
            turn=0
            # While advancing, the display presents the following tick.
            turns=sorted({issue,max(rows),*(t-1 for t in rows if t>issue)})
            for target in turns:
                while turn<target:
                    step=min(64,target-turn)
                    state=play("step",turn,step)["state"]
                    turn+=step
                    require(not state["stop"] and state["turns"]==turn,
                            f"different whale boundary at {turn}, stop={state['stop']}")
                age=turn+int(not state["ended"])-issue
                whales=state["whales"]
                require(len(whales)==2,"different whale inventory")
                for i,item in enumerate(whales):
                    require(item["id"]==first+i and item["track"]==21-i and item["elapsed"]==age and
                            tuple(map(bits,item["position"]))==vector(paths[i][age]),
                            f"different native path at turn {turn}, track {21-i}")
            require(state["ended"] and state["instructions"]==count,"different native completion")


def verify(engine,world,observed,zone,*,live=None):
    curves=guides(world/"bw120.edt")
    reports=[]
    for index,issue,through,count in ((599,2,98,1966),(600,351,376,1690)):
        folder=observed/f"sync{index}/bw120"
        source,_=program("bw120",index=index,zone=zone,script=world/"bw120.chl")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"bw120",frame_limit=97,batch_limit=100)
        save=snapshot("bw120",folder,engine,source,"first")
        require(event["closed"] and save["state_roundtrip"] and save["program_prefix_matched"] and
                event["updates"]==save["ticks"] and not save["tasks"] and save["highest_task"]==1 and
                save["instructions"]==count and max(frames)==through,"different path exit")
        age=save["ticks"]-issue
        require(save["ticks"]>=through,"short path observation")
        paths=[trajectory(pair,age) for pair in curves]
        rows=expected(index,curves,paths)
        require({t:v for t,v in frames.items() if t>=issue}==rows,"different whale commands or readings")
        if index==600:
            with (observed/"sync596/bw120/first.log").open("rb") as stream:
                _,prefix=parse_frames(stream,"bw120",frame_limit=97,batch_limit=100)
            require({t:v for t,v in frames.items() if t<issue}==
                    {t:v for t,v in prefix.items() if t<issue},"different listener prefix")
        check_exit(checked_slot(folder,"first","bw120",player="_T_e_s_t"),paths,age)
        if live:
            compare_live(live,world,source,rows,paths,count)
        reports.append(dict(case=index,issued=issue,next_read=sorted(rows)[1],positions=2*(len(rows)+1),
                            last=through,exit=save["ticks"],instructions=count))
    return dict(cases=reports,native=bool(live),positions=sum(r["positions"] for r in reports))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","world","observed","zone"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--live",type=Path,help="also compare native whale snapshots")
    print(json.dumps(verify(**vars(parser.parse_args()))))
