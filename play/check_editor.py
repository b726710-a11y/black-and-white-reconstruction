"""Local GIO smoke check. Use only a new Xwayland display and temporary state."""
import os
import json
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

from gi.repository import GioUnix, GLib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from play.start import display


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify(folder, number, auth, server):
    os.environ.update(QT_QPA_PLATFORM="xcb", DISPLAY=":"+number, XAUTHORITY=str(auth),
                      XDG_DATA_HOME=str(folder/"data"), XDG_CONFIG_HOME=str(folder/"config"))
    os.environ.pop("WAYLAND_DISPLAY",None)
    entry = GioUnix.DesktopAppInfo.new_from_filename(str(Path.home()/"Desktop/Atelier de hărți.desktop"))
    require(entry and str(ROOT/"mods/launch.py") in entry.get_commandline(), "Unexpected launcher")
    launched = []
    require(entry.launch_uris_as_manager([],None,GLib.SpawnFlags.DO_NOT_REAP_CHILD,None,None,
                                         lambda info,pid,*args:launched.append(pid), None), "GIO launch")
    pid, = launched

    def send(*args, limit=5):
        require(server.poll() is None and os.environ["DISPLAY"]==":"+number and
                os.environ["XAUTHORITY"]==str(auth),"Isolated display required")
        return subprocess.check_output(["xdotool",*args],timeout=limit).strip().decode()

    def title(expected):
        return send("search","--sync","--onlyvisible","--all","--pid",str(pid),
                    "--name","^"+expected+" · Atelier de hărți$",limit=12)

    def done():
        return os.waitid(os.P_PID,pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)

    try:
        window = title("Portul din zori")
        send("windowfocus","--sync",window)
        time.sleep(.5)
        for keys,expected in [(("End",),"Insula mare"), (("Home","Down"),"Golful de chihlimbar"),
                              (("Home",),"Portul din zori")]:
            require(send("getwindowfocus")==window, "Lost focus")
            send("mousemove","--window",window,"540","31","sleep",".22","click","1")
            time.sleep(.25)
            send("key","--delay","100",*keys,"Return")
            require(title(expected)==window, "Sample did not open")
            print(expected,flush=True)
        # Type a new population and save without tabbing out of the spin box.
        send("mousemove","--window",window,"906","503","click","1")
        send("key","--delay","100","ctrl+a","7","ctrl+s")
        dialog=send("search","--sync","--onlyvisible","--all","--pid",str(pid),
                    "--name","^Salvează proiectul")
        send("windowfocus","--sync",dialog,"sleep",".18","key","Return")
        for _ in range(50):
            paths=list(folder.glob("data/black-and-white/mods/projects/*.json"))
            if paths:
                break
            time.sleep(.1)
        require(len(paths)==1,"No saved project in test profile")
        saved=json.loads(paths[0].read_text())
        require(saved["items"][0]["options"]["people"]==7, "Pending population was lost")
        print("Ctrl+S · 7 villagers in the saved project")
        send("windowfocus","--sync",window)
        require(send("getwindowfocus")==window, "Lost focus")
        send("key","--delay","100","ctrl+q")
        for _ in range(50):
            if done():
                break
            time.sleep(.1)
        require(done(), "Quit timed out")
    finally:
        if not done():
            os.kill(pid, signal.SIGTERM)
        status = os.waitpid(pid,0)[1]
    require(status==0,"Editor error")
    require(not (folder/"data/black-and-white/play").exists(),"Unexpected game launch")
    print("GIO · return to first example · exit 0")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        with (folder/"x.log").open("wb") as stream, display(folder,stream) as args:
            verify(folder,*args)
