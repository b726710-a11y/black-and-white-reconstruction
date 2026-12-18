"""Compare 028 and 030 on private clocks and disposable save generations."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.check_live_session import client, require
from tools.check_opening_upgrade import exercise


def verify(old, new, manual, timed, folder):
    require(not (manual/"bw120.camera").exists() and (timed/"bw120.camera").is_file(),
            "expected manual and camera worlds")
    args = ("open","bw120",510,manual,folder)
    with client(old) as play:
        play(*args)
        play("step", 0, 64)
        play("step", 64, 64)
        play("step", 128, 31)
        old_end = play("save")
        require(old_end["state"]["stop"]=="camera_move_order" and old_end["state"]["pc"]==45354,
                "expected the 028 end of the manual opening")
    old_slot, = folder.glob("bw120-*.bwslot")
    raw = old_slot.read_bytes()
    with client(new) as play:
        require(play(*args) == old_end, "manual 028 replay changed")
    args = ("open","bw120",510,timed,folder)
    poses, ends = [], []
    for phase in (0, 96321):
        destination = folder / ("flight"+str(phase))
        destination.mkdir()
        active = (*args[:-1], destination)
        with client(new) as play:
            opening = play(*active)
            require(opening["state"]["inputs"] != old_end["state"]["inputs"] and
                    opening["state"]["turns"]==0, "flight reused a manual slot")
            play("step",0,7)
            first = play("shot",7,0,0)["state"]
            require("camera_pose" in first, "first flight did not start")
            target = next(o for o in first["objects"] if o["selectable"] and o["interaction"])
            chosen = play("shot",8,target["id"],phase)["state"]
            require(chosen["last_pick"]==target["id"] and chosen["clears"]==1 and
                    chosen["camera_phase"]==phase, "selection lost its frame")
            play("step",9,64)
            play("step",73,64)
            play("step",137,21)
            before = play("save")
            redirected = play("shot",158,0,phase)
            require(redirected["state"]["turns"]==159 and len(redirected["state"]["resident_focus"])==4,
                    "the fourth resident focus did not follow the redirect")
            poses.append(redirected["state"]["camera_pose"])
        with client(new) as play:
            require(play(*active)==before and play("shot",158,0,phase)==redirected,
                    "the same phase did not reproduce the camera cut")
            saved = play("save")
            ends.append(saved["hash"])
        with client(new) as play:
            require(play(*active)==saved, "flight restart changed camera or selection")
            play("step",159,52)
            end = play("step",211,1)["state"]
            require(end["turns"]==212 and end["stop"]=="unbound_sys" and
                    end["script"]==185 and end["pc"]==45383 and end["operand"]==458 and end["clears"]==1,
                    "the resident stopped at a different command")
            terminal = play("save")
        with client(new) as play:
            require(play(*active)==terminal, "flight terminal did not reopen")
    require(poses[0] != poses[1] and ends[0] != ends[1] and old_slot.read_bytes()==raw,
            "two display inputs collapsed or the old save changed")
    ci = exercise(old,new,manual,folder,"ci",452,16,108451,"created_towns")
    return {"bw120":dict(manual_unchanged=True, pick_and_phase=True, resumed=159,
                         distinct_poses=True, hashes=ends, terminal_reopened=212), "ci":ci}


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    for name in ("old","current","manual","timed"):
        parser.add_argument(name,type=Path)
    with TemporaryDirectory(prefix="Camera 029 ") as root:
        opts = vars(parser.parse_args())
        print(json.dumps(verify(*(v.resolve(strict=True) for v in opts.values()),Path(root).resolve())))
