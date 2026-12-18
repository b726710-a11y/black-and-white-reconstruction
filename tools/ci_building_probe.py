"""Differential checks for two island buildings and three retained abodes."""
from pathlib import Path
import math
import struct
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require


def program(points,protect):
    require(len(points)==5 and all(len(p)==3 and all(map(math.isfinite,p)) for p in points),
            "five finite positions required")
    names=[b"hall\0"]
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append([op,mode,kind,value])
    def ref(slot):
        emit(2,7,bits(float(slot)),2)
    def xyz(point):
        for v in point:
            emit(2,2,bits(v))
            emit(23,3)
    def start(slot):
        emit(2,2)
        emit(2,7,bits(float(slot)))
        emit(32,7,0,2)
        emit(3,1)
    def switches(slot):
        if not protect:return
        for service,flag in ((291,1),(314 if slot==4 else 418,0)):
            emit(2,6,flag)
            ref(slot)
            emit(5,0,service)
    def observations():
        for slot in (6,3,4,5,1):
            for service in (249,213,214,20):
                ref(slot)
                emit(5,0,service)
                if service==20:
                    for _ in range(3):emit(3,3)
                else:emit(3,1)
    emit(22,1)
    emit(2,1,1)
    emit(2,1)
    xyz(points[0])
    emit(5,0,24)
    emit(3,2,2,2)
    for slot in (3,4,5):
        emit(2,1,2)
        emit(2,1,5000)
        xyz(points[slot-2])
        emit(2,6)
        emit(5,0,23)
        emit(3,2,slot,2)
    emit(25,1,0,2)
    start(6)
    emit(2,1,44)
    emit(2,1,1)
    xyz(points[4])
    emit(2,2,bits(50.))
    emit(2,6)
    emit(5,0,48)
    emit(33,2,0,2)
    for slot in (6,3,4,5):switches(slot)
    start(1)
    emit(2,1,44)
    emit(2,1,0)
    ref(2)
    emit(5,0,20)
    emit(2,2,bits(50.))
    emit(2,6)
    emit(5,0,48)
    emit(33,2,0,2)
    switches(1)
    observations()
    emit(25,1,0,2)
    observations()
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0][3]=len(code)
    emit(27,1)
    emit(0,0,0,0)
    raw=b"LHVM"+words(8,len(names))+b"".join(names)+words(len(code))
    raw+=b"".join(words(*op,i+1) for i,op in enumerate(code))
    raw+=words(1,1,1)+b"BuildingCheck\0probe.txt\0"+words(1,len(names),5)+b"where\0a\0b\0c\0site\0"+words(0,0,1)
    raw+=words(0,0)+bytes(4096)+words(len(names)+1,2,0)+b"Null variable\0"
    raw+=b"".join(words(2,0)+name for name in names)
    return raw,len(code)


def points_from(frames):
    def point(tick,index):
        group=frames.get(tick,[])[index:index+3]
        require(len(group)==3 and all(v[0]=="POP" for v in group),"missing coordinate arguments")
        return tuple(struct.unpack("<f",words(x))[0] for _,x in reversed(group))
    return [point(1,i) for i in (0,8,16,24)]+[point(2,2)]


def inventory(raw,items,protect):
    """Match saved objects independently of their order and the VM handles."""
    require([(r["type"],r["subtype"]) for r in items]==[(44,1),(2,90),(2,87),(2,92),(44,0)],
            "different declaration types")
    identities=[]
    for i,r in enumerate(items):
        position=r["position"]
        require(len(position)==3 and all(map(math.isfinite,position)),"invalid position")
        header,tag=((274,0),(128,0x969),(8,0x96c),(96,0x967),(274,1))[i]
        candidates=[]
        key=words(tag)
        at=raw.find(key,35)
        while at>=0 and at+32<=len(raw):
            p=at-14
            if (raw[p-17:p-13]==words(header) and raw[p:p+8]==raw[p+18:p+26] and raw[p+12]==3):
                x,z=struct.unpack_from("<II",raw,p)
                if (bits(x*10/65536),bits(z*10/65536))==(bits(position[0]),bits(position[2])):
                    candidates.append(p)
            at=raw.find(key,at+1)
        require(len(candidates)==1,"missing or duplicate building")
        at=candidates[0]
        identity=struct.unpack_from("<I",raw,at+30)[0]
        require(identity and identity not in identities,"invalid saved identity")
        identities.append(identity)
        burn=protect and i==2
        fire=protect and not burn
        require(r["indestructible"] is protect and r["fireproof"] is fire and
                r["no_burn_damage"] is burn and raw[at+13]&64==int(protect)<<6 and
                raw[at-4:at]==words((int(burn)<<26)|(int(fire)<<27)),
                "independent protection flags do not match")
    return identities


def verify(engine,level,camera,terrain,observed):
    from tools.bookmark_probe import checked_slot
    from tools.ci_clock_probe import closed
    from tools.ci_prefix_probe import stack_events
    from tools.start_events import parse_host_frames
    from tools.world_probe import run
    with (observed/"sync603/ci/first.log").open("rb") as stream:
        _,reference,_=parse_host_frames(stream)
    points=points_from(reference)
    results=[]
    with tempfile.TemporaryDirectory() as work:
        initial=Path(work)/"before.sav"
        initial.write_bytes(checked_slot(observed/"sync526/ci","first","ci",player="_T_e_s_t"))
        for number,write in ((603,False),(604,True)):
            raw,count=program(points,write)
            folder=observed/f"sync{number}/ci"
            with (folder/"marker.chl").open("rb") as stream:
                require(stream.read(len(raw)+1)==raw,"different control source")
            frames,save=closed(engine,observed,number,raw,1)
            world=checked_slot(folder,"first","ci",player="_T_e_s_t")
            state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,"--identify",initial,
                      "--session=0000,dialogue,empty-player,no-import,waits,trace,markers")
            items=state["ci_buildings"]
            require(state["completed"] and state["instructions"]==count+1==save["instructions"] and
                    stack_events(state)==frames and points_from(frames)==points and
                    [r["id"] for r in items]==[5,2,3,4,6],"lookup, position, flags or reference mismatch")
            identities=inventory(world,items,write)
            if write:
                require(identities==before and [r["position"] for r in items]==positions,
                        "unrelated identity or position change")
            else:
                before=identities
                positions=[r["position"] for r in items]
                require(inventory(initial.read_bytes(),items,False)==before,"different initial identities")
            results.append([number,sum(map(len,frames.values())),state["instructions"]])
    return dict(profile="ci",case_operations_instructions=results,closed_buildings=5)


if __name__=="__main__":
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
