"""Inspect offline XP snapshots, validating CHL structure with two independent readers."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from lab.catalog import LAB, ROOT, identify, parse_listing, read7
from tools.inventory import stamp


PROJECT = Path(__file__).resolve().parents[1]
ENGINE = PROJECT / "build/native/chl-engine"
SHARED = ("chl_version", "scripts", "global_slots", "instructions", "native_calls",
          "distinct_native_ids", "distinct_opcodes")
ROLES = {
    ("bw120", "scripts/quests/challenge.chl"): "primary",
    ("bw120", "profiles/backup/challenge.a216.chl"): "backup",
    ("ci", "scripts/creatureisles/challenge.chl"): "primary",
    ("ci", "scripts/creatureisles/challengebatch.chl"): "batch",
}


def inspect(profile, raw):
    native = json.loads(subprocess.run(
        [ENGINE, "audit", profile], input=raw, timeout=5, capture_output=True, check=True
    ).stdout)
    # The Java reader requires a seekable path. Never persist game data in the repository.
    with tempfile.TemporaryDirectory(dir="/dev/shm") as folder:
        source = Path(folder) / "probe.chl"
        source.write_bytes(raw)
        java = json.loads(subprocess.run(
            [sys.executable, PROJECT / "tools/chl_stats.py", "--profile", profile, source],
            timeout=45, capture_output=True, check=True
        ).stdout)
    if java["profile"] != profile or native["executed"] is not False or any(
            native[key] != java[key] for key in SHARED):
        raise ValueError("Cititorii au rezultate diferite.")
    return dict(native, profile=profile, java_revision=java["tool_commit"],
                control_notices=java["control_notices"])


def snapshot(image, results):
    before = identify(image)
    roles = {"bw120": {}, "ci": {}}
    for profile, path, size, full in parse_listing(read7(image, "l", ROOT.rstrip("/")).decode()):
        if not path.casefold().endswith(".chl"):
            continue
        role = ROLES.get((profile, path.casefold()))
        if not role or role in roles[profile] or not 0 < size <= 16 * 1024**2:
            raise ValueError("Selecție CHL ambiguă sau incompletă.")
        raw = read7(image, "x", full)
        if len(raw) != size:
            raise ValueError("Dimensiune CHL diferită de cea declarată.")
        digest = hashlib.sha256(raw).hexdigest()
        if digest not in results:
            results[digest] = inspect(profile, raw)
        if results[digest]["profile"] != profile:
            raise ValueError("Același conținut în profiluri incompatibile.")
        roles[profile][role] = digest
    if stamp(image.lstat()) != before:
        raise ValueError("Captura s-a modificat în timpul citirii.")
    if not all("primary" in group for group in roles.values()):
        raise ValueError("Lipsește un fișier principal.")
    return roles


def report():
    results = {}
    stages = {name: snapshot(LAB / f"{name}-state.qcow2", results)
              for name in ("installed", "patched")}
    return dict(schema=1, scope="CHL structure only, offline snapshots, no script execution",
                compared_with_java=list(SHARED), snapshots=stages, distinct_contents=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        print(json.dumps(report(), indent=2, sort_keys=True))
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as error:
        parser.error(f"Verificare CHL oprită ({type(error).__name__}).")
