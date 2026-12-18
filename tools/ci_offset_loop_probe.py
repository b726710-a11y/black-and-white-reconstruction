"""Measure four indexed placements on offsets from two generated anchors."""
from pathlib import Path
import sys
import json
import subprocess
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.property_probe import bits
from tools.start_events import require
from sdk.markers import words
from tools.ci_opening_probe import f32
from tools.placement_probe import coordinate_file
from tools.bookmark_probe import checked_slot
from tools.property_probe import snapshot
from tools.start_events import parse_frames


ANCHOR_X=(692.25,716.5)
OFFSETS=((12.5,8.5),(12.5,-8.5),(10.,7.),(10.,-7.))


def program(number):
    require(number in (669,670),"unknown offset control")
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def ref(slot):
        emit(2,7,bits(float(slot)),2)
    def indirect(slot,index):
        emit(2,2,bits(float(index)))
        emit(2,7,bits(float(slot)))
        emit(32,7,0,2)
        emit(3,1)
    def read(index):
        emit(2,2,bits(float(index)))
        emit(2,2,bits(4.))
        emit(4,2)
        emit(34,7,0,2)
    def queries(index):
        for service in (249,213,214,20):
            read(index)
            emit(5,0,service)
            if service==20:
                for _ in range(3):emit(3,3)
            else:emit(3,1)
    emit(22,1)
    for slot,x in enumerate(ANCHOR_X,1):
        emit(2,1,1)
        emit(2,1)
        for value in (x,49.625,1292.375):
            emit(2,2,bits(value))
            emit(23,3)
        emit(5,0,24)
        emit(3,2,slot,2)
    for index,(dx,dz) in enumerate(OFFSETS):
        emit(25,1,0,2)
        indirect(3,0)
        emit(2,1,1)
        emit(2,1)
        emit(2,2,bits(dx))
        emit(23,3)
        emit(2,2,bits(abs(dz)))
        if dz<0:emit(7,2)
        emit(23,3)
        emit(2,3)
        emit(29,1)
        emit(5,0,24)
        emit(33,2,0,2)
        indirect(4,index)
        emit(2,2)
        emit(2,2,bits(1.))
        emit(2,1,8)
        emit(2,1,7)
        ref(1 if index<2 else 2)
        emit(5,0,20)
        ref(3)
        emit(5,0,20)
        emit(4,3)
        emit(5,0,245)
        emit(33,2,0,2)
        if number==670:
            for service,value in ((291,1),(161,0),(162,0)):
                emit(2,6,value)
                read(index)
                emit(5,0,service)
        queries(index)
    emit(25,1,0,2)
    for index in range(4):queries(index)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    names=b"b\0offset\0item\0LHVMA\0LHVMA\0LHVMA\0"
    raw=b"LHVM"+words(8,1)+b"a\0"+words(len(code))+b"".join(code)
    raw+=words(1,1,1)+b"Places\0test.txt\0"+words(1,1,6)+names+words(0,0,1)
    raw+=words(0,0)+bytes(4096)+words(2,2,0)+b"Null variable\0"+words(2,0)+b"a\0"
    return raw,len(code)


def fixed(value):
    return int(f32(value*f32(65536./10.)))


def horizontal(value):
    return f32(fixed(value)*(10./65536.))


def cells():
    result=[]
    for i,(dx,dz) in enumerate(OFFSETS):
        x=f32(horizontal(ANCHOR_X[i//2])+horizontal(dx))
        z=f32(horizontal(1292.375)+horizontal(dz))
        result.append((fixed(x),fixed(z)))
    return result


def identities(raw,locations,mask):
    """Match both cells, the saved scale, the angle and a distinct persistent ID."""
    result=[]
    require(mask in (128,240) and len(locations)==4,"unmeasured settings")
    for x,z in locations:
        key=words(x,z)
        at=raw.find(key)
        require(at>=17 and at+50<=len(raw) and raw.count(key)==2 and raw[at-17:at-13]==words(254) and
                raw[at+8:at+30]==words(0)+bytes([1,mask])+words(0x7b7,x,z,0) and
                raw[at+34:at+50]==words(bits(1.),bits(1.),0,0),"different offset object")
        obj=int.from_bytes(raw[at+30:at+34],"little")
        require(obj and obj not in result,"missing or duplicate saved identity")
        result.append(obj)
    return result


def expectation(positions,enabled):
    require(len(positions)==4 and type(enabled) is bool,"unknown placement group")
    frames={1:[],6:[]}
    def pops(*args):
        return [("POP",x) for x in args]
    def make(x,y,z,handle):
        return pops(bits(z),bits(y),bits(x),0,1)+[("PUSH",handle,4),("POP",handle)]
    def point(x,y,z):
        return [("PUSH",bits(horizontal(x)),3),("PUSH",bits(y),3),("PUSH",bits(horizontal(z)),3)]
    for slot,x in enumerate(ANCHOR_X,1):
        frames[1]+=make(x,49.625,1292.375,slot)
    for i,(dx,dz) in enumerate(OFFSETS):
        marker=3+2*i
        item=marker+1
        anchor=1+i//2
        x=ANCHOR_X[anchor-1]
        batch=make(dx,0.,dz,marker)
        if i:batch+=pops(marker-2)
        batch+=pops(anchor)+point(x,49.625,1292.375)+pops(marker)+point(dx,0.,dz)
        batch+=pops(bits(horizontal(1292.375)+horizontal(dz)),bits(49.625),
                    bits(horizontal(x)+horizontal(dx)),7,8,bits(1.),0)
        batch+=[("PUSH",item,4),("POP",item)]
        if enabled:
            batch+=pops(item,1,item,0,item,0)
        read=[("POP",item),("PUSH",1,6),("POP",item),("PUSH",8,1),
              ("POP",item),("PUSH",7,1),("POP",item)]
        read+=[("PUSH",value,3) for value in positions[i]]
        frames[2+i]=batch+read
        frames[6]+=read
    frames[6]+=pops(2,9,4,6,8,10)
    return frames


def verify(engine,level,terrain,observed):
    locations=cells()
    rows=[]
    for number in (669,670):
        data,count=program(number)
        directory=observed/f"sync{number}/ci"
        save=snapshot("ci",directory,engine,data,"first")
        world=checked_slot(directory,"first","ci",player="_T_e_s_t")
        with (directory/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        require(save["ticks"]==event["updates"]==23 and not save["tasks"] and save["highest_task"]==1 and
                save["state_roundtrip"] and save["program_prefix_matched"] and save["instructions"]==count+4,
                "different marker program or exit")
        if number==669:
            saved=identities(world,locations,128)
            # Derive positions from the supplied terrain and the unmodified
            # 8/7 records. Recheck these against both immediate and late reads.
            with tempfile.TemporaryDirectory() as work:
                path=Path(work)/"20.sav"
                path.write_bytes(world)
                output=subprocess.run([engine,"inspect-placements","ci",level,terrain,path],
                    input=coordinate_file(locations),stdout=subprocess.PIPE,timeout=5,check=True)
                require(path.read_bytes()==world,"snapshot changed during inspection")
            closed=json.loads(output.stdout)
            require(not closed["executed"] and not closed["world_loaded"],"unexpected execution")
            positions=closed["placement_positions"]
        else:
            require(identities(world,locations,240)==saved,"changed placement identities")
        require(frames==expectation(positions,number==670),"different offset, placement or switch order")
        rows.append([number,save["instructions"],sum(map(len,frames.values()))])
    return dict(profile="ci",case_instructions_operations=rows,closed_records=8,masks=[128,240])


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
