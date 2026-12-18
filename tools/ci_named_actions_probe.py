"""Verify the two named companion action orders against an empty control."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.bookmark_probe import checked_slot
from tools.ci_alignment_probe import source
from tools.ci_prefix_probe import stack_events
from tools.property_probe import bits,snapshot
from tools.start_events import parse_frames,require
from tools.world_probe import run

ORDER=(1,2,4,5,22)
CASES={537:(),549:ORDER,550:ORDER[::-1]}


def program(number):
    return source("negative",measure="strength",actions=CASES[number])


def compare_target(raw,units,keys):
    """Check the closed category membership and isolate the two changed regions."""
    shift=87-60-2*units
    pos=5211-shift
    anchor=pos+8+4*len(keys)
    require(len(raw)==5978-shift+4*len(keys) and
            raw[pos:anchor+4]==words(0,len(keys),*keys,1) and
            raw[anchor+24:anchor+28]==words(bits(1.)),"different target actions or strength")
    # Keep the observed category words opaque. Only their membership and
    # independence from insertion order are checked.
    start=4623-shift
    categories=raw[start:start+44*8]
    for i in range(44):
        a,b=categories[i*8:i*8+4],categories[i*8+4:i*8+8]
        require((a!=words(0))==(i in keys) and b==words(0),"different active categories")
    return raw[:start]+raw[start+44*8:pos]+raw[anchor:],categories


def verify(engine,level,camera,terrain,observed):
    baseline=first=target=categories=None
    results=[]
    for number,keys in CASES.items():
        folder=observed/f"sync{number}/ci"
        raw,_=program(number)
        require(raw==(folder/"marker.chl").read_bytes(),"different named action control")
        checked_slot(folder,"first","ci",player="_T_e_s_t")
        save=snapshot("ci",folder,engine,raw,"first")
        with (folder/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        require(event["closed"] and event["save_updates"]==event["exit_updates"]==[23] and
                save["ticks"]==event["updates"]==23 and not save["tasks"] and
                save["state_roundtrip"] and save["program_prefix_matched"] and save["highest_task"]==5 and
                save["instructions"]==179+6*len(keys),"unexpected control exit")

        # These shorter controls do not match the live opening clock. Keep
        # the uncalibrated getter pending rather than injecting a result.
        state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                  "--session=0000,dialogue,empty-player,no-import,waits,trace",status=3)
        pair=[[1,18],[4,3]]*2
        require(state["stop"]["reason"]=="companion_strength_draw_unverified" and
                state["sys_attempts"].pop()==[11,3,3,92,18] and
                state["sys_stacks"].pop()==["stopped",pair,[]] and state["stack"]==pair and
                "placement105_actions" not in state,"uncalibrated action request passed")
        require(stack_events(state)=={**{k:v for k,v in frames.items() if k<11},11:frames[11][:12]},
                "different prefix before the getter")
        if baseline is None:
            baseline=frames
            one=bits(1.)
            require(frames[11][15:24]==[("POP",one),("POP",3),("POP",18),
                    ("POP",3),("POP",8),("PUSH",one,2),("POP",3),("POP",18),("PUSH",one,2)],
                    "missing control write or unit reads")
        extra=[("POP",x) for k in keys for x in (bits(1.),1,k,1,3)]
        require(frames=={**baseline,11:baseline[11][:18]+extra+baseline[11][18:]},
                "unexpected receiver or operation order")
        slot=folder/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20"
        for index,kind in enumerate((12,16)):
            with (slot/f"SavedCreature{index}").open("rb") as stream:
                companion=stream.read(6007)
            data=json.loads(subprocess.run([engine,"inspect-companion","ci","--placed-settings"],
                            input=companion,stdout=subprocess.PIPE,timeout=4,check=True).stdout)
            require(data["placed_subtype"]==kind and not data["executed"] and not data["world_loaded"] and
                    data["action_lists"]==[[],list(keys) if index else []] and data["tattoo_one_enabled"]==1,
                    "different placed action list")
            if not index:
                if first is None:
                    first=companion
                require(first==companion,"first companion changed")
                continue
            require(data["property8_bits"]==bits(.25) and data["property19_bits"]==bits(-.7),
                    "saved scale or alignment changed")
            rest,table=compare_target(companion,data["placed_name_units"],keys)
            if target is None:
                target=rest
            require(rest==target,"unrelated companion fields changed")
            if keys:
                if categories is None:
                    categories=table
                require(categories==table,"different categories for the two request orders")
        results.append([number,sum(map(len,frames.values())),save["instructions"],list(keys)])
    return dict(profile="ci",case_operations_instructions_order=results,closed_companions=6,
                full_replay=False,reload_verified=False,behavior_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
