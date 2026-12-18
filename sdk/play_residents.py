"""Convert the three locally supplied BW intro residents for the display client."""
import argparse
import math
from pathlib import Path
import struct
import tempfile

from . import play_clips, session, slots

# Only the high-detail roles in the BW opening. The same subtype at a
# different age in another scene can require a different model.
FILES = {49: "nors_woman.l3d", 53: "nors_man.l3d", 52: "nors_boy.l3d"}
MAGIC = b"BWRIG1\r\n"
LIMIT = 256 << 10
PIXELS = 256 * 256
BONES = 22


def _check(condition, detail):
    if not condition:
        raise ValueError(f"Unsupported BW intro model ({detail})")


def _rotate(matrix, xyz):
    return tuple(sum(matrix[i + j*3] * xyz[j] for j in range(3)) for i in range(3))


def _point(matrix, xyz):
    return tuple(v + matrix[i+9] for i, v in enumerate(_rotate(matrix, xyz)))


def _check_bone(i, parent, local):
    _check(0 <= parent < i if i else parent == -1, "bone parent")
    _check(all(abs(x) <= 4 for x in local), "bone bounds")
    for a in range(3):
        for b in range(a+1):
            dot = sum(local[3*a+j] * local[3*b+j] for j in range(3))
            # The two wrist bases in this variant have a measured skew of 0.002379.
            _check(abs(dot - int(a == b)) < .0024, "bone basis")


def _skeleton(data):
    encoded = bytearray()
    poses = []
    links = []
    children = [[] for _ in range(BONES)]
    for i in range(BONES):
        parent, first, sibling, *local = struct.unpack_from("<3i12f", data, 100 + i*60)
        _check_bone(i, parent, local)
        links.append((first, sibling))
        if i:
            children[parent].append(i)
            base = poses[parent]
            pose = sum((_rotate(base, local[j:j+3]) for j in (0, 3, 6)), ()) + _point(base, local[9:])
        else:
            # One root reflection turns the original -Z front towards +Z.
            local[2::3] = [-x for x in local[2::3]]
            pose = local
        poses.append(pose)
        encoded.extend(struct.pack("<i12f", parent, *local))
    _check(links[0][1] == -1, "root sibling")
    for i, pending in enumerate(children):
        node = links[i][0]
        while node != -1:
            _check(node in pending, "bone links")
            pending.remove(node)
            node = links[node][1]
        _check(not pending, "detached bone")
    return encoded, poses


def convert(data, subtype):
    """Read the bounded, one-primitive, rigid skin variant supplied for the intro."""
    _check(subtype in FILES and 1472 + 4 + PIXELS*2 <= len(data) <= LIMIT, "size or role")
    magic, flags, end, submeshes, table = struct.unpack_from("<4s4I", data)
    _check((magic, flags, submeshes, table) == (b"L3D0", 0x222116, 1, 76), "header")
    _check(end >= 1472 and end + 4 + 2*PIXELS == len(data), "skin extent")
    box, skins, skin, points, point_ptr, extra, sub = struct.unpack_from("<7I", data, 52)
    _check((box, skins, skin, points, point_ptr, sub) == (0xffffffff, 1, end-4, 0, 0xffffffff, 80),
           "skin table")
    _check(struct.unpack_from("<5I", data, sub) == (0xe0000801, 1, 1420, BONES, 100) and
           struct.unpack_from("<I", data, 1420)[0] == 1424, "submesh")
    mode, cutoff, flags, texture = struct.unpack_from("<IBB2xI", data, 1424)
    _check((mode, cutoff, flags) == ((2, 0, 4) if subtype == 52 else (9, 200, 5)), "material")
    _check(struct.unpack_from("<2I", data, skin) == (end, texture), "skin binding")
    v, vo, t, to, groups, go, blends, blend = struct.unpack_from("<8I", data, 1440)
    _check(3 <= v <= 2048 and 1 <= t <= 2048 and 1 <= groups <= BONES and not blends,
           "geometry counts")
    _check(vo == 1472 and to == vo + 32*v and go == to + 6*t and blend == go and
           extra == go + 4*groups and extra + 836 == skin, "geometry layout")
    _check(struct.unpack_from("<I", data, extra)[0] == 836, "extra bone span")
    skeleton, poses = _skeleton(data)
    output = bytearray(struct.pack("<8s6I", MAGIC, subtype, v, t, BONES, mode, cutoff))
    output.extend(skeleton)
    next_vertex = 0
    used = set()
    for count, bone in struct.iter_unpack("<HH", data[go:extra]):
        _check(count and next_vertex + count <= v and bone < BONES and bone not in used, "vertex group")
        used.add(bone)
        pose = poses[bone]
        for j in range(next_vertex, next_vertex + count):
            row = struct.unpack_from("<8f", data, vo + 32*j)
            _check(all(abs(x) <= 4 for x in row) and abs(math.hypot(*row[5:])-1) < .001, "vertex")
            xyz = _point(pose, row[:3])
            _check(all(abs(x) <= 4 for x in xyz), "posed vertex")
            output.extend(struct.pack("<8fI", *xyz, *row[3:5], *_rotate(pose, row[5:]), bone))
        next_vertex += count
    _check(next_vertex == v, "group coverage")
    for face in struct.iter_unpack("<3H", data[to:go]):
        _check(max(face) < v and len(set(face)) == 3, "triangle index")
        output.extend(struct.pack("<3I", *face))
    # A4R4G4B4 to RGBA8 without resampling the texels.
    for pixel, in struct.iter_unpack("<H", data[end+4:]):
        output.extend(((pixel >> 8 & 15)*17, (pixel >> 4 & 15)*17, (pixel & 15)*17, (pixel >> 12)*17))
    return validate(bytes(output), subtype)


