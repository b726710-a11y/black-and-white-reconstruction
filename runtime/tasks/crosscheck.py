"""Optional cross-build check on the supplied synthetic schedules only."""
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
SOURCES = ("runtime/tasks/main.cpp", "engine/reader.cpp")
FLAGS = ("-std=c++20", "-ffp-contract=off", "-Wall", "-Wextra", "-Wpedantic", "-Werror")


def verify_profile(profile, binaries):
    entry = ("--entry", "41") if profile == "ci" else ()
    seed = 9 if profile == "ci" else 0
    cases = {"uninterrupted": ((), 116), "stop_worker": (("--cancel", "2", "3"), 16),
             "stop_caller": (("--cancel", "1", "1"), 102)}
    hashes = {}
    count = 0

    def execute(binary, *options, saved=b""):
        return subprocess.run([binary, profile, *options], input=saved, check=True,
                              stdout=subprocess.PIPE, timeout=4).stdout

    for name, (options, increment) in cases.items():
        direct = execute(binaries[0], *entry, *options)
        parsed = json.loads(direct)
        if parsed["profile"] != profile or parsed["global"] != seed + increment or not parsed["executed"]:
            raise ValueError(f"{profile} {name} has unexpected final state")
        hashes[name] = hashlib.sha256(direct).hexdigest()
        for source in binaries:
            if execute(source, *entry, *options) != direct:
                raise ValueError(f"{profile} {name} differs between direct executions")
            for tick in ("0", "1", "2"):
                saved = execute(source, *entry, *options, "--save-at", tick)
                for target in binaries:
                    if execute(target, "--resume", saved=saved) != direct:
                        raise ValueError(f"{profile} {name} differs after resume from tick {tick}")
                    count += 1
    return {"resume_comparisons": count, "final_json_sha256": hashes, "matched": count == 36}


def main():
    report = {"domain": "sdk", "origin": "synthetic", "engine": "runtime/tasks",
              "platform": f"{platform.system()} {platform.machine()}",
              "compiler": subprocess.check_output(["g++", "--version"], text=True, timeout=4).splitlines()[0],
              "sources": SOURCES, "flags": FLAGS, "builds": ["-O0", "-O2"],
              "limit": "Synthetic programs and scheduler conventions only. No timing or fidelity reference."}
    with tempfile.TemporaryDirectory() as work:
        binaries = []
        for option in report["builds"]:
            path = Path(work) / ("tasks" + option + (".exe" if platform.system() == "Windows" else ""))
            subprocess.run(["g++", *FLAGS, option, *SOURCES, "-o", path], cwd=ROOT, timeout=25, check=True)
            binaries.append(path)
        report["profiles"] = {p: verify_profile(p, binaries) for p in ("bw120", "ci")}
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
