"""CI scale at one, with an explicit boundary at the unknown strength draw."""
import argparse
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.bookmark_probe import checked_slot
from tools.ci_alignment_probe import source
from tools.ci_prefix_probe import stack_events
from tools.placement105_probe import inspect
from tools.property_probe import bits,snapshot
from tools.start_events import parse_frames,require
from tools.world_probe import run


def saved_strength(world,cell,companion,units):
    """Read only after checking the matching shared layout and companion."""
    key=words(*cell)
    at=world.find(key)
    matches=[]
    while at>=0:
        if at>=17 and world[at-17:at-13]==words(105) and world[at+18:at+26]==key:
            matches.append(at)
        at=world.find(key,at+1)
    require(len(matches)==1,"missing or ambiguous shared placement")
    at=matches[0]
    require(world[at+154:at+158]==words(0) and world[at+166:at+170]==words(0xff01) and
            world[at+683:at+691]==key,"unexpected record extension or slot")
    pos=5211-(87-60-2*units)
    require(companion[pos:pos+12]==words(0,0,1),"unexpected actions or anchor")
    a=world[at+715:at+719]
    b=companion[pos+8+24:pos+8+28]
    require(a==b and len(a)==4 and math.isfinite(struct.unpack("<f",a)[0]),"different saved strengths")
    return struct.unpack("<I",a)[0]


def verify(engine,level,camera,terrain,observed):
    results=[]
    initial=None
    def execute(raw,status=0):
        return run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                   "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
    for number,variant in enumerate(("observe","scale","strength"),535):
        scaled=variant!="observe"
        strong=variant=="strength"
        folder=observed/f"sync{number}/ci"
        raw,count=source("negative",measure=variant)
        require(raw==(folder/"marker.chl").read_bytes(),"different authored control")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        save=snapshot("ci",folder,engine,raw,"first")
        world=checked_slot(folder,"first","ci",player="_T_e_s_t")

        # Use the exact input through the last supported host call. The
        # strength results below never initialize the simulation.
        stopped=execute(raw,3)
        pc=92 if strong else 90 if scaled else 86
        pair=[[1,18],[4,3]]*(2 if strong else 1)
        require(stopped["stop"]["reason"]=="companion_strength_draw_unverified" and
                stopped["sys_attempts"].pop()==[11,3,3,pc,18] and
                stopped["sys_stacks"].pop()==["stopped",pair,[]] and stopped["stack"]==pair and
                stopped["object_globals"]==[[1,3]] and stopped["placement105_property19"]==[[3,bits(-.7)]] and
                stopped.get("placement105_property8",[])==([[3,bits(1.)]] if scaled else []),
                "different strength boundary or live scale")
        before=stack_events(stopped)
        at=12 if scaled else 9
        require(before=={**{k:v for k,v in frames.items() if k<11},11:frames[11][:at]},
                "different executed prefix")

        # Remove only the two independent strength statements in a separate
        # run. Compare its entire trace with those events omitted from Wine.
        projected,short_count=source("negative",measure=variant,with_strength=False)
        state=execute(projected)
        expected=stack_events(state)
        require(save["ticks"]==event["updates"]==23 and not save["tasks"] and
                save["highest_task"]==5 and save["state_roundtrip"] and save["program_prefix_matched"] and
                save["instructions"]==state["instructions"]+count-short_count and
                state["completed"] and state["object_globals"]==[[1,3]] and
                state["placement105_cells"]==stopped["placement105_cells"],"different exit state")
        tick=expected[11]
        require(tick[at:at+3]==[("POP",3),("POP",8),("PUSH",bits(1. if scaled else .25),2)],
                "wrong scale readback")
        observed_word=frames[11][at+2][1]
        if initial is None:
            initial=observed_word
        require(observed_word==initial,"initial strength changed between matched controls")
        final=bits(1.) if strong else initial
        def read(value):
            return [("POP",3),("POP",18),("PUSH",value,2)]
        write=[("POP",bits(1.)),("POP",3),("POP",18)] if strong else []
        expected[11]=tick[:at]+read(initial)+write+tick[at:at+3]+read(final)+tick[at+3:]
        require(expected==frames,"different independent measurements or companion activity")

        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            info=inspect(engine,level,terrain,path,state["placement105_cells"],shared=True)
        require(info["record_variants"]==[0,6] and info["property19_bits"]==[0,bits(-.7)] and
                info["property8_bits"]==[bits(.2),bits(.25)] and info["record_indices"]==[0,1] and
                info["subtypes"]==[12,16] and len(set(info["saved_ids"]))==2 and
                info["placement_positions"]==state["placement105_positions"] and
                not info["executed"] and not info["world_loaded"],"different closed shared placement")
        slot=folder/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20"
        for index,kind in enumerate(info["subtypes"]):
            with (slot/f"SavedCreature{index}").open("rb") as stream:
                companion=stream.read(6007)
            proc=subprocess.run([engine,"inspect-companion","ci","--placed-settings"],input=companion,
                                stdout=subprocess.PIPE,timeout=5,check=True)
            data=json.loads(proc.stdout)
            require(data["placed_subtype"]==kind and data["tattoo_one_enabled"]==1 and
                    data["property8_bits"]==info["property8_bits"][index] and
                    (data["property19_bits"]==bits(-.7) if index else "property19_bits" not in data),
                    "different indexed companion")
            if index:
                saved=saved_strength(world,state["placement105_cells"][index],companion,data["placed_name_units"])
                require(saved==final,"strength read differs from closed copies")
        results.append([number,sum(map(len,before.values())),sum(map(len,frames.values())),save["instructions"]])
    return dict(profile="ci",case_prefix_observed_operations_saved_instructions=results,
                initial_strength_draw_verified=False,full_replay=False,reload_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
