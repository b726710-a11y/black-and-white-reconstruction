"""Check BW six-object asynchronous calls, per-task locals and deferred releases."""
import argparse
import json
from pathlib import Path
import struct
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.bw_belief_probe import execute
from tools.property_probe import snapshot
from tools.start_events import parse_frames
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require
from tools.world_probe import run


def program(profile,*,turns=1,workers=1,siblings=0,repeat=False,guard=0,late=0,
            cycle=False,attach=False,focus=0,preset=False,pause=(),keep=False,watch=(),alternate=False,
            identities=(),extra_signal=None,reset_at=0,handoff=0,cues=(),effect=0,clear_at=0,
            signal_last=False):
    require(profile=="bw120" and 1<=turns<=6 and 1<=workers<=2 and 0<=siblings<=3,
            "invalid worker control")
    code=[]
    table=bytearray()
    require(guard in (0,1,2) and (not guard or siblings) and 0<=late<=24,'invalid guard')
    require(not cycle or (guard and workers==2 and siblings==3),"missing stop signal")
    require(cycle or not (attach or focus or preset),"missing guarded worker")
    require(focus in (0,1,3,6),"invalid target index")
    require(not pause or (cycle and pause in ((2.,),(.5,),(2.,.5))),"invalid timing")
    require(not reset_at or (cycle and reset_at in (2,4)), "invalid local counter limit")
    require(not handoff or (pause and handoff in (9,10)), "invalid placed argument")
    require(not cues or (handoff and len(cues)<=12 and all(isinstance(k,int) and k>=0 for k in cues)),
            "invalid sound batch")
    require(not effect or (handoff and effect in (.1,.5)), "invalid attachment interval")
    require(not keep or (attach and not preset),"missing retained field")
    require(not watch or (cycle and 1<=len(watch)<=4 and all(k in (9,10) for k in watch)),
            "invalid observed slots")
    require(not alternate or bool(watch),"missing watch group")
    require(0<=clear_at<=len(watch),"invalid click reset position")
    require(not identities or (cycle and len(identities)<=8 and
            all(a in (0,9,10) and b in (0,9,10) for a,b in identities)),"invalid comparison")
    dual=extra_signal is not None
    require(not signal_last or (dual and watch), "need both observers before the signal")
    require(not dual or (cycle and not keep and not identities and extra_signal in (0,1)),
            "invalid alternative signal")
    n=10+int(keep or dual) if cycle else (8 if guard else 6)
    def emit(op,t,value=0,mode=0):
        code.append(words(op,mode,t,value,len(code)+1))
    def entry(index,args=0,locals_count=0):
        start=len(code)
        emit(22,1)
        count=args+(1+int(attach) if cycle and args==6 else locals_count)
        table.extend(f"Run{index}\0probe.txt\0".encode()+words(1,n,count)+
                     b"".join(f"a{i}\0".encode()for i in range(count))+words(start,args,index))
        for i in range(args):
            emit(3,2,n+1+i,1)
        return start
    def close(start):
        emit(25,1)
        emit(20,1,len(code)+2,1)
        code[start]=words(22,0,1,len(code),start+1)
        emit(27,1)
    def end(start):
        close(start)
        emit(0,0)
    def signal(flag):
        emit(2,6,flag)
        emit(5,0,445)
    def read(index):
        emit(2,2,index,1)
        emit(5,0,23)
        for _ in range(3):
            emit(3,3)
    def guarded_pair(which):
        # Two independent creators, one stop signal. Each worker uses a
        # different global handle and keeps its own iteration counter.
        slot=9+which
        timed=which==1 and bool(pause)
        def wait(seconds):
            at=len(code)
            emit(2,2,bits(seconds))
            emit(21,2)
            emit(1,1,at)
        inner=len(code)
        emit(22,1)
        emit(2,2,guard+6,1)
        emit(2,2)
        emit(14,2)
        if timed:
            emit(2,2,n+7,1)
            emit(2,2)
            emit(15,2)
            emit(13,1)
        done=len(code)
        emit(1,1,0,1)
        if timed:
            wait(pause[0])
        emit(2,2,slot,1)
        emit(23,4)
        emit(5,0,256)
        emit(11,1)
        skip=len(code)
        emit(1,1,0,1)
        emit(2,1,8)
        emit(2,1,5)
        emit(2,2,n+2,1)
        emit(5,0,23)
        emit(5,0,27)
        emit(3,2,slot,1)
        if attach:
            emit(2,2,slot,1)
            emit(2,2,bits(1.))
            emit(2,1)
            emit(2,1)
            emit(5,0,60)
            emit(3,2,n+8,1)
            emit(2,2,n+8,1)
            emit(5,0,159)
            if keep and which==0:
                emit(2,2,n+8,1)
                emit(3,2,n,1)
        emit(20,1,len(code)+1,1)
        code[skip]=words(1,1,1,len(code),skip+1)
        if focus:
            emit(2,2,slot,1)
            emit(2,2,n+focus,1)
            emit(5,0,23)
            emit(5,0,34)
        read(slot)
        if timed and handoff:
            emit(2,2,handoff,1)
            emit(24,1,8,1)
        if timed and len(pause)>1:
            wait(pause[1])
        if reset_at and which==0:
            # Make crossing the threshold visible to the host via a
            # separate marker read. The common increment follows the reset.
            emit(2,2,n+7,1)
            emit(2,2,bits(float(reset_at)))
            emit(16,2)
            below=len(code)
            emit(1,1,0,1)
            read(n+3)
            emit(2,2,n+7,1)
            emit(3,1)
            emit(2,2,bits(1.))
            emit(7,2)
            emit(3,2,n+7,1)
            emit(20,1,len(code)+1,1)
            code[below]=words(1,1,1,len(code),below+1)
        emit(2,2,n+7,1)
        emit(2,2,bits(1.))
        emit(6 if timed else 4,2)
        emit(3,2,n+7,1)
        emit(20,1,inner+1)
        code[done]=words(1,1,1,len(code),done+1)
        close(inner)
    def observe():
        # A third task observes both object slots until the signal.
        inner=len(code)
        emit(22,1)
        emit(2,2,guard+6,1)
        emit(2,2)
        emit(14,2)
        done=len(code)
        emit(1,1,0,1)
        emit(2,2,n+1,1)
        emit(2,2,bits(1.))
        emit(4,2)
        emit(3,2,n+1,1)
        def query(slots):
            for index,slot in enumerate(slots,1):
                emit(2,2,slot,1)
                emit(5,0,16)
                emit(1,1,len(code)+3,1)
                emit(2,2,n+1,1)
                emit(3,2,n+2,1)
                if index==clear_at:
                    emit(5,0,156)
        if alternate:
            emit(2,2,n+1,1)
            emit(2,2,bits(1.))
            emit(14,2)
            later=len(code)
            emit(1,1,0,1)
            query(watch)
            skip=len(code)
            emit(20,1,0,1)
            code[later]=words(1,1,1,len(code),later+1)
            query(reversed(watch))
            code[skip]=words(20,1,1,len(code),skip+1)
        else:
            query(watch)
        emit(20,1,inner+1)
        code[done]=words(1,1,1,len(code),done+1)
        close(inner)
    def check_identity():
        # Compare same, distinct or empty slots. The music flag consumes
        # each boolean so the host trace contains the result, in order.
        inner=len(code)
        emit(22,1)
        emit(2,2,guard+6,1)
        emit(2,2)
        emit(14,2)
        done=len(code)
        emit(1,1,0,1)
        for a,b in identities:
            for slot in (a,b):
                emit(2,2,slot,int(bool(slot)))
            emit(14,2)
            emit(5,0,445)
        emit(20,1,inner+1)
        code[done]=words(1,1,1,len(code),done+1)
        close(inner)
    def wait_on_either():
        inner=len(code)
        emit(22,1)
        for key,value in ((guard+6,0.),(n,1.)):
            emit(2,2,key,1)
            emit(2,2,bits(value))
            emit(14,2)
        emit(13,1)
        done=len(code)
        emit(1,1,0,1)
        # Clear the second signal and verify that the empty slot cannot
        # be mistaken for an object created earlier in this update.
        emit(2,2,n,1)
        emit(3,1)
        emit(2,2)
        emit(3,2,n,1)
        for slot in (9,n):
            emit(2,2,slot,1)
            emit(23,4)
            emit(5,0,256)
            emit(3,1)
        emit(20,1,inner+1)
        code[done]=words(1,1,1,len(code),done+1)
        close(inner)
    start=entry(1)
    for _ in range(turns):
        emit(25,1,0,1)
    emit(24,1,2,1)
    emit(25,1,0,1)
    signal(0)
    end(start)
    start=entry(2)
    emit(25,1,0,1)
    if dual:
        emit(2,2,bits(float(extra_signal)))
        emit(3,2,n,1)
    for i in range(1,7):
        emit(2,1,1)
        emit(2,1)
        for v in (501.25+i,3.*i,630.5-2*i):
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,27)
        emit(3,2,i,1)
    if preset:
        for j in range(workers):
            emit(2,1,8)
            emit(2,1,5)
            emit(2,2,2+3*j,1)
            emit(5,0,23)
            emit(5,0,27)
            emit(3,2,9+j,1)
    for j in range(workers):
        for i in range(6):
            emit(2,2,1+(0 if repeat else (i+j*3)%6),1)
        emit(24,1,3+j,1)
    for j in range(siblings):
        emit(24,1,3+workers+j,1)
    signal(1)
    if guard:
        check=len(code)
        for key in (7,8):
            emit(2,2,key,1)
            emit(2,2,bits(1.))
            emit(14,2)
        emit(13,1)
        emit(1,1,check)
        signal(0)
    end(start)
    for j in range(workers+siblings):
        worker=j<workers
        listener=watch and j==workers+1
        start=entry(j+3,6 if worker else 0,2 if listener else 0)
        if worker:
            read(n+1)
            if pause and j==1:
                emit(2,2,bits(1.))
                emit(3,2,n+7,1)
        else:
            signal(j%2)
            if listener:
                for slot in (n+1,n+2):
                    emit(2,2)
                    emit(3,2,slot,1)
        emit(25,1,0,1)
        if guard and j==workers+(2 if signal_last else 0):
            for _ in range(late):
                emit(25,1,0,1)
            emit(2,2,bits(1.))
            emit(3,2,guard+6,1)
        if worker:
            if cycle:
                guarded_pair(j)
            for i in range(6):
                read(n+1+i)
        else:
            if listener:
                observe()
            if identities and j==workers+2:
                check_identity()
            if dual and j==workers+(0 if signal_last else 2):
                wait_on_either()
            signal(1-j%2)
        end(start)
    if handoff:
        start=entry(8,1,1)
        emit(2,2)
        emit(3,2,n+2,1)
        emit(25,1,0,1)
        for index in (9,10):
            emit(2,2,n+1,1)
            emit(2,2,index,1)
            emit(14,2)
            emit(5,0,445)
        read(n+1)
        for cue in cues:
            emit(2,1,cue)
            emit(2,1,5)
            emit(2,2,n+1,1)
            emit(5,0,23)
            emit(2,6,1)
            emit(5,0,43)
        if effect:
            emit(2,1,10)
            emit(2,2,n+1,1)
            emit(2,2,bits(effect))
            emit(5,0,53)
            emit(3,2,n+2,1)
        end(start)
    names=b''.join(f"place{i}\0".encode()for i in range(n))
    header=b"LHVM"+words(7,n)+names+words(len(code))
    return header+b"".join(code)+words(1,1,2+workers+siblings+bool(handoff))+table+words(0),len(code)+1


