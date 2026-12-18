"""Verify the installed Linux program without home, project tree, game drives or network."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
APP = Path.home() / ".local/lib/black-and-white/insula/insula"
SOURCE = ROOT / "examples/authoring/orchard.txt"


def check(ok, text):
    if not ok:
        raise RuntimeError(text)


def run_isolated(app, out, *, ci=False, custom=None, challenge=None):
    """Expose the Fedora libraries, video driver, fonts and a single Wayland socket."""
    socket = Path(os.environ["XDG_RUNTIME_DIR"]) / os.environ["WAYLAND_DISPLAY"]
    check(socket.is_socket(), "Wayland session required")
    out.mkdir()
    cmd = ["bwrap", "--unshare-all", "--die-with-parent", "--clearenv", "--proc", "/proc",
           "--dev", "/dev", "--tmpfs", "/tmp", "--dir", "/home/test", "--dir", "/run/test",
           "--setenv", "XDG_RUNTIME_DIR", "/run/test", "--setenv", "HOME", "/home/test",
           "--setenv", "LANG", "C.UTF-8", "--setenv", "SDL_VIDEO_DRIVER", "wayland",
           "--setenv", "WAYLAND_DISPLAY", "wayland-0", "--ro-bind", socket, "/run/test/wayland-0",
           "--ro-bind", app, "/insula", "--bind", out, "/output", "--chdir", "/output",
           "--symlink", "usr/lib64", "/lib64"]
    for path in ("/usr/lib64", "/usr/share/fonts", "/usr/share/fontconfig", "/usr/share/glvnd",
                 "/usr/share/egl", "/usr/share/glib-2.0", "/etc/fonts", "/etc/ld.so.cache",
                 "/etc/glvnd", "/var/cache/fontconfig", "/sys"):
        if Path(path).exists():
            cmd += ["--ro-bind", path, path]
    if Path("/usr/lib64/wine").exists():
        cmd += ["--tmpfs", "/usr/lib64/wine"]
    for node in ("dri", "nvidiactl", "nvidia-modeset", "nvidia0", "nvidia-uvm"):
        path = Path("/dev") / node
        if path.exists():
            cmd += ["--dev-bind", path, path]
    args = ["--ci"] if ci else []
    if custom:
        cmd += ["--ro-bind", custom, "/test.chl"]
        args = ["--script", "ci" if ci else "bw120", "/test.chl"]
    if challenge:
        cmd += ["--ro-bind", challenge, "/test.livada"]
        args += ["--livada","/test.livada"]
    result = subprocess.run(cmd + ["/insula", *args, "--check", "/output/run"],
                            capture_output=True, timeout=16)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace")[-600:])
    data = json.loads(result.stdout)
    data["renderer"] = result.stderr.decode().strip().splitlines()[-1]
    check(data["version"] == (8 if ci else 7) and data["completed"], "wrong edition or incomplete round")
    return data


def main():
    check(APP.read_bytes() == (ROOT / "build/island/insula").read_bytes(), "stale KDE installation")
    report = {"scope":"Original Orchard CHL and native 3D demo only",
              "binary_sha256":hashlib.sha256(APP.read_bytes()).hexdigest(),
              "orchard_sha256":hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
              "runtime":"Fedora Bubblewrap, no host home, project tree, /mnt, /usr/bin or network",
              "profiles":{}}
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work)
        for profile in ("bw120", "ci"):
            data = run_isolated(APP, folder / profile, ci=profile=="ci")
            check((data["capacity"],data["goal"],data["water_after_first_irrigation"]) ==
                  (10,4,9), "incorrect initial rules")
            report["profiles"][profile] = data
        check(report["profiles"]["bw120"]["frame_hashes"] == report["profiles"]["ci"]["frame_hashes"],
              "visible difference between identical rules")
        # A new source file changes both the initial setup and the transition function.
        sample = folder / "edited.txt"
        sample.write_text(SOURCE.read_text().replace("groves = 3", "groves = 4\n    growthSeconds = 4\n    refillSeconds = 3")
                          .replace("unitsNow + unitDelta", "unitsNow + unitDelta * 2"))
        output = folder / "compiled"
        subprocess.run([sys.executable, ROOT / "tools/author.py", "--profile", "ci", "--output",
                        output, sample], check=True, stdout=subprocess.DEVNULL, timeout=35)
        changed = run_isolated(APP, folder / "edited", ci=True, custom=output / "script.chl")
        check((changed["capacity"],changed["goal"],changed["water_after_first_irrigation"]) ==
              (9,5,7), "edited script was ignored")
        report["edited_ci"] = changed
        check((changed["growth_ticks"],changed["refill_ticks"])==(240,180), "CHL timers ignored")
        report["challenges"] = {}
        for path in sorted((ROOT/"examples/insula").glob("*.livada")):
            data = run_isolated(APP,folder/path.stem,challenge=path)
            cap, goal, grow, refill, cost, amount = map(int,path.read_text().split()[1:])
            check((data["capacity"],data["goal"],data["growth_ticks"],data["refill_ticks"],
                   data["water_after_first_irrigation"])==(cap,goal,grow*60,refill*60,cap-cost),path.name)
            report["challenges"][path.name]=data
        check(len(report["challenges"])==4, "incomplete challenge set")
    print(json.dumps(report,indent=2))


if __name__ == "__main__":
    main()
