"""Exercise BW 036/037 gait and terminal migration on disposable local slots."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.check_live_session import client, journal, require


def walk(play,at,end):
    while at<end:
        n=min(64,end-at)
        result=play("step",at,n)
        at+=n
        require(result["state"]["turns"]==at,"short walk")
    return result


def verify(old,new,world):
    voices=world/"audio/speech"
    extra=(voices/"7-59.wav").is_file()
    last=326 if extra else (308 if (voices/"7-60.wav").is_file() else 304)
    reason={304:"speech_binding_required",308:"speech_variant",326:"resident_rate"}[last]
    with tempfile.TemporaryDirectory(prefix="Walk ") as name:
        slot=Path(name).resolve()/"test.bwslot"
        previous=slot.with_suffix(".bwslot.previous")
        op=("open","bw120",510,world,slot)
        def run(play):
            play(*op)
            walk(play,0,301)
            mid=play("save")
            walk(play,301,last)
            return mid,play("save")
        with client(old) as play:
            earlier,prior=run(play)
            st=prior["state"]
            require(st["ended"] and st["stop"]==reason and st["resident_routes"][0][2]==427,
                    "expected an earlier walk code")
        raw=slot.read_bytes()
        first=previous.read_bytes()
        with client(new) as play:
            updated=play(*op)
            st=updated["state"]
            require(updated.get("upgraded") and updated["dirty"] and not prior.get("upgraded") and
                    st["turns"]==last and st["inputs"]==prior["state"]["inputs"] and
                    slot.read_bytes()==raw and previous.read_bytes()==first,"lost an earlier generation")
            require(next(a for a in st["resident_routes"] if a[1]==55)[2]==383 and
                    st["ended"]!=extra and (extra or st["stop"]==reason),"wrong fast walk")
            if extra:
                require(st["resident_routes"][0]==[326,53,384,0,0,1] and st["tick"]==327,
                        "first listener did not move")
            one=play("previous")
            require(one["state"]["turns"]==301 and one["state"]["resident_routes"][0][2]==383 and
                    one["state"]["inputs"]==earlier["state"]["inputs"] and play("load")==updated,
                    "the earlier moving generation could not reopen")
            before=play("save")
            require(previous.read_bytes()==raw and not before.get("upgraded") and not before["dirty"],
                    "earlier terminal was not preserved")
        current=slot.read_bytes()
        rows=raw.splitlines(keepends=True)
        other=current.splitlines(keepends=True)
        require(rows[:299]==other[:299] and all(x!=y for x,y in zip(rows[299:],other[299:],strict=True)),
                "unexpected digest change boundary")
        with client(new) as play:
            require(play(*op)==before,"reopening a migrated slot changed the state")
            for index in (298,299,301,last):
                changed=rows[:-1]
                changed[index]=(other[index] if index in (299,301) else
                                rows[index].split()[0]+b" "+b"0"*64+b"\n")
                slot.write_bytes(journal(b"".join(changed)))
                play(*op,error="Replay diverged.")
                require(play("state")==before,"invalid import replaced the active session")
            slot.write_bytes(current)
            require(play("previous")==updated,"could not recover previous generation")
        with client(old) as play:
            require(play("restore",*op[1:])==dict(prior,dirty=True),"rollback failed")
        result=dict(through=last,upgraded=st["turns"],rejected=4,rollback=True)
        with client(new) as play:
            clean=Path(name).resolve()/"other.bwslot"
            play(*op[:-1],clean)
            walk(play,0,last)
            play("save")
            require(clean.read_bytes()==current,"continuous and migrated journals differ")
            if extra:
                walk(play,last,342)
                mid=play("save")
                routes=mid["state"]["resident_routes"]
                require([r[:3] for r in routes]==[[326,53,384],[341,54,383],[299,55,383]],
                        "different listener actions")
                later=walk(play,342,351)
                require(play("load")==mid and walk(play,342,351)==later,"continuation after both departures changed")
                result["routes"]=later["state"]["resident_routes"]
                result["resumed"]=342
                result["models"]=sum("rig" in x for x in mid["residents"])
        with client(new) as play:
            require(play(*op[:-1],clean)==(mid if extra else before),"restart changed the saved walk")
            if extra:
                require(walk(play,342,351)==later,"restart changed a later position")
        return result


def shore(old,new,world):
    """Reopen 038's last frame before SYS24. Compare a cold restart at sea."""
    with tempfile.TemporaryDirectory(prefix="Shore ") as name:
        root=Path(name).resolve()
        slot=root/"last.bwslot"
        previous=slot.with_suffix(".bwslot.previous")
        op=("open","bw120",510,world,slot)
        with client(old) as play:
            play(*op)
            walk(play,0,342)
            mid=play("save")
            walk(play,342,372)
            prior=play("save")
            s=prior["state"]
            require(s["pc"]==45705 and s["stop"]=="unbound_sys" and s["operand"]==24 and
                    s["turns"]==372 and s["whales"][0]["elapsed"]==21 and
                    "shore_camera" not in s,"old client did not stop at the shore")
        raw=slot.read_bytes()
        earlier=previous.read_bytes()
        with client(new) as play:
            updated=play(*op)
            s=updated["state"]
            boy,=[p for p in updated["residents"] if p["id"]==55]
            require(updated.get("upgraded") and updated["dirty"] and not s["ended"] and
                    s["inputs"]==prior["state"]["inputs"] and s["tick"]==373 and s["turns"]==372 and
                    s["shore_camera"]==[372,1] and s["resident_animations"][-1][2:]==[55,390,4294967295]
                    and not boy["moving"] and boy["position"][1]==0 and s["resident_routes"][-1][-1]==73,
                    "wrong swim or camera after migration")
            require(slot.read_bytes()==raw and previous.read_bytes()==earlier,
                    "automatic replay modified a slot")
            require(play("previous")["hash"]==mid["hash"] and play("load")==updated,
                    "earlier walk was lost")
            rows=raw.splitlines(keepends=True)
            for idx in (342,371,372):
                damaged=rows[:-1]
                damaged[idx]=rows[idx].split()[0]+b" "+b"0"*64+b"\n"
                slot.write_bytes(journal(b"".join(damaged)))
                play(*op,error="Replay diverged.")
                require(play("state")==updated,"invalid migration affected active state")
            slot.write_bytes(raw)
            saved=play("save")
            require(not saved.get("upgraded") and saved["hash"]==updated["hash"] and
                    previous.read_bytes()==raw and slot.read_bytes().splitlines()[:372]==raw.splitlines()[:372],
                    "terminal upgrade changed prior steps")
        with client(old) as play:
            require(play("restore",*op[1:])==dict(prior,dirty=True),"old client rollback failed")
        with client(new) as play:
            require(play(*op)==saved and play("previous")==updated and play("load")==saved,
                    "migrated journal changed on restart")
            cut=walk(play,372,382)
            require(cut["state"]["shore_camera"]==[372,2] and
                    cut["state"]["camera_durations_ms"]==[3000,5000],"focus did not start")
            floating=play("save")
            end=walk(play,382,401)
            require(end["state"]["pc"]==45781 and end["state"]["stop"]=="speech_binding_required" and
                    end["state"]["shore_camera"]==[372,3],"missing second whale")
        with client(new) as play:
            require(play(*op)==floating and walk(play,382,401)==end,"camera changed after restart")
            clean=root/"fresh.bwslot"
            play(*op[:-1],clean)
            walk(play,0,382)
            play("save")
            require(slot.read_bytes()==clean.read_bytes(),"continuous camera journal differs")
        return dict(through=372,upgraded=372,rejected=3,rollback=True,resumed=382,end=401,
                    clips=bool(saved.get("clips")),models=sum("rig" in p for p in saved["residents"]))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shore",action="store_true",help="migrate a 038 four-line slot before the shore placement")
    for key in ("old","new","world"):
        parser.add_argument(key,type=Path)
    args=vars(parser.parse_args())
    check=shore if args.pop("shore") else verify
    print(json.dumps(check(**args)))
