"""Read-only terrain samples and a shared triangle surface for rendering and picking."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import math
import re
import struct
from types import MappingProxyType

STEP = 10
RISE = 0.67
BLOCK = 16
STRIDE = 2520
HEADER = 1052
MAX_BYTES = 16 << 20
Point = tuple[int, int]
Vertex = tuple[float, float, float]
Face = tuple[int, int, int]


def _byte(value, description):
    if type(value) is not int or not 0 <= value <= 255:
        raise ValueError(f"{description} must be an integer in 0..255")


def coordinate(key: str) -> Point:
    """Decode one canonical SDK key shared by terrain samples and map objects."""
    match = re.fullmatch(r"x(0|[1-9][0-9]{0,2}0)_z(0|[1-9][0-9]{0,2}0)", key) if isinstance(key, str) else None
    if not match:
        raise ValueError(f"{key!r} must use xX_zZ with canonical multiples of 10")
    x, z = map(int, match.groups())
    if max(x, z) > 5110:
        raise ValueError(f"{key} outside absolute grid 0..5110")
    return x, z


def coordinates(fields: Mapping[str, int]) -> dict[Point, int]:
    """Convert canonical SDK terrain keys to absolute integer coordinate pairs."""
    if not isinstance(fields, Mapping):
        raise ValueError("expected a mapping of x160_z320 style altitude fields")
    result = {}
    for key, altitude in fields.items():
        x, z = coordinate(key)
        _byte(altitude, key)
        result[x, z] = altitude
    return result


@dataclass(frozen=True, slots=True)
class Sample:
    altitude: int
    flags: int = 0

    def __post_init__(self):
        _byte(self.altitude, "altitude")
        _byte(self.flags, "cell flags")

    @property
    def split(self):
        return bool(self.flags & 0x80)

    @property
    def dry(self):
        """Placement eligibility follows the editor's byte-level filter."""
        return not (self.flags & 0x70) and self.altitude >= 5


@dataclass(frozen=True, slots=True)
class Hit:
    triangle: int
    cell: Point
    position: Vertex
    weights: tuple[float, float, float]


@dataclass(frozen=True, slots=True)
class Geometry:
    vertices: tuple[Vertex, ...]
    triangles: tuple[Face, ...]
    dry_cells: Mapping[Point, int]
    _first: Mapping[Point, int]

    def _weights(self, triangle, x, z):
        """Projected barycentric coordinates in exactly the published face order."""
        a, b, c = (self.vertices[i] for i in self.triangles[triangle])
        dx, dz = x - c[0], z - c[2]
        ax, az = a[0] - c[0], a[2] - c[2]
        bx, bz = b[0] - c[0], b[2] - c[2]
        det = ax * bz - bx * az
        u = (dx * bz - dz * bx) / det
        v = (dz * ax - dx * az) / det
        return u, v, 1.0 - u - v

    def pick(self, x: float, z: float) -> Hit | None:
        """Vertical pick in absolute world coordinates, including masked geometry."""
        if not (math.isfinite(x) and math.isfinite(z)):
            raise ValueError("nonfinite terrain position")
        x0, z0 = math.floor(x / STEP) * STEP, math.floor(z / STEP) * STEP
        # The positive-side owner wins a shared edge. Also admit the outer rim.
        for u in ((x0, x0 - STEP) if x == x0 else (x0,)):
            for v in ((z0, z0 - STEP) if z == z0 else (z0,)):
                first = self._first.get((u, v))
                if first is None:
                    continue
                for index in (first, first + 1):
                    weights = self._weights(index, x, z)
                    if min(weights) >= -1e-12:
                        y = sum(self.vertices[i][1] * w for i, w in zip(self.triangles[index], weights))
                        return Hit(index, (u, v), (x, y, z), weights)
        return None

    def height(self, x: float, z: float) -> float | None:
        hit = self.pick(x, z)
        return hit.position[1] if hit else None


