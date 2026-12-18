"""Resume the BW shoreline dialogue in fresh disposable native slots."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.check_listener_upgrade import walk
from tools.check_live_session import client, journal, require


def position(t,issued,length):
    cursor=(t-issued)*2205+1
    return cursor if 0<cursor<=length else 0


def verify(binary,world):
    """Use a fixed display input and a nominal 22,050 Hz mono mixer."""
    with tempfile.TemporaryDirectory(prefix="Dialogue ") as tmp:
        slot=Path(tmp).resolve()/"saved.bwslot"
        previous=slot.with_suffix(".bwslot.previous")
        fresh=slot.parent/"continuous.bwslot"
        op=("open","bw120",510,world,slot)
        samples={i:((world/f"audio/speech/7-{i}.wav").stat().st_size-44)//2 for i in range(61,66)}
        require(samples=={63:86962,61:100479,62:71423,64:78898,65:73458},"expected verified BW speech samples")

        def advance(play,t):
            first=sum(position(t,issued,samples[clip]) for issued,clip in ((401,63),(474,61),(529,64),(565,65)))
            second=position(t,489,samples[62])
            reply=play("mix",t-1,0,32000,0 if t in (401,474,529,565) else first,0 if t==489 else second)
            state=reply["state"]
            require((state["turns"],state["voice_cursor"],state["extra_cursor"])==(t,first,second),
                    f"unexpected mixer at {t}")
            return reply

        def drive(play,start,end):
            for t in range(start+1,end+1):
                reply=advance(play,t)
            return reply

        with client(binary) as play:
            play(*op)
            walk(play,0,400)
            drive(play,400,410)
            first=play("save")
            require(first["state"]["speech"][-1]==[401,18,4417,7,63],"missing fifth line")
        with client(binary) as play:
            require(play(*op)==first,"fifth line lost on restart")
            play("mix",410,0,32000,86963,0,error="Invalid playback cursor.")
            play("mix",410,0,32000,1,0,error="Invalid playback cursor.")
            require(play("state")==first,"bad cursor advanced the camera")
            begin=drive(play,410,489)["state"]
            require((begin["voice_cursor"],begin["extra_cursor"])==(33076,1),"incorrect second entry point")
            drive(play,489,499)
            pair=play("save")
            s=pair["state"]
            require(s["speech_checks"][-1]==[474,18,4417,0] and
                    s["speech"][-2:]==[[474,18,4415,7,61],[489,18,4416,7,62]],
                    "wrong voice order or fifth query")
        original=slot.read_bytes()
        backup=previous.read_bytes()
        with client(binary) as play:
            require(play(*op)==pair,"lost the second simultaneous dialogue")
            require(play("previous")==dict(first,dirty=True) and play("load")==pair,"lost the earlier branch")
            for column in (2,3):
                rows=original.splitlines(keepends=True)
                payload,_,digest=rows[-2].partition(b" ")
                values=payload.split(b",")
                values[column]=str(int(values[column])+1).encode()
                rows[-2]=b",".join(values)+b" "+digest
                slot.write_bytes(journal(b"".join(rows[:-1])))
                try:
                    play(*op,error="Replay diverged.")
                    require(play("state")==pair and previous.read_bytes()==backup,"failed load damaged a generation")
                finally:
                    slot.write_bytes(original)
        with client(binary) as play:
            require(play(*op)==pair,"lost the two active cursors on restart")
            drive(play,499,554)
            eighth=play("save")
            require(eighth["state"]["speech_checks"][-1]==[554,18,4418,1],"premature end of dialogue")
        with client(binary) as play:
            require(play(*op)==eighth,"failed to resume eighth line")
            drive(play,554,575)
            ninth=play("save")
            require(ninth["state"]["speech"][-1]==[565,18,4419,7,65] and
                    abs(ninth["fade_opacity"]-.275)<.000001,"missing simultaneous fade and dialogue")
        with client(binary) as play:
            require(play(*op)==ninth,"failed to resume ninth line")
            drive(play,575,606)
            final=play("save")
            end=final["state"]
            require((end["turns"],end["pc"],end["operand"],end["stop"])==(606,46056,203,"unbound_sys")
                    and final["fade_opacity"]==1 and not end["voice_cursor"],"incorrect final dialogue state")
        with client(binary) as play:
            play(*op[:-1],fresh)
            walk(play,0,400)
            drive(play,400,499)
            require(play("save")==pair and fresh.read_bytes()==original,"uninterrupted journal differs")
            drive(play,499,606)
            require(play("save")==final and fresh.read_bytes()==slot.read_bytes(),"different final journal")
        return dict(first=[410,first["state"]["voice_cursor"]],dual=[499,s["voice_cursor"],s["extra_cursor"]],
                    eighth=[554,eighth["state"]["voice_cursor"]],ninth=[575,ninth["state"]["voice_cursor"]],
                    through=end["turns"],pc=end["pc"],instructions=end["instructions"],
                    bad_commands=2,bad_slots=2,continuous=True,previous=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary",type=Path)
    parser.add_argument("world",type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
