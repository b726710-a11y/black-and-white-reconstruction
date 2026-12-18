"""Fedora smoke test of a trusted desktop entry in an isolated Xwayland."""
import argparse
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from gi.repository import GioUnix, GLib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from play.start import display


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def verify(desktop, kit, archive, folder, n, auth, server):
    os.environ.update(HOME=str(folder),XDG_DATA_HOME=str(folder/"data"),XDG_CONFIG_HOME=str(folder/"config"),
                      XDG_CACHE_HOME=str(folder/"cache"),QT_QPA_PLATFORM="xcb",DISPLAY=":"+n,XAUTHORITY=str(auth))
    os.environ.pop("WAYLAND_DISPLAY",None)
    if archive:
        dest = folder/"BW-Pentru-Chat"
        dest.mkdir()
        shutil.copyfile(archive,dest/"BW-Referinte-01.zip")
    item = GioUnix.DesktopAppInfo.new_from_filename(str(desktop))
    require(item and item.get_commandline()==str(kit/"center.sh"),"unexpected desktop target")
    pids = []
    require(item.launch_uris_as_manager([],None,GLib.SpawnFlags.DO_NOT_REAP_CHILD,None,None,
                                       lambda _app,pid,*_:pids.append(pid), None),"GIO launch")
    pid, = pids

    def send(*args,timeout=5):
        require(server.poll() is None and os.environ["DISPLAY"]==":"+n and
                os.environ["XAUTHORITY"]==str(auth),"isolated display required")
        return subprocess.check_output(["xdotool",*map(str,args)],timeout=timeout).decode().strip()

    def focus(name, main=False):
        owner = ["--pid",pid] if main else []
        win = send("search","--sync","--onlyvisible","--all",*owner,"--name",name,timeout=12).splitlines()[-1]
        send("windowfocus","--sync",win)
        time.sleep(.25)
        require(send("getwindowfocus")==win,"lost focus")
        return win

    def done():
        return os.waitid(os.P_PID,pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)

    try:
        title = "Centru local"
        window = focus(title,True)
        send("key","--delay","160","ctrl+2","ctrl+3","ctrl+1")
        send("mousemove","--window",window,559,277,"sleep",".18","click","1")
        focus("Offline package creator")
        send("key","ctrl+q")
        time.sleep(.55)
        require(focus(title,True)==window,"lost center after returning from editor")
        print("GIO -> center -> editor -> center",flush=True)
        if archive:
            send("mousemove","--window",window,675,38,"click","1","sleep",".2","key","End","Return")
            send("mousemove","--window",window,169,277,"sleep",".18","click","1")
            focus("Teren 3D")
            time.sleep(.8)
            send("key","--delay","200","1","2","Escape")
            time.sleep(.8)
            require(focus(title,True)==window,"lost center after returning from viewer")
            print("center -> exported terrain viewer -> center",flush=True)
        send("key","ctrl+q")
        for _ in range(50):
            if done():
                break
            time.sleep(.1)
        require(done(),"exit deadline")
    finally:
        if not done():
            os.kill(pid,signal.SIGTERM)
        _, status = os.waitpid(pid,0)
    require(not status,"center exited abnormally")
    require(not (folder/"data/black-and-white/play").exists(),"unexpected game launch")
    print("center exit 0")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("desktop",type=Path)
    parser.add_argument("kit",type=Path)
    parser.add_argument("--archive",type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)
        with (path/"display.log").open("wb") as stream, display(path,stream) as args_x:
            verify(args.desktop.resolve(),args.kit.resolve(),args.archive,path,*args_x)