@dataclass(frozen=True, slots=True)
class Terrain:
    """Cells are keyed by absolute world X,Z and remain independent of overrides."""
    cells: Mapping[Point, Sample]

    def __post_init__(self):
        if not 1 <= len(self.cells) <= 255 * BLOCK * BLOCK:
            raise ValueError("terrain requires 1..65280 samples")
        snapshot = dict(self.cells)
        for key, sample in snapshot.items():
            if (not isinstance(key, tuple) or len(key) != 2 or not isinstance(sample, Sample)
                    or any(type(c) is not int or c % STEP or not 0 <= c < 32 * BLOCK * STEP for c in key)):
                raise ValueError(f"invalid sample or absolute cell coordinate {key!r}")
        object.__setattr__(self, "cells", MappingProxyType(snapshot))

    def geometry(self, overrides: Mapping[Point, int] | None = None) -> Geometry:
        """Build a fresh indexed surface. Overrides replace altitude bytes only."""
        changes = {}
        if overrides is not None:
            if not isinstance(overrides, Mapping) or len(overrides) > len(self.cells):
                raise ValueError("expected a bounded mapping of altitude overrides")
            for key, value in overrides.items():
                if key not in self.cells or any(type(c) is not int for c in key):
                    raise ValueError(f"unknown terrain override coordinate {key!r}")
                _byte(value, f"override at {key!r}")
                changes[key] = value

        vertices, triangles = [], []
        by_point, first, dry = {}, {}, {}

        def corner(x, z):
            key = x, z
            if key not in by_point:
                # The neighboring block owns the shared edge. A missing neighbor
                # contributes a zero-height rim, never an additional cell.
                owner = self.cells.get(key)
                altitude = changes.get(key, owner.altitude if owner else 0)
                by_point[key] = len(vertices)
                vertices.append((float(x), altitude * RISE, float(z)))
            return by_point[key]

        for (x, z), sample in self.cells.items():
            altitude = changes.get((x, z), sample.altitude)
            if Sample(altitude, sample.flags).dry:
                dry[x, z] = altitude
            a, b = corner(x, z), corner(x + STEP, z)
            c, d = corner(x, z + STEP), corner(x + STEP, z + STEP)
            first[x, z] = len(triangles)
            if sample.split:
                triangles.extend(((c, b, a), (b, c, d)))
            else:
                triangles.extend(((a, d, b), (d, a, c)))
        return Geometry(tuple(vertices), tuple(triangles), MappingProxyType(dry), MappingProxyType(first))


def _samples(data: bytes | bytearray):
    """Yield the authoritative sample addresses. Exhaust to validate the directory."""
    if not isinstance(data, (bytes, bytearray)) or not HEADER <= len(data) <= MAX_BYTES:
        raise ValueError("LND expected 1052 bytes through 16 MiB")
    count = struct.unpack_from("<I", data)[0] - 1
    stride, texture_count = struct.unpack_from("<I8xI", data, 1036)
    if not 1 <= count <= 255 or stride != STRIDE or texture_count > 256:
        raise ValueError("unsupported LND header or block stride")

    offset = HEADER
    for page in range(texture_count):
        if offset + 20 > len(data):
            raise ValueError(f"truncated LND texture header {page}")
        length = struct.unpack_from("<I", data, offset + 16)[0]
        offset += 16 + length
        if length < 4 or offset > len(data):
            raise ValueError(f"invalid LND texture length {page}")
    if offset + count * STRIDE > len(data):
        raise ValueError("truncated LND block array")

    expected = bytearray(1024)
    for number in range(1, count + 1):
        index, x, z, bx, bz = struct.unpack_from("<IffII", data, offset + 2312)
        origin = bx * BLOCK * STEP, bz * BLOCK * STEP
        if (index != number or max(bx, bz) >= 32 or origin != (x, z)
                or expected[32 * bx + bz] or data[4 + 32 * bx + bz] != number):
            raise ValueError(f"inconsistent LND block index or absolute origin at block {number}")
        expected[32 * bx + bz] = number
        # Stored columns and rows contain 17 entries. Only the first 16 own cells.
        for local_x in range(BLOCK):
            for local_z in range(BLOCK):
                pos = offset + 8 * ((BLOCK + 1) * local_x + local_z)
                key = origin[0] + STEP * local_x, origin[1] + STEP * local_z
                yield key, pos
        offset += STRIDE
    if data[4:1028] != expected:
        raise ValueError("unexpected LND block directory entries")


def decode(data: bytes | bytearray) -> Terrain:
    """Decode the indexed LND geometry section. Materials are outside this API."""
    return Terrain({key: Sample(data[pos + 4], data[pos + 6]) for key, pos in _samples(data)})


def with_altitudes(data: bytes | bytearray, edits: Mapping[Point, int]) -> bytes:
    """Return a runtime copy. Alter only the altitude byte of each owned cell."""
    if not isinstance(edits, Mapping) or len(edits) > 255 * BLOCK * BLOCK:
        raise ValueError("expected bounded terrain overrides")
    changes = dict(edits)
    if any(not isinstance(key, tuple) or len(key) != 2 or any(type(c) is not int for c in key)
           for key in changes):
        raise ValueError("expected integer terrain coordinates")
    result = None
    for key, pos in _samples(data):
        if key in changes:
            altitude = changes.pop(key)
            _byte(altitude, f"override at {key!r}")
            if result is None:
                result = bytearray(data)
            result[pos + 4] = altitude
    if changes:
        raise ValueError(f"unknown terrain override coordinate {next(iter(changes))!r}")
    return bytes(data if result is None else result)


def synthetic() -> Terrain:
    """One original test block at (160,320), alternating both diagonal orientations."""
    return Terrain({(160 + STEP * u, 320 + STEP * v): Sample(20 + u + v, 0x80 * ((u + v) % 2))
                    for u in range(BLOCK) for v in range(BLOCK)})
