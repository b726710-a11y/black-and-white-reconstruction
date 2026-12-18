"""CI authored tests of an abode linked at a fixed point to one of two script towns."""
from pathlib import Path
import math,struct,sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require


def program(case,point=None):
    require(type(case) is int and case in (609,610,615,616,617),"unknown CI attachment control")
    require((case!=617 and point is None) or
            (case==617 and point is not None and len(point)==3 and all(map(math.isfinite,point))
             and 0<point[0]<4096 and 0<point[2]<4096),"invalid marker")
    clock=case in (615,616)
    names=[b"site\0",b"stop\0",b"townA\0",b"townB\0"]
    code=[]
    table=bytearray()
    def emit(op,kind,value=0,mode=1):
        code.append([op,mode,kind,value])
        return len(code)-1
    def mark(index):
        code[index][3]=len(code)
    def ref(slot):
        emit(2,7,bits(float(slot)),2)
    def offset(slot):
        emit(2,2)
        emit(2,7,bits(float(slot)))
        emit(32,7,0,2)
        emit(3,1)
    def observe():
        for call,kind in ((249,6),(213,1),(214,1),(20,3),(18,2)):
            if call==18:
                emit(2,1,1)
            ref(1)
            emit(5,0,call)
            for _ in range(3 if call==20 else 1):
                emit(3,kind)
        for town in (3,4):
            emit(2,1,10)
            ref(town)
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
                location=point if case==617 and slot==11 else (2800.+slot*10,34.,2270.-slot*10)
                for value in location:
                    emit(2,2,bits(value))
                    emit(23,3)
                emit(5,0,24)
                emit(3,2,slot+4,2)
            for _ in range(9):
                emit(25,1,0,2)
            for slot,source in ((16,5),(17,15)):
                offset(slot)
                emit(2,2)
                ref(source)
                emit(5,0,20)
                emit(2,1,3)
                emit(5,0,478)
                emit(33,2,0,2)
            for slot in (16,17):
                ref(slot)
                emit(3,2,slot-13,2)
            ref(15)
            ref(17)
            emit(24,1,2,2)
            for slot in range(5,15):
                ref(slot)
            ref(16)
            emit(24,1,3,2)
        else:
            for slot in range(5,5+arity):
                emit(3,2,slot,2)
            if task==3:
                emit(2,2)
                emit(3,2,16,2)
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
                ref(5)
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
                ref(3 if case==610 else 6)
                emit(2,6)
                emit(5,0,34)
                emit(3,4)
                mark(skip)
                if clock:
                    emit(20,1,len(code)+1,2)
                    mark(disabled)
                    wait=emit(2,2,bits(1.))
                    emit(21,2)
                    emit(1,1,wait)
                else:
                    mark(disabled)
                emit(25,1)
                finish=emit(20,1,0,2)
                mark(inner)
                if clock:
                    ref(2)
                    emit(2,2,bits(1.))
                    emit(14,2)
                    emit(1,1,len(code)+2,2)
                    emit(20,1,len(code)+1,2)
                emit(27,1)
                mark(finish)
                observe()
                if not clock:
                    emit(25,1,0,2)
                    observe()
            else:
                for slot in range(5,15):
                    ref(slot)
                    emit(5,0,20)
                    for _ in range(3):
                        emit(3,3)
                if case==616:
                    for _ in range(11):
                        emit(25,1,0,2)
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
    for i in range(len(rows)-22):
        if rows[i:i+2]!=[("POP",0),("PUSH",0,6)] or rows[i+9:i+11]!=[("POP",42),("POP",2)]:
            continue
        coords=rows[i+3:i+6]
        if all(x[::2]==("PUSH",3) for x in coords) and rows[i+6:i+9]==[("POP",x[1]) for x in reversed(coords)]:
            points.append(struct.unpack("<3f",words(*(x[1] for x in coords))))
    require(len(points)==1,"missing or ambiguous CI position")
    return points[0]


