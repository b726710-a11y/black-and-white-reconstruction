"""Exercise BW-PLAY-3 -> 4 with separate slots and controlled mixer inputs."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.check_live_session import client, require, journal


def run(old, new, camera, voiced):
    with tempfile.TemporaryDirectory(prefix="Dialogue ") as tmp:
        folder=Path(tmp).resolve()
        prior=("open","bw120",510,camera,folder)
        with client(old) as play:
            play(*prior)
            for i in (0,64,128):
                play("step",i,64)
            play("step",192,20)
            previous=play("save")
            require(previous["state"]["pc"]==45383,"expected previous boundary")
        earlier,=folder.glob("*.bwslot")
        raw=earlier.read_bytes()
        with client(new) as play:
            require(play(*prior)==previous,"previous camera slot diverged")
        report={}
        for delay in (0,3):
            branch=folder/str(delay)
            branch.mkdir()
            args=("open","bw120",510,voiced,branch)
            with client(new) as play:
                start=play(*args)["state"]
                require(start["inputs"]!=previous["state"]["inputs"] and start["turns"]==0 and
                        start["voice_cursor"]==0,"did not isolate voice mode")
                play("step",0,8)
                obj=next(o["id"] for o in play("state")["state"]["objects"]
                         if o["interaction"] and o["selectable"])
                play("mix",8,obj if delay else 0,2718,0)
                play("step",9,64)
                play("step",73,64)
                first=play("step",137,18)["state"]
                require(first["speech"]==[[155,18,4411,7,57]] and first["voice_cursor"]==1,
                        "first speech did not start")
                for t in range(155,174):
                    play("mix",t,0,98123,(t-154)*1000)
                partial=play("save")
            slot,=branch.glob("*.bwslot")
            prefix=slot.read_bytes()
            require(prefix.startswith(b"BW-PLAY-4 ") and partial["state"]["voice_cursor"]==19000,
                    "missing playback checkpoint")
            with client(new) as play:
                require(play(*args)==partial,"speech offset changed on restart")
                head,*rows,footer=prefix.splitlines(keepends=True)
                rows[-1]=rows[-1].replace(b",19000 ",b",19001 ")
                slot.write_bytes(journal(head+b"".join(rows)))
                play(*args,error="Replay diverged.")
                require(play("state")==partial,"failed replay replaced live state")
                slot.write_bytes(prefix)
                for t in range(174,211+delay):
                    row=play("mix",t,0,91000,(t-154)*1000)["state"]
                require(len(row["speech"])==1 and len(row.get("speech_checks",[]))==delay,
                        "second line started while the first was playing")
                next_line=play("mix",211+delay,0,0,0)["state"]
                require(next_line["speech_checks"]==[[t,18,4411,int(t<212+delay)]
                        for t in range(212,213+delay)] and next_line["voice_cursor"]==1 and
                        next_line["speech"][-1]==[212+delay,18,4412,7,58],"different mixer guard")
                play("mix",212+delay,0,93852,2000)
                play("step",213+delay,39)
                require(play("state")["state"]["resident_animations"][-1]==[252+delay,18,55,407,1],
                        "missing speaker gesture after the second line")
                play("step",252+delay,52)
                terminal=play("save")
                end=terminal["state"]
                require(end["turns"]==304+delay and end["stop"]=="speech_binding_required" and
                        end["camera_follow"]==[55,274+delay,299+delay] and
                        end["pc"]==45605 and end["operand"]==340 and end["clears"]==int(bool(delay)) and
                        len(end["resident_animations"])==12 and len(end["speech"])==2 and
                        end["voice_cursor"]==0,"different post-dialogue boundary")
            with client(new) as play:
                require(play(*args)==terminal and play("previous")==dict(partial,dirty=True),
                        "could not reload both generations")
            require(end["resident_animations"][-1]==[304+delay,18,54,210,2] and
                    end["speech_checks"][-1]==[304+delay,18,4412,0],"wrong second speech read")
            report[str(delay)]={k:end[k] for k in ("pc","script","turns","instructions","reads",
                                                  "clears","stop","operand","speech","speech_checks")}
        require(earlier.read_bytes()==raw,"camera slot changed")
        return dict(legacy_unchanged=True,offset=19000,changed_input_rejected=True,cases=report)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("old","new","camera","voiced"):
        parser.add_argument(name,type=Path)
    print(json.dumps(run(*(p.resolve(strict=True) for p in vars(parser.parse_args()).values()))))
