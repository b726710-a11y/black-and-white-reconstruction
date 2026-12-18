"""Migrate fully verified BW/CI terminal slots, preserving rollback through the launcher."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.check_live_session import client, journal, require


def execute(play,op,ci,delay,piers=False):
    play(*op)
    if ci:
        for tick in range(15+piers):
            play("frame",tick,0)
        earlier=play("save")
        play("frame",15+piers,0)
    else:
        state=play("step",0,8)["state"]
        pick=next(o["id"] for o in state["objects"] if o["interaction"] and o["selectable"])
        play("mix",8,pick if delay else 0,2718,0)
        for t in (9,73):
            play("step",t,64)
        play("step",137,18)
        if delay:
            for t in range(155,211+delay):
                play("mix",t,0,35000,1000*(t-154))
        else:
            play("step",155,56)
        play("step",211+delay,55)
        earlier=play("save")
        play("mix",266+delay,0,49000,0)
    return earlier,play("save")


def check_placement(state, actions, *, pair=False):
    rows=state["ci_offset_placements"]
    require(len(rows)==(2 if pair else 1) and (rows[0]["id"],rows[0]["type"],rows[0]["subtype"],rows[0]["mask"])==
            (246,8,7,240) and len(rows[0]["position"])==3 and
            all(abs(a-b)<.0001 for a,b in zip(rows[0]["position"],(706.81897,48.9099998,1300.47217)))
            and state["ci_site_actions"]==actions, "the first lantern or a worker check changed")
    if pair:
        require((rows[1]["id"],rows[1]["type"],rows[1]["subtype"],rows[1]["mask"])==(249,8,7,240)
                and len(rows[1]["position"])==3 and all(abs(a-b)<.0001 for a,b in
                zip(rows[1]["position"],(706.81897,48.9099998,1283.47229))),"the second lantern changed")


def one(old,new,world,folder,ci,delay,*,peer=False,link=False,home=False,guard=False,relative=False,piers=False,abode=False,watch=False,site=False,workers=False):
    op=("open","ci" if ci else "bw120",452 if ci else 510,world,folder)
    with client(old) as play:
        earlier,terminal=execute(play,op,ci,delay,piers or abode or watch or site or workers)
        prior=terminal["state"]
        stop=(108477,"placed_action_context") if ci else (45438,"resident_rate_timing")
        if peer:
            stop=(108581,"unsupported_operation")
            require(prior["instructions"]==5547 and prior["operand"]==1 and
                    [v["id"] for v in prior["companions"] if v["role"]=="placed"]==[108,110],
                    "expected two prior placements")
        if link:
            stop=(108627,"unbound_sys")
            require(prior["instructions"]==5593 and prior["operand"]==473 and
                    prior["companions"][-1]["id"]==112 and
                    all("linked_to" not in v for v in prior["companions"]),"expected an unlinked peer")
        if home:
            stop=(108631,"unbound_sys")
            require(prior["instructions"]==5597 and prior["operand"]==216 and
                    prior["companions"][-1]["linked_to"]==110 and
                    "home_position" not in prior["companions"][-1],"expected a peer without a home")
        if guard:
            stop=(108639,"handler_context")
            require(prior["instructions"]==5605 and prior["operand"]==109413 and
                    prior["companions"][-1]["script_release_requested"],"expected a released peer")
        if relative:
            stop=(48665,"loop_context")
            require(prior["instructions"]==5698 and prior["script"]==166 and
                    prior["task"]==29 and "feature" not in prior,"expected a suspended relative")
        if piers:
            stop=(3416,"reference_index")
            require(prior["instructions"]==5878 and prior["script"]==23 and prior["task"]==5 and
                    prior["turns"]==17 and prior["feature"]["id"]==220 and "ci_piers" not in prior,
                    "expected the unassigned pier reference")
        if abode:
            stop=(109413,"handler_context")
            require(prior["instructions"]==6099 and prior["script"]==313 and prior["task"]==12 and
                    prior["turns"]==17 and len(prior["ci_piers"])==6 and "created_abodes" not in prior,
                    "expected the suspended CI handler")
        if watch:
            stop=(102300,"handler_context")
            require(prior["instructions"]==6398 and prior["script"]==302 and prior["task"]==36 and
                    prior["turns"]==17 and len(prior["linked_abodes"])==10 and prior["operand"]==102465,
                    "expected the suspended building handler")
        if workers:
            stop=(102230,"handler_context")
            require(prior["instructions"]==6607 and prior["script"]==301 and prior["task"]==39 and
                    prior["turns"]==17 and prior["operand"]==102279 and len(prior["ci_site_actions"])==2,
                    "expected the suspended site observer")
        if site:
            stop=(105229,"watch_action_required")
            require(prior["instructions"]==6494 and prior["script"]==309 and prior["task"]==37 and
                    prior["turns"]==17 and prior["operand"]==72 and "ci_site_actions" not in prior,
                    "expected the suspended worker action")
        require(prior["ended"] and (prior["pc"],prior["stop"])==stop,"expected the old stop")
    slot,=folder.glob("*.bwslot")
    backup=slot.with_name(slot.name+".previous")
    raw=slot.read_bytes()
    prefix=backup.read_bytes()
    with client(new) as play:
        opened=play(*op)
        state=opened["state"]
        require(opened.get("upgraded") and opened["dirty"] and opened["hash"]!=terminal["hash"]
                and state["turns"]==prior["turns"] and state["inputs"]==prior["inputs"],"lost terminal")
        if ci:
            named,=[v for v in state["companions"] if v["role"]=="named"]
            placed=[v for v in state["companions"] if v["role"]=="placed"]
            require(named["strength"]==1 and named["action_ids"]==[1,2,4,5,22] and
                    [v["id"] for v in placed]==[108,110,112] and [v["name_id"] for v in placed]==[5033,5035,5036] and
                    all(v["action_lists"]==[[0],[21,22]] for v in placed) and
                    placed[2]["action_weight"]==10 and abs(placed[2]["property20"]-.3)<1e-7 and
                    abs(placed[2]["script_scale"]-.2)<1e-7 and abs(placed[2]["strength"]-.228255898)<1e-7 and
                    [(v["id"],v["linked_to"]) for v in placed if "linked_to" in v]==[(112,110)] and
                    placed[2]["distance_from_home"]==350 and placed[2]["script_release_requested"] and
                    placed[2]["home_position"]!=placed[2]["position"],
                    "changed action receiver")
            if piers or abode or watch or site or workers:
                house,=state["created_abodes"]
                require(house["town_id"]==11 and house["town_handle"]==217 and house["id"]==232 and
                        house["xz"]==state["created_towns"][1]["xz"] and abs(house["health"]-.3)<.00001,
                        "house lost its town")
                require([s["id"] for s in state["linked_abodes"]]==list(range(233,243)) and
                        all(s["town_id"]==10 and s["town_handle"]==216 for s in state["linked_abodes"]),
                        "town lost a transferred building")
                actions=[dict(actor=108,action=248,target=232,started=17,completed=False)]
                if "position" in house:
                    actions.append(dict(actor=110,action=75,target=110,started=17,completed=False))
                    actions.append(dict(actor=212,action=163,target=232,started=17))
                    expected=(22184,70,6708,0,"")
                else:
                    expected=(105318,309,6589,20,"watch_foundation_required")
                require(state["ended"]==("position" not in house) and state["turns"]==17 and state["ci_site_actions"]==actions and
                        tuple(state[k] for k in ("pc","script","instructions","operand","stop"))==expected and
                        [s["id"] for s in state["ci_piers"]]==list(range(223,229)) and
                        [s["id"] for s in state["ci_buildings"]]==[229,18,4,19,230] and
                        [s["id"] for s in state["ci_buildings"] if s["no_burn_damage"]]==[4],
                        "expected the two protection sequences")
            else:
                require(state["pc"]==22184 and state["turns"]==16 and state["instructions"]==5844 and
                        not state["ended"] and state["tick"]==17 and state["script"]==70,
                        "unexpected end of the relative check")
            feature=state["feature"]
            require(feature["id"]==220 and feature["subtype"]==95 and feature["offset"]==-3 and
                    abs(feature["position"][1]-45.91)<.0001 and abs(feature["scale"]-.8)<1e-6 and
                    abs(feature["angle"]+1.57079633)<1e-6 and feature["indestructible"] and
                    feature["fireproof"],"feature identity or position changed")
        else:
            person,=[x for x in opened["residents"] if x["subtype"]==52]
            require(person["moving"] and person["restarted_at"]==267+delay==state["turns"] and
                    state["tick"]==state["turns"]+1 and person["walk"][2]==1966 and
                    all(x<0 for x in person["walk"][:2]) and
                    not state["ended"] and state["resident_routes"][0][:3]==[267+delay,55,379] and
                    state["resident_routes"][0][-1]==1 and state["clears"]==int(bool(delay)),
                    "wrong motion after upgrade")
        require(slot.read_bytes()==raw and backup.read_bytes()==prefix,"load modified a slot")
        require(play("previous")==dict(earlier,dirty=True) and play("load")==opened,"lost sibling")
        rows=raw.splitlines(keepends=True)
        for index in (-2,-3):
            data=rows[:-1]
            data[index+1]=rows[index].split()[0]+b" "+b"0"*64+b"\n"
            slot.write_bytes(journal(b"".join(data)))
            play(*op,error="Replay diverged.")
            require(play("state")==opened,"failed load replaced session")
        slot.write_bytes(raw)
        saved=play("save")
        require(not saved.get("upgraded") and not saved["dirty"] and backup.read_bytes()==raw and
                saved["hash"]==opened["hash"] and saved["state"]==state,"lost previous terminal")
    with client(new) as play:
        require(play(*op)==saved,"restart diverged")
        if workers:
            later=play("frame",17,0)
            boundary=later["state"]
            checked=actions[:2]+[dict(actions[2],completed=False)]
            require(boundary["turns"]==18 and not boundary["ended"] and
                    (boundary["instructions"],boundary["script"],boundary["pc"],boundary["stop"])==
                    (7071,70,22184,""),
                    "lost site orders after restart")
            check_placement(boundary,checked)
        if ci and not (piers or abode or watch or site or workers):
            later=play("frame",16,0)["state"]
            require(later["turns"]==17 and later["feature"]==feature,"lost feature after restart")
        if not ci:
            later=play("step",state["turns"],7)
            route=later["state"]["resident_routes"][0]
            require(route==state["resident_routes"][0][:-1]+[8] and not later["state"]["ended"] and
                    later["state"]["camera_follow"]==[55,274+delay,0] and later["residents"][-1]["walk"][2]==8*1966,
                    "second walk did not continue")
        require(play("previous")==opened,"previous generation diverged")
        if workers:
            require(play("frame",17,0)==dict(later,upgraded=True),"restored site diverged")
        if not ci:
            require(play("step",state["turns"],7)==dict(later,upgraded=True),"restored route diverged")
    with client(old) as play:
        require(play("restore",*op[1:])==dict(terminal,dirty=True),"rollback failed")
    return {k:state[k] for k in ("pc","instructions","reads","turns","clears","stop","operand")}


def retry_site(old,new,world,folder):
    """Stay on turn 18 when the old journal ends inside a worker's wait."""
    op=("open","ci",452,world,folder)
    with client(old) as play:
        play(*op)
        for tick in range(17):
            play("frame",tick,0)
        earlier=play("save")
        play("frame",17,0)
        terminal=play("save")
    prior=terminal["state"]
    require((prior["pc"],prior["instructions"],prior["stop"])==(105000,6860,"abode_wait_order")
            and prior["turns"]==18 and len(prior["ci_site_actions"])==3
            and "completed" not in prior["ci_site_actions"][2],"expected the 043 site wait")
    actions=prior["ci_site_actions"][:2]+[dict(prior["ci_site_actions"][2],completed=False)]
    slot,=folder.glob("*.bwslot")
    backup=slot.with_suffix(".bwslot.previous")
    raw,prefix=slot.read_bytes(),backup.read_bytes()
    with client(new) as play:
        opened=play(*op)
        state=opened["state"]
        require(opened.get("upgraded") and opened["dirty"] and opened["hash"]!=terminal["hash"]
                and state["inputs"]==prior["inputs"] and state["turns"]==18
                and (state["pc"],state["script"],state["instructions"],state["stop"])==
                (22184,70,7071,"") and not state["ended"],
                "expected the next handler after three checks")
        check_placement(state,actions)
        require(slot.read_bytes()==raw and backup.read_bytes()==prefix,"open changed a generation")
        require(play("previous")==dict(earlier,dirty=True) and
                play("frame",17,0)["hash"]==opened["hash"] and play("load")==opened,
                "seventeenth turn did not reproduce the same check")
        for index in (-1,-2):
            rows=raw.splitlines(keepends=True)[:-1]
            rows[index]=rows[index].split()[0]+b" "+b"0"*64+b"\n"
            slot.write_bytes(journal(b"".join(rows)))
            play(*op,error="Replay diverged.")
            require(play("state")==opened and backup.read_bytes()==prefix,"broken row affected state")
        slot.write_bytes(raw)
        saved=play("save")
        require(not saved.get("upgraded") and not saved["dirty"] and saved["state"]==state and
                saved["hash"]==opened["hash"] and backup.read_bytes()==raw,"missing site rollback")
    with client(new) as play:
        require(play(*op)==saved,"lost worker state on restart")
        following=play("frame",18,0)["state"]
        require((following["turns"],following["instructions"],following["pc"],
                 following["stop"])==(19,7426,22184,""),"unexpected second placement")
        check_placement(following,actions,pair=True)
        last=play("frame",19,0)["state"]
        require((last["turns"],last["instructions"],last["script"],last["pc"],
                 last["stop"])==(20,7471,313,109413,"handler_context"),"unexpected following task")
        check_placement(last,actions,pair=True)
        require(play("previous")==opened and play("frame",18,0)["state"]==following,
                "previous generation lost the lantern")
    with tempfile.TemporaryDirectory() as isolated:
        args=(*op[:-1],Path(isolated))
        with client(new) as play:
            play(*args)
            for step in range(19):
                play("frame",step,0)
            pair=play("save")
            require(pair["state"]==following,"pair save differed")
        with client(new) as play:
            require(play(*args)==pair and play("frame",19,0)["state"]==last,
                    "lost the second lantern on restart")
    with client(old) as play:
        require(play("restore",*op[1:])==dict(terminal,dirty=True),"failed site rollback")
    return dict(cases={"ci":{k:state[k] for k in ("pc","instructions","turns","stop","operand")}},
                rollback=True,malformed_rejected=2)


