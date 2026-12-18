"""Check both private terrain ZIPs using the kit's play CLI and live engine, without rendering."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inventory(folder):
    return {path.relative_to(folder).as_posix(): digest(path) for path in folder.rglob("*") if path.is_file()}


BEACON = 1 << 30


def verify(kit, reference, world, bw120, ci, expected_bw=None):
    sys.path.insert(0, str(kit))
    from sdk import landscape, packages, play, play_client, terrain
    from tools.check_live_session import client, require
    from tools.check_play_mod import check_surface, f32
    binary = kit / "Linux/live"
    build = json.loads((kit / "build.json").read_bytes())["Linux"]
    require(digest(binary) == build["live"] and (kit / "sdk/play_client.py").samefile(play_client.__file__),
            "expected the specified Linux SDK and executable")
    before = inventory(world)
    expected_files = inventory(expected_bw) if expected_bw else None
    sources = {path: digest(path) for path in (reference, bw120, ci)}
    report = dict(revision=build["revision"], live=build["live"], source_files=len(before),
                  rendered=False, entry="sdk.play_client.main -> Linux/live", profiles={})
    # One fresh player for both islands and both variants, no real home or saves.
    with tempfile.TemporaryDirectory(prefix="Mod check ") as tmp, patch.dict(
            os.environ, HOME=tmp, XDG_CACHE_HOME=tmp, XDG_DATA_HOME=tmp, XDG_CONFIG_HOME=tmp):
        player = "Probă teren"
        slots = play_client.player_slot(player)
        require(slots.is_relative_to(Path(tmp)), "player not isolated")
        saved_files = {}
        for profile, entry, start, package in (("bw120", 510, 8, bw120), ("ci", 452, 7, ci)):
            bw = profile == "bw120"
            camera = "bw120.camera" in before
            display = "ci.display.ms" in before
            timing = not display and set(play.CI_TIMING) <= set(before)
            near = all(p + ".near.png" in before for p in ("bw120", "ci"))
            # For uncalibrated CI the eighth turn requires an external random state.
            # Keep both generations before that boundary and replay the stop separately.
            uncalibrated = not bw and "ci.opening.tsv" not in before
            if uncalibrated:
                start = 6
            require(packages.validate(package)["profiles"] == [profile], "expected an edition-specific ZIP")
            heights, collect, beacon = landscape.resolve_session(profile, [package])
            if heights:
                x, z = min(heights)
                require(set(heights) == {(x+i,z+j) for i in (0,10) for j in (0,10)} and
                        len(set(heights.values())) == 1, "expected a flat 2x2 terrain mod")
            else:
                require(bw and beacon is not None, "expected a terrain edit or BW beacon")
            active = {}
            rows = []
            for modded, resume in ((False, False), (True, False), (False, True), (True, True)):
                argv = ["sdk.play_client", str(world), "--archive", str(reference),
                        "--profile", profile, "--player", player]
                if modded:
                    argv += ["--mod", str(package)]
                    if resume:
                        for enabled, flag in ((camera, "--bw-camera"), (display, "--ci-display"),
                                              (timing, "--ci-timing"), (near, "--near")):
                            if enabled:
                                argv.append(flag)

                # Intercept just the renderer launch. Use the actual prepared directory and
                # the actual player path while the CLI still owns its transient import.
                def headless(command, cwd):
                    export, sep, verb, prepared, saves, chosen = command
                    require(export == kit/"Linux/session.x86_64" and cwd == export.parent and
                            (sep, verb, saves, chosen) == ("--", "--play", slots, profile),
                            "unexpected client handoff")
                    require((prepared != world) == modded, "wrong world selection")
                    observed = inventory(prepared)
                    objective = collect if modded else 0
                    point = beacon if modded else None
                    next_pick = BEACON if point is not None else 0
                    extra = {"bw120.objective"} if objective else set()
                    if point is not None:
                        extra.add("bw120.beacon")
                        require((prepared / "bw120.beacon").read_bytes() ==
                                f"BW-BEACON-1\t{point[0]}\t{point[1]}\n".encode("ascii"), "wrong beacon")
                    if bw and modded and expected_files is not None:
                        require(observed == expected_files, "BW import differs from the expected world")
                    require(before.keys() | extra == observed.keys(), "unexpected file added or removed")
                    if objective:
                        require((prepared / "bw120.objective").read_bytes() ==
                                f"BW-GOAL-1\tcollect\t{objective}\n".encode("ascii"), "wrong objective")
                    diff = {p for p in before if before[p] != observed[p]}
                    terrain_changed = modded and bool(heights)
                    expected = {profile+".lnd", profile+".bwmesh"} if terrain_changed else set()
                    if terrain_changed and near:
                        expected.add(profile+".near.sha256")
                    require(expected <= diff <= expected | ({profile+".near.png"} if terrain_changed and near else set()),
                            f"unexpected changed inputs: {sorted(diff)}")
                    with client(binary) as send:
                        opened = send("open", profile, entry, prepared, saves)
                        state = opened["state"]
                        slot = saves / (profile + "-" + state["inputs"] + ".bwslot")
                        previous = slot.with_suffix(".bwslot.previous")

                        def advance(turn, pick=0):
                            if bw and camera:
                                return send("shot", turn, pick, (turn*31019+7401) % 100000)
                            if not bw and display:
                                return send("frame", turn, (turn*31+7) % 100)
                            return send("pick", turn, pick) if pick else send("step", turn, 1)

                        if not resume:
                            require(not slot.exists() and not previous.exists() and state["turns"] == 0,
                                    "reused a different branch's save")
                            for turn in range(start):
                                advance(turn)
                            first = send("save")
                            first_bytes = slot.read_bytes()
                            sample = advance(start) if uncalibrated else first
                            matches = [o for o in sample["state"]["objects"]
                                       if (o["type"], o["subtype"]) == ((8,5) if bw else (48,2))
                                       and (not bw or o["selectable"] and o["interaction"])
                                       and (not heights or tuple(int(v//10)*10 for v in o["position"][::2]) == (x,z))]
                            require(len(matches) == 1 if heights else matches, "missing or ambiguous live target")
                            target = matches[0]
                            if terrain_changed:
                                base = active[False][3]
                                altitude = heights[x,z]
                                check_surface(prepared, state, heights, altitude)
                                a, y, b = target["position"]
                                require(target == dict(base, position=[a, y, b]) and y != base["position"][1] and
                                        f32(y) == f32(altitude * f32(0.67)), "object did not follow edited terrain")
                            current = sample if uncalibrated else advance(start, target["id"] if bw else 0)
                            saved = send("save")
                            require(saved == dict(current, dirty=False) and saved["state"]["turns"] == start+1
                                    and not saved["state"]["ended"] and previous.read_bytes() == first_bytes,
                                    "failed to save two distinct generations")
                            if bw:
                                require(saved["state"]["last_pick"] == target["id"] and
                                        saved["state"]["clears"] == first["state"]["clears"]+1, "pick ignored")
                            continuation = advance(start+1, next_pick)
                            expected_stop = "random_state_required" if uncalibrated else ""
                            require(continuation["state"]["turns"] == start+2 and
                                    continuation["state"]["stop"] == expected_stop, "unexpected continuation")
                            active[modded] = first, saved, continuation, target
                            saved_files[slot] = slot.read_bytes()
                            saved_files[previous] = first_bytes
                        else:
                            first, saved, continuation, target = active[modded]
                            require(opened == saved and send("load") == saved, "restored a different checkpoint")
                            require(send("previous") == dict(first, dirty=True) and send("load") == saved,
                                    "earlier generation did not survive the switch")
                            require(advance(start+1, next_pick) == continuation, "next dispatch changed after reopening")
                        after = continuation["state"]
                        if point is not None:
                            sample = terrain.decode((prepared / "bw120.lnd").read_bytes()).cells[point]
                            marker = saved["state"]["beacon"]
                            px, py, pz = marker["position"]
                            require((px, pz) == point and sample.dry and f32(py) == f32(sample.altitude * f32(terrain.RISE))
                                    and marker == dict(id=BEACON, position=[px, py, pz], ready=True, lit=False)
                                    and first["state"]["beacon"] == marker and after["last_pick"] == BEACON
                                    and after["beacon"] == dict(marker, lit=True), "beacon placement or activation failed")
                        else:
                            require(all("beacon" not in row["state"] for row in (first, saved, continuation)),
                                    "unexpected beacon")
                        goal = saved["state"].get("goal")
                        if objective:
                            picks = [target["id"]]
                            if next_pick and objective > 1:
                                picks.append(next_pick)
                            require(first["state"]["goal"] == dict(target=objective, picks=[], complete=False)
                                    and goal == dict(target=objective, picks=[target["id"]], complete=objective==1)
                                    and after["goal"] == dict(target=objective, picks=picks, complete=len(picks)==objective),
                                    "lost objective progress")
                        else:
                            require(goal is None, "unexpected objective")
                        rows.append(dict(mod=modded, resumed=resume, object=target["id"], y=target["position"][1],
                                         turn=saved["state"]["turns"], inputs=state["inputs"],
                                         state=saved["hash"], changed=sorted(diff | extra)))
                        if goal:
                            rows[-1]["goal"] = goal
                        if point is not None:
                            rows[-1]["next_beacon"] = after["beacon"]
                            if goal:
                                rows[-1]["next_goal"] = after["goal"]
                    return 0

                with patch.object(sys, "argv", argv), patch.object(subprocess, "call", side_effect=headless) as handoff:
                    require(play_client.main() == 0, "CLI returned an error")
                    handoff.assert_called_once()
                require(all(p.read_bytes() == data for p, data in saved_files.items()),
                        "an earlier checkpoint changed")
                require(not list(slots.parent.glob(".import-*")), "temporary world left behind")
            report["profiles"][profile] = dict(zip_sha256=sources[package], routes=rows)
            print(profile, "base -> mod -> base -> mod passed", file=sys.stderr, flush=True)
        require(len(saved_files) == 8 and len(list(slots.glob("*.bwslot"))) == 4 and
                len(list(slots.glob("*.bwslot.previous"))) == 4, "expected four distinct two-generation slots")
        require(play_client.players() == [player] and not play_client.player_slot().exists(), "unexpected players")
        report.update(slots=4, generations_verified=8, next_dispatch_equal=True)
        if expected_files is not None:
            report["bw_import_files_verified"] = len(expected_files)
    require(before == inventory(world) and all(digest(p)==value for p, value in sources.items()),
            "an original input changed")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-bw", type=lambda s: Path(s).resolve(strict=True),
                        help="independently prepared BW world to compare byte for byte on both imports")
    for key in ("kit", "reference", "world", "bw120", "ci"):
        parser.add_argument(key, type=lambda s: Path(s).resolve(strict=True))
    print(json.dumps(verify(**vars(parser.parse_args())), indent=2))
