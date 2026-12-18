"""Check elapsed BW script animation status on two stationary listeners."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.check_live_session import client
from tools.property_probe import snapshot
from tools.start_events import parse_frames
from tools.check_level import level_bytes
from tools.check_world import editor, landscape
from sdk.landscape import prepare
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require

def program(profile, *, hold=0, repeat=1, ordered=(1,2,3), samples=68, guard=False, speaker=False,
            replacement=None,post_wait=None,second_wait=None,half_wait=False,short_wait=False,
            reply=None):
    require(profile=="bw120","BW control")
    require(0<=hold<=156 and 1<=samples<=123 and repeat in (1,2) and ordered in ((1,2,3),(1,2)),
            "invalid resident control")
    require(replacement is None or (not guard and not speaker and ordered==(1,2)
            and replacement in (-1,1)),"invalid replacement control")
    require(post_wait is None or (speaker and guard and post_wait in (0,2)),"invalid wait control")
    require(second_wait is None or (post_wait,second_wait) in ((0,2),(2,0)),"invalid wait pair")
    require(not half_wait or second_wait==0,"missing prior wait")
    require(not short_wait or half_wait,"missing half-second wait")
    require(reply is None or (reply in ("poll","guard") and short_wait and hold==156
            and repeat==1),"invalid listener reply control")
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append(words(op,mode,kind,value,len(code)+1))
    def advance():
        emit(25,1,0,1)
    def wait(delay,seconds,signal,*,listen=False):
        for _ in range(delay):
            advance()
        retry=len(code)
        emit(2,2,bits(seconds))
        emit(21,2)
        emit(1,1,retry)
        if listen:
            animation(1,207,1)
        emit(2,6,signal)
        emit(5,0,445)
    def animation(index,clip,loops):
        emit(2,2,index,1)
        emit(2,4,index,1)
        emit(2,1,clip)
        emit(2,2,bits(abs(loops)))
        if loops<0:
            emit(7,2)
        emit(23,1)
        emit(5,0,20)
        emit(2,1,200)
        emit(5,0,17)
    def played(index,*,until_done=False):
        retry=len(code)
        emit(2,2,index,1)
        emit(5,0,64)
        if until_done:
            emit(1,1,retry)
        else:
            emit(3,6)
    def mode(value, enabled):
        emit(2,6,enabled)
        emit(2,1,value)
        emit(2,2,3,1)
        emit(5,0,349)
    emit(22,1)
    advance()
    for i,subtype in enumerate((49,53,52)):
        emit(2,1,4)
        emit(2,1,subtype)
        for v in (540.25+15*i,17.5,650.75):
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,27)
        emit(3,2,i+1,1)
    if speaker:
        emit(2,6,1)
        emit(2,2,3,1)
        emit(5,0,290)
    advance()
    if speaker:
        mode(7,1)
    for _ in range(hold):
        advance()
    animation(3,418,2)
    animation(1,224,repeat)
    animation(2,223,repeat)
    if speaker:
        for _ in range(35):
            advance()
        animation(3,229,1)
        for _ in range(58):
            advance()
        mode(8,0)
        mode(9,1)
        animation(3,407,1)
        if guard:
            played(3,until_done=True)
            mode(8,1)
            if post_wait is not None:
                animation(1,224,1)
                animation(2,223,1)
                animation(1,393,-1)
                animation(2,392,-1)
                emit(2,6,0)
                emit(5,0,445)
                wait(post_wait,.7,1)
                if second_wait is not None:
                    wait(second_wait,2.5,0)
                    if half_wait:
                        wait(0,.5,1)
                        if short_wait and reply is None:
                            wait(0,.4,0)
        else:
            for tick in range(samples):
                if tick:
                    advance()
                played(3)
    elif guard:
        for _ in range(35):
            advance()
        animation(3,229,1)
        played(1,until_done=True)
        emit(2,6,1)
        emit(5,0,445)
    else:
        if replacement is not None:
            animation(1,393,replacement)
            animation(2,392,replacement)
        for tick in range(samples):
            if tick:
                advance()
            if tick==35 and replacement is None:
                animation(3,229,1)
            for index in ordered:
                played(index)
    if reply is not None:
        # 210 starts at the half-second wake. Only the other listener
        # (subtype 49) is polled after the subsequent 0.4 second wait.
        animation(2,210,2)
        wait(0,.4,0,listen=True)
        if reply=="guard":
            played(1,until_done=True)
            emit(2,6,1)
            emit(5,0,445)
        else:
            for tick in range(96):
                if tick:
                    advance()
                played(1)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=words(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    head=b"LHVM"+words(7,3)+b"a\0b\0c\0"+words(len(code))
    table=words(1,1,1)+b"WaitForAction\0check.txt\0"+words(1,3,0,0,0,1,0)
    return head+b"".join(code)+table,len(code)+1


CASES = {539:{}, 540:dict(hold=7,repeat=2,samples=123), 541:dict(hold=156,guard=True)}


def run(program_path, root, source, *, extended=False):
    world = root/"world"
    world.mkdir(exist_ok=True)
    for ext,data in (("txt",level_bytes("bw120")), ("edt",editor("bw120")),
                     ("lnd",landscape()), ("bwmesh",prepare(None,"bw120")), ("chl",source)):
        (world/("bw120."+ext)).write_bytes(data)
    with client(program_path) as play:
        play("open","bw120","auto",world,root/"temp.bwslot")
        # Only the 96-read reply control continues past turn 384.
        for tick in range(0,448 if extended else 384,64):
            state=play("step",tick,64)["state"]
            if state["ended"]:
                return state
        raise ValueError("control overran its turn limit")


def verify(engine, live, observed):
    reports=[]
    for number,options in CASES.items():
        folder=observed/f"sync{number}"/"bw120"
        raw,_=program("bw120",**options)
        require(raw==(folder/"marker.chl").read_bytes(),"different control program")
        checked_slot(folder,"first","bw120",player="_T_e_s_t")
        save=snapshot("bw120",folder,engine,raw,"first")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"bw120",frame_limit=146,batch_limit=64)
        require(save["ticks"]==event["updates"] and not save["tasks"] and
                save["state_roundtrip"] and save["program_prefix_matched"],"different exit state")
        guard=bool(options.get("guard"))
        # The third resident changes clips mid-cycle. Its timing remains
        # unverified. For 539/540 remove only its independent three-op reads.
        projected,_=program("bw120",ordered=(1,2),**options)
        with tempfile.TemporaryDirectory() as work:
            state=run(live,Path(work),projected)
        start=3+options.get("hold",0)
        ticks=range(194,213) if guard else range(start,start+options.get("samples",68))
        expected=[]
        for t in ticks:
            pushes=[v for op,v,*tag in frames[t] if op=="PUSH" and tag==[6]]
            require(len(pushes)==(1 if guard else 3),"wrong number of PLAYED returns")
            for idx,value in enumerate(pushes[:2]):
                expected.append([t,1,idx+1,224-idx,value])
        omitted=0 if guard else 3*len(ticks)
        require(not state["stop"] and state["resident_played"]==expected and
                state["instructions"]+omitted==save["instructions"],"different status or instruction count")
        reports.append(dict(case=number,compared=len(expected),omitted_instructions=omitted,
                            exit_instructions=save["instructions"],last_read=expected[-1][0]))
    return reports


def verify_speaker(engine,live,observed):
    from tools.resident_probe import program as create
    result=[]
    targets=((3,1),(1,1),(2,1))
    for number in (543,547,548):
        guarded=number==548
        if number==543:
            raw,_=create("bw120",detail=targets,detail_modes=((1,7,0),(0,8,2),(1,9,0),(1,8,2)))
        else:
            raw,_=program("bw120",speaker=True,samples=123,hold=156 if guarded else 0,guard=guarded)
        folder=observed/f"sync{number}"/"bw120"
        require(raw==(folder/"marker.chl").read_bytes(),"different speaker program")
        checked_slot(folder,"first","bw120",player="_T_e_s_t")
        save=snapshot("bw120",folder,engine,raw,"first")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"bw120",frame_limit=146,batch_limit=80)
        with tempfile.TemporaryDirectory() as work:
            state=run(live,Path(work),raw)
        require(save["ticks"]==event["updates"] and not save["tasks"] and event["closed"] and
                save["state_roundtrip"] and save["program_prefix_matched"] and not state["stop"] and
                state["instructions"]==save["instructions"],"different speaker exit")
        changes=state["detail_modes"]
        start=252 if guarded else 96
        if number==543:
            require(changes==[[3,3,7,1],[5,3,8,0],[5,3,9,1],[7,3,8,1]],"wrong display modes")
        else:
            require(changes==[[3,3,7,1],[start,3,8,0],[start,3,9,1]]+
                    ([[267,3,8,1]] if guarded else []),"wrong speaker request order")
        for turn,subject,mode,flag in changes:
            expected=[("POP",x) for x in (subject,mode,flag)]
            if number==543:
                expected += [("POP",3),("POP",8),("PUSH",bits(.7),2)]
            operations=frames[turn]
            require(any(operations[i:i+len(expected)]==expected for i in range(len(operations))),
                    "missing detail arguments or changed scale")
        reads=[]
        if number!=543:
            for tick in range(start,268 if guarded else 219):
                values=[v for op,v,*tag in frames[tick] if op=="PUSH" and tag==[6]]
                require(values==[int(tick-start>=15)],"different original speaker timing")
                reads.append([tick,1,3,407,values[0]])
            require(reads==state["resident_played"],"different speaker status sequence")
        result.append(dict(case=number,changes=len(changes),instructions=save["instructions"],
                           compared=len(reads),first_positive=next((r[0] for r in reads if r[-1]),None)))
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--speaker",action="store_true")
    for name in ("engine","live","observed"):
        parser.add_argument(name,type=Path)
    args=vars(parser.parse_args())
    check=verify_speaker if args.pop("speaker") else verify
    print(json.dumps(check(**args)))
