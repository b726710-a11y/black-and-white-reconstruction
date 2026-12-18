"""Import the player's neutral BW hand and sparse cursor motions from local Data files."""
import argparse
from hashlib import sha256
import math
import os
from pathlib import Path
import re
import struct
import subprocess

from . import session, slots
from .play_client import data_home


FILE = "cursor.bwhand"
MAGIC = b"BWCRS1\r\n"
DIGEST = "09bc02f27f538d237ff28335ba8cfd670d9a158c5e76260e47c6cf70da585665"
MODEL = "Hand_Boned_Base2.l3d"
MOTIONS = "hh.HBN"
SPEC = "hndspec5.txt"
PARENTS = (-1, 0, 0, 2, 2, 2, 2, 2, 7, 8, 9, 6, 11, 12, 5, 14, 15, 4, 17, 18, 3, 20)
BONES = len(PARENTS)
VERTICES = 141
FACES = 169
PIXELS = 256 * 256
# Original slot IDs are sparse. In particular OVER_OBJECT uses 24 in BW.
# Values are duration in ms, key count and loop flag, in source order.
CLIPS = {
    0: (266, 2, 1), 1: (533, 3, 0), 2: (533, 5, 0), 3: (533, 4, 1),
    6: (533, 4, 1), 9: (533, 3, 1), 12: (533, 3, 1), 13: (533, 3, 0),
    14: (533, 5, 0), 15: (526, 2, 1), 16: (533, 3, 0), 17: (533, 5, 0),
    24: (533, 2, 1), 25: (533, 5, 0), 27: (533, 4, 1), 33: (533, 4, 1),
    34: (533, 5, 0), 42: (533, 3, 1), 43: (533, 3, 0), 44: (533, 3, 0),
    45: (533, 3, 1), 48: (533, 3, 1), 51: (533, 3, 1), 57: (421, 5, 1),
    60: (266, 2, 1), 63: (266, 2, 1),
}
KEY_OFFSET = 32 + 52*BONES + 36*VERTICES + 12*FACES + 4*PIXELS
SIZE = KEY_OFFSET + sum(24 + count*BONES*24 for _, count, _ in CLIPS.values())


def _check(ok, part):
    if not ok:
        raise ValueError(f"Unsupported BW interactive hand ({part})")


def _mesh(data):
    end = 7082
    _check(len(data) == end + 4 + 2*PIXELS and struct.unpack_from("<4s4I", data) ==
           (b"L3D0", 0x22316, end, 1, 76), "model")
    _check(struct.unpack_from("<7I", data, 52) ==
           (0xffffffff, 1, end-4, 0, 0xffffffff, 0xffffffff, 80), "skin table")
    _check(struct.unpack_from("<5I", data, 80) == (0xe0000801, 1, 1420, BONES, 100),
           "submesh")
    _check(struct.unpack_from("<IIBB", data, 1420) == (1424, 4, 0, 4), "material")
    texture = struct.unpack_from("<I", data, 1432)[0]
    _check(struct.unpack_from("<2I", data, end-4) == (end, texture), "skin binding")
    _check(struct.unpack_from("<8I", data, 1440) ==
           (VERTICES, 1472, FACES, 5984, 20, 6998, 0, 6998), "geometry")
    out = bytearray(struct.pack("<8s6I", MAGIC, VERTICES, FACES, BONES, 256, len(CLIPS), 4))
    out.extend(struct.pack("<22i", *PARENTS))
    # Keep the model basis as well as the HBN keys. The cursor has a different
    # parent for bone 2 than the standalone hands used by the introduction.
    for i, (parent, first, sibling, *local) in enumerate(struct.iter_unpack("<3i12f", data[100:1420])):
        child = next((j for j, p in enumerate(PARENTS) if p == i), -1)
        other = next((j for j, p in enumerate(PARENTS) if j > i and p == parent), -1)
        _check((parent, first, sibling) == (PARENTS[i], child, other), "hierarchy")
        for a in range(3):
            for b in range(a+1):
                dot = sum(local[3*a+j] * local[3*b+j] for j in range(3))
                _check(abs(dot - int(a == b)) < .00001, "bone basis")
        a, b, c, d, e, f, g, h, k = local[:9]
        det = a*(e*k-f*h) + b*(f*g-d*k) + c*(d*h-e*g)
        _check(abs(det - (-1 if i == 0 else 1)) < .00001, "handedness")
        _check(all(abs(x) <= 1024 for x in local[9:]), "bone offset")
        out.extend(struct.pack("<12f", *local))
    cursor = 1472
    seen = set()
    for count, bone in struct.iter_unpack("<HH", data[6998:end-4]):
        _check(count and cursor + count*32 <= 5984 and bone < BONES and bone not in seen, "group")
        seen.add(bone)
        for _ in range(count):
            row = struct.unpack_from("<8f", data, cursor)
            _check(all(abs(x) <= 512 for x in row[:3]) and all(0 <= x <= 1 for x in row[3:5])
                   and abs(math.hypot(*row[5:])-1) < .001, "vertex")
            out.extend(struct.pack("<8fI", *row, bone))
            cursor += 32
    _check(cursor == 5984, "group coverage")
    for face in struct.iter_unpack("<3H", data[5984:6998]):
        _check(max(face) < VERTICES and len(set(face)) == 3, "triangle")
        out.extend(struct.pack("<3I", *face))
    for value, in struct.iter_unpack("<H", data[end+4:]):
        out.extend(((value>>8 & 15)*17, (value>>4 & 15)*17, (value & 15)*17, (value>>12)*17))
    return out


