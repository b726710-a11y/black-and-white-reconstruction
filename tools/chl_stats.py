#!/usr/bin/env python3
"""Read only explicitly named CHL files and print aggregate metadata, never script content."""
import argparse
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from check_authoring import PINS, run, sources


def stats(profile, files):
    name, pin, version = PINS[profile]
    box = ["bwrap", "--unshare-all", "--die-with-parent", "--clearenv", "--setenv", "PATH",
           "/usr/bin", "--setenv", "HOME", "/tmp", "--setenv", "LANG", "C.UTF-8",
           "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/lib", "/lib",
           "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--chdir", "/tmp"]
    for path in ("/usr", "/etc/java", "/etc/alternatives", "/etc/crypto-policies"):
        box.extend(["--ro-bind", path, path])
    inputs = []
    mounts = []
    for i, path in enumerate(files, 1):
        if path.is_symlink() or not path.is_file() or path.suffix.lower() != ".chl":
            raise ValueError(f"input {i} must be a regular .chl file, no symlinks")
        inputs.append(f"/inputs/{i}.chl")
        mounts.extend(["--ro-bind", path.resolve(), inputs[-1]])
    with TemporaryDirectory() as work:
        root = Path(work)
        src = sources(name, pin, root, False)
        classes = root / "classes"
        classes.mkdir()
        java = sorted("/src/" + str(p.relative_to(src)) for p in src.rglob("*.java"))
        adapter = Path(__file__).with_name("ChlStats.java").resolve()
        run(box + ["--ro-bind", src, "/src", "--ro-bind", adapter, "/ChlStats.java",
                   "--bind", classes, "/classes", "javac", "-J-Xmx256m", "-proc:none",
                   "--release", "11", "-encoding", "UTF-8", "-d", "/classes", "/ChlStats.java", *java])
        try:
            line = run(box + ["--ro-bind", classes, "/classes", *mounts, "java", "-Xmx384m",
                              "-cp", "/classes", "ChlStats", str(version), *inputs])
        except RuntimeError as err:
            reason = re.search(r"ERROR (\d+) (\w+)", str(err))
            if reason:
                raise ValueError(f"input {reason[1]} failed: {reason[2]}") from None
            raise
    fields = ("scripts", "global_slots", "instructions", "native_calls", "distinct_opcodes",
              "distinct_native_ids", "control_notices")
    if not re.fullmatch(r"[0-9]+(?: [0-9]+){6}", line):
        raise ValueError("invalid output from metadata reader")
    return {"profile": profile, "tool_commit": pin, "chl_version": version, "files": len(files),
            **dict(zip(fields, map(int, line.split()), strict=True))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, choices=PINS)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        result = stats(args.profile, args.files)
    except ValueError as err:
        parser.exit(2, f"{err}\n")
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as err:
        parser.exit(2, f"source cache, sandbox or Java failure ({type(err).__name__})\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
