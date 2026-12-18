"""Reopen the exported Godot application in fresh processes, using only private input copies."""
from argparse import ArgumentParser
from hashlib import file_digest
import json
import math
from pathlib import Path
import struct
import subprocess
import tempfile


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def vector_bytes(point):
    """Compare the exact binary32 components used by the exported Godot Vector3.

    The Windows and Linux JSON writers can round the last decimal digit of
    the same component in opposite directions. No geometric tolerance.
    """
    if len(point) != 3 or not all(math.isfinite(x) for x in point):
        raise ValueError("invalid point")
    return struct.pack("<3f", *point)


def run(client, world, saves, profile, resume, display):
    cmd = [client, "--audio-driver", "Dummy"]
    if not display:
        cmd.append("--headless")
    cmd.extend(("--", "--play", world, saves, profile, "--resume-test" if resume else "--verify"))
    # The extra three speech clips must actually finish in the test mixer.
    limit = 100 if profile == "bw120" and (world / "intro.bwhand").is_file() else 60
    completed = subprocess.run(cmd, cwd=client.parent, capture_output=True, timeout=limit)
    raw = (completed.stdout + b"\n" + completed.stderr).decode("utf-8", "replace")
    records = [json.loads(row[8:]) for row in raw.splitlines() if row.startswith("PLAY_OK ")]
    if (completed.returncode or len(records) != 1 or "ERROR:" in raw or "leaked" in raw
            or records[0]["profile"] != profile or records[0]["resumed"] != resume
            or records[0]["rendered"] != display or display and records[0]["changed_pixels"] < 6):
        raise RuntimeError(f"play check failed for {profile} ({completed.returncode})\n{raw[-1600:]}")
    return records[0]


def check(client, world, display=False, other=None, profile=None):
    client = client.resolve(strict=True)
    world = world.resolve(strict=True)
    other = other.resolve(strict=True) if other else client
    report = {"client": digest(client), "resume_client": digest(other), "profiles": {}}
    for edition in ([profile] if profile else ["bw120", "ci"]):
        with tempfile.TemporaryDirectory(prefix="Sesiune nouă ") as folder:
            slots = Path(folder).resolve()
            first = run(client, world, slots, edition, False, display)
            path = slots / f"{edition}-{first['inputs']}.bwslot"
            saved = digest(path)
            resumed = run(other, world, slots, edition, True, display)
            if (first["saved_hash"] != resumed["initial_hash"] or digest(path) != saved or
                    any(first[key] != resumed[key] for key in
                        ("saved_hash", "next_hash", "picked", "inputs", "stop", "next_turn")) or
                    vector_bytes(first["point"]) != vector_bytes(resumed["point"]) or
                    any(first.get(key) != resumed.get(key)
                        for key in ("followup", "speech", "display", "resident", "towns", "goal", "beacon")) or
                    first["effects"] != int(edition == "bw120") or resumed["effects"] or resumed["pcm_started"]):
                raise ValueError(f"{edition} divergent save, next update or duplicated output")
            report["profiles"][edition] = dict(start=first, resume=resumed, slot=saved)
    return report


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("client", type=Path)
    parser.add_argument("world", type=Path)
    parser.add_argument("--display", action="store_true")
    parser.add_argument("--other", type=Path, help="another build to test as the reader of the first build's save")
    parser.add_argument("--profile", choices=["bw120", "ci"])
    print(json.dumps(check(**vars(parser.parse_args())), indent=2))
