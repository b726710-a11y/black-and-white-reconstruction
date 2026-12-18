"""Cross the former camera-dialogue stop using only a fully verified terminal digest."""
from pathlib import Path
import argparse
import json
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.check_live_session import client, require, journal


def run(old, new, world):
    results=[]
    for selected in (False,True):
        with tempfile.TemporaryDirectory(prefix="Speaker ") as tmp:
            directory=Path(tmp).resolve()
            op=("open","bw120",510,world,directory)
            with client(old) as play:
                play(*op)
                state=play("step",0,8)["state"]
                target=next(o["id"] for o in state["objects"] if o["interaction"] and o["selectable"])
                play("mix",8,target if selected else 0,23000,0)
                for t in (9,73,137):
                    play("step",t,64)
                play("step",201,50)
                earlier=play("save")
                play("mix",251,0,41000,0)
                terminal=play("save")
                require(terminal["state"]["stop"]=="detail_mode_unverified","expected 031 terminal")
            slot,=directory.glob("*.bwslot")
            backup=slot.with_name(slot.name+".previous")
            raw=slot.read_bytes()
            prior=backup.read_bytes()
            with client(new) as play:
                restored=play(*op)
                state=restored["state"]
                require(restored.get("upgraded") and restored["dirty"] and not state["ended"] and
                        state["turns"]==252 and state["resident_animations"][-1]==[252,18,55,407,1]
                        and state["detail_modes"][-2:]==[[252,55,8,0],[252,55,9,1]],"lost speaker")
                require(slot.read_bytes()==raw and backup.read_bytes()==prior,"load changed disk")
                require(play("previous")==dict(earlier,dirty=True),"previous generation changed")
                require(play("load")==restored,"alternate reload failed")
                rows=raw.splitlines(keepends=True)
                bad=rows[-2].split()[0]+b" "+b"0"*64+b"\n"
                for variant,message in ((rows[:-2]+[bad],"Replay diverged."),
                                        (rows[:-2]+[b"0"+rows[-2]],"Invalid number."),
                                        (rows[:-1]+[bad],"Replay diverged.")):
                    slot.write_bytes(journal(b"".join(variant)))
                    play(*op,error=message)
                    require(play("state")==restored,"invalid digest changed the current session")
                slot.write_bytes(raw)
                play("step",252,52)
                end=play("save")
                state=end["state"]
                require(state["turns"]==304 and len(state["resident_played"])==35 and
                        state["resident_played"][-1]==[267,18,55,407,1] and state["pc"]==45605 and
                        state["stop"]=="speech_binding_required" and state["operand"]==340 and
                        state["camera_follow"]==[55,274,299] and
                        not end.get("upgraded"),"wrong motion boundary")
                require(backup.read_bytes()==raw,"previous terminal missing after save")
            with client(new) as play:
                require(play(*op)==end and play("previous")==restored,"upgraded slot failed after restart")
            with client(old) as play:
                require(play("restore",*op[1:])==dict(terminal,dirty=True),"031 rollback failed")
            results.append({k:state[k] for k in ("pc","instructions","reads","turns","clears","stop")})
    return dict(cases=results,legacy_hash=True,rollback=True,malformed_rejected=6)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("old","new","world"):
        parser.add_argument(name,type=Path)
    print(json.dumps(run(**vars(parser.parse_args()))))
