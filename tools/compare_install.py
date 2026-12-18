"""Compare two pairs of private directory inventories and emit aggregate counts only."""

import argparse
import json
import os
from pathlib import Path
import stat
import unicodedata

if __package__:
    from . import assess, inventory
else:
    import assess
    import inventory


STATES = ("added", "removed", "changed", "unchanged")
KINDS = {**inventory.BY_SUFFIX, ".lnd": "terrain", ".l3d": "mesh", ".anm": "animation", ".sad": "audio"}


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def read_inventory(folder, profile, identities):
    filename = f"installed-{profile}.json"
    flags = os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW
    with os.fdopen(os.open(filename, flags, dir_fd=folder), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("expected a regular inventory file")
        data = json.loads(stream.read(), object_pairs_hook=unique_keys)
        if inventory.stamp(info) != inventory.stamp(os.fstat(stream.fileno())):
            raise ValueError("inventory changed during read")
    if set(data) != {"schema", "profile", "file_count", "total_bytes", "files"}:
        raise ValueError("expected a directory inventory")
    rows = assess.validate(data, profile)
    files = {}
    for row in rows:
        if set(row) != {"path", "size", "sha1", "sha256", "kind"}:
            raise ValueError("unexpected inventory row")
        parts = [unicodedata.normalize("NFC", p.casefold()).rstrip(" .") for p in row["path"].split("/")]
        if profile == "bw120" and (
                any(p.replace(" ", "").replace("-", "").replace("_", "") == "creatureisle"
                    for p in parts[:-1])
                or parts[-1] in {"creatureisle.exe", "creatureisle-decrypted.exe"}):
            raise ValueError("expansion files inside the base inventory")
        if profile == "ci" and parts[-1] in {"runblack.exe", "runblack-decrypted.exe"}:
            raise ValueError("base executable inside the expansion inventory")
        digest = row["sha256"]
        identity = row["sha1"], row["size"]
        if identities.setdefault(digest, identity) != identity:
            raise ValueError("conflicting payload metadata")
        files["/".join(parts)] = (digest, row["size"])
    return files, (folder, filename, inventory.stamp(info))


def totals(files):
    return dict(file_count=len(files), total_bytes=sum(size for _, size in files.values()))


def delta(before, after):
    counts = dict.fromkeys(STATES, 0)
    sizes = {state: dict(before=0, after=0) for state in STATES}
    by_kind = {}
    for path in before.keys() | after.keys():
        if path not in before:
            state = "added"
        elif path not in after:
            state = "removed"
        else:
            state = "unchanged" if before[path] == after[path] else "changed"
        counts[state] += 1
        sizes[state]["before"] += before.get(path, (None, 0))[1]
        sizes[state]["after"] += after.get(path, (None, 0))[1]
        # Never pass an arbitrary private extension or manifest label to the output.
        kind = KINDS.get(Path(path).suffix, "other")
        by_kind.setdefault(kind, dict.fromkeys(STATES, 0))[state] += 1
    return dict(before=totals(before), after=totals(after), **counts,
                by_kind=dict(sorted(by_kind.items())), bytes_by_change=sizes)


def compare(before, after):
    profiles, identities, pending = {}, {}, []
    with inventory.directory(before) as first, inventory.directory(after) as last:
        if os.path.samestat(os.fstat(first), os.fstat(last)):
            raise ValueError("expected separate snapshot directories")
        for profile in assess.TARGETS:
            old, old_stamp = read_inventory(first, profile, identities)
            new, new_stamp = read_inventory(last, profile, identities)
            pending.extend((old_stamp, new_stamp))
            profiles[profile] = delta(old, new)
        for folder, name, stamp in pending:
            if inventory.stamp(os.stat(name, dir_fd=folder, follow_symlinks=False)) != stamp:
                raise ValueError("inventory changed during comparison")
    return dict(schema=1, profiles=profiles)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    try:
        result = compare(args.before, args.after)
    except (OSError, KeyError, TypeError, ValueError, AttributeError, RuntimeError) as error:
        parser.error(f"Cannot validate both separate directory snapshots ({type(error).__name__})")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
