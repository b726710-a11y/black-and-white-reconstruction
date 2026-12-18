"""Private, read-only CHL comparison. Keep stdout outside source and release trees."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile


PROFILES = {"bw120": ("BW120", 7), "ci": ("CreatureIsle", 8)}
AUDIT = {
    "chl_version", "scripts", "global_slots", "instructions", "native_calls",
    "distinct_native_ids", "distinct_opcodes", "autorun", "script_calls",
    "distinct_call_targets", "jumps", "backward_or_self", "handlers",
    "task_variables", "initializers", "executed",
}
LIMIT = 16 * 1024**2


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        h = hashlib.sha256()
        for block in iter(lambda: stream.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def read_json(path):
    with path.open("rb") as stream:
        data = stream.read(LIMIT+1)
    check(len(data) <= LIMIT, "Reference too large")
    return json.loads(data)


def compare(engine, archive, reference, inputs, *, roundtrip=False):
    """Run only non-executing reader modes, never a package-supplied executable."""
    engine = engine.resolve(strict=True)
    check(archive.stat().st_size <= 96 * 1024**2, "Archive too large")
    expected = read_json(reference)
    report = {
        "scope": "Private structural checks. Only opcode 24 edges. No script execution or native binding.",
        "archive_sha256": digest(archive),
        "engine_sha256": digest(engine),
        "reference_sha256": digest(reference),
        "profiles": {},
    }
    with zipfile.ZipFile(archive) as pack:
        for profile, (folder, version) in PROFILES.items():
            name = folder + "/Challenge.chl"
            members = [item for item in pack.infolist() if item.filename == name]
            check(len(members) == 1, f"{profile}: missing or duplicate input")
            item = members[0]
            check(0 < item.file_size <= LIMIT and item.compress_type in (0, 8)
                  and not item.flag_bits & 1, f"{profile}: unsupported archive entry")
            with pack.open(item) as source:
                raw = source.read(LIMIT+1)
            check(len(raw) == item.file_size, f"{profile}: truncated input")
            baseline = expected["profiles"][folder]
            metadata = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
            check(metadata.items() <= baseline.items(), f"{profile}: different input")

            def inspect(mode, data, selected, *options, reject=False):
                result = subprocess.run([engine, mode, selected, *options], input=data,
                                        capture_output=True, timeout=5)
                if reject:
                    check(result.returncode == 2 and not result.stdout and result.stderr,
                          f"{profile}: {mode} must refuse invalid input")
                    return
                check(result.returncode == 0 and not result.stderr,
                      f"{profile}: {mode} failed {result.stderr[:240]!r}")
                row = json.loads(result.stdout)
                check(row["executed"] is False and row["chl_version"] == version,
                      f"{profile}: wrong classification")
                return row

            audit = inspect("audit", raw, profile)
            check(audit.keys() == AUDIT, f"{profile}: changed audit fields")
            entries = inputs.get(profile)
            detail = inspect("classify", raw, profile, *([entries] if entries else []))
            check(detail["profile"] == profile, f"{profile}: incorrect profile label")
            check(audit.items() <= detail.items(), f"{profile}: audit and classification differ")
            check(detail["autorun_present"] is bool(audit["autorun"]), f"{profile}: invalid entry flag")
            check({str(x["id"]) for x in detail["unbound_sys"]} == detail["native_sites_by_id"].keys(),
                  f"{profile}: missing unbound SYS diagnostic")
            comparable = {key: value for key, value in detail.items()
                          if key not in {"profile", "autorun_present", "entry_sources", "unbound_sys"}}
            comparable.update(metadata)
            check(comparable.keys() == baseline.keys(), f"{profile}: changed reference fields")
            for key, value in comparable.items():
                check(json.dumps(value, sort_keys=True) == json.dumps(baseline[key], sort_keys=True),
                      f"{profile}: mismatch in {key}")
            for mode in ("audit", "classify"):
                inspect(mode, raw, "ci" if profile == "bw120" else "bw120", reject=True)
                inspect(mode, raw[:-1], profile, reject=True)
            report["profiles"][profile] = {
                **detail, **metadata, "matched_reference_fields": len(comparable),
                "matched_audit_fields": len(audit), "opposite_profile_and_truncation_rejected": True,
                "entry_source_sha256": digest(entries) if entries else None,
            }
            if roundtrip:
                listing = subprocess.run([engine, "lift", profile], input=raw,
                                         capture_output=True, timeout=12)
                check(listing.returncode == 0 and not listing.stderr
                      and listing.stdout.count(b"\nscript S") == audit["scripts"]
                      and listing.stdout.count(b"\nL") == audit["instructions"],
                      f"{profile}: incomplete intermediate representation")
                rebuilt = subprocess.run([engine, "assemble", profile], input=listing.stdout,
                                         capture_output=True, timeout=12)
                check(rebuilt.returncode == 0 and not rebuilt.stderr and rebuilt.stdout == raw,
                      f"{profile}: byte mismatch after reassembly")
                report["profiles"][profile]["exact_chlir_roundtrip"] = True
    common = set.intersection(*(set(row["native_sites_by_id"]) for row in report["profiles"].values()))
    check(len(common) == expected["shared_numeric_native_ids"], "Common ID count mismatch")
    report["shared_numeric_native_ids"] = len(common)
    check(report["engine_sha256"] == digest(engine), "Reader changed during the comparison")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--engine", type=Path, required=True, help="trusted local chl-engine binary")
    parser.add_argument("--reference", type=Path, required=True, help="independently generated CHL report")
    parser.add_argument("--roundtrip", action="store_true", help="lift and reassemble in separate processes")
    for profile in PROFILES:
        parser.add_argument(f"--{profile}-entries", type=Path, help="optional declared external entry IDs")
    args = parser.parse_args()
    sidecars = {p: getattr(args, f"{p}_entries") for p in PROFILES}
    try:
        print(json.dumps(compare(args.engine, args.archive, args.reference, sidecars, roundtrip=args.roundtrip), indent=2))
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))
