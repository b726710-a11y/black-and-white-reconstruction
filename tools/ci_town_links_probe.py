"""Measure ten CI abode lookups, their script-town attachments and two protected waits."""
from pathlib import Path
import math,struct,sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require


def program(case,points):
    require(type(case) is int and case in (618,619,622,623,626,632) and len(points)==10 and
            all(len(p)==3 and all(map(math.isfinite,p)) for p in points),"invalid CI selection control")
    names=[b"site\0",b"stop\0",b"townA\0",b"townB\0"]
    timed=case in (622,623)
    if timed:names.append(b'watch\0')
    names.extend(f"abode{i}\0".encode() for i in range(10))
    code=[]
    table=bytearray()
    def emit(op,kind,value=0,mode=1):
        if timed and op==3 and mode==2 and value>4:
            value+=1
        code.append([op,mode,kind,value])
        return len(code)-1
    def mark(index):
        code[index][3]=len(code)
    def ref(slot):
        emit(2,7,bits(float(slot+int(timed and slot>4))),2)
    def offset(slot):
        emit(2,2)
        emit(2,7,bits(float(slot+int(timed and slot>4))))
        emit(32,7,0,2)
        emit(3,1)
    def pause(seconds):
        at=emit(2,2,bits(seconds))
        emit(21,2)
        emit(1,1,at)
    def resume(inner,slot):
        emit(25,1)
        finish=emit(20,1,0,2)
        mark(inner)
        if slot:
            emit(2,7,bits(float(slot)),2)
            emit(2,2,bits(1.))
            emit(14,2)
            emit(1,1,len(code)+2,2)
            emit(20,1,len(code)+1,2)
        emit(27,1)
        mark(finish)
    def observe():
        if case in (626,632):
            emit(2,1,1)
            ref(1)
            emit(5,0,18)
            emit(3,1)
            if case==632:
                for service in (249,163):
                    ref(1)
                    emit(5,0,485)
                    if service==249:
                        emit(23,4)
                    emit(5,0,service)
                    emit(3,1)
            ref(1)
            emit(5,0,485)
            emit(5,0,249)
            emit(3,1)
            ref(1)
            emit(5,0,163)
            emit(3,1)
        for slot in range(5,15):
            for call in (249,213,214,20,18):
                if call==18:
                    emit(2,1,1)
                ref(slot)
                emit(5,0,call)
                for _ in range(3 if call==20 else 1):
                    emit(3,3 if call==20 else 1)
        emit(2,1,10)
        ref(25)
        emit(2,2)
        emit(2,6)
        emit(5,0,368)
        emit(3,4)
    for task,count,arity in ((1,13,0),(2,2,2),(3,12,11)):
        start=len(code)
        table+=f"Group{task}\0probe.txt\0".encode()+words(1,len(names),count)
        table+=b"".join(f"Item{i}\0".encode() for i in range(count))+words(start,arity,task)
        outer=emit(22,1)
        if task==1:
            for slot in range(1,12):
                emit(2,1,1)
                emit(2,1)
                location=points[slot-1] if slot<11 else (2910.,34.,2160.)
                for value in location:
                    emit(2,2,bits(value))
                    emit(23,3)
                emit(5,0,24)
                emit(3,2,slot+14,2)
            for _ in range(9):
                emit(25,1,0,2)
            for slot,source in ((26,15),(27,25)):
                offset(slot)
                emit(2,2)
                ref(source)
                emit(5,0,20)
                emit(2,1,3)
                emit(5,0,478)
                emit(33,2,0,2)
            for slot in (26,27):
                ref(slot)
                emit(3,2,slot-23,2)
            ref(25)
            ref(27)
            emit(24,1,2,2)
            for slot in range(15,25):
                ref(slot)
            ref(26)
            emit(24,1,3,2)
        else:
            for slot in range(15,15+arity):
                emit(3,2,slot,2)
            if task==3:
                emit(2,2)
                emit(3,2,26,2)
            emit(25,1,0,2)
            if task==2:
                inner=emit(22,1)
                ref(1)
                emit(23,4)
                emit(5,0,249)
                missing=emit(1,1,0,2)
                skip=emit(20,1,0,2)
                mark(missing)
                emit(2,6,1)
                disabled=emit(1,1,0,2)
                offset(1)
                emit(2,1,2)
                emit(2,1,42)
                ref(15)
                emit(5,0,20)
                emit(5,0,24)
                emit(33,2,0,2)
                emit(2,1,1)
                ref(1)
                emit(30,0,1,0)
                emit(30,0,1,0)
                emit(5,2,18)
                emit(3,1)
                emit(2,2,bits(.3))
                emit(5,2,19)
                ref(1)
                ref(16)
                emit(2,6)
                emit(5,0,34)
                emit(3,4)
                mark(skip)
                if case==623:
                    emit(20,1,len(code)+1,2)
                mark(disabled)
                if case==623:
                    pause(1.)
                resume(inner,2 if case==623 else 0)
                if case==623:
                    emit(2,1,1)
                    ref(1)
                    emit(5,0,18)
                    emit(3,1)
                    for _ in range(12):
                        emit(25,1,0,2)
            else:
                for i in range(10):
                    offset(5+i)
                    emit(2,1,2)
                    emit(2,1,58 if i in (3,8) else 5000)
                    ref(15+i)
                    emit(5,0,20)
                    emit(2,2,bits(10.))
                    emit(2,6)
                    emit(5,0,48)
                    emit(33,2,0,2)
                    if case!=618:
                        ref(5+i)
                        ref(25)
                        emit(2,6)
                        emit(5,0,34)
                        emit(3,4)
                if timed:
                    inner=emit(22,1)
                    pause(2.)
                    resume(inner,5)
                observe()
                emit(25,1,0,2)
                observe()
        emit(25,1)
        emit(20,1,len(code)+2,2)
        mark(outer)
        emit(27,1)
        emit(0,0,0,0)
    data=b"LHVM"+words(8,len(names))+b"".join(names)+words(len(code))
    data+=b"".join(words(*op,i+1) for i,op in enumerate(code))+words(1,1,3)+table+words(0,0)
    data+=bytes(4096)+words(len(names)+1,2,0)+b"Null variable\0"
    data+=b"".join(words(2,0)+name for name in names)
    return data,len(code)


