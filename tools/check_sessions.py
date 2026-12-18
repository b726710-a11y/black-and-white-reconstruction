"""Independent acceptance from a built client. All content and saves are temporary."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sdk import packages, session
from runtime.build import compiler_flags
from tools.check_creator import remove_scratch

BATCH = b"commands\nfirst add\nlater queue 3\nclock tick 2\nfirst add\n"
FIRST = ["first add", "later queue 3", "clock tick 2", "first add"]


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def stats(values):
    samples = sorted(values)
    require(len(samples) > 0, "missing samples")
    return {"n": len(samples), **{f"p{q}": round(samples[math.ceil(q*len(samples)/100)-1], 5)
                                  for q in (50, 95, 99)}}


def hardware():
    result = {"host":platform.system(), "arch":platform.machine(),
              "kernel":platform.release(), "python":platform.python_version()}
    if sys.platform == "linux":
        result["cpu"] = next(s.split(":", 1)[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines()
                             if s.startswith("model name"))
        result["system"] = platform.freedesktop_os_release().get("PRETTY_NAME")
    if shutil.which("nvidia-smi"):
        p = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"],
                           text=True, capture_output=True, timeout=6)
        result["adapter"] = p.stdout.strip() if not p.returncode else "unavailable"
    return result


@contextmanager
def isolated_wine(work, env):
    wine_env = dict(env, WINEPREFIX=str(work/"prefix"), WINEARCH="win64", WINEDEBUG="-all",
                    WINEDLLOVERRIDES="winemenubuilder.exe,mscoree,mshtml=")
    try:
        log = work/"wineboot.txt"
        with log.open("wb") as stream:
            subprocess.run(["wineboot", "-i"], stdout=stream, stderr=subprocess.STDOUT,
                           env=wine_env, check=True, timeout=55)
        yield wine_env
    finally:
        subprocess.run(["wineserver", "-k"], env=wine_env, capture_output=True, timeout=6)
        subprocess.run(["wineserver", "-w"], env=wine_env, capture_output=True, timeout=15, check=True)


def inspect(report, profile, editor, win, step, height):
    require(report["editor"] == editor and report["profile"] == profile, "profile or host mismatch")
    require(report["os"] == ("Windows" if win else "Linux"), "unexpected OS")
    require((report["counter"], report["reward"], report["tick"]) == (step, 3, 2),
            f"unexpected world: {report}")
    require(report["height"] == height, "vertex height mismatch")


def acceptance(args, work, env, wine_env):
    win = os.name == "nt"
    root = args.build.resolve()
    target = root / ("Windows" if win else "Linux")
    kernel = target / ("kernel.exe" if win else "kernel")
    client = target / ("session.exe" if win else "session.x86_64")
    build = json.loads((root/"build.json").read_bytes())
    version = build[target.name]["godot"]
    for entry, label in [(kernel, "kernel"), (client, "export"),
                         (target / ("session.dll" if win else "session.so"), "extension")]:
        require(digest(entry.read_bytes()) == build[target.name][label], "modified " + label)
    measure = work/("measure.exe" if win else "measure")
    driver, link = compiler_flags(args.compiler, win)
    subprocess.run([*driver, "-std=c++20", "-O2", *link, ROOT/"runtime/kernel.cpp", ROOT/"runtime/measure.cpp",
                    "-o", measure], check=True, timeout=105 if len(driver)>1 else 30)
    # Source exports may lack Git. Record the actual sources in either environment.
    revision = None
    if (ROOT/".git").exists() and shutil.which("git"):
        revision = subprocess.check_output(["git","rev-parse","HEAD"], cwd=ROOT, timeout=4, text=True).strip()
    summary = {"domain":"sdk", "origin":"original", "platform":hardware(), "build":build, "profiles":{},
               "revision":revision, "sources":{rel:digest((ROOT/rel).read_bytes()) for rel in
                   ("runtime/kernel.cpp","runtime/measure.cpp","runtime/godot.cpp","runtime/build.py",
                    "sdk/packages.py","sdk/session.py","tools/check_sessions.py")},
               "limits":"Original triangle, one counter, reward and event only. No campaign, game fidelity, input latency or human acceptance.",
               "comparison":"Exact ordered save bytes, identical ID replay and integer heights. 24 warm-up and 128 measured queries. Nearest-rank percentiles. 60 Hz slow threshold 16666.67 us. Graphics only with --display."}
    editor = [args.editor.resolve(), "--headless", "--path", root/"project"]
    project = editor + ["--editor", "res://main.tscn", "--quit-after", "400"]
    paths = [("headless", editor, False), ("editor", project, True), ("export", [client, "--headless"], False)]
    for profile in ("bw120", "ci"):
        print(version, profile, "standalone, headless, editor, export", file=sys.stderr, flush=True)
        folder = work / ("Creație independentă " + profile)
        folder.mkdir()
        content = folder/"Instalat local"
        original, bonus, patch = (folder/name for name in ("Date", "Bonus", "Schimbare"))
        creator = dict(author="SDK acceptance fixtures", license="LicenseRef-Unassigned")
        packages.create(original, "org.sample.base", **creator)
        packages.create(bonus, "org.sample.bonus", patch="org.sample.base", reward=3, **creator)
        packages.create(patch, "org.sample.patch", patch="org.sample.base", step=8, height=2, **creator)
        archive = folder/"Pachet pentru schimb.zip"
        packages.pack(patch, archive)
        packages.install(archive, content)
        runtime = folder/"Date externe"
        inventory = packages.export_runtime([content, original, bonus], profile, runtime)
        first = session.transact(kernel, runtime, folder/"Demo.state", FIRST)
        state = (folder/"Demo.state").read_bytes()
        repeat = session.transact(kernel, runtime, folder/"Demo.state", FIRST, client=client, headless=True)
        require(not repeat["updated"] and first["sha256"] == repeat["sha256"], "slot changed after restart")
        plan = (runtime/"runtime.plan").read_bytes()
        require(state == session.run_core(kernel, plan, BATCH), "state from CLI differs")
        observed = {"config_sha256":inventory["config_sha256"], "archive_sha256":digest(archive.read_bytes()),
                    "state_sha256":digest(state), "native_restart":True, "runs":{}}
        summary["profiles"][profile] = observed
        for label, command, is_editor in paths:
            records = []
            for old in (b"", state):
                answer, report = session.run_client(command, runtime, old+BATCH, env=env)
                inspect(report, profile, is_editor, win, 8, 2)
                require(report["headless"] and report["version"].startswith(version+"-"), "wrong engine")
                require(answer == state, label+" bytes differ")
                records.append(report)
            observed["runs"][label] = records
            observed[label+"_restart"] = True
        try:
            session.run_client([client, "--headless"], runtime, BATCH+b"\0extra add\n", env=env)
        except ValueError as exc:
            require("SESSION_ERROR incomplete input" in str(exc), str(exc))
            observed["nul_rejected"] = True
        else:
            raise RuntimeError("NUL truncated request accepted")
        # A -> B -> A exercises a genuinely changed parameter and vertex data, without rebuilding.
        plain = folder/"Primul set"
        packages.export_runtime([original, bonus], profile, plain)
        heights = []
        for source, expected, height in ((plain, 2, 1), (runtime, 8, 2), (plain, 2, 1)):
            answer, report = session.run_client([client, "--headless"], source, BATCH, env=env)
            inspect(report, profile, False, win, expected, height)
            require(answer == session.run_core(kernel, (source/"runtime.plan").read_bytes(), BATCH),
                    "external data mismatch")
            heights.append(report["height"])
        observed["external_heights"] = heights
        observed["external_data"] = True
        native = subprocess.run([measure], input=plan+state+b"commands\n", timeout=5,
                                check=True, stdout=subprocess.PIPE)
        values = [int(x)/1000 for x in native.stdout.splitlines()]
        require(len(values) == 128, "missing native samples")
        observed["core_replay_us"] = stats(values)
        timings = {"read_us":[], "save_us":[]}
        for i in range(32):
            path = folder / f"{i}.state"
            start = perf_counter_ns()
            session.commit(path, None, state)
            written = perf_counter_ns()
            expected = session.load(path)
            ended = perf_counter_ns()
            require(expected == state, "slot IO altered bytes")
            timings["save_us"].append((written-start)/1000)
            timings["read_us"].append((ended-written)/1000)
        observed["new_slot_io"] = {key:stats(items) for key, items in timings.items()}
        if args.display:
            options = ["--audio-driver","Dummy","--resolution","1920x1080","--disable-vsync"]
            if not win:
                options += ["--display-driver","x11"]
            graphical = [client]
            if not win and Path("/usr/bin/time").is_file():
                graphical = ["/usr/bin/time", "-f", "%M", "-o", folder/"peak", client]
            answer, report = session.run_client(graphical, runtime, state+BATCH,
                                                 flags=options, measure=True, env=env)
            inspect(report, profile, False, win, 8, 2)
            require(not report["headless"] and answer == state and report["model_samples"] > 0
                    and report["size"] == [1920,1080], "no rendered external geometry or changed state")
            if (folder/"peak").exists():
                report["peak_rss_kib"] = int((folder/"peak").read_text())
            report["slow_frames"] = sum(x > 1e6/60 for x in report["frame_us"])
            for name in ("frame_us","adapter_us","render_cpu_ms","render_gpu_ms"):
                samples = report.pop(name)
                require(len(samples) == 128, "incomplete frame sequence")
                report[name] = stats(samples) if max(samples) > 0 else None
            observed["graphics"] = report
            observed["rendered"] = True
        if wine_env:
            print(version, profile, "Win64 via Wine", file=sys.stderr, flush=True)
            wdir = root/"Windows"
            for exe, field in [("kernel.exe","kernel"),("session.exe","export"),("session.dll","extension")]:
                require(digest((wdir/exe).read_bytes()) == build["Windows"][field], "changed Win64 binary")
            previous = b""
            reports = []
            for old in (b"", state):
                result = subprocess.run(["wine",wdir/"kernel.exe"], input=plan+old+BATCH,
                                        env=wine_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        check=True, timeout=30)
                require(result.stdout == state, "Win64 CLI state differs")
                previous, report = session.run_client(["wine",wdir/"session.exe","--headless"],
                                                      runtime, old+BATCH, wine=True, env=wine_env)
                inspect(report, profile, False, True, 8, 2)
                require(previous == state, "Win64 export state differs")
                reports.append(report)
            require(session.run_core(kernel, plan, previous+BATCH) == state, "Wine -> Linux mismatch")
            observed["runs"]["win64_wine"] = reports
            observed["wine_restart"] = True
    require(summary["profiles"]["bw120"]["state_sha256"] != summary["profiles"]["ci"]["state_sha256"],
            "profile identity lost")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", required=True, type=Path)
    parser.add_argument("--editor", required=True, type=Path)
    parser.add_argument("--compiler", default="g++", help="C++ driver used for the standalone measurement")
    parser.add_argument("--display", action="store_true")
    parser.add_argument("--wine", action="store_true", help="Linux only, creates a temporary prefix")
    options = parser.parse_args()
    # Keep shader-cache paths short on Windows, even inside a private staging tree.
    name = tempfile.mkdtemp(prefix="o-")
    try:
        work = Path(name)
        env = dict(os.environ, HOME=name, XDG_DATA_HOME=str(work/"data"),
                   XDG_CONFIG_HOME=str(work/"config"), XDG_CACHE_HOME=str(work/"cache"))
        if os.name == "nt":
            env.update(USERPROFILE=name, APPDATA=str(work/"data"), LOCALAPPDATA=str(work/"cache"))
        if options.wine:
            with isolated_wine(work, env) as wine:
                report = acceptance(options, work, env, wine)
        else:
            report = acceptance(options, work, env, None)
    finally:
        remove_scratch(Path(name))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
