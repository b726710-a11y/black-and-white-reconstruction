"""Build a private near surface from an LND, with no external texture files.

The scalar material equations and sample order follow the CC0-1.0 reference
bw1-decomp 718eec1e7c44db60be5f9dd4386ccdfdbddbf173, LH3DIsland.cpp and
LH3DLandscape.cpp (BuildCoeff, ProcessTextureLine128, ProcessCell128 and
BlendCountry128). This vectorized implementation bakes the base surface only,
before dynamic shadows, footprints, overlays and lighting.
"""
from hashlib import sha256
from io import BytesIO
import struct

from . import terrain


def _weights(np):
    """Four 8x8 corner weights, sum 255. The last largest corner wins ties."""
    x, z = np.mgrid[0:16:2, 0:16:2]
    distance = np.stack([np.hypot(x - u, z - v) for u, v in ((0, 0), (0, 16), (16, 16), (16, 0))])
    strength = np.maximum(14 - distance, 0)
    weights = (strength * (255 / strength.sum(axis=0))).astype(np.int32)
    weights[3 - weights[::-1].argmax(axis=0), x // 2, z // 2] += 255 - weights.sum(axis=0)
    return weights


def _regions(np, raw, start, materials, countries):
    # Each country stores a 4-byte prefix then 256 (first, second, blend)
    # records. Each material starts with a 16-bit type preceding the pixels.
    pixels = start + countries * 3076
    noise = pixels + materials * 131074
    if noise + 2 * 65536 > len(raw):
        raise ValueError("truncated LND near surface")
    regions = np.ndarray((countries, 256, 3), "<u4", raw, start + 4, (3076, 12, 4))
    if (regions[:, :, :2] >= materials).any() or (regions[:, :, 2] > 255).any():
        raise ValueError("invalid LND material or blend")
    # The 128 path reads even positions of each 256x256 source. Noise and
    # bump in a saved LND are already prepared for use, one byte per sample.
    textures = np.ndarray((materials, 128, 128), "<u2", raw, pixels + 2, (131074, 1024, 4))
    maps = np.ndarray((2, 128, 128), "u1", raw, noise, (65536, 512, 2))
    return regions, textures, maps[0].astype(np.int32), maps[1].astype(np.int32)


def _shade(np, regions, area, level, textures, bump, x, z):
    first, second, blend = regions[area, level].transpose(2, 0, 1)
    a, b = textures[first, x, z], textures[second, x, z]
    # Interpolate unpacked RGB555 with a denominator of 256. Apply the bump
    # before reducing to four bits. Quantize before mixing adjacent regions.
    rgb = np.empty((*level.shape, 3), np.int32)
    for channel, shift in enumerate((10, 5, 0)):
        base = ((a >> shift) & 31) * blend + ((b >> shift) & 31) * (256 - blend)
        rgb[..., channel] = np.minimum((base * bump) >> 16, 15)
    return rgb


def _block(np, heights, flags, weights, regions, textures, noise, bump, x, z):
    # First axis is world X, matching the layout of the saved 17x17 grid.
    def corners(values):
        return (values[:-1, :-1], values[:-1, 1:], values[1:, 1:], values[1:, :-1])

    def expand(values):
        return values.repeat(8, axis=0).repeat(8, axis=1)

    altitude = sum(w * expand(h) for w, h in zip(weights, corners(heights)))
    level = np.minimum((altitude >> 8) + noise, 255)
    countries = corners(flags & 15)
    if any((area >= len(regions)).any() for area in countries):
        raise ValueError("invalid LND country index")

    def shade(area):
        return _shade(np, regions, expand(area), level, textures, bump, x, z)

    rgb = shade(countries[0])
    if any((area != countries[0]).any() for area in countries[1:]):
        mixed = weights[0][..., None] * rgb
        for w, area in zip(weights[1:], countries[1:]):
            mixed += w[..., None] * shade(area)
        rgb = mixed // 255

    # The shore uses signed noise, unlike the unsigned altitude lookup.
    shore = altitude + 4 * ((noise + 128) % 256 - 128)
    opacity = np.array([0, 0, 0, 1, 2, 4, 6, 8, 9, 10, 10, 11, 12, 13, 14, 15], dtype="u1")
    index = 15 - (950 - np.clip(shore, 512, 950)) * 15 // 438
    alpha = np.where(altitude >= 1024, 15, opacity[index])
    water = expand((flags[:-1, :-1] & 0x200) != 0) | (altitude < 256)
    result = np.empty((128, 128, 4), dtype="u1")
    result[..., :3] = 17 * rgb
    result[..., 3] = 17 * alpha
    result[water] = 0
    return result.transpose(1, 0, 2)


def bake(raw):
    """Return a lossless RGBA8 PNG with the UV bounds of the distant atlas."""
    import numpy as np
    from PIL import Image

    grid = terrain.decode(raw)
    count = struct.unpack_from("<I", raw)[0] - 1
    materials, countries, _, ms, cs, pages = struct.unpack_from("<6I", raw, 1028)
    if not (1 <= materials <= 128 and 1 <= countries <= 16 and (ms, cs) == (131074, 3076)
            and 1 <= pages <= 32):
        raise ValueError("unsupported LND near surface layout")
    start = terrain.HEADER
    for _ in range(pages):
        if struct.unpack_from("<I", raw, start + 16)[0] != 65664 or raw[start+100:start+104] != b"DXT3":
            raise ValueError("expected LND distant BC2 page")
        start += 16 + 65664
    regions, textures, noise, bump = _regions(np, raw, start + count * terrain.STRIDE, materials, countries)
    cells = np.ndarray((count, 17, 17, 8), "u1", raw, start, (terrain.STRIDE, 136, 8, 1))
    blocks = [(i // 32, i % 32, n - 1) for i, n in enumerate(raw[4:1028]) if n]
    xs, zs, _ = zip(*blocks)
    left, top = min(xs), min(zs)
    atlas = Image.new("RGBA", ((max(xs) + 1 - left) * 128, (max(zs) + 1 - top) * 128))
    weights = np.tile(_weights(np), (1, 16, 16))
    x, z = np.ogrid[:128, :128]
    for bx, bz, n in blocks:
        block = cells[n]
        heights = block[..., 4].copy()
        flags = block[..., 6].astype(np.int32) + 256 * block[..., 7].astype(np.int32)
        # A terrain layer edits only the owning neighbour. Refresh the two
        # stored seam copies in memory, leaving unmatched outer texels intact.
        for u, v in [(16, i) for i in range(17)] + [(i, 16) for i in range(16)]:
            owner = grid.cells.get(((bx * 16 + u) * terrain.STEP, (bz * 16 + v) * terrain.STEP))
            if owner:
                heights[u, v] = owner.altitude
                flags[u, v] = owner.flags
        pixels = _block(np, heights, flags, weights, regions, textures, noise, bump, x, z)
        atlas.paste(Image.fromarray(pixels), ((bx - left) * 128, (bz - top) * 128))
    output = BytesIO()
    atlas.save(output, format="PNG", compress_level=2)
    return output.getvalue()


def prepare(ground, mesh):
    """Bind all three files. The optional presentation adds no new simulation input."""
    png = bake(ground)
    digest = sha256(ground)
    digest.update(mesh)
    digest.update(png)
    return png, (digest.hexdigest() + "\n").encode("ascii")
