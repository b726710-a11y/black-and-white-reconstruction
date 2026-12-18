"""Independent short host controls for visibility of camera bookmarks."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import autorun,words
from tools.start_events import require


def program(profile, sequence):
    require(profile=="bw120" and len(sequence) in (0,2) and all(v in (14,15) for v in sequence),
            "unsupported bookmark control")
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append(words(op,mode,kind,value,len(code)+1))
    def query():
        for key in (14,15):
            emit(2,1,key)
            emit(5,0,327)
            emit(3,1)
    emit(22,1)
    emit(25,1,0,1)
    query()
    for setting in sequence:
        emit(2,1,setting)
        emit(5,0,326)
        query()
        emit(25,1,0,1)
        query()
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=words(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    return autorun(7,b"".join(code)),len(code)+len(sequence)


def checked_slot(folder,label,profile="bw120",*,player="_M_e_a_s_u_r_e"):
    """Check the script and world from the very same exit slot."""
    from sdk.profile import world_header
    slot=folder/(label+"-tree")
    if profile=="ci":
        slot/="CreatureIsle"
    require(player in ("_M_e_a_s_u_r_e","_T_e_s_t"),"unknown lab profile")
    slot=slot/"Profiles"/player/"Saved Games/20"
    def read(name,budget):
        with (slot/name).open("rb") as stream:
            raw=stream.read(budget+1)
        require(0<len(raw)<=budget,"bad slot file length")
        return raw
    raw=read("20.sav",16<<20)
    world_header(profile,20,read("SaveGame.inf",260),raw)
    with (folder/(label+".sha256")).open("rb") as stream:
        require(sha256(read("Script_20.sav",16<<20)).hexdigest().encode()==stream.read(65),
                "different script companion")
    return raw


def verify(engine,level,editor,terrain,observed):
    from tools.property_probe import snapshot
    from tools.start_events import parse_frames,parse
    from tools.world_probe import run
    profile="bw120"
    def scene(data,*args):
        return run(engine,profile,data,"probe-scene","auto",level,editor,terrain,*args,
                   "--session=0000,dialogue")
    query=[("POP",14),("PUSH",1,6),("POP",15),("PUSH",1,6)]
    reader,_=program(profile,())
    cases=[]
    for order in ((14,15),(15,14)):
        folder=observed/("bm%d-%d"%order)/profile
        data,count=program(profile,order)
        visible=int(order[-1]==14)
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,profile)
        require(frames=={2:query+[("POP",order[0])]+query,
                         3:query+[("POP",order[1])]+query,4:query},"different host operations")
        with (folder/"second.log").open("rb") as stream:
            after=parse(stream,profile,resume=True)
        require(after["closed"] and after["resumed"] and after["_identity"]==event["_identity"] and
                after["exit_updates"]==after["save_updates"]==[after["updates"]],"invalid cold restart")
        native=scene(data)
        require(native["bookmark_commands"]==list(order) and native["instructions"]==count==44
                and native["bookmark_queries"]==[14,15]*5 and native["bookmark_visible"]==visible
                and native["bookmark_results"]==[row[1] for rows in frames.values()
                                                  for row in rows if row[0]=="PUSH"],
                "different reader result")
        total=0
        for label,trace in (("first",event),("second",after)):
            state=snapshot(profile,folder,engine,data,label)
            total+=trace["updates"]
            require(state["profile"]==profile and state["program_prefix_matched"] and
                    state["state_roundtrip"] and not state["tasks"] and state["highest_task"]==1 and
                    state["instructions"]==count and state["ticks"]==total,"unmatched saved state")
            raw=checked_slot(folder,label)
            require(raw[-181:-177]==words(visible),"unexpected visibility in saved world")
            with tempfile.TemporaryDirectory() as work:
                copy=Path(work)/"scene.sav"
                copy.write_bytes(raw)
                seen=scene(reader,copy)
                require(seen["restored_bookmark_visible"]==seen["bookmark_visible"]==visible
                        and not seen["bookmark_commands"] and seen["bookmark_results"]==[1,1]
                        and copy.read_bytes()==raw,"world read differs or changed the input")
        cases.append(dict(order=order,visible=visible,queries=10,instructions=count,
                          first_ticks=event["updates"],resumed_ticks=total))
    return dict(profile=profile,host="Wine",native="probe-scene",cases=cases,world_loaded=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","editor","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
