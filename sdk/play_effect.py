"""Read the three cells used by the post-movie BW trail from a local installation."""
from hashlib import sha256
from pathlib import Path

from . import slots

FILE = "intro.bwfx"
MAGIC = b"BWFX01\r\n"
SIZE = len(MAGIC) + 96 * 32 * 4
DIGEST = "3d46e8c2056aabb944790c9b6df958986072afa022c885d4f9be12cd57a9ba45"
_PLANES = (("misc0.raw", 3, "3475798c4c2a28b0ec025fdceb99b6eea1c42c2e6c250b92ac3e813e47ad0e86"),
           ("misc0a.raw", 1, "fceb8aa971ccfcdd07cc01c552f6a12bb2dddd85456448b4ee56cbb38c616293"))


def pack(rgb, alpha):
    """Interleave local RGB and alpha planes from cells 48, 49 and 50 only."""
    if len(rgb) != 256 * 256 * 3 or len(alpha) != 256 * 256:
        raise ValueError("invalid BW effect plane size")
    result = bytearray(MAGIC)
    for y in range(6 * 32, 7 * 32):
        for x in range(3 * 32):
            at = y * 256 + x
            result.extend(rgb[at * 3:at * 3 + 3])
            result.append(alpha[at])
    return bytes(result)


def validate(data):
    if len(data) != SIZE or not data.startswith(MAGIC) or sha256(data).hexdigest() != DIGEST:
        raise ValueError("unverified BW intro effect")
    return data


def read(directory):
    planes = []
    for name, channels, expected in _PLANES:
        data = slots.read(slots.direct(Path(directory) / name), 256 * 256 * channels)
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"unverified BW effect input {name}")
        planes.append(data)
    return validate(pack(*planes))
