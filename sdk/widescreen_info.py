"""Read the full widescreen transition duration from a supplied Scripts/info.dat.

The two supported Info blocks have distinct lengths and record offsets.
Identify the record by the surrounding tables before reading its duration.
No game executable, script or network access is required.
"""
import argparse
import json
import math
from pathlib import Path
import struct


PAYLOAD = {"bw120": 0x8e186, "ci": 0x99206}
HEADER = struct.Struct("<40sI")
GUIDANCE = struct.Struct("<34I")
HELP = struct.Struct("<ffii")
REACTION = struct.Struct("<7I2fIfI4f2ifI")
# Balance.cpp places the help system between influence and alignment.
# Each count is a count of rows, not a byte offset.
GUIDANCE_ROWS = 22
REACTION_ROWS = 41
ALIGNMENT_SIZE = 7 * 14 * 4
LEFT = 6 * 4 + GUIDANCE_ROWS * GUIDANCE.size + 3 * 4
RIGHT = HELP.size + ALIGNMENT_SIZE + REACTION_ROWS * REACTION.size


def require(ok, message):
    if not ok:
        raise ValueError(message)


def normal(value):
    """The measured tables use finite binary32 normals and zero."""
    return math.isfinite(value) and (value == 0 or abs(value) >= 2.0**-126)


def neighbors(data, at):
    """Validate surrounding tables without examining any of the four help fields."""
    start = at - LEFT
    belief = struct.unpack_from("<6f", data, start)
    if not all(normal(x) for x in belief) or not any(belief):
        return False
    start += 24
    for i in range(GUIDANCE_ROWS):
        samples = GUIDANCE.unpack_from(data, start + i * GUIDANCE.size)
        if not samples[0]:
            return False
        # A nonempty run of sample IDs, padded with zeroes when short.
        if 0 in samples and any(samples[samples.index(0):]):
            return False
    radii = struct.unpack_from("<3f", data, at - 12)
    if not all(normal(x) and x > 0 for x in radii):
        return False
    alignment = struct.unpack_from("<98f", data, at + HELP.size)
    if not all(normal(x) for x in alignment) or not min(alignment) < 0 < max(alignment):
        return False
    start = at + HELP.size + ALIGNMENT_SIZE
    for i in range(REACTION_ROWS):
        row = REACTION.unpack_from(data, start + i * REACTION.size)
        if (any(row[k] not in (0, 1) for k in (5, 6, 9)) or
                not all(normal(row[k]) for k in (7, 8, 10, 12, 13, 14, 15, 18)) or
                not row[7] > 0 or not 0 <= row[8] <= 1 or not 0 <= row[12] <= row[13] or
                not -1 <= row[16] < 17 or not -1 <= row[17] < 17 or row[19] > 2):
            return False
    return True


def decode(profile, data):
    require(profile in PAYLOAD and len(data) == HEADER.size + PAYLOAD[profile],
            "unsupported edition or Info block size")
    name, size = HEADER.unpack_from(data)
    require(name == b"LiOnHeAdInfo".ljust(40, b"\0") and size == PAYLOAD[profile],
            "invalid Info segment")
    # Search all byte positions, including unaligned binary records. Reject
    # ambiguous matches even if only one candidate's duration looks usable.
    found = None
    for at in range(HEADER.size + LEFT, len(data) - RIGHT + 1):
        reaction = at + HELP.size + ALIGNMENT_SIZE
        # First reject impossible boolean flags and an empty maximum distance.
        if (data[reaction + 31] == 0 or data[reaction + 20] > 1 or data[reaction + 24] > 1 or
                data[reaction + 36] > 1):
            continue
        if neighbors(data, at):
            require(found is None, "ambiguous help system tables")
            found = at
    require(found is not None, "missing help system tables")
    distance, seconds, base, per_word = HELP.unpack_from(data, found)
    require(normal(distance) and distance > 0 and base > 0 and per_word > 0,
            "invalid help system parameters")
    require(normal(seconds) and seconds > 0, "invalid transition duration")
    milliseconds = round(seconds * 1000)
    require(0 < milliseconds <= 0xffffffff and
            struct.pack("<f", milliseconds / 1000) == struct.pack("<f", seconds),
            "duration cannot be represented in whole milliseconds")
    return dict(profile=profile, help_system_offset=found, duration_offset=found + 4,
                transition_ms=milliseconds, display_samples_verified=False)


def read(profile, path):
    with Path(path).open("rb") as stream:
        return decode(profile, stream.read(HEADER.size + max(PAYLOAD.values()) + 1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=PAYLOAD)
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    print(json.dumps(read(args.profile, args.file)))
