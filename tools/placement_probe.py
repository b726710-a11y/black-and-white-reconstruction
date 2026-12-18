"""Isolated generated CHL 8 creation and position probes for local references."""
import argparse
import json
import subprocess
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require


def samples(variant):
    entries=[(634.25+10.042*i,32.25+i*1.375,734.125+3.99*i) for i in range(11)]
    if variant==4:
        return [(x,(0.,128.,170.)[i%3],z) for i,(x,y,z) in enumerate(entries)]
    if not variant:
        return entries[:1]
    if variant==2:
        return [(x+169.09,y+80,z+97.7) for x,y,z in entries[::-1]]
    return entries


def program(variant,entries=None):
    require(variant in range(5),"unknown variant")
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def read():
        emit(2,7,bits(55.),2)
        emit(5,0,249)
        emit(3,1)
        emit(2,7,bits(55.),2)
        emit(5,0,20)
        for _ in range(3):
            emit(3,3)
        emit(2,1,25)
        emit(2,7,bits(55.),2)
        emit(5,0,18)
        emit(3,2)
    emit(22,1)
    emit(25,1,0,2)
    for i,coords in enumerate(samples(variant) if entries is None else entries):
        if variant==2 and i%3==2:
            emit(25,1,0,2)
        emit(2,2)
        emit(2,7,bits(55.))
        emit(32,7,0,2)
        emit(3,1)
        emit(2,1,8)
        emit(2,1,7)
        for value in coords:
            emit(2,2,bits(value))
            emit(23,3)
        emit(5,0,24)
        emit(33,2,0,2)
        if variant!=3:
            read()
    if not variant:
        emit(25,1,0,2)
        read()
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    pads=[f"pad{i}\0".encode() for i in range(54)]
    data=b"LHVM"+words(8,len(pads))+b"".join(pads)+words(len(code))+b"".join(code)
    data+=words(1,1,1)+b"Measure\0probe.txt\0"+words(1,len(pads),1)+b"item\0"+words(0,0,1,0)
    data+=words(0)+bytes(4096)+words(len(pads)+1,2,0)+b"Null variable\0"
    data+=b"".join(words(2,0)+name for name in pads)
    return data,len(code)


def coordinate_file(cells):
    return "".join(f"{x}\t{z}\n" for x,z in cells).encode("ascii")


def verify(engine,level,camera,terrain,observed):
    from tools.bookmark_probe import checked_slot
    from tools.start_events import parse_frames,parse
    from tools.property_probe import snapshot
    from tools.world_probe import run
    changes=commands=readbacks=restarts=matched=0
    baseline=None
    for variant in range(5):
        folder=observed/f"point{121+variant}"/"ci"
        data,n=program(variant)
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci",batch_limit=256)
        save=snapshot("ci",folder,engine,data,"first")
        require(event["updates"]==save["ticks"] and not save["tasks"] and
                save["instructions"]==n+len(frames)-1 and save["highest_task"]==1,
                "unexpected exit state")
        streams={t:iter(entries) for t,entries in frames.items()}
        def take(tick,*values):
            for word in values:
                require(next(streams[tick],None)==("POP",word),"operand or release differs")
        def result(tick,kind):
            entry=next(streams[tick],None)
            require(entry and entry[0]=="PUSH" and entry[2]==kind,"wrong result type")
            return entry[1]
        transitions=[]
        positions=[]
        def read(tick,handle):
            take(tick,handle)
            require(result(tick,6)==1,"invalid handle")
            take(tick,handle)
            coords=[result(tick,3) for _ in range(3)]
            take(tick,handle,25)
            require(result(tick,2)==coords[0],"X property mismatch")
            positions.append(coords)
        old=0
        for i,(x,y,z) in enumerate(samples(variant)):
            tick=2+((i+1)//3 if variant==2 else 0)
            take(tick,bits(z),bits(y),bits(x),7,8)
            handle=result(tick,4)
            take(tick,handle)
            if old:
                take(tick,old)
            transitions.append([old,handle])
            if variant!=3:
                read(tick,handle)
            old=handle
        if not variant:
            tick+=1
            read(tick,old)
        take(tick,old)
        transitions.append([old,0])
        require(list(frames)==list(range(2,tick+1)) and
                all(next(stream,None) is None for stream in streams.values()),"extra stack events")
        state=run(engine,"ci",data,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits")
        require(state["completed"] and state["instructions"]==save["instructions"] and
                state["placement_changes"]==transitions and
                state["position_words"]==[v for p in positions for v in p] and
                state["x_words"]==[p[0] for p in positions] and
                state.get("valid_reads",[])==[1]*len(positions),"different native result")
        if positions:
            require(state["placement_positions"]==positions[:len(transitions)-1],"different origin")
        if variant==1:
            baseline=state["placement_positions"]
        if variant==4:
            require(state["placement_positions"]==baseline,"input Y altered ground position")
        changes+=len(transitions)
        commands+=len(transitions)-1
        readbacks+=len(positions)
        for phase in (("first","second") if variant in (2,3) else ("first",)):
            if phase=="second":
                with (folder/"second.log").open("rb") as stream:
                    later=parse(stream,"ci",resume=True)
                after=snapshot("ci",folder,engine,data,phase)
                require(later["resumed"] and later["closed"] and event["_identity"]==later["_identity"] and
                        later["save_updates"]==later["exit_updates"]==[later["updates"]] and
                        after["ticks"]==save["ticks"]+later["updates"] and
                        not after["tasks"] and after["instructions"]==save["instructions"],
                        "restart or replay mismatch")
                restarts+=1
            original=checked_slot(folder,phase,"ci")
            path=next((folder/(phase+"-tree")).rglob("20.sav"))
            output=subprocess.run([engine,"inspect-placements","ci",level,terrain,path],
                                  input=coordinate_file(state["placement_cells"]),
                                  timeout=8,stdout=subprocess.PIPE,check=True)
            with path.open("rb") as stream:
                require(stream.read(len(original)+1)==original,"world input changed")
            require(json.loads(output.stdout)=={"profile":"ci","executed":False,"world_loaded":False,
                    "placement_positions":state["placement_positions"]},"wrong saved position")
            matched+=len(state["placement_cells"])
    return dict(profile="ci",controls=variant+1,validity=readbacks,x_readbacks=readbacks,
                position_readbacks=readbacks,local_changes=changes,commands=commands,
                cold_restarts=restarts,matched_records=matched,world_loaded=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
