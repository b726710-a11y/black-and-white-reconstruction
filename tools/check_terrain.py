#!/usr/bin/env python3
"""Compare supplied terrain inputs with their private GLB and placement references."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import stat
import struct
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mods import terrain as editor
from sdk import terrain

# Absolute world-unit tolerances fixed before comparison. Horizontal coordinates,
# triangle order, tile metadata and byte-derived Python heights require exact equality.
GLB_Y_TOLERANCE = 1e-5
CENTROID_TOLERANCE = 1e-9
INPUTS = {"bw120": "BW120/Land1.lnd", "ci": "CreatureIsle/Isle01.lnd"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read(path, budget):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= budget, f"invalid size or link for {path.name}")
    with path.open("rb") as stream:
        raw = stream.read(budget + 1)
    require(len(raw) == info.st_size, f"changed file {path.name}")
    return raw


def glb_arrays(raw):
    """Read the fixed indexed GLB reference layout. No scene loader or texture decoder."""
    magic, version, size, metadata_bytes, kind = struct.unpack_from("<4sIII4s", raw)
    require((magic, version, size, kind) == (b"glTF", 2, len(raw), b"JSON"), "invalid GLB header")
    offset = 20 + metadata_bytes
    require(offset + 8 <= len(raw), "truncated GLB metadata")
    gltf = json.loads(raw[20:offset].decode("utf-8"))
    length, kind = struct.unpack_from("<I4s", raw, offset)
    require(kind == b"BIN\0" and offset + 8 + length == len(raw), "invalid GLB binary chunk")
    require(len(gltf["buffers"]) == 1 and "uri" not in gltf["buffers"][0], "external GLB data")
    require(len(gltf["meshes"]) == 1 and len(gltf["meshes"][0]["primitives"]) == 1, "unexpected mesh count")
    require(len(gltf["nodes"]) == 1 and gltf["nodes"][0]["mesh"] == 0
            and set(gltf["nodes"][0]).issubset({"mesh", "name"}), "unexpected transform")
    primitive = gltf["meshes"][0]["primitives"][0]
    require(primitive.get("mode", 4) == 4, "expected TRIANGLES")
    binary = memoryview(raw)[offset + 8:]

    def array(index, kind, component, element_bytes):
        entry = gltf["accessors"][index]
        view = gltf["bufferViews"][entry["bufferView"]]
        require(entry["type"] == kind and entry["componentType"] == component and "sparse" not in entry
                and not entry.get("normalized") and view.get("byteStride", element_bytes) == element_bytes
                and view["buffer"] == 0, "unsupported GLB accessor")
        start = view.get("byteOffset", 0)
        left = start + entry.get("byteOffset", 0)
        right = left + entry["count"] * element_bytes
        require(0 <= start <= left < right <= start + view["byteLength"] <= len(binary), "invalid GLB range")
        return binary[left:right]

    points = array(primitive["attributes"]["POSITION"], "VEC3", 5126, 12)
    indices = array(primitive["indices"], "SCALAR", 5125, 4)
    return struct.iter_unpack("<fff", points), struct.iter_unpack("<III", indices)


def compare(raw, model):
    """Check all vertices, both faces of every cell and all independently filtered points."""
    decoded = terrain.decode(raw)
    mesh = decoded.geometry()
    dry = editor.parse(raw).cells
    require(dry == mesh.dry_cells, "placement filter differs from editor")
    positions, indices = glb_arrays(model)
    glb_dry = {}
    max_vertical = 0.0
    for i, (actual, expected) in enumerate(zip(mesh.vertices, positions, strict=True)):
        x, y, z = expected
        error = abs(actual[1] - y)
        require((actual[0], actual[2]) == (x, z) and error <= GLB_Y_TOLERANCE,
                f"GLB position mismatch at vertex {i}")
        max_vertical = max(max_vertical, error)
        if (x, z) in dry:
            glb_dry[x, z] = y

    max_centroid = 0.0
    for i, (face, expected) in enumerate(zip(mesh.triangles, indices, strict=True)):
        require(face == expected, f"GLB diagonal or winding mismatch at triangle {i}")
        x, y, z = (sum(axis) / 3 for axis in zip(*(mesh.vertices[j] for j in face)))
        hit = mesh.pick(x, z)
        require(hit is not None and hit.triangle == i, f"wrong selection at triangle {i}")
        error = abs(hit.position[1] - y)
        require(error <= CENTROID_TOLERANCE, f"wrong centroid height at triangle {i}")
        max_centroid = max(max_centroid, error)

    require(len(glb_dry) == len(dry), "GLB dry point missing")
    max_dry = 0.0
    for point, byte in dry.items():
        expected = 0.67 * byte
        require(mesh.height(*point) == expected, f"dry altitude query differs at {point}")
        error = abs(glb_dry[point] - expected)
        require(error <= GLB_Y_TOLERANCE, f"dry GLB height differs at {point}")
        max_dry = max(max_dry, error)
    return {
        "grid_samples": len(decoded.cells), "blocks": len(decoded.cells) // 256,
        "split_cells": sum(cell.split for cell in decoded.cells.values()),
        "dry_planning_samples": len(dry), "vertices": len(mesh.vertices), "triangles": len(mesh.triangles),
        "max_height_byte": max(cell.altitude for cell in decoded.cells.values()),
        "centroids_checked": len(mesh.triangles), "max_y_error_glb": max_vertical,
        "max_y_error_glb_dry": max_dry, "max_y_error_centroid": max_centroid,
    }


def verify(archive, models, reference):
    table = json.loads(read(reference, 1 << 20))
    results = {}
    with zipfile.ZipFile(archive) as source:
        for profile, name in INPUTS.items():
            require(source.namelist().count(name) == 1, f"{profile} requires exactly one {name}")
            member = source.getinfo(name)
            require(terrain.HEADER <= member.file_size <= terrain.MAX_BYTES, f"{profile} LND exceeds budget")
            raw = source.read(member)
            model = read(models / (Path(name).stem + ".glb"), 32 << 20)
            info = table[name]
            for label, blob in (("lnd", raw), ("glb", model)):
                require(hashlib.sha256(blob).hexdigest() == info["sha256_" + label], f"{profile} {label} hash")
            metrics = compare(raw, model)
            for key in ("grid_samples", "blocks", "split_cells", "dry_planning_samples", "vertices",
                        "triangles", "max_height_byte"):
                require(metrics[key] == info[key], f"{profile} {key} mismatch")
            results[profile] = metrics | {"input": name, "sha256_lnd": info["sha256_lnd"],
                                          "sha256_glb": info["sha256_glb"]}
    return {"glb_y_tolerance": GLB_Y_TOLERANCE, "centroid_tolerance": CENTROID_TOLERANCE,
            "profiles": results, "scope": "LND geometry, editor filter and private GLB positions and indices"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--report", type=Path, help="Defaults to ../report/terrain.json next to models")
    args = parser.parse_args()
    reference = args.report or args.models.parent / "report" / "terrain.json"
    try:
        result = verify(args.archive, args.models, reference)
    except (ValueError, KeyError, TypeError, IndexError, OSError, struct.error, zipfile.BadZipFile) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
