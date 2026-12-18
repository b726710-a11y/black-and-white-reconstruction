"""Read only ten program-file fingerprints from each offline standalone lab snapshot."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys


LAB = Path.home() / ".local/share/black-and-white/Black-and-White-Lab"
REFERENCE = json.loads((Path(__file__).resolve().parents[1] / "evidence/upstream.json").read_bytes())
PROFILES = {"bw120": ("BW1W120", ""), "ci": ("BW1WCI", "CreatureIsle/")}
ROOT = "Program Files/Lionhead Studios Ltd/Black & White/"


def inspect(image):
    if image.is_symlink() or image.stat().st_mode & 0o222:
        raise ValueError("use the read-only, powered-off capture")
    before = image.stat()
    listing = subprocess.check_output(["7z", "l", "-slt", "--", image], timeout=15)
    files = [line[7:] for line in listing.decode("utf-8", "replace").splitlines()
             if line.startswith("Path = " + ROOT)]
    output = {}
    for profile, (target, subdir) in PROFILES.items():
        expected = REFERENCE["versions"][target]["inputs_sha1"]
        records = {}
        for ref_name, digest in expected.items():
            local = ref_name.replace("-decrypted.exe", ".exe")
            paths = [p for p in files if p.casefold() == (ROOT + subdir + local).casefold()]
            if len(paths) != 1:
                raise ValueError("expected exactly one file for " + local)
            raw = subprocess.check_output(["7z", "x", "-so", "--", image, paths[0]], timeout=8)
            if raw[:2] != b"MZ":
                raise ValueError("invalid input for " + local)
            actual = hashlib.sha1(raw, usedforsecurity=False).hexdigest()
            records[local] = {"size": len(raw), "match": actual == digest}
        if len(records) != 5:
            raise ValueError("unexpected list of reference inputs")
        output[profile] = {"target": target, "inputs": records,
                           "matched": sum(r["match"] for r in records.values()), "expected": len(records)}
    after = image.stat()
    if (before.st_ino, before.st_size, before.st_ctime_ns) != (after.st_ino, after.st_size, after.st_ctime_ns):
        raise ValueError("snapshot changed")
    return output


if __name__ == "__main__":
    try:
        result = {"reference": REFERENCE["revision"], "scope": "installed EXE and four adjacent DLLs only",
                  "before": inspect(LAB/"installed-state.qcow2"),
                  "after": inspect(LAB/"patched-state.qcow2")}
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Lab check failed ({type(error).__name__})")
    print(json.dumps(result, indent=2))