def from_prefix(frames):
    rows=frames.get(17,[])
    points=[]
    for i in range(len(rows)-16):
        row=rows[i:i+17]
        coords=row[1:4]
        if (row[0][0]=="POP" and all(c[::2]==("PUSH",3) for c in coords) and
                row[4:9]==[("POP",0),("POP",bits(10.)),*(("POP",c[1]) for c in reversed(coords))] and
                row[9] in (("POP",5000),("POP",58)) and row[10]==("POP",2) and
                row[11][::2]==("PUSH",4) and row[12:14]==[("POP",row[11][1]),("POP",0)] and
                row[15]==row[12] and row[16]==("PUSH",row[14][1],4)):
            points.append((i,row[9][1],struct.unpack("<3f",words(*(c[1] for c in coords)))))
    require(len(points)==10 and all(at==points[0][0]+17*i and tag==(58 if i in (3,8) else 5000)
                                    for i,(at,tag,_) in enumerate(points)),"different selection group")
    return [p for _,_,p in points]


def inventory(raw,items,flags):
    # Check the persistent identities from the initial world independently
    # of the ordering of objects in either script or world file.
    kinds={81:(7,0x972),82:(7,0x971),84:(7,0x96f),85:(7,0x96e),88:(80,0x96b),58:(128,0x989)}
    require(len(items)==10 and flags in (0x80,0x82,0x86),"invalid CI membership control")
    found=[]
    for row in items:
        header,tag=kinds[row["subtype"]]
        position=row["position"]
        matches=[]
        at=raw.find(words(tag),35)
        while at>=0 and at+32<=len(raw):
            p=at-14
            if (raw[p-17:p-13]==words(header) and raw[p:p+8]==raw[p+18:p+26] and raw[p+12]==3):
                x,z=struct.unpack_from("<II",raw,p)
                if (bits(x*10/65536),bits(z*10/65536))==(bits(position[0]),bits(position[2])):
                    matches.append(p)
            at=raw.find(words(tag),at+1)
        require(len(matches)==1,"missing or duplicate town building")
        p=matches[0]
        record=struct.unpack_from("<4I",raw,p+30)
        require(raw[p+13]==flags and record[0] and record[1]==bits(1.) and
                record[0] not in [r[0] for r in found],"different town building identity, flags or health")
        found.append((*record,raw[p+8:p+12]))
    return found


