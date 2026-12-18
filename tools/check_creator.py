"""Black-box API 1 acceptance in a trusted, unpacked platform kit. No project imports."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import time


def require(ok, message):
    if not ok:
        raise ValueError(message)


def compare_transfer(path, snapshot):
    """Compare only an ordinary file and leave it untouched, including on failure."""
    meta = path.lstat()
    require(stat.S_ISREG(meta.st_mode) and meta.st_size == len(snapshot),
            "different state after transfer")
    with path.open("rb") as stream:
        remote = stream.read(len(snapshot)+1)
    require(remote == snapshot, "different state after transfer")
    return remote


def model(target):
    # Original rectangle of height 3, made separately from the SDK's generator.
    raw = struct.pack("<18f", 0,0,0, 2,0,0, 2,3,0, 0,0,0, 2,3,0, 0,3,0)
    uri = "data:application/octet-stream;base64," + base64.b64encode(raw).decode("ascii")
    target.write_text(json.dumps({
        "asset":{"version":"2.0"}, "scene":0, "scenes":[{"nodes":[0]}],
        "nodes":[{"mesh":0}], "meshes":[{"primitives":[{"attributes":{"POSITION":0}}]}],
        "buffers":[{"uri":uri,"byteLength":len(raw)}],
        "bufferViews":[{"buffer":0,"byteLength":len(raw)}],
        "accessors":[{"bufferView":0,"componentType":5126,"count":6,
                      "type":"VEC3","min":[0,0,0],"max":[2,3,0]}]
    }), encoding="utf-8")


def check_markers(cli, folder, profile):
    source = folder/"poziții de probă 雪.tsv"
    original = b"8\t0.125\r\n21\t512.25\r\n"
    source.write_bytes(original)
    command = ("marker-x", "--profile", profile, source)
    expected = {"profile":profile, "markers":[{"id":21,"x":512.25}, {"id":8,"x":.125},
                                               {"id":0,"x":0.0}, {"id":21,"x":512.25}]}
    require(cli(*command, "21", "8", "0", "21") == expected, "marker reader mismatch")
    cli(*command, "21", "99", refused=("Unknown nonzero marker",))
    require(source.read_bytes() == original, "modified marker input")


def accept(kit, work, receive=None, display=False, markers=False):
    system = platform.system()
    require(system in ("Linux", "Windows"), "use a Linux or Windows kit")
    core = kit / system / ("kernel.exe" if system == "Windows" else "kernel")
    client = core.with_name("session.exe" if system == "Windows" else "session.x86_64")
    require(core.is_file() and client.is_file(), "missing trusted platform binaries")
    env = dict(os.environ, PATH=str(work/"empty"), HOME=str(work), USERPROFILE=str(work),
               APPDATA=str(work/"app"), LOCALAPPDATA=str(work/"local"), XDG_DATA_HOME=str(work/"data"),
               XDG_CONFIG_HOME=str(work/"config"), XDG_CACHE_HOME=str(work/"cache"))
    (work/"empty").mkdir()

    def cli(*args, module="sdk", refused=()):
        p = subprocess.run([sys.executable, "-BES", "-X", "utf8", "-m", module, *args],
                           env=env, cwd=kit, capture_output=True, timeout=30, encoding="utf-8")
        if refused:
            require(p.returncode == 2 and not p.stdout and all(msg in p.stderr for msg in refused),
                    f"expected rejection containing {refused}, got {p.returncode} {p.stderr[-500:]}")
            return
        require(p.returncode == 0, p.stderr[-700:])
        return json.loads(p.stdout)

    transfer = work/"transfer"
    transfer.mkdir()
    author = ["--author", "Independent check", "--license", "LicenseRef-Unassigned"]
    key = "org.example.counter"
    local = work/"Model propriu.gltf"
    model(local)
    cli("create", "--id", key, *author, "--model", local, "--step", "8", "-o", work/"base")
    for name, field, value in (("bonus","reward","3"), ("a","step","5"), ("b","step","9")):
        cli("create", "--id", "org.example."+name, "--patch", key, *author,
            "--"+field, value, "-o", work/name)
    base, bonus = work/"Instalat", work/"Regulă"
    for package, target, archive in (("base",base,"Primul pachet.zip"), ("bonus",bonus,"Regulă.zip")):
        cli("pack", work/package, "-o", transfer/archive)
        source = (receive or transfer)/archive
        cli("validate", source)
        cli("install", source, "-o", target)
        require(cli("validate", target) == cli("validate", work/package), "package differs after transfer")
    version = ["--version","2.0.0","--state-version","2"]
    cli("duplicate", bonus, *version, "-o", work/"v2")
    cli("duplicate", bonus, *version, "--amount", "4", "-o", work/"changed")
    report = {"domain":"sdk", "origin":"original", "platform":system, "arch":platform.machine(),
              "python":platform.python_version(), "receiver":receive is not None, "display":display,
              "export_sha256":hashlib.sha256(client.read_bytes()).hexdigest(),
              "limits":"Automated test of a trusted kit. No game inputs or human timing.", "profiles":{}}
    for profile in ("bw120", "ci"):
        folder = work/profile
        folder.mkdir()
        if markers:
            check_markers(cli, folder, profile)
        selected = ["--profile",profile]
        combo = [work/"a", bonus, base, work/"b"]
        cli("preview", *selected, *combo, refused=("org.example.a","org.example.b","sample.counter.step"))
        for name, winner in (("A","a"), ("B","b"), ("again","a")):
            cli("export", *selected, "--choose", "sample.counter.step=org.example."+winner,
                "-o", folder/name, *(reversed(combo) if name == "again" else combo))
        for name, items in (("plain",[base]), ("v1",[bonus,base]), ("v2",[base,work/"v2"]),
                            ("invalid",[work/"changed",base])):
            cli("export", *selected, "-o", folder/name, *items)

        def session(active, slot, command, *args, refused=(), show=False):
            return cli("--core", core, "--client", client, "--runtime", folder/active,
                       "--slot", folder/(slot+".state"), "--command", command, *args,
                       *([] if show else ["--headless"]), module="sdk.session", refused=refused)

        def observed(result, count, reward, updated):
            rendered = result["client"]
            for row in (result, rendered):
                require((row["counter"], row["reward"]) == (count, reward), "unexpected rule result")
            require(result["updated"] is updated and rendered["height"] == 3
                    and rendered["profile"] == profile, "lost model, profile or command ID")

        observed(session("plain","plain","first add"), 8, 0, True)
        plain = (folder/"plain.state").read_bytes()
        observed(session("A","A","first add"), 5, 3, True)
        observed(session("B","B","first add"), 9, 3, True)
        observed(session("again","A","first add"), 5, 3, False)
        first = session("v1","v1","first add",show=display)
        observed(first, 8, 3, True)
        require(first["client"]["headless"] is (not display), "wrong display mode")
        original = folder/"v1.state"
        snapshot = original.read_bytes()
        filename = profile+".state"
        (transfer/filename).write_bytes(snapshot)
        if receive:
            remote = compare_transfer(receive/filename, snapshot)
            (folder/"copy.state").write_bytes(remote)
            observed(session("v1","copy","first add"), 8, 3, False)
        session("plain","v1","first add",refused=("restore the saved packages",))
        observed(session("plain","plain","first add"), 8, 0, False)
        observed(session("v1","v1","first add"), 8, 3, False)
        session("invalid","bad","second add","--copy-from",original,refused=("incompatible",))
        require(not (folder/"bad.state").exists(), "failed migration committed a slot")
        observed(session("v2","v2","second add","--copy-from",original), 16, 6, True)
        observed(session("v2","v2","second add"), 16, 6, False)
        require(snapshot == original.read_bytes() and plain == (folder/"plain.state").read_bytes(),
                "changed initial slot")
        report["profiles"][profile] = dict(passed=True, state_sha256=hashlib.sha256(snapshot).hexdigest(),
                                           migrated=16, reward=6, conflict_steps=[5,9,5], model_height=3)
        if markers:
            report["profiles"][profile]["marker_x"] = True
    return report


def remove_scratch(path):
    """A closed Windows client may still have pending deletions in the shader cache."""
    for delay in (0, .05, .1, .2, .4, .8):
        if delay:
            time.sleep(delay)
        try:
            shutil.rmtree(path)
            return
        except FileNotFoundError:
            if os.path.lexists(path):
                raise
            return
        except OSError as exc:
            if getattr(exc, "winerror", None) not in (5, 32, 33, 145) or delay == .8:
                raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    parser.add_argument("--display", action="store_true")
    parser.add_argument("--markers", action="store_true", help="require the bundled marker X reader")
    direction = parser.add_mutually_exclusive_group()
    direction.add_argument("--send", type=Path, help="write only generated packages and states to a new folder")
    direction.add_argument("--receive", type=Path, help="check a folder generated by --send")
    args = parser.parse_args()
    root = Path(tempfile.mkdtemp(prefix="Mod ă "))
    try:
        outcome = accept(args.kit.resolve(), root, args.receive and args.receive.resolve(), args.display, args.markers)
        if args.send:
            shutil.copytree(root/"transfer", args.send)
    finally:
        remove_scratch(root)
    print(json.dumps(outcome, indent=2))