def foundation(raw,x,z):
    # The saved building carries its own altitude adjustment. This is
    # a measurement in the check, not an altitude source for the client.
    key=words(x,z)
    matches=[]
    at=raw.find(key,17)
    while at>=0 and at+38<=len(raw):
        if (raw[at-17:at-13]==words(128) and raw[at+12]==3 and
                raw[at+14:at+26]==words(0x999,x,z)):
            matches.append(at)
        at=raw.find(key,at+1)
    require(len(matches)==1,"missing or duplicate saved abode")
    at=matches[0]
    offset=struct.unpack_from("<f",raw,at+8)[0]
    require(math.isfinite(offset) and -5<offset<0 and
            raw[at+30:at+34]!=words(0) and raw[at+34:at+38]==words(bits(.3)),
            "different saved abode foundation, identity or health")
    return offset


def readback(handle,xyz):
    pop=lambda v:("POP",v)
    push=lambda v,k:("PUSH",v,k)
    sample=[pop(14),push(1,6),pop(14),push(2,1),pop(14),push(42,1),pop(14),
            *(push(q,3) for q in xyz),pop(14),pop(1),push(bits(.3),2)]
    # Both towns were created empty. SYS368 queried the first building
    # with match-required false. This does not test subtype filtering.
    for town in (12,13):
        sample.extend([pop(0),pop(0),pop(town),pop(10),push(14 if town==handle else 0,4)])
    return sample


def verify(engine,level,camera,terrain,observed):
    from sdk.terrain import decode
    from tools.bookmark_probe import checked_slot
    from tools.bw_listener_probe import height
    from tools.ci_clock_probe import closed
    from tools.ci_opening_probe import f32
    from tools.ci_prefix_probe import stack_events
    from tools.start_events import parse_startup_prefix
    from tools.world_probe import run
    with (observed/"sync167/ci/interrupted.log").open("rb") as stream:
        _,reference=parse_startup_prefix(stream,"ci",18)
    actual=from_prefix(reference)
    ground=decode(terrain.read_bytes()).cells
    results=[]
    offsets=set()
    for number in (609,610,615,616,617):
        source,_=program(number,actual if number==617 else None)
        folder=observed/f"sync{number}/ci"
        with (folder/"marker.chl").open("rb") as stream:
            require(stream.read(len(source)+1)==source,"different attachment input")
        frames,saved=closed(engine,observed,number,source,3)
        raw=checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=run(engine,"ci",source,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace",status=3)
        turn,steps,total={615:(20,362,395),616:(21,387,426)}.get(number,(11,223,342))
        handle=12 if number==610 else 13
        items=state.get("created_abodes",[])
        require(not state["stack"] and state["stop"]["reason"]=="abode_observation_required" and
                state["dispatch_update"]==turn and state["instructions"]==steps and
                state.get("wait_updates",[])==([turn-11] if turn>11 else []) and
                saved["instructions"]==total and saved["ticks"]>=22 and
                state["async_starts"]==[2,3] and len(items)==1 and
                items[0]==dict(id=14,type=2,subtype=42,health=.3,xz=state["created_towns"][1]["xz"],
                               town_handle=handle,town_id=state["created_towns"][handle-12]["id"]),
                "different attachment, health, wait or observation boundary")
        prefix=stack_events(state)
        require(prefix[11][19:23]==[("POP",0),("POP",handle),("POP",14),("PUSH",handle,4)],
                "different attachment operands")
        fixed=lambda v:int(f32(v*f32(65536/10)))
        a,_,b=struct.unpack("<3f",words(*(entry[1] for entry in prefix[11][3:6])))
        x,z=fixed(a),fixed(b)
        offset=foundation(raw,x,z)
        offsets.add(bits(offset))
        position=bits(x*10/65536),bits(height(ground,x,z)+offset),bits(z*10/65536)
        observation=readback(handle,position)
        if turn==11:
            # The other worker and the two readbacks run beyond the native stop.
            tail=[]
            for k,(_,before,_) in enumerate(state["sys_stacks"][:10],1):
                tail.extend([("POP",k),*(("PUSH",v,3) for _,v in before[2:])])
            prefix[11]+=observation+tail+[("POP",v) for v in [*range(1,11),12]]
            turn=12
        if number==616:
            prefix[22]=[("POP",v) for v in [*range(1,11),12]]
        prefix[turn]=observation+[("POP",11),("POP",13)]
        require(prefix==frames,"different exterior observation or release order")
        results.append([number,sum(map(len,frames.values())),total])
    require(len(offsets)==1,"different foundation adjustment")
    return dict(profile="ci",case_operations_instructions=results,
                common_foundation_observed=True,foundation_rule_verified=False)


if __name__=="__main__":
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
