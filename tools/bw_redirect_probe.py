"""Compare an in-flight BW speed change, relocation and new walk with closed local controls."""
import argparse
import json
import re
import sys
import struct
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.bookmark_probe import checked_slot
from tools.check_scene_host import properties
from tools.property_probe import bits,snapshot
from tools.resident_motion_probe import fixed, number
from tools.world_probe import run
from tools.bw_departure_probe import case
from tools.resident_probe import program as first
from tools.start_events import parse_frames, require


SAMPLES={*range(1,36),*range(36,211,6),*range(124,131),*range(211,231)}


def operands(file):
    # Use the local script as a source of inputs only. The probe emits
    # its own program and does not embed any coordinates from the campaign.
    raw=file.read_bytes()
    require(raw[:8]==b'LHVM\x07\0\0\0' and len(raw)<=32*1024*1024,'route input')
    offset=12
    for _ in range(struct.unpack_from('<I',raw,8)[0]):
        offset=raw.index(b'\0',offset)+1
    def op(pc):
        return struct.unpack_from('<4I',raw,offset+4+20*pc)
    def scalar(pc):
        cmd=op(pc)
        require(cmd[:3]==(2,0,2),'expected float literal')
        return number(cmd[3])
    def vector(pc):
        return tuple(scalar(pc+n) for n in (0,2,4))
    for pc,k,v in ((45521,2,21),(45524,2,22),(45532,0,24),(45535,0,68),(45544,0,33)):
        require(op(pc)==(5,0,k,v),'changed command order')
    require(op(45439)[:3]==(2,1,2) and
            all(op(pc)==op(45439) for pc in (45518,45520,45525,45533,45536)),
            'different actor')
    require(op(45517)==op(45519)==(2,0,1,11) and op(45534)==(2,0,1,351),
            'different property or animation')
    require(vector(45537)==vector(45440) and op(45543)==(2,0,2,0),'different destination')
    return scalar(45437),scalar(45523),vector(45526),vector(45537)


def program(profile,*,rate,position,target,action=351,speed=0.,extend=None,**options):
    require(len(position)==len(target)==3 and options.get("departure"),"invalid redirection")
    late=SAMPLES
    if extend is not None:
        require(230<extend<300,"exit outside the controlled walk")
        late=late|{extend}
    ticks,previous,stride,_,extra,request=options['departure']
    options['departure']=(ticks,previous,stride,(1,7,31,32),extra,request)
    raw,count=first(profile,**options)
    count-=1
    require(raw[18:22]==words(count),'unexpected program table')
    code=list(struct.iter_unpack('<5I',raw[22:22+20*count]))[:-4]
    tail=raw[22+20*count:]
    def emit(op,kind,value=0,mode=0):
        code.append((op,mode,kind,value,len(code)+1))
    def actor():
        emit(2,2,3,1)
    def entry():
        emit(2,1,11)
        actor()
    def read_rate():
        entry()
        emit(5,2,21)
        emit(3,1)
    def sample():
        actor()
        emit(5,0,23)
        for _ in range(3):
            emit(3,3)
        read_rate()
    def point(v):
        for x in v:
            emit(2,2,bits(x))
            emit(23,3)
    # Keep both operands of the pending write below the additional read.
    entry()
    read_rate()
    emit(2,2,bits(rate))
    emit(5,2,22)
    sample()
    actor()
    point(position)
    emit(5,0,24)
    sample()
    actor()
    emit(2,1,action)
    emit(5,0,68)
    sample()
    actor()
    point(target)
    emit(2,2,bits(speed))
    emit(5,0,33)
    sample()
    for tick in range(1,max(late)+1):
        emit(25,1,0,1)
        if tick in late:
            sample()
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    return raw[:18]+words(len(code))+b''.join(words(*row) for row in code)+tail,len(code)+1


