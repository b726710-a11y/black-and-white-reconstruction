"""Independent three-track witness for a sleeping task and runnable siblings."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import PROFILES,words
from tools.property_probe import bits
from tools.start_events import require


def program(profile,long=False,delay=False,*,gated=False,call=False,spawn=0,overlap=False,
            towns=(),followers=0,join=None):
    version,prop,query,_,create=PROFILES[profile]
    plain=version-7
    code=[]
    table=bytearray()
    def emit(op,kind,value=0,mode=plain):
        code.append(words(op,mode,kind,value,len(code)+1))
    def signal(n,set_gate=False):
        emit(2,1,prop)
        emit(2,1,1)
        emit(2,1)
        for v in (500.+n,0.,512.):
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,create)
        if set_gate:
            emit(3,2,1,plain+1)
            emit(2,7,bits(1.),plain+1)
            emit(23,4)
        emit(5,0,query)
        emit(3,2)
    def select(row):
        x,z=row
        emit(2,1,9)
        emit(2,1,5000)
        for value in (x,0.,z):
            emit(2,2,bits(value))
            emit(23,3)
        emit(2,2,bits(10.))
        emit(2,6)
        emit(5,0,48)
        emit(3,2,2,2)
    def change(amount):
        emit(2,7,bits(2.),2)
        emit(2,1,6)
        emit(2,2,bits(amount))
        emit(5,0,334)
    require(not (gated or call) or (version==8 and delay and not long),"unsupported control")
    require(not spawn or (version==8 and delay and not long and (not call or gated) and 1<=spawn<=4),
            "unsupported child control")
    require(not overlap or (spawn and call and gated),"expected a suspended sibling")
    require(not towns or (overlap and spawn==3 and len(towns)==2 and towns[0]!=towns[1]),
            "expected distinct towns and four pending tasks")
    require(not followers or (towns and 1<=followers<=8),"invalid follower control")
    require(join is None or (followers==5 and join in (0,1)),"invalid second call control")
    tracks=3+int(call)+spawn+bool(towns)+followers+(join is not None)
    for track in range(1,tracks+1):
        start=len(code)
        local=b"selected\0" if towns and track in (1,8) else b""
        table.extend(f"Test{track}\0test.txt\0".encode()+words(1,int(gated),int(bool(local)))+
                     local+words(start,int(track==8 and bool(towns)),track))
        emit(22,1)
        if track==1:
            emit(25,1,0,plain+1)
            signal(10)
            if towns:
                select(towns[0])
            emit(24,1,2,plain+1)
            emit(24,1,3,plain+1)
        else:
            if track==8 and towns:
                emit(3,2,2,2)
                change(.25)
            signal(track*10)
        if track==1 and gated:
            check=len(code)
            emit(2,7,bits(1.),plain+1)
            emit(23,4)
            emit(5,0,249)
            emit(1,1,check)
            signal(11)
            if towns:
                emit(2,7,bits(2.),2)
                emit(24,1,8,2)
                for child in range(followers):
                    emit(24,1,9+child,2)
                if join is not None:
                    emit(24,1,tracks)
                # Replace the caller's slot before any pending child runs.
                select(towns[1])
                change(.75)
        elif track==2:
            if delay:
                emit(25,1,0,plain+1)
            emit(2,2,bits(9. if long else .3))
            emit(21,2)
            emit(1,1,len(code)-2)
            signal(21,gated)
            for child in range(spawn):
                emit(24,1,child+4+int(call),plain+1)
            if not towns:
                emit(25,1,0,plain+1)
                signal(22)
        elif track==tracks and join==0:
            pass
        elif track>=4:
            emit(25,1,0,plain+1)
            if track==8 and towns:
                change(-.5)
            signal(track*10+1)
            if track==4 and overlap:
                for n in (42,43):
                    emit(25,1,0,plain+1)
                    signal(n)
        else:
            for i in range(1,6):
                emit(25,1,0,plain+1)
                if track==3 and i==1 and call:
                    emit(24,1,4)
                signal(track*10+i)
        emit(25,1)
        emit(20,1,len(code)+2,plain+1)
        code[start]=words(22,plain,1,len(code),start+1)
        emit(27,1)
        emit(0,0,0,0)
    data=b"LHVM"+words(version,int(gated))+(b"gate\0" if gated else b"")
    data+=words(len(code))+b"".join(code)+words(1,1,tracks)+table+words(0)
    if version==8:
        data+=words(0)+bytes(4096)+words(1+int(gated),2,0)+b"slot\0"
        if gated:
            data+=words(2,0)+b"gate\0"
    return data,len(code)


def observations(folder,engine,source,label="first"):
    from tools.bookmark_probe import checked_slot
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames
    with (folder/(label+".log")).open("rb") as stream:
        event,frames=parse_frames(stream,"ci",resume=label=="second")
    state=snapshot("ci",folder,engine,source,label)
    require(state["state_roundtrip"] and state["program_prefix_matched"] and not state["executed"],
            "inconsistent exit state")
    if label=="first":
        require(state["ticks"]==event["updates"],"wrong exit time")
    world=checked_slot(folder,label,"ci")
    return state,event["updates"],frames,world


def decode(frames,expected,*,gated=False):
    """Check all stack events. Only normalized signals leave the lab."""
    require(list(frames)==list(expected),"updates differ")
    events=[]
    gate=None
    for tick,signals in expected.items():
        rows=iter(frames[tick])
        def expect(*op):
            require(next(rows,None)==op,"unexpected argument or stack lifetime")
        for signal in signals:
            if gated and signal==0:
                expect("POP",gate or 0)
                expect("PUSH",int(bool(gate)),6)
                continue
            for value in (bits(512.),0,bits(500.+signal),0,1):
                expect("POP",value)
            obj=next(rows,None)
            require(obj and obj[0]=="PUSH" and obj[2]==4 and obj[1],"missing object")
            if gated and signal==21:
                gate=obj[1]
                expect("POP",gate)
            expect("POP",obj[1])
            expect("POP",PROFILES["ci"][1])
            word=next(rows,None)
            require(word and word[0]=="PUSH" and word[2]==2,"missing coordinate")
            events.append((tick,signal//10,word[1]))
        require(next(rows,None) is None,"extra operations in batch")
    return events


def verify_timers(root,engine,level,camera,terrain):
    from tools import bindings_probe
    from tools.world_probe import run
    data,n=bindings_probe.program("ci",timers=True)
    save,_,frames,_=observations(root/"timers/ci",engine,data)
    require(save["instructions"]==n+1==101 and save["highest_task"]==1 and not save["tasks"],
            "timer snapshot mismatch")
    expected={2:[],3:[]}
    for obj in range(1,4):
        expected[2].extend([("POP",0),("PUSH",obj,4),("POP",obj)])
    for tick,order in ((2,(1,3,2)),(3,(2,3,1))):
        for obj in order:
            expected[tick].extend([("POP",obj),("PUSH",1,6),("POP",obj),("PUSH",0,2),
                                   ("POP",obj),("PUSH",bits(.1) if tick==3 else 0,2)])
    require(frames==expected,"timer handle, tag or value mismatch")
    native=run(engine,"ci",data,"probe-scene","auto",level,camera,terrain,"--session=0000,dialogue")
    require(native["instructions"]==101 and native["valid_reads"]==[1]*6 and
            native["timer_reads"]==[0]*6+[0,bits(.1)]*3 and
            native["object_globals"]==[[1,2],[2,3],[3,1]],"wrong native timer")
    return dict(instructions=101,validity=6,time_words=12)


def scalars(profile,array=False,*,reset=False):
    """Integer casts written through a reference and read after a yield."""
    require(profile=="ci","reference control needs CHL 8")
    n=19
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    emit(25,1,0,2)
    for i in range(n):
        index=(7*i)%n
        emit(2,2,bits(float(index)) if array else 0)
        emit(2,7,bits(2. if array else float(1+index)))
        emit(32,7,0,2)
        emit(3,1)
        emit(2,1,i)
        emit(23,2)
        emit(33,2,0,2)
    if reset:
        for index in range(0,n,2):
            emit(2,2,bits(float(index)) if array else 0)
            emit(2,7,bits(2. if array else float(1+index)))
            emit(32,7,0,2)
            emit(3,1)
            emit(2,2)
            emit(33,2,0,2)
    emit(25,1,0,2)
    for slot in range(1,n+1):
        emit(2,1,PROFILES["ci"][1])
        emit(2,1,1)
        emit(2,1)
        emit(2,7,bits(float(slot+int(array))),2)
        emit(2,2,bits(500.))
        emit(4,2)
        emit(23,3)
        for v in (0.,512.):
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,PROFILES["ci"][4])
        emit(5,0,PROFILES["ci"][2])
        emit(3,2)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    names=[f"number{i}\0".encode() for i in range(n)]
    if array:
        names=[b"before\0",b"values\0"]+[b"LHVMA\0"]*(n-1)+[b"after\0"]
        n=len(names)
    data=b"LHVM"+words(8,n)+b"".join(names)+words(len(code))+b"".join(code)
    data+=words(1,1,1)+b"Scalars\0test.txt\0"+words(1,n,0,0,0,1,0)
    data+=words(0)+bytes(4096)+words(n+1,2,0)+b"Null variable\0"
    return data+b"".join(words(2,0)+name for name in names),len(code)



def loop(profile):
    """Fill an indexed column using two local counters in an inner scope."""
    require(profile=="ci","reference control needs CHL 8")
    n=18
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def read(i):
        emit(2,7,bits(float(i)),2)
    def ref(i):
        emit(2,7,bits(float(i)))
        emit(32,7,0,2)
    def start():
        label=len(code)
        emit(22,1)
        return label
    def close(label):
        emit(25,1)
        emit(20,1,len(code)+2,2)
        code[label]=words(22,1,1,len(code),label+1)
        emit(27,1)
    outer=start()
    for i in (n+1,n+2):
        emit(2,2)
        emit(3,2,i,2)
    emit(25,1,0,2)
    inner=start()
    check=len(code)
    read(n+1)
    emit(2,2,bits(float(n)))
    emit(19,2)
    end=len(code)
    emit(1,1,0,2)
    read(n+2)
    ref(1)
    emit(3,1)
    read(n+1)
    emit(33,2,0,2)
    for i in (n+1,n+2):
        emit(2,2)
        ref(i)
        emit(2,2,bits(1.))
        emit(4,2)
        emit(33,2,0,2)
    emit(20,1,check)
    code[end]=words(1,2,1,len(code),end+1)
    close(inner)
    for i in range(1,n+1):
        emit(2,1,PROFILES["ci"][1])
        emit(2,1,1)
        emit(2,1)
        read(i)
        emit(2,2,bits(500.))
        emit(4,2)
        emit(23,3)
        for v in (0.,512.):
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,PROFILES["ci"][4])
        emit(5,0,PROFILES["ci"][2])
        emit(3,2)
    close(outer)
    emit(0,0,0,0)
    names=[b"column\0"]+[b"LHVMA\0"]*(n-1)
    data=b"LHVM"+words(8,n)+b"".join(names)+words(len(code))+b"".join(code)
    data+=words(1,1,1)+b"Fill\0test.txt\0"+words(1,n,2)+b"a\0b\0"+words(0,0,1,0)
    data+=words(0)+bytes(4096)+words(n+1,2,0)+b"Null variable\0"
    return data+b"".join(words(2,0)+name for name in names),len(code)


def signals(long=False,gated=False,call=False):
    if gated:
        return ({2:[10,0,20,30],3:[0,40],4:[0,41],5:[0,21,31],
                 6:[0,11,22,32],7:[33],8:[34],9:[35]} if call else
                {2:[10,0,20,30],3:[0,31],4:[0,32],5:[0,21,33],6:[0,11,22,34],7:[35]})
    base={2:[10,20,30],3:[11,31],4:[12,32],5:[13,33],6:[14,34],7:[15,35]}
    if long:
        base.update({91:[21],92:[22]})
    else:
        base[5].insert(1,21)
        base[6].insert(1,22)
    return base


def child_signals(gated,call,overlap=False):
    batches=signals(gated=gated,call=call)
    if overlap:
        batches.update({5:[0,21,42],6:[0,11,22,43],7:[31],8:[32],9:[33],10:[34],11:[35]})
    first=5 if call else 4
    for update in (5,6):
        batches[update].extend(task*10+update-5 for task in range(first,first+3))
    return batches


def compare(state,events,instructions):
    require(state["completed"] and state["instructions"]==instructions and not state["clock_advanced"] and
            state["x_words"]==[v for _,_,v in events] and
            state["x_dispatch"]==[[t,i] for t,i,_ in events],"different instruction, task, tick or X")


def verify(engine,root,level,camera,terrain):
    import tempfile
    from tools.world_probe import run
    report={"timers":verify_timers(root,engine,level,camera,terrain)}
    flags="--session=0000,dialogue,waits"
    for label,delay,long,gated,call,count in [
            (32,False,False,False,False,233),(33,True,False,False,False,231),
            (35,True,True,False,False,575),(37,True,False,True,False,200),
            (38,True,False,True,True,232)]:
        data,_=program("ci",long,delay,gated=gated,call=call)
        folder=root/f"schedule{label}/ci"
        save,_,frames,_=observations(folder,engine,data)
        require(save["highest_task"]==3+int(call) and not save["tasks"] and
                save["instructions"]==count,"incorrect final task table")
        events=decode(frames,signals(long,gated,call),gated=gated)
        full=run(engine,"ci",data,"probe-level","auto",level,flags)
        compare(full,events,count)
        require(full["guard_retries"]==4*int(gated) and full["queued_tasks"]==0 and
                full.get("valid_reads",[])==([0,0,0,0,1] if gated else []),"guard retries differ")
        report[str(label)]=dict(markers=len(events),instructions=count,last=full["dispatch_update"])
        if not long:
            continue
        copy=root/"schedule34/ci"
        first,before,early,world=observations(copy,engine,data)
        second,after,late,_=observations(copy,engine,data,"second")
        require(7<=before<91 and first["tasks"]==[dict(id=2,script=2,pc=99,wait=0,timer=before+1)] and
                second["ticks"]==before+after and not second["tasks"] and second["instructions"]==count and
                first["highest_task"]==second["highest_task"]==3,"mismatched restart")
        begin=decode(early,{k:row for k,row in signals(True).items() if k<=before})
        end=decode(late,{91-before:[21],92-before:[22]})
        require(begin+[(t+before,i,v) for t,i,v in end]==events,"changed trace across restart")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"world.sav"
            path.write_bytes(world)
            result=run(engine,"ci",data,"probe-world","2",level,path,copy/"first.sav")
            compare(result,end,count-first["instructions"])
            require(result["wake_updates"]==91-before and result["snapshot_ticks"]==before,
                    "different wake prediction")
            report["resume"]=dict(ticks=before,prior=first["instructions"],wake=result["wake_updates"],
                                  remainder=result["instructions"],total=count)
    for array,label in ((False,"scalars"),(True,"array")):
        data,n=scalars("ci",array)
        saved,_,frames,_=observations(root/label/"ci",engine,data)
        events=decode(frames,{3:[(11*i)%19 for i in range(19)]})
        native=run(engine,"ci",data,"probe-level","auto",level)
        require(saved["instructions"]==native["instructions"]==n+1==407 and not saved["tasks"] and
                saved["globals"]==20+2*array and native["x_words"]==[v for _,_,v in events],
                "numeric references")
        report[label]=dict(instructions=n+1,readbacks=len(events))
    data,n=loop("ci")
    saved,_,frames,_=observations(root/"loop/ci",engine,data)
    events=decode(frames,{20:list(range(18))})
    native=run(engine,"ci",data,"probe-level","auto",level,flags)
    require(saved["instructions"]==719 and not saved["tasks"] and saved["globals"]==19 and
            native["loop_updates"]==18 and native["handler_steps"]==37,"incorrect nested loop")
    compare(native,[(t,1,v) for t,_,v in events],719)
    report["loop"]=dict(instructions=719,readbacks=len(events),tick=20)
    return report


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","root","level","camera","terrain"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args())),sort_keys=True))
