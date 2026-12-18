"""Reconcile current game claims with versioned observations. The SDK has its own log."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = Path("metadata/progress")
INITIAL_SHA256 = "a21a7d46ee4f4df6368811c3e3767df314ff2ae3777fbe30910154b049284e56"
OUTCOMES = {"pass": "verified", "fail": "failed", "partial": "partial", "blocked": "blocked"}
FIELDS = ("id", "profile", "revision", "platform", "origin", "engine", "command", "result",
          "limit", "proof", "pointer")
PROFILES = ("bw120", "ci")
METRICS = ("discovered", "understood", "reconstructed", "compiled", "linked_from_source",
           "exact_match", "equivalent", "ported", "behaviour_verified")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique_pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, "duplicate JSON key " + key)
        result[key] = value
    return result


def read(raw):
    def invalid_number(token):
        raise ValueError(f"invalid JSON number {token}")
    return json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=invalid_number)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def initial(root):
    raw = (root / DIRECTORY / "initial.json").read_bytes()
    require(sha256(raw) == INITIAL_SHA256, "historical fixture differs from d4d5c157")
    return read(raw)


def evidence(root, name):
    path = Path(name)
    require(path.parts and path.parts[0] == "evidence" and path.suffix == ".json"
            and ".." not in path.parts and path.as_posix() == name,
            "proof must be a relative file under evidence/")
    file = root / path
    require(file.resolve() == file.absolute() and file.is_file(), f"absent or indirect proof {name}")
    return file.read_bytes()


def resolve(document, pointer):
    require(pointer.startswith("/"), "expected a JSON pointer")
    for item in pointer[1:].split("/"):
        require(not re.search(r"~(?![01])", item), "invalid JSON pointer escape")
        key = item.replace("~1", "/").replace("~0", "~")
        if isinstance(document, list):
            require(re.fullmatch(r"0|[1-9][0-9]*", key) and int(key) < len(document), "invalid index")
            document = document[int(key)]
        else:
            require(isinstance(document, dict) and key in document, f"missing proof at {pointer}")
            document = document[key]
    return document


def check_event(root, event, domain):
    required = set(FIELDS) | {"sha256"}
    if domain == "games":
        required |= {"metric", "previous"}
    require(isinstance(event, dict) and set(event) == required and all(
        isinstance(v, str) and v.strip() for v in event.values()), "invalid observation fields")
    require(re.fullmatch("[a-zA-Z0-9_.-]+", event["id"]), "invalid identifier")
    require(re.fullmatch("[0-9a-f]{40}", event["revision"]), "use a full Git revision")
    profiles = PROFILES if domain == "games" else (*PROFILES, "independent")
    require(event["profile"] in profiles, "unknown profile")
    result = event["result"]
    require(result in OUTCOMES, "invalid result")
    data = evidence(root, event["proof"])
    require(event["sha256"] == sha256(data), f"proof changed: {event['proof']}")
    report = read(data)
    finding = resolve(report, event["pointer"])
    if domain == "sdk":
        require(isinstance(report, dict) and report.get("domain", "sdk") == "sdk",
                "expected an SDK report")
        require(event["origin"] in ("original", "open", "synthetic"), "SDK needs independent inputs")
        if "profiles" in report and event["profile"] in PROFILES:
            require(event["pointer"].startswith(f"/profiles/{event['profile']}/"), "wrong SDK profile")
        if result in ("pass", "fail"):
            require(finding is (result == "pass"), "SDK result requires a matching boolean")
        else:
            require(finding is not None and finding not in ("", [], {}), "empty SDK observation")
        return
    inventory = (event["origin"] == "external-metadata" and event["metric"] == "gate"
                 and event["id"] in ("G0", "G1") and result != "pass")
    require(inventory or event["origin"] in ("owner-installation", "supplied-reference", "reference-build"),
            "independent content cannot establish game coverage")
    require(isinstance(finding, dict) and finding.get("domain") == domain,
            "expected a game observation")
    for key in ("profile", "id", "metric", "revision", "origin", "platform", "engine", "result",
                "command", "limit"):
        require(finding.get(key) == event[key], f"game observation mismatch for {key}")
    require(isinstance(finding.get("observed"), str) and finding["observed"].strip(),
            "missing measured result")
    if result == "pass" and (event["id"] == "G1" or event["metric"] in
                             ("compiled", "linked_from_source", "exact_match")):
        require(event["origin"] == "reference-build", "require reference build evidence")


def ledger(root, domain, candidate=None):
    data = candidate if candidate is not None else read((root / DIRECTORY / f"{domain}.json").read_bytes())
    require(isinstance(data, dict) and type(data.get("schema")) is int and data["schema"] == 1
            and data.get("domain") == domain and isinstance(data.get("events"), list),
            f"invalid {domain} ledger")
    used = set()
    for event in data["events"]:
        check_event(root, event, domain)
        witness = event["sha256"], event["pointer"]
        require(witness not in used, "duplicate proof")
        used.add(witness)
    return data


def game_event(root, proof, pointer, previous):
    raw = evidence(root, proof)
    finding = resolve(read(raw), pointer)
    event = {k: finding[k] for k in (*FIELDS, "metric") if k not in ("proof", "pointer")}
    event.update(proof=proof, pointer=pointer, previous=previous, sha256=sha256(raw))
    check_event(root, event, "games")
    return event


def aggregate(statuses):
    """A shared gate requires both profiles. One observed failure reopens the gate."""
    if len(statuses) == 1:
        return next(iter(statuses))
    if "failed" in statuses:
        return "failed"
    return "blocked" if "blocked" in statuses else "partial"


def check_summaries(root, status, rows, gates, events):
    successful = {p for p, state in gates["G1"].items() if state == "verified"}
    require(status["local_reference_builds"] == [status["profiles"][p] for p in PROFILES if p in successful],
            "unsupported local reference builds")
    behaviour = {row[k] for row in rows for k in ("behaviour_verified", "equivalent")}
    if status["local_behavioural_equivalence"] is not None:
        if status["local_behavioural_equivalence"] is True:
            require(behaviour == {"verified"} and status["gates"]["G6"]["status"] == "verified",
                    "incomplete behavioural evidence")
        else:
            require(status["local_behavioural_equivalence"] is False and "failed" in behaviour,
                    "no negative behavioural evidence")
    if status["complete"] is not False:
        require(status["complete"] is True and status["local_behavioural_equivalence"] is True
                and all(g["status"] == "verified" for g in status["gates"].values())
                and all(row[m] == "verified" for row in rows for m in METRICS if m != "exact_match"),
                "unsupported completion")
    percent = status["local_source_only_percent"]
    if percent is not None:
        require(type(percent) in (float, int) and status["gates"]["G4"]["status"] == "verified",
                "source-only percentage needs a measured denominator for each profile")
        numerator = total = 0
        for profile in PROFILES:
            measurements = [e for e in events if e["metric"] == "gate" and e["id"] == "G4"
                            and e["profile"] == profile]
            require(measurements and measurements[-1]["origin"] == "reference-build", "require local counts")
            event = measurements[-1]
            record = resolve(read(evidence(root, event["proof"])), event["pointer"])
            count, size = record.get("source_only_bytes"), record.get("total_bytes")
            require(type(count) is int and type(size) is int and 0 <= count <= size and size > 0,
                    "invalid source-only byte counts")
            numerator += count
            total += size
        require(percent == round(100 * numerator / total, 2), "source-only percentage mismatch")


def check_games(root):
    fixed = initial(root)
    previous = fixed["status"]
    status = read((root / "STATUS.json").read_bytes())
    require(status["profiles"] == previous["profiles"] and status["ledger"] == previous["ledger"],
            "unexpected profiles or ledger")
    expected = {(row["id"], row["profile"]): row for row in fixed["rows"]}
    gates = {key: dict.fromkeys(PROFILES, gate["status"]) for key, gate in previous["gates"].items()}
    require(status["gates"].keys() == gates.keys(), "unexpected gates")
    events = ledger(root, "games")["events"]
    for event in events:
        key, profile, metric = event["id"], event["profile"], event["metric"]
        if metric == "gate":
            require(key in gates, "unknown gate")
            row, column = gates[key], profile
        else:
            require(metric in METRICS and (key, profile) in expected, "unknown subsystem or metric")
            row, column = expected[key, profile], metric
        require(row[column] == event["previous"], f"stale {profile} {key} {metric} observation")
        row[column] = OUTCOMES[event["result"]]
    for key, profiles in gates.items():
        require(aggregate(set(profiles.values())) == status["gates"][key]["status"],
                f"unsupported gate {key}")
    with (root / status["ledger"]).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        require(reader.fieldnames == list(fixed["rows"][0]), "invalid ledger columns")
        rows = list(reader)
    require(len(rows) == len(expected) and {(r["id"], r["profile"]) for r in rows} == expected.keys(),
            "missing or duplicated game entry")
    for row in rows:
        key = row["id"], row["profile"]
        reference = expected[key]
        for field in ("target", *METRICS):
            require(row[field] == reference[field], f"unsupported {key} {field}")
        if row["evidence"]:
            path = root / row["evidence"]
            require(path.resolve().is_relative_to(root.resolve()) and path.is_file(), "missing evidence")
    check_summaries(root, status, rows, gates, events)
    return {"rows": len(rows), "observations": len(events), "gates": gates}


def check(root=ROOT):
    games = check_games(root)
    sdk = ledger(root, "sdk")["events"]
    latest = {}
    for event in sdk:
        key = event["id"], event["profile"], event["platform"]
        latest[key] = {field: event[field] for field in ("id", "profile", "platform", "result", "limit")}
    return {"games": games, "sdk": {"observations": len(sdk), "latest": list(latest.values())}}


def record_sdk(root, observation):
    file = root / DIRECTORY / "sdk.json"
    # Concurrent writers cannot silently overwrite one another.
    with file.with_suffix(".lock").open("x") as lock:
        try:
            candidate = ledger(root, "sdk")
            event = dict(observation, sha256=sha256(evidence(root, observation["proof"])))
            candidate["events"].append(event)
            ledger(root, "sdk", candidate)
            with tempfile.TemporaryDirectory(dir=file.parent) as work:
                tmp = Path(work) / file.name
                tmp.write_text(json.dumps(candidate, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                os.replace(tmp, file)
        finally:
            lock.close()
            Path(lock.name).unlink()
    return event


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("check")
    game = commands.add_parser("game-event", help="print a validated event for review before appending")
    for key in ("proof", "pointer", "previous"):
        game.add_argument("--" + key, required=True)
    add = commands.add_parser("record-sdk")
    for key in FIELDS:
        add.add_argument("--" + key, required=True)
    args = vars(parser.parse_args())
    try:
        action = args.pop("action")
        if action == "check":
            output = check()
        elif action == "game-event":
            output = game_event(ROOT, **args)
        else:
            output = record_sdk(ROOT, args)
    except (ValueError, KeyError, TypeError, OSError, csv.Error) as error:
        sys.exit(f"progress: {error}")
    print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