CASES={
    244:dict(turns=1,workers=1),
    245:dict(turns=5,workers=2,siblings=3),
    246:dict(turns=3,workers=2,siblings=1,repeat=True),
    247:dict(turns=1,workers=2,siblings=3,guard=1),
    248:dict(turns=5,workers=2,siblings=3,guard=2,late=3),
}
PAIR=dict(workers=2,siblings=3,cycle=True)
CASES.update({
    253:dict(PAIR,guard=1),
    254:dict(PAIR,turns=5,guard=2,late=3,attach=True),
    255:dict(PAIR,turns=3,guard=2,late=1,attach=True,focus=1),
    256:dict(PAIR,turns=2,guard=1,late=3,preset=True),
    257:dict(PAIR,turns=2,guard=1,late=3,preset=True,focus=1),
    258:dict(PAIR,turns=2,guard=1,late=3,preset=True,focus=3),
    259:dict(PAIR,guard=2,late=2,preset=True,focus=6),
    260:dict(PAIR,turns=2,guard=1,late=3,preset=True,pause=(2.,)),
    261:dict(PAIR,guard=1,pause=(.5,)),
    262:dict(PAIR,turns=2,guard=1,late=3,preset=True,focus=1,pause=(2.,.5)),
    263:dict(PAIR,turns=5,guard=2,late=3,attach=True,pause=(2.,.5)),
    264:dict(PAIR,turns=5,guard=1,preset=True,pause=(2.,)),
    265:dict(PAIR,turns=3,guard=2,late=1,preset=True,pause=(.5,)),
    266:dict(PAIR,turns=5,guard=2,late=3,attach=True,pause=(2.,.5),keep=True),
    267:dict(PAIR,guard=1,attach=True,pause=(.5,)),
    268:dict(PAIR,guard=1,late=1,attach=True,pause=(.5,)),
    269:dict(PAIR,turns=2,guard=1,late=3,preset=True,watch=(9,10,9)),
    270:dict(PAIR,guard=1,watch=(10,9)),
    271:dict(PAIR,turns=2,guard=1,late=3,preset=True,focus=1,pause=(2.,.5),watch=(10,10,9,10)),
    272:dict(PAIR,turns=5,guard=2,late=1,attach=True,watch=(9,10)),
    273:dict(PAIR,turns=2,guard=1,late=3,preset=True,watch=(9,9,10,10),alternate=True),
    274:dict(PAIR,turns=5,guard=2,late=3,attach=True,watch=(10,9),alternate=True),
    275:dict(PAIR,turns=2,guard=1,late=3,preset=True,
             identities=((0,9),(9,0),(9,10),(10,9),(9,9),(10,10))),
    276:dict(PAIR,turns=5,guard=2,late=3,attach=True,
             identities=((9,9),(0,10),(10,9),(9,0),(0,0))),
    277:dict(PAIR,turns=2,guard=1,late=3,preset=True,focus=1,pause=(2.,.5),
             identities=((0,10),(10,10),(10,9),(9,10),(0,9))),
    278:dict(PAIR,guard=1,extra_signal=0),
    279:dict(PAIR,guard=1,extra_signal=1),
    280:dict(PAIR,turns=2,guard=1,late=3,preset=True,focus=1,pause=(2.,.5),extra_signal=0),
    281:dict(PAIR,turns=5,guard=2,late=3,attach=True,extra_signal=1),
    282:dict(PAIR,guard=1,late=4,preset=True,pause=(2.,)),
    283:dict(PAIR,turns=2,guard=2,late=9,attach=True,pause=(2.,.5),extra_signal=0),
    284:dict(PAIR,turns=3,guard=1,late=16,preset=True,focus=1,pause=(2.,.5),
             watch=(9,10),alternate=True,extra_signal=1),
    285:dict(PAIR,guard=1,late=9,preset=True,pause=(2.,),reset_at=4),
    286:dict(PAIR,turns=2,guard=2,late=16,attach=True,pause=(2.,.5),reset_at=2),
    287:dict(PAIR,guard=1,late=2,preset=True,pause=(.5,),handoff=9),
    288:dict(PAIR,guard=2,turns=2,late=3,attach=True,pause=(2.,.5),handoff=10),
    289:dict(PAIR,guard=1,turns=3,late=16,preset=True,focus=1,pause=(2.,.5),
             watch=(9,10),extra_signal=1,reset_at=4,handoff=9),
    290:dict(PAIR,guard=1,late=2,preset=True,pause=(.5,)),
    291:dict(PAIR,guard=1,pause=(.5,),handoff=10),
    292:dict(PAIR,guard=2,turns=5,late=1,preset=True,pause=(2.,.5),handoff=9),
    293:dict(PAIR,guard=2,late=17,preset=True,pause=(2.,.5),handoff=10),
    294:dict(PAIR,guard=1,late=18,preset=True,pause=(2.,.5),handoff=10),
    295:dict(PAIR,guard=2,turns=2,late=21,preset=True,focus=3,pause=(2.,.5),
             watch=(10,9,10),extra_signal=1,reset_at=4,handoff=9),
    296:dict(PAIR,guard=1,late=19,preset=True,pause=(2.,.5),handoff=9,watch=(9,10)),
    297:dict(PAIR,guard=2,late=20,preset=True,pause=(2.,.5),watch=(10,9),extra_signal=0),
    298:dict(PAIR,guard=1,pause=(.5,),handoff=10,cues=(50,49,46)),
    299:dict(PAIR,guard=1,late=2,preset=True,pause=(.5,),handoff=9,cues=(51,52,53),effect=.1),
    300:dict(PAIR,guard=2,turns=2,late=3,attach=True,pause=(2.,.5),handoff=10,
             cues=(54,55,56),effect=.5),
    301:dict(PAIR,guard=2,turns=3,late=4,preset=True,focus=1,pause=(2.,.5),
             handoff=9,cues=(56,46,49,56),effect=.5),
    302:dict(PAIR,guard=2,turns=3,late=3,attach=True,keep=True,pause=(2.,.5),
             handoff=9,cues=(50,),effect=.1),
    303:dict(PAIR,guard=1,attach=True,pause=(.5,),handoff=9,effect=.5),
    304:dict(PAIR,turns=2,guard=1,late=3,preset=True,watch=(9,10,9),clear_at=1),
    305:dict(PAIR,turns=3,guard=2,late=3,attach=True,watch=(10,9,10,9),
             clear_at=2,alternate=True),
    306:dict(PAIR,turns=3,guard=1,late=22,preset=True,pause=(2.,.5),
             watch=(9,10,9),clear_at=1,extra_signal=1),
})


