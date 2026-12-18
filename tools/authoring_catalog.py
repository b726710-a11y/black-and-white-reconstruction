#!/usr/bin/env python3
"""Measure the two pinned authoring tools' Java declarations offline. No game inputs."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from check_authoring import PINS, digest, sources


def declarations(path):
    # Only the single-line declaration style of these pinned files is supported.
    body = path.read_text(encoding="utf-8").split("public enum " + path.stem + " {", 1)[1]
    result = {}
    for line in body.strip().splitlines():
        match = re.fullmatch(
            r'\s*(?:/\*\s*(\d+)\*/\s*)?(\w+)\((.*?)\)([,;])\s*((?://|/\*).*)?', line)
        if not match:
            raise ValueError(f"{path.name}: unsupported format at ordinal {len(result)}")
        ordinal, name, args, separator, comment = match.groups()
        comment = comment or ""
        if path.stem == "OPCode":
            label = re.match(r"//\s*(0x[0-9A-Fa-f]+|[0-9]+)\b", comment)
            ordinal = label and label[1]
        if ordinal is None or int(ordinal, 16 if ordinal.startswith("0x") else 10) != len(result):
            raise ValueError(f"{path.name}: inconsistent numbering at ordinal {len(result)}")
        if name in result:
            raise ValueError(f"{path.name}: duplicate name")
        result[name] = (len(result), args, comment)
        if separator == ";":
            return result
    raise ValueError(f"{path.name}: unterminated declaration list")


def summary(path, entries):
    stats = {
        "sha256": digest(path), "count": len(entries),
        "ordinal_range": [0, len(entries)-1], "labels_contiguous": True,
        "unknown_or_unused_name_tokens": sum(
            bool(re.search(r"(?:^|_)(?:UNKNOWN|UNK|UNUSED)\d*(?:_|$)", name)) for name in entries),
        "none_name": int("NONE" in entries),
        "never_found_comments": sum("never found" in c.lower() for _, _, c in entries.values()),
    }
    if path.stem == "NativeFunction":
        # Integer overloads with a positive count create ArgType.UNKNOWN argument entries.
        numeric = [args for _, args, _ in entries.values() if re.match(r"^[1-9]\d*\b", args)]
        stats.update(
            calls_with_untyped_arguments=len(numeric),
            untyped_argument_slots=sum(int(a.split(",")[0]) for a in numeric),
            of_these_calls_untyped_result=sum(bool(re.match(r"^\d+,\s*1\b", a)) for a in numeric),
            empty_constructors=sum(not a for _, a, _ in entries.values()),
        )
    return stats


def main():
    report = {"scope": "tool-side Java declarations only", "profiles": {}, "comparison": {}}
    raw = {}
    for profile, (repo, pin, version) in PINS.items():
        raw[profile] = {}
        record = {"commit": pin, "chl_version": version}
        with TemporaryDirectory() as work:
            folder = sources(repo, pin, Path(work), False) / "it/ld/bw/chl/model"
            for kind in ("OPCode", "NativeFunction"):
                path = folder / f"{kind}.java"
                entries = raw[profile][kind] = declarations(path)
                record[kind] = summary(path, entries)
                record[kind]["url"] = (f"https://github.com/Daniels118/{repo}/blob/{pin}/"
                                       + path.relative_to(work).as_posix())
        report["profiles"][profile] = record
    for kind, a in raw["bw120"].items():
        b = raw["ci"][kind]
        common = a.keys() & b.keys()
        report["comparison"][kind] = {
            "bw120_only_names": len(a.keys() - common), "ci_only_names": len(b.keys() - common),
            "common_names": len(common),
            "common_names_different_ordinal": sum(a[k][0] != b[k][0] for k in common),
            "common_names_different_constructor_text": sum(a[k][1] != b[k][1] for k in common),
        }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
