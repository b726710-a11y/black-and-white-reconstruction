"""Prepare the local BW introduction hand, its skin and two standalone animations."""
import argparse
from hashlib import sha256
import math
from pathlib import Path
import struct

from . import session, slots


FILE = "intro.bwhand"
MAGIC = b"BWHND1\r\n"
DIGEST = "057e0185ecaa81a8b952a4684e4ce04c6d045ec95632d1212105d62a321ce392"
MODEL = "hand_intro.l3d"
# File suffix, original clip label, milliseconds, number of keys, cyclic flag.
CLIPS = (
    (2, "hand_intro2.anm", b"Hand_Pick_Up_Swimmer", 766, 8, 0),
    (1, "hand_intro.anm", b"Hand_Put_Down_Swimmer", 3066, 30, 1),
)
PARENTS = (-1, 0, 1, 2, 2, 2, 2, 2, 7, 8, 9, 6, 11, 12, 5, 14, 15, 4, 17, 18, 3, 20)
BONES = len(PARENTS)
VERTICES = 137
FACES = 169
PIXELS = 256 * 256
SIZE = (32 + 4*BONES + 36*VERTICES + 12*FACES + 4*PIXELS +
        sum(16 + count*BONES*48 for _, _, _, _, count, _ in CLIPS))


def _check(ok, part):
    if not ok:
        raise ValueError(f"Unsupported BW intro hand ({part})")


def _pose(index, local):
    # Local axes form a rigid basis. Only the root reflects the Z axis.
    for a in range(3):
        for b in range(a + 1):
            dot = sum(local[3*a+j] * local[3*b+j] for j in range(3))
            _check(abs(dot - int(a == b)) < .00001, "bone basis")
    a, b, c, d, e, f, g, h, i = local[:9]
    det = a*(e*i-f*h) + b*(f*g-d*i) + c*(d*h-e*g)
    _check(abs(det - (-1 if index == 0 else 1)) < .00001, "handedness")
    # This model is in large local units. The wrist carries the long path.
    limit = 10000 if index == 1 else 512
    _check(all(abs(x) <= limit for x in local[9:]), "bone offset")


def _mesh(data):
    end = 7790
    _check(len(data) == end + 4 + 2*PIXELS and struct.unpack_from("<4s4I", data) ==
           (b"L3D0", 0x222316, end, 1, 76), "model")
    _check(struct.unpack_from("<7I", data, 52) ==
           (0xffffffff, 1, end-4, 0, 0xffffffff, 6950, 80), "skin table")
    _check(struct.unpack_from("<5I", data, 80) == (0xe0000801, 1, 1420, BONES, 100),
           "submesh")
    _check(struct.unpack_from("<IIBB", data, 1420) == (1424, 4, 0, 4), "material")
    texture = struct.unpack_from("<I", data, 1432)[0]
    _check(struct.unpack_from("<I", data, 6950)[0] == 836 and
           struct.unpack_from("<2I", data, end-4) == (end, texture), "skin binding")
    v, vo, t, to, groups, go, blends, blend = struct.unpack_from("<8I", data, 1440)
    _check((v, vo, t, to, groups, go, blends, blend) ==
           (VERTICES, 1472, FACES, 5856, 20, 6870, 0, 6870), "geometry")
    result = bytearray(struct.pack("<8s6I", MAGIC, v, t, BONES, 256, len(CLIPS), 4))
    for i, (parent, first, sibling, *local) in enumerate(struct.iter_unpack("<3i12f", data[100:1420])):
        child = next((j for j, p in enumerate(PARENTS) if p == i), -1)
        other = next((j for j, p in enumerate(PARENTS) if j > i and p == parent), -1)
        _check((parent, first, sibling) == (PARENTS[i], child, other), "hierarchy")
        _pose(i, local)
        result.extend(struct.pack("<i", parent))
    # Each source vertex already lives in one bone's space. Storing that
    # position avoids an unnecessary rest transform and inverse at playback.
    seen = set()
    cursor = vo
    for count, bone in struct.iter_unpack("<HH", data[go:6950]):
        _check(count and cursor + count*32 <= to and bone < BONES and bone not in seen, "group")
        seen.add(bone)
        for _ in range(count):
            row = struct.unpack_from("<8f", data, cursor)
            _check(all(abs(x) <= 512 for x in row[:3]) and all(0 <= x <= 1 for x in row[3:5])
                   and abs(math.hypot(*row[5:])-1) < .001, "vertex")
            result.extend(struct.pack("<8fI", *row, bone))
            cursor += 32
    _check(cursor == to, "group coverage")
    for face in struct.iter_unpack("<3H", data[to:go]):
        _check(max(face) < v and len(set(face)) == 3, "triangle")
        result.extend(struct.pack("<3I", *face))
    for texel, in struct.iter_unpack("<H", data[end+4:]):
        result.extend(((texel>>8 & 15)*17, (texel>>4 & 15)*17, (texel & 15)*17, (texel>>12)*17))
    return result


def _clip(data, spec):
    code, _, name, ms, count, loop = spec
    stride = 16 + 48*BONES
    _check(len(data) == 84 + (stride+4)*count, "animation length")
    _check(struct.unpack_from("<32sI5f7I", data) == (
        name.ljust(32, b"\0"), ms, 0, 0, 0, 0, 0, count, 1, len(data), 1, 0, 84, 0x416 | (loop << 8)),
        "animation")
    encoded = bytearray(struct.pack("<4I", code, ms, count, loop))
    for k in range(count):
        at = 84 + count*4 + stride*k
        _check(struct.unpack_from("<I", data, 84+4*k)[0] == at and
               struct.unpack_from("<4I", data, at) == (at+4, at+8, BONES, at+16), "frame")
        keys = data[at+16:at+stride]
        for i, local in enumerate(struct.iter_unpack("<12f", keys)):
            _pose(i, local)
        encoded.extend(keys)
    return encoded


def pack(model, pickup, release):
    """Keep local pose keys and the full alpha gradient, independent of the scene clock."""
    data = _mesh(model)
    for raw, spec in zip((pickup, release), CLIPS, strict=True):
        data.extend(_clip(raw, spec))
    return bytes(data)


def validate(data: bytes) -> bytes:
    _check(len(data) == SIZE and data.startswith(MAGIC) and sha256(data).hexdigest() == DIGEST,
           "display pack")
    return data


def read(directory):
    """Only the three known files in a direct Data/Misc folder are used."""
    source = slots.direct(Path(directory))
    model = slots.read(source / MODEL, 144 << 10)
    animations = [slots.read(source / name, 32 << 10) for _, name, *_ in CLIPS]
    return validate(pack(model, *animations))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="local BW Data/Misc directory")
    parser.add_argument("dest", type=Path, help="new intro.bwhand in a private world")
    args = parser.parse_args(argv)
    try:
        source = slots.direct(args.directory)
        dest = slots.direct(args.dest.parent) / args.dest.name
        if dest.is_relative_to(source):
            raise ValueError("choose a destination outside Data/Misc")
        session._write(dest, read(source), new=True)
        print(dest)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
