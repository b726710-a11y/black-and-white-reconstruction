"""Verify an editable terrain package and the original save on each private opening."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import platform
import struct
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sdk import landscape, packages, play, slots, terrain
from tools.check_live_session import client, require


def f32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def check_surface(world, state, corners, altitude):
    """Check all four vertices in both representations, independently of object Y."""
    profile = state["profile"]
    ground = terrain.decode((world / (profile + ".lnd")).read_bytes())
    mesh = (world / (profile + ".bwmesh")).read_bytes()
    require(sha256(mesh[:-32]).hexdigest() == state["mesh"] == mesh[-32:].hex(), "mesh changed")
    _, _, count, *_ = landscape.HEADER.unpack_from(mesh)
    start = landscape.HEADER.size
    vertices = struct.iter_unpack("<fff", memoryview(mesh)[start:start + 12 * count])
    heights = {(x, z): y for x, y, z in vertices if (x, z) in corners}
    for point in corners:
        require(ground.cells[point].altitude == altitude and heights[point] == f32(altitude * terrain.RISE),
                "ground and display disagree")


def inventory(folder):
    """Include nested audio, relative names, added files and missing files."""
    return {p.relative_to(folder).as_posix(): sha256(p.read_bytes()).digest()
            for p in folder.rglob("*") if p.is_file()}


def verify_profile(root, program, reference, inputs, options, profile, entry, turns):
    base, saves = root / "base", root / "saves"
    bw = profile == "bw120"
    calibrated = not bw and (base / "ci.opening.tsv").is_file()

    def advance(send, turn, count=1, pick=0):
        if bw and options["bw_camera"]:
            for tick in range(turn, turn+count):
                result = send("shot", tick, pick, (tick*31019+7401) % 100000)
            return result
        if not bw and options["ci_display"]:
            for tick in range(turn, turn+count):
                result = send("frame", tick, (tick*31+7) % 100)
            return result
        return send("pick", turn, pick) if pick else send("step", turn, count)

    def save(world):
        with client(program) as send:
            opened = send("open", profile, entry, world, saves)
            advanced = advance(send, 0, turns)
            saved = send("save")
        state = saved["state"]
        require(state["profile"] == profile and state["entry"] == str(entry) and
                opened["state"]["turns"] == 0 and state["turns"] == turns and not state["ended"] and
                not saved["dirty"] and advanced["hash"] == saved["hash"] and
                state["calibrated"] == calibrated, "unexpected opening or save")
        path = saves / (profile + "-" + state["inputs"] + ".bwslot")
        return saved, path, path.read_bytes()

    original = save(base)
    # Derive a layer from a real instance at runtime. No level coordinates,
    # reference assets, script edits or fixed object identifiers are bundled.
    targets = [obj for obj in original[0]["state"]["objects"]
               if (obj["type"], obj["subtype"]) == ((8, 5) if bw else (48, 2))
               and (not bw or obj["selectable"] and obj["interaction"])]
    require(targets, "no target on this opening")
    target = targets[0]
    x, old_y, z = target["position"]
    step = terrain.STEP
    gx, gz = math.floor(x / step) * step, math.floor(z / step) * step
    corners = {(gx + i, gz + j) for i in (0, step) for j in (0, step)}
    # A flat cell makes the expected height independent of interpolation.
    altitude = round(old_y / terrain.RISE) + 12
    fields = {f"x{i}_z{j}": altitude for i, j in sorted(corners)}
    mod, archive = root / (profile + "-layer"), root / (profile + ".zip")
    packages.create_terrain(mod, "org.example." + profile, fields,
                            author="Local example", license="LicenseRef-Unassigned")
    packages.pack(mod, archive)
    world = play.prepare(reference, inputs, root / (profile + "-mod"), profile=profile,
                         mods=[archive], **options)
    before, after = inventory(base), inventory(world)
    require(before.keys() == after.keys(), "unexpected file added or removed")
    changed = {name for name in before if before[name] != after[name]}
    expected = {profile + ".lnd", profile + ".bwmesh"}
    if options["near"]:
        # A different surface always changes the signature. A small edit
        # can leave the actual material colours at these samples unchanged.
        expected.add(profile + ".near.sha256")
        changed.discard(profile + ".near.png")
    require(changed == expected, "unexpected files changed")
    modified = save(world)
    require(original[1] != modified[1], "reused original slot")
    state = modified[0]["state"]
    check_surface(world, state, corners, altitude)
    matches = [obj for obj in state["objects"] if obj["id"] == target["id"]]
    require(len(matches) == 1, "lost or ambiguous instance")
    new_y = matches[0]["position"][1]
    require(matches[0] == dict(target, position=[x, new_y, z]) and old_y != new_y and
            f32(new_y) == f32(altitude * f32(terrain.RISE)), "native object did not follow ground")

    # Disable the mod, then reactivate it. Replay the same next input
    # without committing either branch.
    stops = []
    for source, (saved, path, data) in ((base, original), (world, modified)):
        with client(program) as send:
            restored = send("open", profile, entry, source, saves)
            after = advance(send, turns, pick=target["id"] if bw else 0)
        require(path.read_bytes() == data and restored == saved, "saved progress changed")
        event = after["state"]
        require(event["turns"] == turns + 1 and event["instructions"] > saved["state"]["instructions"] and
                (not bw or (event["last_pick"] == target["id"] and
                            event["clears"] == saved["state"]["clears"] + 1)),
            "input was not consumed")
        stops.append(event["stop"])
    allowed = {""} if bw or calibrated else {"", "random_state_required"}
    require(stops[0] == stops[1] and stops[0] in allowed, "unexpected stop after restoring the mod or base")
    return dict(entry=entry, turns=turns, calibrated=state["calibrated"], object_id=target["id"],
                original_y=old_y, modified_y=new_y, edited_samples=len(corners), pick_checked=bw,
                original_restored=True, mod_restored=True, next_stop=stops[0],
                inputs=[original[0]["state"]["inputs"], state["inputs"]])


def verify(program, reference, inputs, ci_timing=False, keep=None, *, ci_display=False, bw_camera=False, near=False):
    options = dict(ci_timing=ci_timing, ci_display=ci_display, bw_camera=bw_camera, near=near)
    if keep is not None:
        keep = slots.direct(keep.parent) / keep.name
        require(not keep.exists() and not keep.is_symlink() and not keep.is_relative_to(slots.direct(inputs)),
                "choose a new private destination outside the inputs")
    report = dict(platform=platform.system(), program_sha256=sha256(program.read_bytes()).hexdigest(),
                  profiles={}, rendered=False)
    with tempfile.TemporaryDirectory(prefix="Probă strat ", dir=keep.parent if keep else None) as name:
        root = Path(name).resolve() / "play"
        root.mkdir(mode=0o700)
        (root / "saves").mkdir(mode=0o700)
        play.prepare(reference, inputs, root / "base", **options)
        for profile, entry, turns in (("bw120", 510, 8), ("ci", 452, 7)):
            report["profiles"][profile] = verify_profile(root, program.resolve(strict=True), reference, inputs,
                                                         options, profile, entry, turns)
        if keep:
            slots.publish_directory(root, keep)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("program", "reference", "inputs"):
        parser.add_argument(arg, type=Path)
    clock = parser.add_mutually_exclusive_group()
    clock.add_argument("--ci-timing", action="store_true", help="use explicit external CI clock tables")
    clock.add_argument("--ci-display", action="store_true", help="use the CI display clock")
    parser.add_argument("--bw-camera", action="store_true", help="use the BW camera clock")
    parser.add_argument("--near", action="store_true", help="also verify local close-up material layers")
    parser.add_argument("--keep", type=Path, help="retain private worlds, packages and saves in a new directory")
    print(json.dumps(verify(**vars(parser.parse_args())), indent=2))
