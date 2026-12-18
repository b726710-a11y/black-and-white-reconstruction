"""Compare a CI scalar worker after two separate full process restarts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.property_probe import bits,snapshot
from tools.random_probe import program,WIDE,OTHER
from tools.start_events import parse_frames,require
from tools.world_probe import run


def verify(engine,level,observed,gaps):
    final=[]
    counts=[]
    ticks=[]
    for number,intervals in enumerate((WIDE,OTHER),186):
        folder=observed/f"sync{number}"/"ci"
        raw,_=program(intervals[:6],62)
        saves=[]
        for label in ("first","second"):
            with (folder/(label+".log")).open("rb") as stream:
                event,frames=parse_frames(stream,"ci",resume=label=="second")
            data=checked_slot(folder,label,"ci",player="_T_e_s_t")
            if label=="first":
                first_world=data
            save=snapshot("ci",folder,engine,raw,label)
            before=saves[0]["ticks"] if saves else 0
            require(save["ticks"]==event["updates"]+before and save["state_roundtrip"] and
                    save["program_prefix_matched"] and save["highest_task"]==1,
                    "invalid exit or mismatched clock")
            saves.append(save)
        first,last=saves
        require(first["ticks"]==42 and len(first["tasks"])==1 and not last["tasks"],
                "unexpected saved worker")
        with tempfile.TemporaryDirectory(prefix="draw-restore-") as work:
            world,script=(Path(work)/name for name in ("lume test.sav","stare reluată.sav"))
            world.write_bytes(first_world)
            with (folder/"first.sav").open("rb") as source:
                payload=source.read((16<<20)+1)
            require(len(payload)<=16<<20 and sha256(payload).hexdigest()==
                    (folder/"first.sha256").read_text("ascii"),"script changed after inspection")
            script.write_bytes(payload)
            state=run(engine,"ci",raw,"resume-draws",level,world,script,gaps)
            require(world.read_bytes()==first_world and script.read_bytes()==payload,"edited slot")
        task=first["tasks"][0]
        require(state["snapshot_ticks"]==state["draw_restore_ticks"]==state["draw_session_ticks"]==first["ticks"]
                and state["task"]==task["id"] and state["saved_pc"]==task["pc"]
                and state["snapshot_instructions"]==first["instructions"]
                and state["instructions"]==last["instructions"]-first["instructions"]==1052
                and state["handler_steps"]==state["script_updates"]==state["draw_rows_used"]==21
                and not state["clock_advanced"] and not state["scheduler_advanced"],
                "different initial cursor, continuation or scope")
        actual={}
        for tick,low,high,result in state["random_draws"]:
            actual.setdefault(tick,[]).extend([("POP",bits(float(high))),("POP",bits(float(low))),
                                               ("PUSH",bits(float(result)),2)])
        require(actual==frames and list(actual)==list(range(1,22)) and len(state["random_draws"])==126,
                "different post-restart input, result, order or update")
        counts.append(state["instructions"])
        ticks.append([first["ticks"],last["ticks"]])
        final.append(state["random_state"])
    require(final[0]==final[1],"different state at the end of the script")
    return dict(profile="ci",instructions=counts,original_ticks=ticks,calibration=126,
                independent_draws=126,host_advances_supplied=True,world_loaded=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","observed","gaps"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