def compare(state,frames):
    loop={}
    refs=iter(state["sys_references"])
    pending=next(refs,None)
    calls=zip(state["sys_attempts"],state["sys_stacks"],strict=True)
    for index,(call,(status,before,after)) in enumerate(calls,1):
        tick,_,_,_,op=call
        require(status=="returned","incomplete action")
        inputs,outputs={27:(5,1),23:(1,3),445:(1,0),256:(1,1),16:(1,1),
                        60:(4,1),159:(1,0),34:(4,0),43:(6,0),53:(3,1),156:(0,0)}[op]
        # A marker read can sit on top of CREATE's two type tags or a
        # focus target. Only the suffix is exchanged with the host.
        base=len(before)-inputs
        require(base>=0 and len(after)==base+outputs and before[:base]==after[:base] and
                (not base or (op==23 and base in (1,2))),"unexpected call signature")
        row=loop.setdefault(tick,[])
        row.extend(("POP",x) for _,x in reversed(before[base:]))
        row.extend(("PUSH",x,t) for t,x in after[base:])
        while pending and pending[0]==index:
            _,turn,old,new=pending
            require(bool(old)!=bool(new),"expected assignment or release")
            loop.setdefault(turn,[]).append(("POP",old or new))
            pending=next(refs,None)
    require(pending is None and loop==frames,"different arguments, release, returns or timing")
    return sum(map(len,loop.values()))


