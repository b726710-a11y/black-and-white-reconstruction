"""Verify private Ghidra passes and lower two straight-line initializer shapes offline."""
import argparse
from collections import Counter
import json
from hashlib import sha256
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.pe_plan import DIGESTS, SYMBOL_REVISION, intervals, require, text_range, verified


def initializer(raw):
    """Emit memory effects with explicit register widths. Never execute addresses.

    Scope is flat 32-bit data, forward string operations and a balanced register
    save area disjoint from the data. Flags, aliasing with the frame, exceptions
    and post-return register values are outside the model.
    """
    require(0 < len(raw) <= 65536, "initializer byte budget")
    names = ("eax", "ecx", "edx", "ebx", "esp", "ebp", "esi", "edi")
    stack, body = [], []
    at = 0

    def take(size=1):
        nonlocal at
        require(at+size <= len(raw), "truncated initializer")
        start = at
        at += size
        return int.from_bytes(raw[start:at], "little")

    def reg(n, bits):
        require(n != 4 and (bits != 8 or n < 4), "unsupported register")
        return names[n] if bits == 32 else f"low{bits}({names[n]})"

    while at < len(raw):
        start = at
        op = take()
        width = 32
        if op == 0x66:
            width, op = 16, take()
            require(op in (0x89, 0x8b, 0xa1, 0xa3, 0xa5, 0xab), "unsupported word instruction")
        elif op in (0x88, 0x8a, 0xa0, 0xa2, 0xa4, 0xaa):
            width = 8
        if op == 0xc3:
            require(not stack and at == len(raw), "unbalanced or early return")
            return body + [(start, "return")]
        if 0x50 <= op <= 0x5f:
            name = reg(op % 8, 32)
            if op < 0x58:
                stack.append(name)
                line = f"save({name})"
            else:
                require(stack and stack.pop() == name, "register restore mismatch")
                line = f"restore({name})"
        elif op == 0x33:
            m = take()
            require(m >= 192 and (m & 7) == (m >> 3 & 7), "unexpected xor")
            line = reg(m & 7, 32) + " = 0"
        elif 0xb8 <= op <= 0xbf:
            line = f"{reg(op-0xb8, 32)} = 0x{take(4):08x}"
        elif op in (0x88, 0x89, 0x8a, 0x8b, 0xa0, 0xa1, 0xa2, 0xa3, 0xc7):
            m = 5 if 0xa0 <= op <= 0xa3 else take()
            require(m & 0xc7 == 5 and (op != 0xc7 or m == 5), "non-absolute data access")
            loc = f"data{width}[0x{take(4):08x}]"
            value = f"0x{take(4):08x}" if op == 0xc7 else reg(m >> 3 & 7, width)
            line = f"{value} = {loc}" if op in (0x8a, 0x8b, 0xa0, 0xa1) else f"{loc} = {value}"
        elif op in (0xa4, 0xa5, 0xaa, 0xab, 0xf3):
            repeat = op == 0xf3
            if repeat:
                op = take()
                require(op in (0xa5, 0xab), "unsupported repeated operation")
            inc = width // 8
            move = op in (0xa4, 0xa5)
            source = f"data{width}[esi]" if move else reg(0, width)
            line = f"data{width}[edi] = {source}, edi += {inc}"
            if move:
                line += f", esi += {inc}"
            if repeat:
                line = "while ecx != 0 { " + line + ", ecx -= 1 }"
        else:
            raise ValueError(f"unmodeled initializer operation at byte {start}")
        body.append((start, line))
    raise ValueError("missing return")


def read_private(path, limit):
    require(not path.is_symlink() and path.is_file() and path.stat().st_size <= limit,
            "missing, indirect or oversized analysis record")
    return path.read_bytes()


