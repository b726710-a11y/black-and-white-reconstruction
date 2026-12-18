"""Resume the former camera and speed stops across clean launches."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.check_live_session import client, journal, require


def run(old,new,world,speed=False):
    turn,pc,operand,reason=(299,45524,22,"resident_rate") if speed else (274,45494,278,"unbound_sys")
    midturn=301 if speed else 287
    expected=[55,274,299 if speed else 0]
    with tempfile.TemporaryDirectory(prefix="Camera BW ") as tmp:
        slot=Path(tmp).resolve()/"walk.bwslot"
        op=("open","bw120",510,world,slot)
        with client(old) as play:
            play(*op)
            for tick in range(0,256,64):
                play("step",tick,64)
            play("step",256,turn-256)
            prior=play("save")
            s=prior["state"]
            require(s["turns"]==turn and s["pc"]==pc and s["operand"]==operand and
                    s["ended"] and s["stop"]==reason,"expected an earlier stop")
        data=slot.read_bytes()
        with client(new) as play:
            upgraded=play(*op)
            s=upgraded["state"]
            require(upgraded.get("upgraded") and upgraded["dirty"] and not s["ended"] and
                    slot.read_bytes()==data and s["camera_follow"]==expected and s["turns"]==turn,
                    "did not validate the former terminal")
            if speed:
                require(s["resident_routes"][0][:3]==[299,55,383] and s["resident_routes"][0][-1]==1 and
                        s["camera_durations_ms"]==[40000,20000],"missing redirected walk or camera")
            rows=data.splitlines(keepends=True)
            rows[-2]=rows[-2].split()[0]+b" "+b"0"*64+b"\n"
            slot.write_bytes(journal(b"".join(rows[:-1])))
            play(*op,error="Replay diverged.")
            require(play("state")==upgraded,"invalid replay modified the active scene")
            slot.write_bytes(data)
            for tick in range(turn,midturn):
                play("mix",tick,0,tick*729%100000,0)
            mid=play("save")
            require(mid["state"]["camera_follow"]==expected and not mid["dirty"] and
                    not mid.get("upgraded") and slot.with_suffix(".bwslot.previous").read_bytes()==data,
                    "rollback generation was lost")
            next_frame=play("mix",midturn,0,69065,0)
            end=play("step",midturn+1,303-midturn)
        with client(new) as play:
            require(play(*op)==mid,"moving pose diverged after restart")
            other=play("mix",midturn,0,540,0)
            require(other["state"]["camera_pose"]!=next_frame["state"]["camera_pose"] and
                    other["residents"]==next_frame["residents"],"phase leaked into movement")
            require(play("load")==mid and play("mix",midturn,0,69065,0)==next_frame and
                    play("step",midturn+1,303-midturn)==end,"camera continuation diverged")
            s=end["state"]
            require(s["camera_follow"]==[55,274,299] and s["turns"]==304 and
                    s["pc"]==45605 and s["operand"]==340 and s["stop"]=="speech_binding_required",
                    "unexpected reset boundary")
        with client(old) as play:
            require(play("restore",*op[1:])==dict(prior,dirty=True),"failed to roll back")
        return {"upgrade":turn,"resume":midturn,"rollback":True,"phase_changes_pose":True,
                "stop":{k:s[k] for k in ("pc","turns","instructions","reads","stop")}}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--speed",action="store_true",help="migrate the 035 stop before the redirected walk")
    for name in ("old","new","world"):
        parser.add_argument(name,type=Path)
    print(json.dumps(run(**vars(parser.parse_args()))))
