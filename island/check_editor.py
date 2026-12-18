"""Start the installed editor through GIO and play an orchard challenge in a fresh profile."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

from gi.repository import GioUnix, GLib

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from play.start import display
from island.check_desktop import APP, check

ENTRY=Path.home()/"Desktop/Atelier de livezi.desktop"


def verify(folder,number,auth,server):
    os.environ.update(DISPLAY=":"+number,XAUTHORITY=str(auth),SDL_VIDEO_DRIVER="x11",
                      QT_QPA_PLATFORM="xcb",XDG_DATA_HOME=str(folder/"data"),
                      XDG_CONFIG_HOME=str(folder/"cfg"))
    os.environ.pop("WAYLAND_DISPLAY",None)
    entry=GioUnix.DesktopAppInfo.new_from_filename(str(ENTRY))
    editor=APP.with_name("editor.py")
    check(entry and str(editor) in entry.get_commandline(),"Missing editor")
    check(editor.read_bytes()==(ROOT/"island/editor.py").read_bytes(),"Editor out of date")
    started=[]
    check(entry.launch_uris_as_manager([],None,GLib.SpawnFlags.DO_NOT_REAP_CHILD,None,None,
                                       lambda info,pid,*args:started.append(pid),None),"GIO")
    pid,=started
    def send(*args):
        check(server.poll() is None and os.environ["DISPLAY"]==":"+number and
              os.environ["XAUTHORITY"]==str(auth),"Isolated display required")
        return subprocess.check_output(["xdotool",*args],timeout=7).strip().decode()

    def focus(win):
        send("windowfocus","--sync",win)
        time.sleep(.45)
        check(send("getwindowfocus")==win,"Focus changed")
    def done():
        return os.waitid(os.P_PID,pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
    try:
        w=send("search","--sync","--onlyvisible","--all","--pid",str(pid),"--name","^Atelier de livezi$")
        focus(w)
        send("key","--delay","100","End")
        time.sleep(.25)
        size=dict(line.split("=",1) for line in send("getwindowgeometry","--shell",w).splitlines())
        send("mousemove","--window",w,str(int(size["WIDTH"])-95),str(int(size["HEIGHT"])-42),
             "sleep",".3","click","1")
        game=send("search","--sync","--onlyvisible","--name","^Insula izvoarelor$")
        child=Path("/proc")/send("getwindowpid",game)
        check((child/"exe").resolve()==APP,"Unexpected game")
        cmd=(child/"cmdline").read_bytes().split(b"\0")
        check(cmd[1]==b"--livada","Missing challenge")
        level=Path(os.fsdecode(cmd[2]))
        check(level.is_relative_to(folder) and level.read_bytes()==(ROOT/"examples/insula/samanta.livada").read_bytes(),
              "Wrong challenge")
        focus(game)
        send("key","--delay","140","1","1")
        time.sleep(2.4)
        send("key","--delay","140","1","F5","ctrl+q")
        deadline=time.monotonic()+5
        while child.exists() and time.monotonic()<deadline:
            time.sleep(.1)
        check(not child.exists(),"Game exit")
        manual,=folder.glob("data/black-and-white/insula/*/manual.sav")
        check(manual.read_text().split()[4:6]==["4","120"],"Harvest not recorded")
        check(manual.read_bytes()==manual.with_name("auto.sav").read_bytes(),"Auto save differs")
        focus(w)
        # The previous Play click left focus on the button. Select the reservoir
        # directly and save the pending edit without confirming it first.
        send("mousemove","--window",w,"220","260","click","1")
        send("key","--delay","110","ctrl+a","7","ctrl+s")
        dialog=send("search","--sync","--onlyvisible","--all","--pid",str(pid),
                    "--name","^Salvează provocarea")
        send("windowfocus","--sync",dialog,"sleep",".18","key","Return")
        recipe=folder/"data/black-and-white/insula/provocari/livada.livada"
        for _ in range(40):
            if recipe.exists():
                break
            time.sleep(.10)
        check(recipe.read_bytes()==b"LIVADA1 7 1 2 3 2 1\n","Ctrl+S lost the new reservoir size")
        focus(w)
        send("key","--delay","100","ctrl+q")
        for _ in range(50):
            if done():
                break
            time.sleep(.08)
        check(done(),"Editor exit")
    finally:
        if not done():
            os.kill(pid,signal.SIGTERM)
        _,result=os.waitpid(pid,0)
    check(result==0,"Editor error")
    print(json.dumps({"launcher":ENTRY.name,"challenge":"samanta.livada","growth_ticks":120,
                      "harvest":1,"manual_matches_auto":True,"editor_exit":0,
                      "keyboard_saved_capacity":7},ensure_ascii=False))


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        with (folder/"test.log").open("wb") as stream,display(folder,stream) as args:
            verify(folder,*args)
