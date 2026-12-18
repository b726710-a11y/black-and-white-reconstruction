"""Validate observation records and compare exact repeats without running the subject."""
import argparse
from itertools import zip_longest
import json
from pathlib import Path
import re
import sys


HEADER = {"schema", "scenario", "profile", "provenance", "mode", "duration_ms",
          "build_sha256", "initial_state_sha256"}
CYCLE = {"save": "exit", "exit": "restart", "restart": "load", "load": "running"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "duplicate JSON key")
    return result


def digest(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value)


def label(value):
    return isinstance(value, str) and value.strip()


def validate(record):
    require(isinstance(record, dict) and record.keys() == HEADER | {"events"},
            "unexpected or missing fields, expected " + ", ".join(sorted(HEADER | {"events"})))
    require(type(record["schema"]) is int and record["schema"] == 1, "expected schema 1")
    require(label(record["scenario"]), "missing scenario identifier")
    require(record["profile"] in ("bw120", "ci"), "expected profile bw120 or ci")
    require(record["provenance"] in ("synthetic", "private"), "invalid provenance")
    require(record["mode"] == "exact", "only exact repeats supported, no stochastic comparison")
    for field in ("build_sha256", "initial_state_sha256"):
        require(digest(record[field]), f"invalid {field}")
    duration = record["duration_ms"]
    require(type(duration) is int and duration >= 0, "invalid duration_ms")
    require(isinstance(record["events"], list), "expected events array")

    previous, phase = 0, "running"
    observed = has_input = False
    saved = None
    for i, event in enumerate(record["events"]):
        where = f"events[{i}]"
        require(isinstance(event, dict), f"{where} must be an object")
        time, kind = event.get("at_ms"), event.get("kind")
        require(type(time) is int and previous <= time <= duration, f"{where} invalid at_ms")
        previous = time
        if phase == "running":
            require(kind in ("input", "observe", "save"), f"{where} expected input, observe or save")
        else:
            require(kind == phase, f"{where} expected {phase}")

        fields = {"at_ms", "kind"}
        if kind in ("input", "observe"):
            fields.update(("name", "value"))
            require(label(event.get("name")), f"{where} invalid name")
            require(type(event.get("value")) in (str, int, bool),
                    f"{where} expected text, integer or boolean value")
            has_input |= kind == "input"
            observed |= kind == "observe"
        else:
            if kind in ("save", "load"):
                fields.add("state_sha256")
                state = event.get("state_sha256")
                require(digest(state), f"{where} invalid state_sha256")
                if kind == "save":
                    require(observed, f"{where} expected an observation before save")
                    saved, observed = state, False
                else:
                    require(state == saved, f"{where} loaded artifact differs from save")
            phase = CYCLE[kind]
        require(event.keys() == fields, f"{where} unexpected or missing fields")
    require(phase == "running", f"unfinished cycle, expected {phase}")
    require(observed, "expected observation in final process")
    require(has_input, "expected at least one input")


def read_record(path, index):
    try:
        record = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
        validate(record)
        return record
    except OSError as exc:
        raise ValueError(f"file {index} read failed ({exc.strerror})") from exc
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"file {index} invalid ({exc})") from exc


def compare(first, second):
    for key in sorted(HEADER):
        require(first[key] == second[key], f"incomparable metadata ({key})")
    for i, (left, right) in enumerate(zip_longest(first["events"], second["events"])):
        if left is None or right is None:
            return f"events[{i}] missing from one record"
        for key in sorted(left.keys() | right.keys()):
            a, b = left.get(key), right.get(key)
            if type(a) is not type(b) or a != b:
                return f"events[{i}].{key} differs"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("validate", "compare"):
        sub = commands.add_parser(action)
        sub.add_argument("first", type=Path)
        if action == "compare":
            sub.add_argument("second", type=Path)
    args = parser.parse_args()
    try:
        first = read_record(args.first, 1)
        scope = f"{first['profile']} {first['provenance']}"
        if args.action == "compare":
            difference = compare(first, read_record(args.second, 2))
            if difference:
                print(scope, difference)
                return 1
            print(scope, "exact event match")
        else:
            print(scope, "valid record,", len(first["events"]), "events")
        return 0
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