def check_pass(folder, selected):
    require(folder.is_dir() and not folder.is_symlink(), "invalid pass directory")
    require(read_private(folder/"finished", 12) == str(len(selected)).encode(), "unfinished analysis")
    seen = {}
    for row in read_private(folder/"index.tsv", 32 << 20).decode().splitlines():
        key, status, decoded, digest, note = row.split("\t", 4)
        require(key in selected and key not in seen and decoded.isdecimal(), "bad entry inventory")
        n = int(decoded)
        require(status in ("emitted", "review", "failed", "empty", "overlap", "no_instruction"),
                "unknown pass status")
        if status in ("emitted", "review"):
            sub = folder/key[:5]
            require(not sub.is_symlink() and n > 0, "indirect folder or empty entry")
            code = read_private(sub/(key+".c"), 8 << 20)
            require(b"{" in code and sha256(code).hexdigest() == digest, "changed or empty output")
            signals = (b"WARNING", b"halt_baddata", b"unaff_", b"in_stack_")
            if note or any(s in code for s in signals):
                require(status=="review", "missing review flag")
        else:
            require(digest == "-", "inconsistent entry status")
        seen[key] = (status, n)
    require(set(seen) == set(selected), "incomplete entry inventory")
    return seen


def lower_pair(image, plan, selected):
    keys = sorted(selected)
    require(len(keys) == 2, "expected a wrapper and an initializer")
    lo, _ = text_range(image)
    pe, = struct.unpack_from("<I", image, 60)
    start = pe+24+struct.unpack_from("<H", image, pe+20)[0]
    sections = (start+40*i for i in range(struct.unpack_from("<H", image, pe+6)[0]))
    offset = next(struct.unpack_from("<I", image, i+20)[0] for i in sections
                  if image[i:i+8].rstrip(b"\0") == b".text")
    (a, end), (dest, stop) = (plan[k] for k in keys)
    wrapper = image[offset+a-lo:offset+end-lo]
    require(len(wrapper) == 5 and wrapper[0] == 0xe9 and
            end + struct.unpack_from("<i", wrapper, 1)[0] == dest, "unexpected wrapper")
    statements = initializer(image[offset+dest-lo:offset+stop-lo])
    return [(a, f"tail_call(0x{dest:08x})")] + [(dest+i, line) for i, line in statements]


def audit(profile, image, folder, linear_output=None):
    binary_hash, map_hash = DIGESTS[profile]
    raw = verified(image, 12 << 20, binary_hash)
    lo, hi = text_range(raw)
    symbols = verified(folder/"symbols.txt", 32 << 20, map_hash)
    rows = list(intervals(symbols.decode(), lo, hi))
    expected = {f"{a:08x}": f"{a:08x}\t{b:08x}\t{k}\t{s}" for a,b,k,s in rows}
    spans = {f"{a:08x}": (a,b) for a,b,_,_ in rows}
    unresolved = set(expected)
    accepted = {}
    counts = {}
    for run, filename in (("analysis","functions"), ("second","retry"),
                          ("normalized","remaining"), ("extended","extended")):
        lines = read_private(folder/(filename+".tsv"), 32 << 20).decode().splitlines()
        selected = {line[:8] for line in lines}
        require(len(lines) == len(selected) and selected <= unresolved and
                all(expected[line[:8]] == line for line in lines), "inconsistent retry plan")
        if run == "analysis":
            require(selected == unresolved, "partial first pass")
        index = check_pass(folder/run, selected)
        counts[run] = dict(Counter(status for status,_ in index.values()))
        for key, result in index.items():
            if result[0] in ("emitted","review"):
                unresolved.remove(key)
                accepted[key] = result
    pair = {k for k in unresolved if expected[k].split("\t")[3].startswith("_$E_")}
    output = lower_pair(raw, spans, pair)
    data = "".join(f"{address:08x}\t{line}\n" for address,line in output).encode()
    if linear_output:
        with linear_output.open("xb") as dest:
            dest.write(data)
    return dict(profile=profile, symbol_revision=SYMBOL_REVISION, image_sha256=binary_hash,
                entries=len(rows), passes=counts, pseudocode=len(accepted),
                review=sum(s=="review" for s,_ in accepted.values()),
                decoded_size_differs=sum(n!=spans[k][1]-spans[k][0] for k,(_,n) in accepted.items()),
                outside_intervals=hi-lo-sum(b-a for a,b in spans.values()),
                linear_only=len(pair), linear_statements=len(output),
                linear_sha256=sha256(data).hexdigest(), unresolved=len(unresolved-pair),
                source_reconstructed=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=DIGESTS)
    parser.add_argument("image", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--linear-output", type=Path)
    try:
        print(json.dumps(audit(**vars(parser.parse_args()))))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
