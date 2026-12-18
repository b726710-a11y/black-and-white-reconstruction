"""Independent two-line BW dialogue control with a timed wait after a status read."""
import struct
import argparse
import json
from pathlib import Path
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.landscape import prepare
from sdk.markers import words
from tools.check_level import level_bytes
from tools.check_live_session import client
from tools.check_world import editor, landscape
from tools.bookmark_probe import checked_slot
from tools.start_events import parse_frames
from tools.property_probe import snapshot
from tools.bw_wait_probe import program as nested
from tools.property_probe import bits
from tools.start_events import require


def program(profile,*,gap=57):
    require(profile=="bw120" and gap in (5,57),"unknown dialogue control")
    source,_=nested(profile,5,nested=True,guarded=True)
    count=struct.unpack_from("<I",source,12)[0]
    code=list(struct.iter_unpack("<5I",source[16:16+20*count]))
    tail=source[16+20*count:]
    start=max(i for i,row in enumerate(code) if row[0]==22)
    code=code[:-4]
    def emit(op,kind,value=0,mode=0):
        code.append((op,mode,kind,value,len(code)+1))
    def say(text):
        emit(2,6)
        emit(2,1,text)
        for _ in range(3):
            emit(2,3)
        emit(2,6)
        emit(5,0,340)
    def status(text):
        emit(2,6)
        emit(2,1,text)
        emit(5,0,458)
    def signal(value):
        emit(2,6,value)
        emit(5,0,445)
    say(4411)
    for i in range(gap):
        if i in (0,1,3):
            status(4411)
            emit(3,1)
        emit(25,1,0,1)
    again=len(code)
    status(4411)
    emit(11,1)
    emit(1,1,again)
    signal(0)
    say(4412)
    retry=len(code)
    emit(2,2,bits(4.0))
    emit(21,2)
    emit(1,1,retry)
    signal(1)
    status(4412)
    emit(3,1)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[start]=(22,0,1,len(code),start+1)
    emit(27,1)
    emit(0,0)
    return source[:12]+words(len(code))+b"".join(words(*row) for row in code)+tail,len(code)


def inputs(world):
    # Synthetic mono signed PCM16. No game files are used by the port here.
    (world/"audio/speech").mkdir(parents=True)
    (world/"bw120.camera").write_bytes(b"frame-us-v1\n")
    for number,frames in ((57,1024),(58,2048)):
        audio=bytes(2*frames)
        header=struct.pack("<4sI8sIHHIIHH4sI",b"RIFF",36+len(audio),b"WAVEfmt ",16,
                           1,1,22050,44100,2,16,b"data",len(audio))
        (world/f"audio/speech/7-{number}.wav").write_bytes(header+audio)


def verify(engine, live, observed):
    folder=observed/"sync542/bw120"
    raw,_=program("bw120")
    require((folder/"marker.chl").read_bytes()==raw,"different control program")
    checked_slot(folder,"first","bw120",player="_T_e_s_t")
    save=snapshot("bw120",folder,engine,raw,"first")
    with (folder/"first.log").open("rb") as stream:
        event,frames=parse_frames(stream,"bw120")
    require(save["ticks"]==event["updates"] and not save["tasks"] and
            save["state_roundtrip"] and save["program_prefix_matched"],"different exit state")
    with tempfile.TemporaryDirectory() as work:
        root=Path(work)
        world=root/"world"
        inputs(world)
        for ext,data in (("txt",level_bytes("bw120")), ("edt",editor("bw120")),
                         ("lnd",landscape()), ("bwmesh",prepare(None,"bw120")), ("chl",raw)):
            (world/("bw120."+ext)).write_bytes(data)
        with client(live) as play:
            play("open","bw120","auto",world,root/"temp.bwslot")
            for t in range(0,320,64):
                play("step",t,64)
            end=play("step",320,8)["state"]
    expected=[[229,3,4411,0],[230,3,4411,0],[232,3,4411,0],[286,3,4411,0],[326,3,4412,0]]
    require(end["ended"] and end["turns"]==328 and not end["stop"] and
            end["instructions"]==save["instructions"]==1123 and
            end["speech"]==[[229,3,4411,7,57],[286,3,4412,7,58]] and
            end["speech_checks"]==expected,"silent dialogue replay mismatch")
    pulse=lambda v:[("POP",v)]
    say=lambda text:pulse(0)*4+pulse(text)+pulse(0)
    check=lambda text:pulse(text)+pulse(0)+[("PUSH",0,6)]
    expected_frames={229:pulse(1)+say(4411)+check(4411),230:check(4411),232:check(4411),
                     286:check(4411)+pulse(0)+say(4412),326:pulse(1)+check(4412),327:pulse(0),328:pulse(0)}
    require({t:v for t,v in frames.items() if t>=229}==expected_frames,"different speech or timer order")
    return dict(case=542,instructions=end["instructions"],queries=len(expected),
                timing=[286,326],silent=True,physical_output=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","live","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