def events(state,case):
    from tools.ci_prefix_probe import stack_events
    if case!=623:
        return stack_events(state)
    # The first worker exits two turns after the final SYS. Only these
    # two known local releases belong outside the ordinary trace window.
    n=len(state["sys_attempts"])
    refs=state["sys_references"]
    require(state["completed"] and state["dispatch_update"]==33 and
            state["sys_attempts"][-1][:2]==[31,3] and state["sys_attempts"][-1][-1]==368 and
            refs[-2:]==[[n,33,11,0],[n,33,13,0]],"different delayed town releases")
    trace=stack_events(dict(state,sys_references=refs[:-2]))
    trace[33]=[("POP",11),("POP",13)]
    return trace


def verify(engine,level,camera,terrain,initial,observed):
    from tools.bookmark_probe import checked_slot
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames,parse_startup_prefix
    from tools.world_probe import run
    with (observed/"sync167/ci/interrupted.log").open("rb") as stream:
        _,reference=parse_startup_prefix(stream,"ci",18)
    points=from_prefix(reference)
    results=[]
    items=None
    for case,steps,waits in ((618,724,[]),(619,774,[]),(622,951,[19]),(623,1073,[19,10]),
                             (626,796,[]),(632,814,[])):
        raw,count=program(case,points)
        folder=observed/f"sync{case}/ci"
        with (folder/"marker.chl").open("rb") as stream:
            require(stream.read(len(raw)+1)==raw,"different selection source")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci",batch_limit=360)
        save=snapshot("ci",folder,engine,raw,"first")
        world=checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,"--identify",initial,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace,markers")
        require(save["ticks"]==event["updates"] and not save["tasks"] and save["highest_task"]==3 and
                save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"]==steps and state["completed"] and
                state.get("wait_updates",[])==waits and state["async_starts"]==[2,3] and
                events(state,case)==frames,"different selection, waiting order or release")
        if case in (626,632):
            first=[("POP",14),("POP",1),("PUSH",bits(.3),2)]
            empty=[("POP",14),("PUSH",0,4),("POP",0),("PUSH",0,6)]
            expected=first+empty*(3 if case==632 else 1)+[("POP",14),("PUSH",0,6)]
            require(frames[11][193:193+len(expected)]==frames[12][:len(expected)]==expected,
                    "different site, health or wood pile")
        rows=state.get("linked_abodes",[])
        if case==618:
            require(not rows,"unexpected attachment in baseline")
            baseline=world
        else:
            require([r["id"] for r in rows]==list(range(15,25)) and
                    all(r["town_handle"]==12 and r["town_id"]==state["created_towns"][0]["id"] and
                        r["health"]==1 and r["type"]==2 for r in rows),"different linked town")
            if items is None:
                items=rows
                source=inventory(initial.read_bytes(),rows,0x80)
                require(inventory(baseline,rows,0x82)==source,"different baseline inventory")
            require(rows==items and inventory(world,rows,0x86)==source,
                    "changed building identity or position after attachment")
        results.append([case,sum(map(len,frames.values())),steps])
    return dict(profile="ci",case_operations_instructions=results,abodes=len(items),
                protected_wait_observed=True,campaign_wake_verified=False)


if __name__=="__main__":
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","initial","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