def compare_objects(world,state,params):
    """Distinguish marker, attached field and object at the same cell."""
    yaw=dict(state.get("placed_yaw",[]))
    require(len(state["placed_objects"])==2 and len(yaw)==(2 if params.get("focus") else 0),
            "wrong number of object headings")
    attachments={target:field for field,target,_ in state.get("attached_fields",[])}
    held={value for _,value in state["object_globals"]}
    effects=state.get("effect_commands",[])
    require(len(effects)==int(bool(params.get("effect"))),"unexpected effect count")
    target=0
    if effects:
        _,_,kind,target,parameter,result=effects[0]
        require(kind==10 and target==dict(state["object_globals"])[params["handoff"]] and
                parameter==bits(params["effect"]) and result and result not in held,
                "different attached effect")
    require(len(attachments)==(2 if params.get("attach") else 0) and
            list(attachments.values())==state.get("field_releases",[]),
            "incomplete attachment history")
    identities=set()
    for handle,subtype,x,z,offset,_ in state["placed_objects"]:
        cell=words(x,z)
        p=world.find(cell)
        candidates=[]
        fields=[]
        while p>=0:
            if world[p+18:p+26]==cell:
                candidates.append(p)
            if p>=17 and world[p-17:p-13]==words(73):
                fields.append(p)
            p=world.find(cell,p+1)
        require(subtype==5 and len(candidates)==1 and candidates[0]+46<=len(world),
                "missing or ambiguous placed object")
        p=candidates[0]
        initial,identity=struct.unpack_from("<II",world,p+26)
        require(world[p+8:p+13]==words(0)+bytes([3]) and initial==offset and
                identity and identity not in identities,"changed placement or identity")
        identities.add(identity)
        require((handle in yaw)==bool(params.get("focus")) and
                world[p+42:p+46]==words(yaw.get(handle,0)),"different saved heading")
        # A reference can precede the definition of its target. When
        # the effect serializes it first, the field only holds the ID.
        has_effect=p>=53 and world[p-53:p-49]==words(110) and world[p-36:p-28]==cell
        require(has_effect==(handle==target),"different effect target")
        if has_effect:
            require(world[p-28:p-21]==bytes(6)+b"\x01" and world[p-17:p-13]==words(84),
                    "invalid attached effect")
        require(len(fields)==int(bool(params.get("attach"))),"unexpected field count")
        if params.get("attach"):
            field=attachments[handle]
            # A recycled number may identify a new *object* in globals.
            # Only a retained field is still flagged in the older record.
            retained=field in held and all(field!=record[0] for record in state["placed_objects"])
            at=fields[0]
            key=world[p-21:p-17]
            require(p>=35 and key!=words(0) and world[p-17:p-13]==words(84) and
                    world[at+8:at+14]==words(0)+bytes([0,2 if retained else 0]) and
                    world[at+14:at+18]==key and
                    (at==p-35 if not has_effect else at>p and world[at+18:at+22]==words(2)),
                    "different retained field")


