"""Hash a selected directory once and report the input matches for each relevant revision."""
import argparse
import json
from pathlib import Path
import sys

if __package__:
    from . import assess, inventory
else:
    import assess
    import inventory


def check(root, profile, output=None):
    manifest = inventory.collect(root, profile, output)
    rows = assess.validate(manifest, profile)
    target = assess.TARGETS[profile]
    results = {}
    for version in assess.UPSTREAM["versions"]:
        if (version == assess.TARGETS["ci"]) != (profile == "ci"):
            continue
        states = assess.installed_check(rows, version)
        if len(states) != 5:
            raise ValueError("incomplete reference manifest")
        results[version] = dict(matched=list(states.values()).count("matched"),
                                expected=len(states), files=states)
    score = results[target]
    return dict(profile=profile, target=target, reference=assess.UPSTREAM["revision"],
                file_count=manifest["file_count"], total_bytes=manifest["total_bytes"],
                versions=results, target_inputs_match=score["matched"] == score["expected"],
                game_execution_verified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--profile", required=True, choices=assess.TARGETS)
    parser.add_argument("--output", type=Path, help="optionally save a NEW private inventory outside the source")
    args = parser.parse_args()
    try:
        result = check(args.root, args.profile, args.output)
    except OSError as exc:
        parser.error(exc.strerror or "filesystem error")
    except (ValueError, RuntimeError) as exc:
        parser.error("unreadable input name" if isinstance(exc, UnicodeError) else str(exc))
    print(json.dumps(result, indent=2))
    return 0 if result["target_inputs_match"] else 1


if __name__ == "__main__":
    sys.exit(main())
