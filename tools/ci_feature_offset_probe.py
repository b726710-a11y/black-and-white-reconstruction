"""CHL 8 marker placement and offset controls for a single feature."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require


def program(number):
    require(number in (597,598),"unknown placement control")
    names=[b"origin\0",b"made\0"]
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append([op,mode,kind,value])
    def ref(slot):
        emit(2,7,bits(float(slot)),2)
    def marker():
        emit(2,1,1)
        emit(2,1,0)
    def prop():
        emit(2,1,26)
        ref(2)
    def queries():
        for service in (249,213,214,20):
            ref(2)
            emit(5,0,service)
            if service==20:
                for _ in range(3):emit(3,3)
            else:emit(3,1)
        prop()
        emit(5,0,18)
        emit(3,1)
    emit(22,1)
    marker()
    for x in (692.25,49.625,1292.375):
        emit(2,2,bits(x))
        emit(23,3)
    emit(5,0,24)
    emit(3,2,1,2)
    for slot in (3,4):
        emit(2,2)
        emit(3,2,slot,2)
    marker()
    ref(1)
    emit(5,0,20)
    emit(5,0,24)
    emit(3,2,5,2)
    emit(25,1,0,2)
    emit(2,2)
    emit(2,7,bits(2.))
    emit(32,7,0,2)
    emit(3,1)
    emit(2,2,bits(90.))
    emit(7,2)
    emit(2,2,bits(.8))
    emit(2,1,3)
    emit(2,1,95)
    ref(5)
    emit(5,0,20)
    emit(5,0,245)
    emit(33,2,0,2)
    prop()
    if number==598:
        for _ in range(2):emit(30,0,1,0)
    emit(5,2,18)
    emit(3,1)
    if number==598:
        emit(2,2,bits(3.))
        emit(7,2)
        emit(5,2,19)
        for service,value in ((291,1),(418,0)):
            emit(2,6,value)
            ref(2)
            emit(5,0,service)
    queries()
    emit(25,1,0,2)
    queries()
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0][3]=len(code)
    emit(27,1)
    emit(0,0,0,0)
    raw=b"LHVM"+words(8,len(names))+b"".join(names)+words(len(code))
    raw+=b"".join(words(*op,i+1) for i,op in enumerate(code))
    raw+=words(1,1,1)+b"Oriented\0probe.txt\0"+words(1,len(names),3)+b"a\0b\0mark\0"+words(0,0,1)
    raw+=words(0,0)+bytes(4096)+words(len(names)+1,2,0)+b"Null variable\0"
    raw+=b"".join(words(2,0)+name for name in names)
    return raw,len(code)


def record(world,cell,angle,details):
    """Check both copies of the horizontal pair and the stored transform."""
    import struct
    handle,x,z=cell
    require(len(details)==6 and details[0]==handle and angle[0]==handle,"feature identity")
    _,scale,height,_,protected,fireproof=details
    require(scale==bits(.8) and angle[1]==bits(-1.5707963267948966) and
            (height,protected,fireproof) in ((0,0,0),(bits(-3.),1,1)),"unexpected transform")
    key=words(x,z)
    require(world.count(key)<=8,"ambiguous feature location")
    candidates=[]
    at=world.find(key)
    while at>=0:
        if at>=21 and at+67<=len(world) and world[at-17:at-13]==words(116) and world[at+18:at+26]==key:
            candidates.append(at)
        at=world.find(key,at+1)
    require(len(candidates)==1,"missing or duplicate feature")
    at=candidates[0]
    def word(index):
        return struct.unpack_from("<I",world,at+index)[0]
    require(word(-21) and word(30) and word(-4)==0x40000000+(fireproof<<27) and
            word(8)==height and world[at+12]==3 and ((world[at+13]>>6)&1)==protected and
            not word(26) and word(34)==bits(1.) and word(38)==scale and word(42)==angle[1] and
            not word(46) and not word(50) and world[at+54]==8 and word(55)==bits(1.) and
            not word(59) and not word(63),"different saved feature")
    return word(-21),word(30)


def verify(engine,level,camera,terrain,observed):
    from tools.bookmark_probe import checked_slot
    from tools.ci_prefix_probe import stack_events
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames
    from tools.world_probe import run
    import struct
    results=[]
    for number in (597,598):
        raw,size=program(number)
        folder=observed/f"sync{number}"/"ci"
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        world=checked_slot(folder,"first","ci",player="_T_e_s_t")
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace,markers")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==1 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"]==size+1 and state["completed"] and
                stack_events(state)==frames,"different signed placement or release")
        require(len(state["feature_cells"])==len(state["feature_angles"])==1,"unexpected feature count")
        cell=state["feature_cells"][0]
        angle=state["feature_angles"][0]
        details=state["oriented_feature"]
        record(world,cell,angle,details)
        changed=int(number==598)
        require(details[2]==(bits(-3.) if changed else 0),"different height")
        require(details[4:]==[changed,changed],"different feature protection")
        if not changed:
            prior=(cell,angle)
            surface=struct.unpack("<f",words(details[3]))[0]
        else:
            require((cell,angle)==prior and details[3]==bits(surface-3.),"height is not relative")
        results.append([number,sum(map(len,frames.values())),state["instructions"],details[2]])
    return dict(profile="ci",case_operations_instructions_offset=results,closed_features=len(results))


if __name__=="__main__":
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
