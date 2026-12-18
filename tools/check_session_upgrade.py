"""Verify an offline SDK slot across two trusted native exports and a rollback."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
FIRST = ("initial add", "later queue 3", "advance tick 2", "initial add")
NEXT = ("finish tick 1",)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        h = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
        return h.hexdigest()


def artifacts(build, system):
    require(system in ("Linux", "Windows"), "requires a Linux or Windows export")
    manifest = json.loads((build / "build.json").read_bytes())[system]
    names = (("kernel.exe", "session.dll", "session.exe") if system == "Windows"
             else ("kernel", "session.so", "session.x86_64"))
    paths = dict(zip(("kernel", "extension", "export"), (build / system / n for n in names)))
    hashes = {key: digest(path) for key, path in paths.items()}
    for key, value in hashes.items():
        require(value == manifest[key], f"{system} {key} differs from build.json")
    return paths, hashes


def invoke(tree, env, module, *args):
    result = subprocess.run([sys.executable, "-B", "-E", "-s", "-m", module, *args],
                            cwd=tree, env=env, capture_output=True, timeout=20)
    if result.returncode:
        raise ValueError(result.stderr[-800:].decode("utf-8", "replace"))
    return json.loads(result.stdout)


def verify(previous_tree, previous_build, build):
    previous_tree, previous_build, build = (p.resolve(strict=True) for p in (previous_tree, previous_build, build))
    require(previous_build != build, "use two separate build directories")
    system = platform.system()
    old, old_hashes = artifacts(previous_build, system)
    new, new_hashes = artifacts(build, system)
    report = dict(domain="sdk", platform=system, input="sdk/fixtures/base+bonus",
                  previous=old_hashes, current=new_hashes, profiles={})
    for tree, hashes in ((previous_tree, old_hashes), (ROOT, new_hashes)):
        hashes["session_cli"] = digest(tree / "sdk/session.py")
    with tempfile.TemporaryDirectory(prefix="SDK upgrade ") as name:
        root = Path(name)
        env = dict(os.environ, HOME=name, USERPROFILE=name, APPDATA=str(root/"app"),
                   LOCALAPPDATA=str(root/"local"), XDG_CACHE_HOME=str(root/"cache"),
                   XDG_CONFIG_HOME=str(root/"config"), XDG_DATA_HOME=str(root/"data"))
        for profile in ("bw120", "ci"):
            folder = root / ("Salvări portabile " + profile)
            folder.mkdir()
            runtime = folder / "Date externe"
            slot = folder / "Demo.state"
            previous = folder / "Demo.state.previous"
            fixtures = previous_tree / "sdk/fixtures"
            invoke(previous_tree, env, "sdk", "export", "--profile", profile, "-o", runtime,
                   fixtures / "base", fixtures / "bonus")

            def play(tree, paths, commands, destination=slot):
                flags = [x for command in commands for x in ("--command", command)]
                data = invoke(tree, env, "sdk.session", "--core", paths["kernel"],
                              "--client", paths["export"], "--headless", "--runtime", runtime,
                              "--slot", destination, *flags)
                client = data["client"]
                require(data["sha256"] == digest(destination) and client["headless"] is True and
                        client["editor"] is False and client["os"] == system and client["profile"] == profile and
                        all(client[k] == data[k] for k in ("tick", "counter", "reward")),
                        "wrong host, profile, counters or saved bytes")
                return data

            first = play(previous_tree, old, FIRST)
            initial = slot.read_bytes()
            require(first["updated"] is True and first["tick"] == 2 and first["reward"] == 3 and
                    first["counter"] == 2, "unexpected initial sample state")
            resumed = play(ROOT, new, FIRST)
            require(not resumed["updated"] and slot.read_bytes() == initial and not previous.exists(),
                    "repeating the initial commands changed the slot")
            updated = play(ROOT, new, NEXT)
            final = slot.read_bytes()
            require(updated["updated"] and updated["tick"] == 3 and updated["reward"] == 6 and
                    updated["counter"] == 2 * first["counter"] and previous.read_bytes() == initial,
                    "lost event, duplicate reward or damaged backup")
            control = folder / "Control.state"
            play(previous_tree, old, FIRST + NEXT, control)
            require(control.read_bytes() == final, "update differs from uninterrupted reference")
            reverted = play(previous_tree, old, NEXT)
            require(not reverted["updated"] and slot.read_bytes() == final and previous.read_bytes() == initial,
                    "rollback changed the slot or its previous generation")
            report["profiles"][profile] = dict(before=first["sha256"], after=updated["sha256"],
                                               queued_event_once=True, rollback_exact=True)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("previous-tree", "previous-build", "build"):
        parser.add_argument("--" + flag, type=Path, required=True)
    try:
        print(json.dumps(verify(**vars(parser.parse_args()))))
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as error:
        parser.error(str(error))
