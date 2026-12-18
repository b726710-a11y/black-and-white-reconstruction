"""Decode the BW introduction's local animation pack for display only."""
import math
import struct

MAGIC = b"BWANM1\r\n"
FILE = "intro.bwanm"
LIMIT = 12 << 20
PARENTS = (-1,0,0,0,3,4,5,5,5,7,9,10,6,12,13,14,2,16,17,1,19,20)
BONES = len(PARENTS)
COUNT = 441
# ID, label suffix, duration in milliseconds, frames, cyclic flag.
SEVENTEEN = (
    (207, b"Attract_Your_Attention", 1666, 16, 1),
    (210, b"Beckon", 2833, 29, 0),
    (223, b"Couple_Kiss_Man", 5133, 52, 0),
    (224, b"Couple_Kiss_Woman", 5133, 52, 0),
    (229, b"Crowd_Lost", 4266, 42, 1),
    (334, b"Panic_Man", 2866, 28, 1),
    (335, b"Panic_Woman", 2866, 28, 1),
    (379, b"Skip02", 4733, 47, 1),
    (383, b"Sprint_Run_Man", 800, 8, 1),
    (384, b"Sprint_Run_Woman", 800, 8, 1),
    (385, b"Stand", 1000, 10, 1),
    (390, b"Swim2", 1000, 10, 1),
    (392, b"Talk1_Male", 3833, 38, 1),
    (393, b"Talk2_Female", 4333, 43, 1),
    (407, b"Turn_180", 1333, 14, 0),
    (418, b"Waiting_Impateintly", 5600, 56, 1),
    (427, b"Walk_Man", 1000, 10, 1),
)
FIFTEEN = tuple(row for row in SEVENTEEN if row[0] not in (334, 335))
EARLIER = tuple(row for row in FIFTEEN if row[0] not in (229, 390, 418))
# Keep the previous body as an exact prefix. Entries here describe source
# assets only. Actor selection and the completion clock belong to the VM.
CLIPS = SEVENTEEN + (
    (204, b"Ambient2", 6666, 66, 1),
    (267, b"F_dance_C", 4000, 40, 1),
    (272, b"Gossip_Man", 6000, 60, 1),
    (273, b"Gossip_Woman_1", 4600, 46, 1),
    (279, b"Hug", 3466, 35, 0),
    (307, b"Landed_From_Back", 4866, 49, 0),
    (311, b"Look_At_Hand", 4000, 40, 1),
    (323, b"Out_Of_Pray", 1266, 12, 1),
    (340, b"Pick_Up_Sticks", 3333, 33, 1),
    (343, b"Pray", 3633, 36, 1),
    (397, b"Thank_You", 4266, 42, 1),
    (398, b"Thank_You_Female", 7333, 73, 1),
    (399, b"Thrown", 4166, 41, 1),
    (413, b"Waiting_For_Ball_2", 2500, 25, 1),
)


def _extent(rows):
    return 16 + sum(20 + frames * BONES * 48 for _, _, _, frames, _ in rows)


SIZE = _extent(CLIPS)
PACKS = {_extent(rows): rows for rows in (EARLIER, FIFTEEN, SEVENTEEN, CLIPS)}


def _check(ok, detail):
    if not ok:
        raise ValueError(f"Unsupported BW intro animation ({detail})")


def check_binding(rig):
    """The animation keys address bone indices in this fixed hierarchy."""
    _check(len(rig) >= 32 + 52*BONES and rig[:8] == b"BWRIG1\r\n" and
           struct.unpack_from("<I", rig, 20)[0] == BONES and
           all(struct.unpack_from("<i", rig, 32 + i*52)[0] == parent
               for i, parent in enumerate(PARENTS)), "rig hierarchy")


