"""Read the X coordinate of original markers with the independent native reader."""
import json
import math
from pathlib import Path
import struct
import subprocess

from .slots import bundled_reader

# CHL version, X property, property query, position query, marker creation
PROFILES = {"bw120": (7, 23, 21, 23, 27), "ci": (8, 25, 18, 20, 24)}


def words(*items):
    return struct.pack(f"<{len(items)}I", *items)


def autorun(version, body):
    """Single parameterless script, without globals or external data."""
    if version not in (7, 8) or len(body)%20 or not body:
        raise ValueError("invalid marker program")
    prefix = b"LHVM" + words(version, 0, len(body)//20) + body
    table = words(1, 1, 1) + b"Entry0\0probe.txt\0" + words(1, 0, 0, 0, 0, 1, 0)
    tail = words(0) + bytes(4096) + words(1, 2, 0) + b"slot\0" if version == 8 else b""
    return prefix + table + tail


def queries(profile, identifiers):
    """Build a straight-line program for the independent, read-only host."""
    if profile not in PROFILES:
        raise ValueError("unknown marker profile")
    version, prop, query, _, _ = PROFILES[profile]
    mode = version-7
    body = bytearray()
    for line, entity in enumerate(identifiers, 1):
        if line > 2048 or type(entity) is not int or not 0 <= entity <= 0xffffffff:
            raise ValueError("expected at most 2048 unsigned 32-bit marker IDs")
        for kind in (0, 2):
            body += words(2, mode, 1, prop, line)
            body += words(2, mode, 4, entity, line)
            body += words(5, mode, kind, query, line)
            body += words(3, mode, 2 if not kind else 1, 0, line)
    if not body:
        raise ValueError("expected at least one marker ID")
    return autorun(version, body + words(0, 0, 0, 0, 0))


def read(profile, source, identifiers, reader=None):
    """Report one result per input ID, after comparing both call encodings."""
    body = queries(profile, identifiers)
    engine = Path(reader).resolve(strict=True) if reader else bundled_reader()
    path = Path(source).resolve(strict=True)
    if not path.is_file():
        raise ValueError("marker input must be a regular file")
    try:
        process = subprocess.run([engine, "marker-x", profile, path], input=body,
                                 capture_output=True, timeout=6)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("marker reader timeout") from exc
    if process.returncode:
        raise ValueError(process.stderr[:1024].decode(errors="replace").strip() or "marker query failed")
    result = json.loads(process.stdout)
    if (not isinstance(result, dict) or result.get("profile") != profile or
            result.get("type") != "float32" or not isinstance(result.get("bits"), list) or
            len(result["bits"]) != 2 * len(identifiers)):
        raise ValueError("unexpected marker reply")
    values = []
    for i, identifier in enumerate(identifiers):
        first, second = result["bits"][2*i:2*i+2]
        if (type(first) is not int or type(second) is not int or first != second or
                not 0 <= first <= 0xffffffff or (not identifier and first != 0)):
            raise ValueError("inconsistent marker results")
        x = struct.unpack("<f", words(first))[0]
        if not math.isfinite(x):
            raise ValueError("nonfinite coordinate")
        values.append({"id": identifier, "x": x})
    return {"profile": profile, "markers": values}