def replay_clicks(engine,level,camera,terrain,raw,samples,*,status=0):
    with tempfile.TemporaryDirectory(prefix="worker-input-") as work:
        path=Path(work)/"intrări test.tsv"
        path.write_text("".join(f"{tick}\t{item}\n" for tick,item in samples),encoding="ascii")
        return run(engine,"bw120",raw,"probe-scene","auto",level,camera,terrain,
                   "--clicks",path,"--session=0000,dialogue,waits,trace",status=status)


WAKE={503:dict(CASES[295],late=24,signal_last=True)}


def verify(engine,level,camera,terrain,observed,wake=False):
    results=[]
    for number,params in (WAKE if wake else CASES).items():
        folder=observed/f"sync{number}"/"bw120"
        raw,_=program("bw120",**params)
        if params.get("watch"):
            # The closed research profiles did not click any scene object.
            state=replay_clicks(engine,level,camera,terrain,raw,
                                [(i,0) for i in range(1,params.get("turns",1)+params.get("late",0)+4)])
            turns=params.get("late",0)+int(params.get("signal_last",False))
            require(len(state["click_queries"])==turns*len(params["watch"]),
                    "unexpected number of click queries")
        else:
            state=execute(engine,level,camera,terrain,raw)
        with (folder/"first.log").open("rb") as stream:
            # Longer waits spread a small number of observations across
            # more updates. Stay within the initial 990 x 12 word budget.
            batch,updates=(360,32) if params.get("late",0)>3 else (990,12)
            event,frames=parse_frames(stream,"bw120",batch_limit=batch,frame_limit=updates)
        world=checked_slot(folder,"first","bw120",player="_T_e_s_t")
        save=snapshot("bw120",folder,engine,raw,"first")
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["highest_task"]==2+params["workers"]+params.get("siblings",0)+bool(params.get("handoff")) and
                save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"],f"different exit state {number}")
        operations=compare(state,frames)
        if params.get("cycle"):
            compare_objects(world,state,params)
        results.append([number,operations,state["instructions"]])
    return dict(profile="bw120",case_operations_instructions=results)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--wake",action="store_true")
    print(json.dumps(verify(**vars(parser.parse_args()))))