def compare(state,frames,options):
    properties([],False,{2:frames[2],3:frames[3][:12]},state,origins=options["origins"])
    expected={}
    positions=rates=0
    for call,(status,before,after) in zip(state["sys_attempts"],state["sys_stacks"],strict=True):
        tick,_,_,_,op=call
        if tick<3:
            continue
        arity={21:2,22:3,23:1,24:4,33:5,68:2}[op]
        if op in (21,22) and before[-arity]!=[1,11]:
            continue
        base=len(before)-arity
        require(status=="returned" and base>=0 and before[:base]==after[:base],"bad resident stack")
        row=expected.setdefault(tick,[])
        row.extend(("POP",x) for _,x in reversed(before[base:]))
        row.extend(("PUSH",x,t) for t,x in after[base:])
        positions+=int(op==23)
        rates+=int(op==21)
    require(expected=={3:frames[3][12:],**{t:row for t,row in frames.items() if t>3}}
            and len(frames)==len(expected)+1,"different position, rate, action or turn")
    return positions,rates


def check_record(data,tick,moving,goal,positions):
    # The moving form has an extra byte before the destination. This is
    # an exit observation only. Do not admit either form for Continue.
    rows=[]
    for marker in re.finditer(rb"\x06\0\0\0\0\0\0\0....\0\0\0\0@",data,re.S):
        start=marker.start()+17
        row=data[start:start+287]
        if len(row)==287 and struct.unpack_from("<I",row,14)[0]==2195:
            rows.append(row)
    require(len(rows)==1,"missing or duplicate speaker record")
    def word(at):
        return struct.unpack_from("<I",rows[0],at)[0]
    def pair(at):
        return word(at),word(at+4)
    shift=int(moving)
    require(pair(63+shift)==pair(147+shift)==goal and word(126+shift)==261 and
            word(238+shift)==1 and word(8)==word(26)==0,"changed target or actor form")
    action=word(183+shift)
    if moving:
        steps={t:(x,z) for t,h,x,z,_ in positions if h==3}
        require(tick in steps and tick-1 in steps,"missing exit step")
        delta=tuple((a-b)&0xffffffff for a,b in zip(steps[tick],steps[tick-1]))
        require(pair(0)==steps[tick] and pair(18)==steps[tick-1] and delta==(word(80),word(88))
                and word(100)==0x40401 and word(104)==tick-299 and action==427,
                "different redirected walk at exit")
    else:
        require(pair(0)==pair(18)==goal and word(99)==0x40004 and word(103)==tick-522-1
                and action==385,"different arrival at exit")
    return action


def verify(engine,world,observed,zone):
    def execute(raw):
        return run(engine,"bw120",raw,"probe-scene","auto",world/"bw120.txt",world/"bw120.edt",
                   world/"bw120.lnd","--session=0000,dialogue,trace")
    script=world/"bw120.chl"
    original,changed,position,target=operands(script)
    goal=(fixed(target[0]),fixed(target[2]))
    options=case(552,zone,script)
    options["departure"]=(*options["departure"][:4],True,True)
    reports=[]
    for label,rate in ((583,changed),(584,original)):
        moving=label==584
        args=dict(options,rate=rate,position=position,target=target)
        raw,_=program("bw120",**args)
        folder=observed/f"sync{label}/bw120"
        data=checked_slot(folder,"first","bw120",player="_T_e_s_t")
        save=snapshot("bw120",folder,engine,raw,"first")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"bw120",batch_limit=100,frame_limit=130)
        state=execute(raw)
        tick=save["ticks"]
        require(tick==event["updates"] and not save["tasks"] and save["highest_task"]==1 and
                save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],"different exit state")
        coords,rates=compare(state,frames,options)
        positions=state["resident_motion"]
        if moving:
            # Ask the synthetic actor for one more position on the exit
            # turn. All steps through the last recorded query must agree.
            extended,_=program("bw120",**args,extend=tick-299)
            extra=execute(extended)["resident_motion"]
            require(extra[:len(positions)]==positions,"additional read changed the walk")
            positions=extra
        else:
            require(state["resident_arrivals"][-1]==[522,3,*goal],"different arrival turn")
        action=check_record(data,tick,moving,goal,positions)
        require(state["resident_routes"]==[[299,3,action,*goal,230 if moving else 223]],
                "different destination, action or elapsed steps")
        reports.append(dict(case=label,positions=coords,rate_reads=rates,action=action,
                            instructions=state["instructions"]))
    return reports


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","world","observed","zone"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