def _spec(data):
    lines = data.decode("ascii").splitlines()
    _check(lines[:1] == ["5"] and lines[-1:] == ["E"], "specification")
    roles = []
    sections = []
    for line in lines[1:-1]:
        if line.startswith("="):
            sections.append((len(roles), line[1:]))
        else:
            _check(re.fullmatch(r"[CL][a-z0-9_]+", line), "motion name")
            roles.append(line)
    _check(len(roles) == 69 and sections == [(0,"standard"), (24,"reward"), (33,"punish"),
           (42,"camera"), (57,"individual"), (60,"special_hold")], "slot layout")
    for slot, (_, _, loop) in CLIPS.items():
        _check(roles[slot][0] == ("C" if loop else "L"), "motion type")
    for slot, label in ((0,"Cwiggle"), (1,"Lwiggle_lr"), (2,"Lwiggle_fb"), (12,"Ccan_pickup"),
                        (24,"Cstroke"), (42,"Cgrip"), (45,"Crotate"), (48,"Cpitch"), (51,"Czoom")):
        _check(roles[slot] == label, "motion binding")


def _motion(out, data, slot):
    _check(len(data) >= 44, "motion header")
    ms, loop, *extra, count, bones, angles, positions = struct.unpack_from("<2I5f4I", data)
    _check(CLIPS[slot] == (ms, count, loop) and bones == BONES and
           all(math.isfinite(x) for x in extra), "motion timing")
    n = angles + positions
    _check(0 < angles <= BONES and positions <= BONES and len(data) == 44+n*(4+count*12),
           "channel count")
    ids = struct.unpack_from(f"<{n}I", data, 44)
    masks = []
    for group in (ids[:angles], ids[angles:]):
        _check(group == tuple(sorted(set(group))) and all(i < BONES for i in group), "channel order")
        masks.append(sum(1 << i for i in group))
    if slot == 0:
        _check(angles == positions == BONES, "incomplete reference")
    out.extend(struct.pack("<6I", slot, ms, count, loop, *masks))
    keys = 44 + 4*n
    # Each frame contains XYZ angles in radians, then XYZ local position,
    # per bone. Masks preserve the distinction between absent and zero.
    for frame in range(count):
        values = [0.] * (6*BONES)
        for j, bone in enumerate(ids):
            at = keys + 12*(frame*n + j)
            xyz = struct.unpack_from("<3f", data, at)
            offset = 6*bone + (3 if j >= angles else 0)
            limit = 1024 if j >= angles else math.tau
            _check(all(abs(x) <= limit for x in xyz), "key")
            values[offset:offset+3] = xyz
        out.extend(struct.pack(f"<{6*BONES}f", *values))


