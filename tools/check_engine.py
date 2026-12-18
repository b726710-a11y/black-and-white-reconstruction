"""Run and recompile the project's own examples. Optionally compare a Win64 build through Wine."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from check_authoring import ROOT, digest

NATIVE = ROOT / "build/native/chl-engine"
WINDOWS = ROOT / "build/win64/chl-engine.exe"
EXAMPLES = ROOT / "examples/authoring"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def compile_script(profile, folder, source):
    result = subprocess.run(
        [sys.executable, ROOT / "tools/author.py", "--profile", profile, "--output", folder, source],
        stdout=subprocess.PIPE, timeout=40, check=True)
    return (folder / "script.chl").read_bytes(), json.loads(result.stdout)["stats"]


def invoke(folder, cmd, script, action, profile, *extra, failure=False):
    # Wine background processes can inherit output pipes after the CLI has exited.
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        result = subprocess.run([*cmd, action, profile, *extra], cwd=folder, input=script,
                                stdout=output, stderr=errors, timeout=20)
        output.seek(0)
        errors.seek(0)
        out, err = output.read(), errors.read()
    if failure:
        check(result.returncode == 2 and not out and err, f"expected rejection: {action}")
        return err
    check(result.returncode == 0, f"{action}: {err[-300:]!r}")
    return out


def guards(folder, profile, loop, mean, saved, orchard):
    # These synthetic binaries have no globals. Instructions begin at byte 16.
    def mutate(raw, pc, field, value):
        data = bytearray(raw)
        struct.pack_into("<I", data, 16 + 20*pc + 4*field, value)
        return data

    def reject(action, raw, *args, target=profile):
        return invoke(folder, [NATIVE], raw, action, target, *args, failure=True)

    reject("audit", loop, target="bw120" if profile == "ci" else "ci")
    reject("audit", loop[:-1])
    reject("audit", loop + b"\x00")
    reject("audit", loop[:12] + b"\xff"*4 + loop[16:])
    reject("audit", mutate(loop, 0, 3, 0xffffffff))
    reject("audit", mutate(loop, 2, 0, 45))
    reject("audit", mutate(mutate(loop, 1, 0, 5), 1, 3, 600))
    reject("audit", mutate(mutate(loop, 1, 0, 24), 1, 3, 2))
    reject("run", mutate(loop, 1, 3, 0x7fc00000))  # NaN
    reject("decompile", mutate(loop, 7, 3, 0x3fc00000))  # invalid slot
    reject("run", mutate(loop, 10, 3, 4))  # inside script but outside loop grammar
    # The first branch is unreachable after this change. Reject a SYS even there.
    unreachable = mutate(loop, 12, 3, 0x42c80000)
    native = mutate(mutate(unreachable, 15, 0, 5), 15, 3, 1)
    reject("run", native)
    reject("decompile", native)
    reject("pause", loop, "0")
    reject("pause", loop, "200")
    zero = mutate(mean, 11 if profile == "ci" else 9, 3, 0)
    check(b"zero" in reject("run", zero), "division by zero not detected")
    stuck = mutate(loop, 42 if profile == "ci" else 36, 3, 0)
    check(b"100000" in reject("run", stuck), "step limit not enforced")
    (folder / "invalid.chs").write_bytes(saved[:-2] + b"x\n")
    reject("resume", loop, "invalid.chs")
    reject("resume", mean, "native.chs")
    reject("resume", mutate(loop, 1, 4, 10), "native.chs")
    call = 32 if profile == "ci" else 30
    for action in ("run", "decompile"):
        reject(action, mutate(orchard, call, 3, 2))  # arity mismatch
        reject(action, mutate(orchard, call, 1, 2 if profile == "ci" else 1))  # async
        reject(action, mutate(orchard, 2, 3, 1))  # two parameters bound to the same slot
    (folder / "invalid.chs").write_bytes((folder / "call-native.chs").read_bytes()[:-6])
    reject("resume", orchard, "invalid.chs")
    reject("resume", orchard, "native.chs")


def verify(profile, folder, targets):
    results = {}
    fixtures = {}
    for kind, source, expected, last in (
        ("mean", "original.txt", {"points": 25}, 25),
        ("loop", "control.txt", {"indexValue": 5, "scoreValue": 17}, 5),
        ("orchard", "orchard.txt", {"roofs": 2, "groves": 4}, 4),
        ("difference", "original.asm", {}, 30.5),
    ):
        sample, stats = compile_script(profile, folder / kind, EXAMPLES / source)
        fixtures[kind] = sample
        outputs = {}
        for name, cmd in targets.items():
            outputs[name] = {op: invoke(folder, cmd, sample, op, profile)
                             for op in ("audit", "decompile", "run")}
        native = outputs["native"]
        check(all(value == native for value in outputs.values()), f"target mismatch: {kind}")
        audit = json.loads(native["audit"])
        for field in ("chl_version", "scripts", "global_slots", "instructions", "native_calls",
                      "distinct_native_ids", "distinct_opcodes"):
            check(audit[field] == stats[field], "audit mismatch: " + field)
        check(audit["executed"] is False, "audit must not execute a script")
        result = json.loads(native["run"])
        check(result["locals"] == expected and result["last"] == last, f"math mismatch: {kind}")
        current = dict(source=source, source_sha256=digest(EXAMPLES / source),
                       script_sha256=hashlib.sha256(sample).hexdigest(),
                       tool_commit=stats["tool_commit"], instructions=stats["instructions"],
                       result=result, compared_targets=list(outputs))
        if source.endswith(".txt"):
            restored = folder / (kind + ".txt")
            restored.write_bytes(native["decompile"])
            second, _ = compile_script(profile, folder / (kind + "-again"), restored)
            check(second == sample, f"not byte-identical: {kind}")
            current.update(recompiled_exact=True, recovered_sha256=digest(restored))
        else:
            check(b"discard (42.5 - 12)" in native["decompile"], "missing expression")
            current["recompiled_exact"] = None
        if kind == "orchard":
            check(result["callee"] == {"name": "Collect", "locals": {
                "roofCount": 4, "dryDays": 3, "waterYield": 10}}, "incorrect argument order")
            check(audit["script_calls"] == 1, "incorrect call count")
            after = invoke(folder, targets["native"], sample, "pause", profile, "34")
            (folder / "after.chs").write_bytes(after)
            check(invoke(folder, targets["native"], sample, "resume", profile, "after.chs") ==
                  native["run"], "last returned values lost")
            current["after_return_resumed_at"] = 34
        if kind in ("loop", "orchard"):
            at, prefix = (22, "") if kind == "loop" else (13, "call-")
            for name, cmd in targets.items():
                state = invoke(folder, cmd, sample, "pause", profile, str(at))
                fields = state.split()
                if kind == "orchard":
                    check(fields[0] == b"CHS2" and fields[5] == b"2" and
                          fields[13:17] == [b"1", b"2", b"0", b"1"], "expected second frame")
                else:
                    check(fields[0] == b"CHS1" and fields[7] == b"1", "expected non-empty stack")
                    if profile == "ci":
                        check(fields[5] == b"2", "expected pending indexed assignment")
                (folder / (prefix + name + ".chs")).write_bytes(state)
            states = {digest(folder / (prefix + name + ".chs")) for name in targets}
            check(len(states) == 1, "state mismatch")
            pairs = []
            for name in targets:
                for other, cmd in targets.items():
                    resumed = invoke(folder, cmd, sample, "resume", profile, prefix + name + ".chs")
                    check(resumed == native["run"], "resume mismatch")
                    pairs.append(f"{name}->{other}")
            current.update(saved_at_step=at, state_sha256=states.pop(), resumed_exact=pairs)
        results[kind] = current
    guards(folder, profile, fixtures["loop"], fixtures["mean"], (folder / "native.chs").read_bytes(),
           fixtures["orchard"])
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wine", action="store_true", help="compare Win64 using a dedicated WINEPREFIX")
    args = parser.parse_args()
    targets = {"native": [NATIVE]}
    if args.wine:
        if not os.environ.get("WINEPREFIX"):
            parser.error("Set an isolated WINEPREFIX for this test.")
        targets["win64_wine"] = ["wine", WINDOWS]
    report = {"scope": "original arithmetic, control flow and synchronous call examples only",
              "binary_sha256": {name: digest(cmd[-1]) for name, cmd in targets.items()},
              "profiles": {}}
    for profile in ("bw120", "ci"):
        with tempfile.TemporaryDirectory() as work:
            report["profiles"][profile] = verify(profile, Path(work), targets)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
