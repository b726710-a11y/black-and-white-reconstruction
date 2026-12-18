"""Verify the shipped Godot export, using an original data layer by default."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sdk import landscape, packages


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def controls(client, temp, env):
    """Use XTest only inside a dedicated non-networked Xwayland display."""
    from play.start import display
    with (temp/"xlog").open("wb") as stream, display(temp, stream) as (n, auth, server):
        isolated = dict(env, DISPLAY=":"+n, XAUTHORITY=str(auth))
        isolated.pop("WAYLAND_DISPLAY", None)

        def call(*args):
            require(server.poll() is None, "lost private Xwayland")
            return subprocess.check_output(args, timeout=10, env=isolated)

        def x(*args):
            return call("xdotool", *map(str, args)).decode().strip()

        command = [client, "--display-driver", "x11", "--audio-driver", "Dummy",
                   "--", "--terrain", temp, "bw120"]
        proc = subprocess.Popen(command, env=isolated, stdout=stream, stderr=subprocess.STDOUT)
        try:
            window = x("search", "--sync", "--onlyvisible", "--all", "--pid", proc.pid,
                       "--name", "Teren 3D").splitlines()[-1]
            x("windowfocus", window)

            def snap(wait=0.25):
                time.sleep(wait)
                require(proc.poll() is None, "client exited early")
                return call("magick", "import", "-window", window, "-depth", "8", "rgb:-")

            start = snap(1.3)
            geometry = dict(line.split("=", 1) for line in
                            x("getwindowgeometry", "--shell", window).splitlines())
            sw, sh = map(int, x("getdisplaygeometry").split())
            require(0 <= int(geometry["X"]) <= sw-int(geometry["WIDTH"]) and
                    0 <= int(geometry["Y"]) <= sh-int(geometry["HEIGHT"]), "viewer exceeds screen")
            cx, cy = int(geometry["WIDTH"]) // 2, int(geometry["HEIGHT"]) // 2
            x("mousemove", "--window", window, cx, cy, "click", 1)
            require(snap() != start, "no pick result")
            x("key", "2")
            second = snap(0.9)
            require(second != start, "no transition")
            last = second
            for name, args in [
                ("orbit", ("mousedown",1,"mousemove","--window",window,cx+48,cy+46,"mouseup",1)),
                ("zoom", ("click",4)),
                ("pan", ("mousedown",3,"mousemove","--window",window,cx+148,cy+56,"mouseup",3)),
                ("top", ("key","t")),
                ("hide", ("key","h")),
            ]:
                x(*args)
                current = snap()
                require(current != last, name + " did not change the image")
                last = current
            x("key","h","key","r")
            require(snap() == second, "reset changed pixels")
            x("mousemove","--window",window,80,25,"click",1,"mousemove","--window",window,cx,cy)
            require(snap(0.8) == start, "button return changed pixels")
            x("key","Escape")
            require(proc.wait(timeout=6) == 0, "client exit failed")
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=5)
        stream.flush()
        require(b"ERROR:" not in (temp/"xlog").read_bytes(), "viewer emitted errors")


def verify(client, source, display, interactive):
    with tempfile.TemporaryDirectory(prefix="viewer-") as folder:
        temp = Path(folder)
        env = dict(os.environ, HOME=folder, XDG_DATA_HOME=str(temp/"data"),
                   XDG_CONFIG_HOME=str(temp/"config"), XDG_CACHE_HOME=str(temp/"cache"))
        if os.name == "nt":
            env.update(USERPROFILE=folder, APPDATA=str(temp/"data"), LOCALAPPDATA=str(temp/"cache"))
        edits = []
        if not source:
            package = temp/"Layer"
            packages.create_terrain(package, "org.example.layer", {"x160_z320":50},
                                    author="Acceptance", license="LicenseRef-Unassigned")
            packages.pack(package, temp/"Mod cu spații.zip")
            edits.append(temp/"Mod cu spații.zip")
        for profile in landscape.SOURCES:
            payload = landscape.prepare(source, profile, edits if profile == "ci" else ())
            (temp/(profile+".bwmesh")).write_bytes(payload)
        args = [client, "--audio-driver", "Dummy"]
        if not display:
            args.append("--headless")
        args += ["--","--terrain",temp,"bw120","--verify"]

        def launch(expected):
            p = subprocess.run(args, timeout=35, capture_output=True, env=env)
            output = (p.stdout + p.stderr).decode("utf-8", "replace")
            require(p.returncode == expected and "ERROR:" not in output, output[-1000:])
            return output

        text = launch(0)
        rows = [s for s in text.splitlines() if s.startswith("TERRAIN_OK ")]
        require(len(rows) == 1, "missing or repeated observation")
        result = json.loads(rows[0].split(" ",1)[1])
        seq = result["sequence"]
        require(result["rendered"] == display and seq[0] == seq[2], "inconsistent round trip")
        require([x["profile"] for x in seq] == ["bw120","ci","bw120"], "edition mismatch")
        if display:
            require(all(row["viewport"] == seq[0]["viewport"] and min(row["viewport"]) > 0
                        for row in seq), "unstable viewport")
        if not source:
            require([round(x["first_y"],4) for x in seq] == [13.4,33.5,13.4], "lost altitude edit")
        for row in seq:
            raw = (temp/(row["profile"]+".bwmesh")).read_bytes()
            require(row["digest"] == raw[-32:].hex(), "consumer disagrees with producer")
        if interactive:
            controls(client, temp, env)
        dst = temp/"ci.bwmesh"
        intact = dst.read_bytes()
        dst.write_bytes(intact[:-1] + bytes([intact[-1]^1]))
        rejected = launch(4)
        require("TERRAIN_ERROR" in rejected and "TERRAIN_OK" not in rejected, "missed corruption")
        return {"source":"user local" if source else "synthetic", "controls":interactive,
                "rendered":display, "roundtrip":True, "reject_damage":True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", required=True, type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--display", action="store_true")
    parser.add_argument("--controls", action="store_true")
    opts = parser.parse_args()
    print(json.dumps(verify(opts.client.resolve(), opts.archive, opts.display, opts.controls)))
