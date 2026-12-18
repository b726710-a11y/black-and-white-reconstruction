"""Generate independent CHL fixtures and measure the native CLI on Linux."""
import hashlib
import json
import math
from pathlib import Path
import platform
import struct
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ((7, "bw120"), (8, "ci"))


def words(*items):
    return struct.pack(f"<{len(items)}I", *items)


def fixture(version, *, scripts=1, starts=(1,), body=None, globals_count=0, data_bytes=0,
            tasks=0, initializers=1, parameters=0, locals_count=0, kind=1):
    """Emit empty named scripts, or one script with a specified instruction stream."""
    mode = version - 7
    code, table = bytearray(), bytearray()
    for i in range(scripts):
        start = len(code) // 20
        if body is None:
            code += (words(22, mode, 1, start + 4, 1) + words(25, mode+1, 1, 0, 2)
                     + words(25, mode, 1, 0, 4) + words(20, mode+1, 1, start + 5, 4)
                     + words(27, mode, 1, 0, 4) + words(0, 0, 0, 0, 5))
        else:
            code += body
        # Only the last script uses the requested signature, so a separate
        # automatic entry can remain parameterless.
        count = locals_count if i+1 == scripts else 0
        table += f"Entry{i}".encode() + b"\0probe.txt\0" + words(kind, 0, count)
        for j in range(count):
            table += f"Local{j}".encode() + b"\0"
        table += words(start, parameters if i+1 == scripts else 0, i+1)
    data = b"LHVM" + words(version, globals_count) + b"g\0" * globals_count
    data += words(len(code)//20) + code + words(len(starts), *starts, scripts) + table
    data += words(data_bytes) + bytes(data_bytes)
    if version == 8:
        data += (words(tasks) + bytes(8 * max(512, tasks)) + words(initializers)
                 + (words(2, 0) + b"slot\0") * initializers)
    return data


def arithmetic(version, count):
    """Exactly count instructions, each value discarded before the next expression."""
    mode = version - 7
    push, pop = words(2, mode, 2, 0, 1), words(3, mode, 2, 0, 2)
    extra = push + words(7, mode, 2, 0, 1) + pop if count % 2 == 0 else b""
    body = extra + (push + pop) * ((count - 1 - len(extra)//20)//2) + words(0, 0, 0, 0, 3)
    return fixture(version, body=body)


def endless(version):
    """A valid empty while loop whose condition (0 == 0) never changes."""
    m = version - 7
    code = [words(22, m, 1, 13, 1), words(25, m+1, 1, 0, 1),
            words(22, m, 1, 10, 2), words(2, m, 2, 0, 2), words(2, m, 2, 0, 2),
            words(14, m, 2, 0, 2), words(1, m+1, 1, 8, 2), words(20, m, 1, 3, 3),
            words(25, m, 1, 0, 3), words(20, m+1, 1, 11, 3), words(27, m, 1, 0, 3),
            words(25, m, 1, 0, 4), words(20, m+1, 1, 14, 4), words(27, m, 1, 0, 4),
            words(0, 0, 0, 0, 5)]
    return fixture(version, body=b"".join(code))


def cases(version):
    """Yield one payload at a time so the generator does not retain large buffers."""
    yield "64 scripts", "run", fixture(version, scripts=64), {"steps": 5}
    yield "65 scripts", "run", fixture(version, scripts=65), ("verify", "scripts", 65, 64)
    yield "no automatic entry", "run", fixture(version, starts=()), ("verify", "autorun", 0, 1)
    yield "8192 instructions", "run", arithmetic(version, 8192), {"steps": 8192}
    yield "8193 instructions", "run", arithmetic(version, 8193), ("verify", "instructions", 8193, 8192)
    yield "unbounded loop", "run", endless(version), ("execute", "steps", 100001, 100000)
    yield "500000 instructions", "audit", arithmetic(version, 500000), {"instructions": 500000}
    excess = b"LHVM" + words(version, 0, 500001)
    yield "excess declared count", "audit", excess, ("read", "instructions", 500001, 500000)
    limit = 16 * 1024 * 1024
    padding = limit - len(fixture(version))
    yield "16 MiB", "audit", fixture(version, data_bytes=padding), {"scripts": 1}
    yield "excess byte", "audit", fixture(version, data_bytes=padding+1), ("read", "file_bytes", limit+1, limit)


def distribution(values):
    ordered = sorted(values)
    return {f"p{p}": ordered[math.ceil(len(values)*p/100)-1] for p in (50, 95, 99)}


def measure(folder, version, profile, label, action, payload, expected, repeats):
    src, rss = folder / "fixture.chl", folder / "rss"
    src.write_bytes(payload)
    elapsed, memory = [], []
    cmd = ["./chl-engine", action, profile]
    accepted = isinstance(expected, dict)
    if not accepted:
        stage, cause, observed, limit = expected
        prefix = (f"CHL profile={profile} version={version} stage={stage} cause={cause} "
                  f"observed={observed} limit={limit} ")
    for _ in range(repeats):
        with src.open("rb") as stream:
            start = time.perf_counter_ns()
            res = subprocess.run(["/usr/bin/time", "-q", "-f", "%M", "-o", rss, *cmd],
                                 cwd=folder, stdin=stream, timeout=3, capture_output=True)
            elapsed.append(round((time.perf_counter_ns() - start) / 1e6, 3))
        memory.append(int(rss.read_text()))
        if accepted:
            output = json.loads(res.stdout)
            ok = (res.returncode == 0 and not res.stderr and output["chl_version"] == version
                  and (action != "audit" or output["executed"] is False) and expected.items() <= output.items())
        else:
            output = res.stderr.decode().strip()
            ok = res.returncode == 2 and not res.stdout and output.startswith(prefix)
        if not ok or memory[-1] <= 0:
            raise RuntimeError(f"{label} {cmd} failed: {res!r}")
    return {"case": label, "command": " ".join(cmd) + " < fixture.chl", "input_bytes": len(payload),
            "input_sha256": hashlib.sha256(payload).hexdigest(), "exit": res.returncode,
            "result": output, "elapsed_ms": distribution(elapsed), "peak_rss_kib": distribution(memory)}


def main():
    if platform.system() != "Linux":
        raise SystemExit("Measurement needs Linux and GNU time.")
    repeats = 100
    build = ["g++", "-std=c++20", "-O2", "-ffp-contract=off", "main.cpp", "script.cpp", "reader.cpp"]
    sources = ["main.cpp", "script.cpp", "reader.cpp", "chl.hpp", "chl_diagnostic.hpp", "markers.hpp", "host.hpp"]
    engine = ROOT / "engine"
    cpu = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name")), platform.machine())
    with tempfile.TemporaryDirectory(prefix="chl-budgets-") as tmp:
        folder = Path(tmp)
        # Bind the evidence to the exact sources even before an integration commit.
        files = [engine / name for name in sources] + [ROOT / "tools/chl_budgets.py"]
        hashes = {str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
        subprocess.run([*build, "-o", folder/"chl-engine"], cwd=engine, timeout=30, check=True)
        report = {
            "origin": "synthetic fixtures generated by tools/chl_budgets.py",
            "source_base": subprocess.check_output(["git", "log", "-1", "--format=%H", "--", "engine"],
                                                   cwd=ROOT, timeout=3, text=True).strip(),
            "source_sha256": hashes,
            "platform": [platform.freedesktop_os_release()["PRETTY_NAME"], platform.release(),
                         platform.machine(), cpu],
            "compiler": subprocess.check_output(["g++", "--version"], text=True, timeout=3).splitlines()[0],
            "build_in_engine": " ".join(build) + " -o <temporary>/chl-engine",
            "binary_sha256": hashlib.sha256((folder/"chl-engine").read_bytes()).hexdigest(),
            "reproduce": "timeout 90s python3 tools/chl_budgets.py",
            "repeats_per_case": repeats,
            "method": "Nearest rank. Wall time includes process startup and GNU time. RSS is GNU time %M.",
            "scope": "Native Linux CLI only. No rendering, game data, Windows or fidelity claim.",
            "profiles": {p: {"version": v, "cases": [measure(folder, v, p, *case, repeats)
                                                      for case in cases(v)]} for v, p in PROFILES},
        }
        if any(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != h for path, h in hashes.items()):
            raise RuntimeError("Measured sources changed during this run.")
        print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
