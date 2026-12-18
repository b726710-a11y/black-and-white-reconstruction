"""Exercise an authored package and deterministic replay without commercial inputs."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def run(*args, seconds=15):
    completed = subprocess.run(args, cwd=ROOT, timeout=seconds, check=True,
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    return completed.stdout


def exercise(directory, compiler):
    """Build the SDK kernel, apply the bonus rule and retry one event."""
    binary = directory / ("kernel.exe" if os.name == "nt" else "kernel")
    package, slot = directory / "Example", directory / "Example.state"
    run(compiler, "-std=c++20", "runtime/kernel.cpp", "runtime/main.cpp",
        "-o", binary, seconds=75)
    run(sys.executable, "-B", "-m", "sdk", "export", "--profile", "bw120",
        "-o", package, "sdk/fixtures/base", "sdk/fixtures/bonus")
    command = (sys.executable, "-B", "-m", "sdk.session", "--core", binary,
               "--runtime", package, "--slot", slot, "--command", "first add")
    first = json.loads(run(*command))
    before = slot.read_bytes()
    again = json.loads(run(*command))
    if (first["counter"], first["reward"], first["updated"]) != (2, 3, True):
        raise ValueError("the base counter or bonus rule changed")
    if again != dict(first, updated=False) or before != slot.read_bytes():
        raise ValueError("replaying the same event changed the slot")
    return first["sha256"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default=os.environ.get("CXX", "g++"),
                        help="C++20 compiler with a g++ compatible command line")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="bw-quickstart-") as tmp:
        digest = exercise(Path(tmp).resolve(), args.compiler)
    print("Counter 2   /   Reward 3   /   Replay unchanged")
    print("State SHA-256", digest)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise SystemExit(f"First run failed. Check Python 3.11+ and your C++20 compiler.\n{error}")