def pack(model, motions, specification):
    """Preserve all populated base slots. The two alignment variants have empty tables."""
    _spec(specification)
    _check(len(motions) == 21680 and struct.unpack_from("<8s32sI", motions) ==
           (b"LiOnHeAd", b"Hand".ljust(32,b"\0"), 21636), "container")
    data = motions[44:]
    _check(struct.unpack_from("<3I", data) == (0, 5, 6), "version")
    names = (b"hand_boned_base2", b"hand_boned_evil2", b"hand_boned_good2")
    _check(data[12:236] == b"".join(s.ljust(32,b"\0") for s in names).ljust(224,b"\0"),
           "mesh names")
    offsets = struct.unpack_from("<70I", data, 236)
    used = [(i, o) for i, o in enumerate(offsets) if o]
    _check([i for i, _ in used] == [*CLIPS, 69] and offsets[0] == 516 and offsets[-1] == 20964
           and all(a < b for (_, a), (_, b) in zip(used, used[1:])), "motion table")
    _check(data[20964:] == struct.pack("<276xI276xI112x", 21244, 21524), "secondary tables")
    out = _mesh(model)
    for (slot, lo), (_, hi) in zip(used, used[1:]):
        _motion(out, data[lo:hi], slot)
    return bytes(out)


def validate(data: bytes) -> bytes:
    _check(len(data) == SIZE and data.startswith(MAGIC) and sha256(data).hexdigest() == DIGEST,
           "cursor pack")
    return data


def read(directory):
    source = slots.direct(Path(directory))
    model = slots.read(slots.direct(source / "CreatureMesh") / MODEL, 144 << 10)
    motions = slots.read(slots.direct(source / "CTR") / MOTIONS, 24 << 10)
    specification = slots.read(source / SPEC, 2048)
    return validate(pack(model, motions, specification))


def preview_directory():
    return data_home() / "atelier" / ("bw120-" + DIGEST[:12])


def prepare_preview(source=None):
    """Keep the converted neutral model out of every world and player slot."""
    directory = preview_directory().absolute()
    dest = directory / FILE
    if directory.resolve() != directory:
        raise ValueError("choose a direct preview path")
    if source is not None:
        source = slots.direct(Path(source))
        if directory.is_relative_to(source) or source.is_relative_to(directory):
            raise ValueError("keep preview and source separate")
        payload = read(source)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        session._write(slots.direct(directory) / FILE, payload, new=True)
    validate(slots.read(slots.direct(dest), SIZE))
    return directory


def preview(source=None):
    root = Path(__file__).resolve().parents[1]
    client = root / ("Windows/session.exe" if os.name == "nt" else "Linux/session.x86_64")
    if not client.is_file() or client.is_symlink():
        raise ValueError("run the installed hand preview from the kit")
    directory = prepare_preview(source)
    return subprocess.call([client, "--", "--hand-preview", directory], cwd=client.parent)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true", help="open the private gesture viewer, importing once if Data is given")
    parser.add_argument("directory", nargs="?", type=Path, help="local BW Data directory")
    parser.add_argument("dest", nargs="?", type=Path, help="new cursor.bwhand outside the installation")
    args = parser.parse_args(argv)
    try:
        if args.preview:
            if args.dest is not None:
                parser.error("--preview takes only an optional Data directory")
            return preview(args.directory)
        if args.directory is None or args.dest is None:
            parser.error("both Data and a new destination are required")
        source = slots.direct(args.directory)
        dest = slots.direct(args.dest.parent) / args.dest.name
        if dest.is_relative_to(source):
            raise ValueError("choose a destination outside Data")
        session._write(dest, read(source), new=True)
        print(dest)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
