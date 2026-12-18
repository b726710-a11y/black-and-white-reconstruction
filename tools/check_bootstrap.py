"""Trace selected map references in a read-only XP capture. Print metadata, never run scripts."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lab.catalog import identify, parse_listing, read7
from lab.verify import LAB, ROOT
from sdk.landscape import SOURCES, _source

CONFIG = {"bw120":"originalgame.cfg", "ci":"creatureisles.cfg"}


def relative(name):
    """Normalize Windows relative paths within an already enumerated profile only."""
    key = name.replace("\\", "/").removeprefix("./").removesuffix("/").lower()
    if any(not re.fullmatch(r"[a-z0-9][a-z0-9_.-]*", part) for part in key.split("/")):
        raise ValueError("invalid or non-relative game reference")
    return key


def directives(raw):
    if not raw or len(raw) > 2**21 or b"\0" in raw:
        raise ValueError("unsupported setup text")
    found = {}
    markers = dict(event=0, external=0)
    for line in raw.decode("latin1").splitlines():
        line = line.strip()
        name = re.match(r"[a-zA-Z_0-9]+", line)
        if not name or name[0].lower() == "rem":
            continue
        key = name[0].upper()
        if key in ("QUESTDIR", "MAPFILE"):
            if key in found:
                raise ValueError("ambiguous " + key)
            found[key] = relative(line[len(key):].strip())
        elif key in ("LOAD_FEATURE_SCRIPT", "LOAD_LANDSCAPE", "SET_STARTUP"):
            arg = re.fullmatch(r'\(\s*"([^"]+)"\s*\)', line[len(key):].strip())
            if not arg or key in found:
                raise ValueError("ambiguous or invalid " + key)
            found[key] = relative(arg[1]) if key != "SET_STARTUP" else arg[1]
        elif key in ("ON_EVENT", "REGISTER_EVENT"):
            markers["event"] += 1
        elif key in ("CALL_SCRIPT", "START_SCRIPT", "RUN_SCRIPT"):
            markers["external"] += 1
    return found, markers


def trace(profile, read, chl, land, lookup):
    # The base configuration shipped with the expansion is a separate observation.
    cfg, _ = directives(read("ci", "scripts/" + CONFIG[profile]))
    selected, map_markers = directives(read(profile, cfg["MAPFILE"]))
    level, level_markers = directives(read(profile, selected["LOAD_FEATURE_SCRIPT"]))
    if read(profile, level["LOAD_LANDSCAPE"]) != land:
        raise ValueError(profile + ": map selects different terrain bytes")
    if read(profile, cfg["QUESTDIR"] + "/challenge.chl") != chl:
        raise ValueError(profile + ": different CHL in configured quest directory")
    candidate = selected.get("SET_STARTUP")
    if candidate is not None and not re.fullmatch(r"[A-Za-z0-9_]{1,255}", candidate):
        raise ValueError("unrecognized startup token")
    return {"config_from":"extension", "configured_map_read":True, "terrain_matches":True,
            "quest_directory_candidate_matches":True, "startup_token_present":candidate is not None,
            "exact_script_name_matches":len(lookup(candidate)) if candidate else None,
            "recognized_directives":{"map":map_markers, "level":level_markers},
            "script_started":False, "engine_event_delivery":"unverified", "external_calls":"unverified"}


def check(archive, engine):
    snapshot = LAB / "patched-state.qcow2"
    before = identify(snapshot)
    index = {}
    for edition, _, size, full in parse_listing(read7(snapshot, "l", ROOT.rstrip("/")).decode()):
        name = full[len(ROOT):].lower()
        if edition == "ci":
            name = name.removeprefix("creatureisle/")
        key = edition, name
        if key in index:
            raise ValueError("ambiguous installation")
        index[key] = full, size

    def read(edition, key):
        if not key.startswith(("scripts/", "data/landscape/")):
            raise ValueError("outside map and script folders")
        path, size = index[edition, key]
        if not 0 < size <= 16 << 20:
            raise ValueError("invalid setup size")
        data = read7(snapshot, "x", path)
        if len(data) != size:
            raise ValueError("short setup read")
        return data

    report = {"scope":"Static paths from the two extension configurations only. "
                       "The directive allowlist is not a general command parser or a runtime trace.",
              "engine_sha256":hashlib.sha256(engine.read_bytes()).hexdigest(), "profiles":{}}
    for profile, (_, terrain) in SOURCES.items():
        chl = _source(archive, terrain.split("/")[0] + "/Challenge.chl")
        land = _source(archive, terrain)

        def lookup(name):
            result = subprocess.run([engine.resolve(), "lookup", profile, name], input=chl,
                                    capture_output=True, timeout=8, check=True)
            data = json.loads(result.stdout)
            if data["executed"] is not False or data["profile"] != profile:
                raise ValueError("unexpected reader mode")
            return data["matching_ids"]

        report["profiles"][profile] = trace(profile, read, chl, land, lookup)
    if before != identify(snapshot):
        raise ValueError("capture changed during inspection")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--engine", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(check(args.archive, args.engine), indent=2))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        parser.error(str(exc))
