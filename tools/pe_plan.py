"""Build a private, reproducible PE32 analysis plan from verified inputs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import struct

# This pin identifies the symbol inventory, not an implementation of either game.
SYMBOL_REVISION = "e8b8f6a2896c8360db247ac94b4e8e56f3837e5c"
DIGESTS = {
    "bw120": ("9d879322dac5b9adbbda92db188dd6b4171866ec4d2438eb24976f0ae2b81348",
              "088608e5355068c7b78b88ac1fb7f6a1f0258ec1c1b20c257530e276d13c1790"),
    "ci": ("72345d04368a40ec22e2960aed9e43b57f63bc299dfad56cbcd4bbf8faea3636",
           "b360bf5dc7eaeb68c3bd123b2179af4fba23a8cf5ddfae321b8b5155301ecadd"),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def text_range(raw):
    require(len(raw) >= 64 and raw[:2] == b"MZ", "expected DOS header")
    pe, = struct.unpack_from("<I", raw, 60)
    require(64 <= pe <= len(raw)-24 and raw[pe:pe+4] == b"PE\0\0", "expected PE header")
    arch, count, size = struct.unpack_from("<HH12xH", raw, pe+4)
    require(arch == 0x14c and 1 <= count <= 96 and size >= 96, "expected x86 PE32")
    opt = pe+24
    require(opt+size+40*count <= len(raw), "truncated section table")
    magic, base = struct.unpack_from("<H26xI", raw, opt)
    require(magic == 0x10b, "expected 32-bit optional header")
    ranges = []
    for i in range(count):
        name, length, rva, disk, offset = struct.unpack_from("<8sIIII", raw, opt+size+40*i)
        if name.rstrip(b"\0") == b".text":
            require(length and disk and offset >= opt+size+40*count and offset+disk <= len(raw)
                    and base+rva+length <= 2**32, "invalid .text bounds")
            # One image has file padding, the other has a zero-filled virtual tail.
            ranges.append((base+rva, base+rva+min(length,disk)))
    require(len(ranges) == 1, "expected a single .text section")
    return ranges[0]


def intervals(symbols, lo, hi):
    records = {}
    for line in symbols.splitlines():
        if "type:function" not in line:
            continue
        row = re.fullmatch(r"([^\t]+) = \.text:0x([a-fA-F0-9]{8}); // type:function"
                           r"(?: size:0x([a-fA-F0-9]{1,8}))?(?: .*)?", line)
        require(row, "unrecognized function declaration")
        start, length = int(row[2],16), int(row[3] or "0",16)
        require(lo <= start < hi and start not in records, "outside .text or repeated function")
        records[start] = (length, row[1])
    require(records, "empty function map")
    order = sorted(records)
    for start, limit in zip(order, order[1:]+[hi]):
        length, name = records[start]
        end = start+length
        kind = "inferred" if not length else "clipped" if end > limit else "declared"
        yield start, limit if kind != "declared" else end, kind, name


def verified(path, limit, digest):
    with path.open("rb") as stream:
        raw = stream.read(limit+1)
    require(len(raw) <= limit and sha256(raw).hexdigest() == digest, "wrong edition or unverified input")
    return raw


def plan(profile, image, symbols, output):
    binary_hash, map_hash = DIGESTS[profile]
    lo, hi = text_range(verified(image, 12 << 20, binary_hash))
    rows = list(intervals(verified(symbols, 32 << 20, map_hash).decode(), lo, hi))
    with output.open("x", encoding="utf-8", newline="\n") as dest:
        for start, end, kind, name in rows:
            dest.write(f"{start:08x}\t{end:08x}\t{kind}\t{name}\n")
    return dict(profile=profile, symbol_revision=SYMBOL_REVISION, image_sha256=binary_hash,
                map_sha256=map_hash, plan_sha256=sha256(output.read_bytes()).hexdigest(),
                text_bytes=hi-lo, entries=len(rows), interval_bytes=sum(b-a for a,b,_,_ in rows),
                inferred=sum(k=="inferred" for _,_,k,_ in rows),
                clipped=sum(k=="clipped" for _,_,k,_ in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=DIGESTS)
    for key in ("image", "symbols", "output"):
        parser.add_argument(key, type=Path)
    try:
        print(json.dumps(plan(**vars(parser.parse_args()))))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