def validate(data, subtype):
    """Recheck a prepared display mesh before carrying it across a terrain edit."""
    _check(len(data) >= 32 and subtype in FILES, "display header")
    magic, role, v, t, bones, mode, cutoff = struct.unpack_from("<8s6I", data)
    _check((magic, role, bones) == (MAGIC, subtype, BONES) and
           (mode, cutoff) == ((2, 0) if subtype == 52 else (9, 200)), "display binding")
    vertices = 32 + 52*BONES
    indices = vertices + 36*v
    texture = indices + 12*t
    _check(3 <= v <= 2048 and 1 <= t <= 2048 and len(data) == texture + 4*PIXELS, "display extent")
    for i, (parent, *local) in enumerate(struct.iter_unpack("<i12f", data[32:vertices])):
        _check_bone(i, parent, local)
    for *row, bone in struct.iter_unpack("<8fI", data[vertices:indices]):
        _check(bone < BONES and all(abs(x) <= 4 for x in row) and
               abs(math.hypot(*row[5:])-1) < .0025, "display vertex")
    for face in struct.iter_unpack("<3I", data[indices:texture]):
        _check(max(face) < v and len(set(face)) == 3, "display triangle")
    return data


def _clips(path, source=None):
    if path is not None:
        return play_clips.convert(slots.read(slots.direct(Path(path)), play_clips.LIMIT))
    if source is not None:
        file = source / play_clips.FILE
        if file.exists() or file.is_symlink():
            return play_clips.validate(slots.read(file, play_clips.SIZE))
    return None


def _write_set(dest, rigs, clips):
    for subtype, rig in rigs:
        if clips is not None:
            play_clips.check_binding(rig)
        session._write(dest / f"{subtype}.bwrig", rig, new=True)
    if clips is not None:
        session._write(dest / play_clips.FILE, clips, new=True)
    slots.sync_dir(dest)


def carry(source, dest, *, bw_clips=None):
    """Copy the fixed trio and optional clips into an unpublished world."""
    source = slots.direct(source)
    clips = _clips(bw_clips, source)
    dest.mkdir(mode=0o700)
    rigs = ((i, validate(slots.read(source / f"{i}.bwrig", 384 << 10), i)) for i in FILES)
    _write_set(dest, rigs, clips)


def import_residents(source, dest, *, bw_clips=None):
    """Publish a complete new residents directory without touching any save."""
    source = slots.direct(Path(source))
    dest = Path(dest)
    dest = slots.direct(dest.parent) / dest.name
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(17, "destination already exists", dest)
    if dest.is_relative_to(source):
        raise ValueError("choose a destination outside the source directory")
    clips = _clips(bw_clips)
    with tempfile.TemporaryDirectory(prefix=".residents-", dir=dest.parent) as work:
        stage = Path(work) / "residents"
        stage.mkdir(mode=0o700)
        rigs = ((i, convert(slots.read(source / name, LIMIT), i)) for i, name in FILES.items())
        _write_set(stage, rigs, clips)
        slots.publish_directory(stage, dest)
        slots.sync_dir(dest.parent)
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="local BW Data/Misc/Intro directory")
    parser.add_argument("dest", type=Path, help="new residents directory inside the private world")
    parser.add_argument("--bw-clips", type=Path, metavar="AllAnims.anm",
                        help="also convert the local BW introduction clips from Data/AllAnims.anm")
    args = parser.parse_args(argv)
    try:
        print(import_residents(args.source, args.dest, bw_clips=args.bw_clips))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