def run(old,new,world,peer=False,link=False,home=False,guard=False,relative=False,piers=False,abode=False,watch=False,site=False,workers=False,retry=False):
    if retry:
        with tempfile.TemporaryDirectory(prefix="Șantier ") as directory:
            return retry_site(old,new,world,Path(directory).resolve())
    results={}
    for ci,delay in ([(True,0)] if peer or link or home or guard or relative or piers or abode or watch or site or workers else [(True,0),(False,0),(False,3)]):
        with tempfile.TemporaryDirectory(prefix="Scenă ") as tmp:
            results["ci" if ci else f"bw120+{delay}"]=one(old,new,world,Path(tmp).resolve(),ci,delay,peer=peer,link=link,home=home,guard=guard,relative=relative,piers=piers,abode=abode,watch=watch,site=site,workers=workers)
    return dict(cases=results,rollback=True,malformed_rejected=2*len(results))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--peer",action="store_true",help="migrate the 033 CI stop on the third creature")
    group.add_argument("--link",action="store_true",help="migrate the 034 CI stop before the creature link")
    group.add_argument("--home",action="store_true",help="migrate the 035 CI stop before setting the home")
    group.add_argument("--guard",action="store_true",help="migrate the 036 CI stop before registering the second handler")
    group.add_argument("--relative",action="store_true",help="migrate the 037 CI stop on the first relative check")
    group.add_argument("--piers",action="store_true",help="migrate the 038 CI stop before the six piers")
    group.add_argument("--abode",action="store_true",help="migrate the 039 CI stop before the new building")
    group.add_argument("--watch",action="store_true",help="migrate the 040 CI building handler")
    group.add_argument("--workers",action="store_true",help="migrate the 042 site with measured foundation")
    group.add_argument("--retry",action="store_true",help="migrate the 043 retry with measured foundation")
    group.add_argument("--site",action="store_true",help="migrate the 041 first worker action")
    for name in ("old","new","world"):
        parser.add_argument(name,type=Path)
    print(json.dumps(run(**vars(parser.parse_args()))))
