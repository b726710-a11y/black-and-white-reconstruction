"""Compare local container fingerprints with public metadata without fetching or opening images."""
import argparse
import json
from pathlib import Path
import re
import sys

if __package__:
    from .media import scan
else:
    from media import scan


INDEX = Path(__file__).resolve().parents[1] / "metadata/media.json"
ITEMS = {"bw120": ("black-white-win", (".zip",)),
         "ci": ("bnwci_202601", (".ccd", ".cue", ".img", ".sub"))}
DIGESTS = {"sha1": 40, "md5": 32, "crc32": 8}


def catalog(metadata, profile):
    """Keep only media checksums. Discard descriptions, user fields, reviews and local names."""
    identifier, suffixes = ITEMS[profile]
    if metadata["metadata"]["identifier"] != identifier:
        raise ValueError("unexpected archive identifier")
    records = {}
    for entry in metadata["files"]:
        ext = Path(entry["name"]).suffix.lower()
        if entry.get("source") != "original" or ext not in suffixes:
            continue
        if ext in records or not re.fullmatch("[1-9][0-9]*", entry["size"]):
            raise ValueError("ambiguous public media")
        records[ext] = {"size": int(entry["size"])}
        for key, width in DIGESTS.items():
            value = entry[key].lower()
            if not re.fullmatch(f"[0-9a-f]{{{width}}}", value):
                raise ValueError("invalid checksum")
            records[ext][key] = value
    if set(records) != set(suffixes):
        raise ValueError("missing public media")
    return {"identifier": identifier, "metadata_url": "https://archive.org/metadata/" + identifier,
            "records": {ext: records[ext] for ext in suffixes}}


def compare(rows, ref):
    """One local file per role. No success on mixtures, extra files or different containers."""
    found = {}
    for row in rows:
        ext = Path(row["path"]).suffix.lower()
        if ext in found:
            raise ValueError("duplicate input type")
        found[ext] = row
    result = {}
    for ext, record in ref["records"].items():
        if ext not in found:
            result[ext] = "missing"
        else:
            row = found.pop(ext)
            checks = ["size", *DIGESTS]
            result[ext] = "matched" if all(record[k] == row[k] for k in checks) else "different"
    result.update({k: "incomparable" for k in sorted(found)})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, choices=ITEMS)
    parser.add_argument("--metadata", type=Path, help="optionally check a local metadata snapshot against pinned values")
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        ref = json.loads(INDEX.read_bytes())[args.profile]
        if args.metadata and catalog(json.loads(args.metadata.read_bytes()), args.profile) != ref:
            raise ValueError("public metadata changed")
        rows, _ = scan(args.files, False, archive_checksums=True)
        checks = compare(rows, ref)
    except (OSError, KeyError, TypeError, ValueError, AttributeError, RuntimeError) as exc:
        parser.error(f"Cannot compare input files or verify metadata ({type(exc).__name__})")
    ok = all(v == "matched" for v in checks.values())
    print(json.dumps({"profile": args.profile, "identifier": ref["identifier"], "containers": checks,
                      "all_containers_match": ok, "installed_version_verified": False}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