def _layout(data):
    _check(len(data) <= LIMIT and data[:8] == b"LiOnHeAd", "pack")
    cursor = 8
    spans = []
    for index in range(COUNT + 1):
        wanted = b"Body" if index == COUNT else f"Julien{index}".encode("ascii")
        _check(cursor + 36 <= len(data), "short segment")
        name, size = struct.unpack_from("<32sI", data, cursor)
        cursor += 36
        _check(name == wanted.ljust(32, b"\0") and cursor + size <= len(data), "segment")
        spans.append((cursor, size))
        cursor += size
    body, length = spans.pop()
    _check(cursor == len(data) and length == 8 + 92 * COUNT and
           struct.unpack_from("<4sI", data, body) == (b"MKJC", COUNT), "index")
    table = 8 + 8 * COUNT
    for i, (_, size) in enumerate(spans):
        _check(struct.unpack_from("<II", data, body + 8 + i*8) ==
               (table + i*84, size + 84), "header span")
    return body + table, spans


def _check_pose(bone, local):
    # Same basis convention as BWRIG1. A reflected, unweighted hand helper
    # remains at index 15. The wrists have a small skew in the input.
    _check(all(abs(x) <= (3 if bone == 0 else .32) for x in local[9:]), "translation")
    for a in range(3):
        for b in range(a + 1):
            dot = sum(local[3*a+j] * local[3*b+j] for j in range(3))
            _check(abs(dot - int(a == b)) < .0024, "basis")
    a,b,c,d,e,f,g,h,i = local[:9]
    det = a*(e*i-f*h) + b*(f*g-d*i) + c*(d*h-e*g)
    _check(abs(det - (-1 if bone == 15 else 1)) < .00001, "orientation")


def validate(data):
    """Validate a prepared, optional display pack before retaining it."""
    rows = PACKS.get(len(data))
    _check(rows is not None and struct.unpack_from("<8sII", data) ==
           (MAGIC, len(rows), BONES), "display header")
    cursor = 16
    for code, _, duration, count, cyclic in rows:
        *row, distance = struct.unpack_from("<4If", data, cursor)
        _check(row == [code, duration, count, cyclic] and
               (.05 <= distance < 11 if code in (267, 379, 383, 384, 407, 427) else distance == 0),
               "display clip")
        cursor += 20
        for _ in range(count):
            for i in range(BONES):
                _check_pose(i, struct.unpack_from("<12f", data, cursor))
                cursor += 48
    return data


def convert(data):
    """Convert only the observed human clips. No clock or game state is implied."""
    table, spans = _layout(data)
    result = bytearray(struct.pack("<8sII", MAGIC, len(CLIPS), BONES))
    for code, label, duration, count, cyclic in CLIPS:
        offset, size = spans[code]
        header = struct.unpack_from("<32sI5f7I", data, table + 84*code)
        name, ms, speed, distance, x, y, z, n, parts, total, sound, sounds, first, flags = header
        _check(name == (b"M_P_" + label).ljust(32, b"\0") and
               (ms, n, parts, total, sound, sounds, first, flags) ==
               (duration, count, 1, size+84, 1, 0, 84, 0x416 | (cyclic << 8)), "clip")
        _check(abs(distance - math.hypot(x, y, z)) < .000001 and
               abs(speed - distance/ms) < .000001, "distance")
        # Panic_Man has a one-off export residue on Z. Keep stationary
        # gestures at zero travel without rounding any of their pose keys.
        if code == 334 and (distance, x, y, z) == (2**-26, 0, 0, 2**-26):
            distance = 0.
        stride = 16 + 48*BONES
        _check(size == (4 + stride) * count, "frame span")
        result.extend(struct.pack("<4If", code, duration, count, cyclic, distance))
        for frame in range(count):
            # Stored offsets are relative to the 84-byte header, which the
            # cache places in a separate segment from this frame table.
            p = 84 + 4*count + stride*frame
            at = offset + p - 84
            _check(struct.unpack_from("<I", data, offset + 4*frame)[0] == p and
                   struct.unpack_from("<4I", data, at) == (p+4, p+8, BONES, p+16), "frame")
            root = list(struct.unpack_from("<12f", data, at+16))
            root[2::3] = [-v for v in root[2::3]]
            result.extend(struct.pack("<12f", *root))
            result.extend(data[at+64:at+stride])
    return validate(bytes(result))
