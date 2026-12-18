#!/usr/bin/env python3
"""Build the two public CHL utilities from pinned source and test only our arithmetic fixture."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path.home() / ".local/share/black-and-white/authoring/source-cache"
FIXTURE = ROOT / "examples/authoring/arithmetic.asm"
PINS = {
    "bw120": ("blackandwhite", "11081d435b95de7d7710df5d0f489e5aa3d268b3", 7),
    "ci": ("blackandwhite_ci", "62fca538e99a72d635a17323a1e8eb868471f75b", 8),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(args, *, data=None, expected_error=None):
    env = {"PATH": "/usr/bin", "LANG": "C.UTF-8", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1"}
    result = subprocess.run(args, timeout=20, env=env, input=data, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if expected_error is None:
        accepted = result.returncode == 0
    else:
        accepted = result.returncode == 1 and expected_error in result.stdout
    if not accepted:
        raise RuntimeError(f"{args[0]} returned {result.returncode}: {result.stdout}")
    return result.stdout.strip()


def sources(name, pin, dest, fetch):
    """Fetch commit/tree metadata and only the Java tool sources, text resources and license."""
    repo = CACHE / pin
    folder = "chlasm_ci/src" if name.endswith("_ci") else "chlasm/src"
    git = ["git", "-C", repo]
    if fetch:
        repo.mkdir(parents=True, exist_ok=True, mode=0o700)
        run(git + ["init", "--bare", "-q"])
        run(git + ["config", "remote.origin.url", f"https://github.com/Daniels118/{name}.git"])
        run(git + ["config", "remote.origin.promisor", "true"])
        request = git + ["-c", "fetch.negotiationAlgorithm=noop", "fetch", "--quiet",
                         "--no-tags", "--no-write-fetch-head", "--no-recurse-submodules",
                         "--filter=blob:none"]
        run(request + ["--depth=1", "origin", pin])
        listing = run(git + ["ls-tree", "-r", pin, folder, "LICENSE"])
        blobs = []
        for line in listing.splitlines():
            mode, kind, oid, path = line.split(maxsplit=3)
            if (mode, kind) != ("100644", "blob") or not (
                    path == "LICENSE" or path.endswith((".java", ".txt"))):
                raise ValueError(f"Unexpected source entry {path}")
            blobs.append(oid)
        run(request + ["--refetch", "--stdin", "origin"], data="\n".join(blobs) + "\n")
        run(git + ["update-ref", "refs/heads/pinned", pin])
    if not repo.is_dir():
        raise FileNotFoundError(f"Missing {repo}. Run with --fetch first.")
    run(git + ["--work-tree", dest, "restore", "--worktree", "--source", pin, "--", folder, "LICENSE"])
    return dest / folder


def audit(profile, source, work):
    name, pin, version = PINS[profile]
    work.mkdir()
    (work / "classes").mkdir()
    sandbox = ["bwrap", "--unshare-all", "--die-with-parent", "--clearenv", "--setenv", "PATH",
               "/usr/bin", "--setenv", "HOME", "/tmp", "--setenv", "LANG", "C.UTF-8",
               "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/lib", "/lib",
               "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--ro-bind", source, "/src",
               "--bind", work, "/work", "--chdir", "/work"]
    for path in ("/usr", "/etc/java", "/etc/alternatives", "/etc/crypto-policies"):
        sandbox.extend(["--ro-bind", path, path])
    java = sorted("/src/" + str(path.relative_to(source)) for path in source.rglob("*.java"))
    run(sandbox + ["javac", "-J-Xmx256m", "-proc:none", "--release", "11", "-encoding", "UTF-8",
                   "-d", "classes", *java])
    cli = sandbox + ["java", "-Xmx128m", "-cp", "classes:/src", "it.ld.bw.chl.Main"]
    files = ("first.chl", "second.chl", "third.chl")
    asm = ("probe.asm", "round1.asm", "round2.asm")
    (work / asm[0]).write_bytes(FIXTURE.read_bytes())
    notices = set()
    for i, out in enumerate(files):
        if i:
            lines = run(cli + ["-chlasm", "-i", files[i-1], "-o", asm[i]])
            notices.update(line for line in lines.splitlines() if line.startswith("NOTICE"))
        run(cli + ["-asmchl", "-i", asm[i], "-o", out])
        payload = (work / out).read_bytes()
        if payload[:8] != b"LHVM" + version.to_bytes(4, "little"):
            raise ValueError(f"{profile}: wrong header in {out}")
    # Do not silently normalize differences. Check the exact locations and line values.
    first, second, third = [(work / f).read_bytes() for f in files]
    diff = [(i, a, b) for i, (a, b) in enumerate(zip(first, second, strict=True)) if a != b]
    lines = (work / asm[1]).read_text().splitlines()
    def operations(rows):
        return [s.split("//", 1)[0].strip() for s in rows]

    start = next(i for i, line in enumerate(lines, 1) if line.strip() == "PUSHF 3.25")
    if operations(lines[start-1:start+4]) != operations(FIXTURE.read_text().splitlines()[6:11]):
        raise ValueError(f"{profile}: arithmetic instructions changed")
    if diff != [(32 + 20*i, 7+i, start+i) for i in range(5)] or second != third:
        raise ValueError(f"{profile}: unexpected differences {diff}")
    errors = {}
    for bad, label in [("OFFSPEC", "Unknown opcode"), ("SYS UNKNOWN_TEST_7", "Unknown native function")]:
        (work / "bad.asm").write_text(FIXTURE.read_text().replace("ADDF", bad))
        errors[label] = run(cli + ["-asmchl", "-i", "bad.asm", "-o", "bad.chl"],
                            expected_error=label).splitlines()[-1]
        if (work / "bad.chl").exists():
            raise ValueError("Invalid input produced an output file")
    return cli, {
        "tool": "Daniels118/" + name, "commit": pin, "source_files_java": len(java),
        "license_sha256": digest(source.parents[1] / "LICENSE"),
        "main_class_sha256": digest(work / "classes/it/ld/bw/chl/Main.class"),
        "version": version, "size_bytes": len(first), "sha256": {f: digest(work/f) for f in files},
        "first_round_exact": first == second, "diff_offset_before_after": diff,
        "second_round_exact": second == third, "notices": sorted(notices), "rejections": errors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="fetch pinned tool sources from GitHub")
    args = parser.parse_args()
    evidence = {"fixture": "synthetic arithmetic", "input_sha256": digest(FIXTURE),
                "javac": run(["javac", "-version"]), "java": run(["java", "-version"]),
                "git": run(["git", "--version"]), "sandbox": run(["bwrap", "--version"]),
                "profiles": {}}
    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        commands = {}
        for profile, (name, pin, _) in PINS.items():
            dest = base / name
            dest.mkdir()
            src = sources(name, pin, dest, args.fetch)
            commands[profile], evidence["profiles"][profile] = audit(profile, src, base / profile)
        for profile, other in [("bw120", "ci"), ("ci", "bw120")]:
            work = base / profile
            (work / "cross.chl").write_bytes((base / other / "first.chl").read_bytes())
            msg = run(commands[profile] + ["-chlasm", "-i", "cross.chl", "-o", "cross.asm"],
                      expected_error="UnsupportedVersionException")
            if (work / "cross.asm").exists():
                raise ValueError("Wrong profile produced output")
            evidence["profiles"][profile]["rejections"][other] = next(
                line for line in msg.splitlines() if "UnsupportedVersionException" in line)
    print(json.dumps(evidence, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
