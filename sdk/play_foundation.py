"""Derive the CI type 2/42 horizontal mesh bounds from the owner's Data directory."""
import argparse
import math
from pathlib import Path
import re
import struct

from . import session, slots

LAYOUT = struct.Struct("<8sII4f")
MAGIC = b"CIFOUND1"
LIMIT = 32 << 20


def _check(test, part):
    if not test:
        raise ValueError(f"Unsupported CI foundation ({part})")


def validate(row):
    _check(len(row) == LAYOUT.size, "size")
    signature, kind, subtype, x, z, dx, dz = LAYOUT.unpack(row)
    _check((signature, kind, subtype) == (MAGIC, 2, 42), "role")
    _check(abs(x) < dx <= 64 and abs(z) < dz <= 64, "horizontal bounds")
    return row


def _object(pack, header):
    _check(44 <= len(pack) <= LIMIT and pack[:8] == b"LiOnHeAd", "pack")
    _check(0 < len(header) <= 1 << 20, "index")
    names = re.findall(rb"^[ \t]*MSH_B_AZTC_WONDER[ \t]*=[ \t]*(\d{1,5})[ \t]*,", header, re.M)
    _check(len(names) == 1, "mesh name")
    index = int(names[0])
    mesh = None
    at = 8
    for _ in range(4096):
        if at == len(pack):
            break
        _check(at + 36 <= len(pack), "block header")
        name, size = struct.unpack_from("<32sI", pack, at)
        at += 36
        _check(0 < size <= len(pack) - at, "block size")
        if name.rstrip(b"\0") == b"MESHES":
            _check(mesh is None, "duplicate mesh block")
            mesh = memoryview(pack)[at:at + size]
        at += size
    _check(at == len(pack) and mesh is not None and len(mesh) >= 8 and mesh[:4] == b"MKJC", "directory")
    count, = struct.unpack_from("<I", mesh, 4)
    _check(0 < index < count <= 4096 and 8 + count * 4 <= len(mesh), "mesh index")
    starts = (*struct.unpack_from(f"<{count}I", mesh, 8), len(mesh))
    _check(starts[0] == 8 + count * 4 and all(a < b for a, b in zip(starts, starts[1:])), "offsets")
    return mesh[starts[index]:starts[index + 1]]


def convert(pack, header):
    """Only unskinned, unrotated building geometry with the measured three layers."""
    raw = _object(pack, header)
    _check(88 <= len(raw) <= 1 << 20, "model size")
    _check(struct.unpack_from("<4s4I", raw) == (b"L3D0", 0x92b000, len(raw), 3, 76), "model")
    # The static bounding box is empty on disk. Include every mesh layer
    # when computing the box, including the lower detail geometry.
    _check(raw[20:52] == bytes(32) and struct.unpack_from("<I", raw, 56)[0] == 0, "box or skins")
    end, = struct.unpack_from("<I", raw, 72)
    _check(88 < end <= len(raw), "footprint offset")
    starts = struct.unpack_from("<3I", raw, 76)
    cursor = 88
    xs, zs = [], []
    for at, flags in zip(starts, (0xe0000810, 0x2800, 0xe0000800), strict=True):
        _check(at == cursor and at + 20 <= end, "layer extent")
        tag, count, table, bones, bone_table = struct.unpack_from("<5I", raw, at)
        _check((tag, bones, bone_table) == (flags, 0, 0xffffffff), "layer type")
        _check(0 < count <= 32 and table == at + 20 and table + 4 * count <= end, "primitive table")
        cursor = table + 4 * count
        for primitive in struct.unpack_from(f"<{count}I", raw, table):
            _check(primitive == cursor and primitive + 48 <= end, "primitive extent")
            n, points, faces, triangles, groups, group, blends, blend = struct.unpack_from("<8I", raw, primitive + 16)
            cursor = triangles + 6 * faces
            _check(0 < n <= 8192 and 0 < faces <= 8192 and points == primitive + 48 and
                   triangles == points + 32 * n and cursor <= end and
                   (groups, group, blends, blend) == (0, cursor, 0, cursor), "vertex extent")
            for x, y, z in struct.iter_unpack("<3f20x", raw[points:triangles]):
                _check(all(math.isfinite(v) and abs(v) <= 128 for v in (x, y, z)), "vertex")
                xs.append(x)
                zs.append(z)
    _check(cursor == end, "geometry boundary")
    x, z = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
    dx, dz = (max(xs) - min(xs)) / 2, (max(zs) - min(zs)) / 2
    return validate(LAYOUT.pack(MAGIC, 2, 42, x, z, dx, dz))


def read(source):
    source = slots.direct(Path(source))
    return convert(slots.read(source / "AllMeshes.g3d", LIMIT), slots.read(source / "AllMeshes.h", 1 << 20))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="local CI Data directory")
    parser.add_argument("dest", type=Path, help="new ci.foundation file inside the private world")
    args = parser.parse_args(argv)
    try:
        row = read(args.source)
        parent = slots.direct(args.dest.parent)
        session._write(parent / args.dest.name, row, new=True)
        slots.sync_dir(parent)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
