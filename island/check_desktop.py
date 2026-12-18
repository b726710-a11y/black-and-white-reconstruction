"""Exercise save recovery through the real KDE entry with disposable state."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

from gi.repository import GioUnix, GLib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from play.start import display

APP = Path.home() / ".local/lib/black-and-white/insula/insula"
ENTRY = Path.home() / "Desktop/Insula izvoarelor.desktop"


def check(ok, text):
    if not ok:
        raise RuntimeError(text)


@contextmanager
def session(entry, number, auth, server):
    launched = []
    check(entry.launch_uris_as_manager([], None, GLib.SpawnFlags.DO_NOT_REAP_CHILD,
                                       None, None, lambda info, pid, *args: launched.append(pid), None),
          "GIO launch failed")
    pid, = launched

    def send(*args):
        check(server.poll() is None and os.environ["DISPLAY"] == ":" + number and
              os.environ["XAUTHORITY"] == str(auth), "isolated display required")
        return subprocess.check_output(["xdotool", *args], timeout=5)

    waited = False
    try:
        window = send(
            "search", "--sync", "--onlyvisible", "--all", "--pid", str(pid), "--name", "^Insula izvoarelor$")
        wid, = window.decode().strip().splitlines()
        check(Path(f"/proc/{pid}/exe").resolve() == APP, "unexpected process")
        send("windowfocus", "--sync", wid)
        time.sleep(.45)
        def keys(*args):
            check(send("getwindowfocus").strip() == wid.encode(), "lost focus")
            send("key", "--delay", "95", *args)
            time.sleep(.20)
        yield keys
        keys("ctrl+q")
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            res, status = os.waitpid(pid, os.WNOHANG)
            if res:
                waited = True
                check(status == 0, "bad exit")
                break
            time.sleep(.08)
        check(waited, "quit timed out")
    finally:
        if not waited and not os.waitpid(pid, os.WNOHANG)[0]:
            os.kill(pid, signal.SIGTERM)
            os.waitpid(pid, 0)


def main():
    entry = GioUnix.DesktopAppInfo.new_from_filename(str(ENTRY))
    check(entry and entry.get_commandline() == f'"{APP}"', "wrong KDE entry")
    check(APP.read_bytes() == (ROOT / "build/island/insula").read_bytes(), "stale installation")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        with (folder / "test.log").open("wb") as log, display(folder, log) as (number, auth, server):
            os.environ.update(DISPLAY=":" + number, XAUTHORITY=str(auth), SDL_VIDEO_DRIVER="x11",
                              XDG_DATA_HOME=str(folder / "data"))
            os.environ.pop("WAYLAND_DISPLAY", None)
            with session(entry, number, auth, server) as keys:
                keys("1", "F5", "2")
            auto, = folder.glob("data/black-and-white/insula/*/auto.sav")
            manual = auto.with_name("manual.sav")
            before = manual.read_bytes()
            check(before.split()[4:8] == [b"1", b"0", b"0", b"0"], "manual save")
            check(auto.read_bytes().split()[4:8] == [b"1", b"0", b"1", b"0"], "auto save")
            with session(entry, number, auth, server) as keys:
                keys("3", "F5")
                check(manual.read_bytes().split()[4:10] == [b"1", b"0"]*3, "auto resume")
                keys("4", "F9")
            check(auto.read_bytes() == manual.read_bytes(), "manual resume")
            # Only the disposable profile is damaged. Start through KDE's real entry.
            previous = manual.read_bytes()
            auto.write_bytes(b"partial save\n")
            reserved = auto.with_name("auto.sav.damaged")
            reserved.write_bytes(b"earlier copy\n")
            with session(entry, number, auth, server) as keys:
                keys("4","F5")
                check(manual.read_bytes().split()[4:12]==[b"1",b"0"]*4,"Manual fallback lost plots")
            check(previous!=manual.read_bytes() and auto.read_bytes()==manual.read_bytes(),"No repaired autosave")
            check(reserved.read_bytes()==b"earlier copy\n" and
                  auto.with_name("auto.sav.damaged.1").read_bytes()==b"partial save\n","Lost damaged file")
            with session(entry, number, auth, server) as keys:
                keys("5","F5")
                check(manual.read_bytes().split()[4:14]==[b"1",b"0"]*5,"Repaired autosave did not resume")
            check(auto.read_bytes()==manual.read_bytes(),"New automatic save failed")
            print(json.dumps({"launcher":ENTRY.name, "launches":4, "exit":[0,0,0,0],
                              "damaged_auto_preserved":True, "recovered_manual":True, "auto_repaired":True,
                              "save_resume":True, "auto_resume":True, "display":"isolated Xwayland",
                              "installed_sha256":hashlib.sha256(APP.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
