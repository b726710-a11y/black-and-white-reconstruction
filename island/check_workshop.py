"""Launch a modified script via the real Qt buttons with private data and a nested display."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from play.start import display
from workshop.atelier import Workshop, W, ISLAND
from PySide6.QtTest import QTest


def check(ok, text):
    if not ok:
        raise RuntimeError(text)


def run(folder):
    app = W.QApplication([])
    app.setStyle("Fusion")
    w = Workshop(folder / "draft")
    w.show()
    w.target.setCurrentIndex(1)
    w.tabs.setCurrentWidget(w.motor)
    w.call_example.click()
    w.replace_text(w.editor.toPlainText().replace("groves = 3", "groves = 4")
                   .replace("unitsNow + unitDelta", "unitsNow + unitDelta * 2"))
    for button in (w.actions[-1], w.execute):
        button.click()
        deadline = time.monotonic() + 38
        while w.pending and time.monotonic() < deadline:
            QTest.qWait(50)
        check(not w.pending and w.result, w.summary.toPlainText())
    check(w.island.isEnabled() and "waterYield = 9" in w.engine_view.toPlainText(), "unexpected script")
    with (folder / "test.log").open("wb") as log, display(folder, log) as (number, auth, server):
        os.environ.update(DISPLAY=":" + number, XAUTHORITY=str(auth), SDL_VIDEO_DRIVER="x11")
        os.environ.pop("WAYLAND_DISPLAY", None)

        def send(*args):
            check(server.poll() is None and os.environ["DISPLAY"] == ":" + number and
                  os.environ["XAUTHORITY"] == str(auth), "isolated display required")
            return subprocess.check_output(["xdotool", *args], timeout=6).decode().strip()

        w.island.click()
        check("Am pornit" in w.status.text(), w.status.text())
        wid = send("search", "--sync", "--onlyvisible", "--name", "^Insula izvoarelor$")
        pid = send("getwindowpid", wid)
        check(pid.isdigit() and Path(f"/proc/{pid}/exe").resolve() == ISLAND, "unexpected process")
        cmd = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
        check(cmd[1:4] == [b"--script", b"ci", os.fsencode(w.result / "script.chl")], "wrong arguments")
        send("windowfocus", "--sync", wid)
        QTest.qWait(450)
        check(send("getwindowfocus") == wid, "child lost focus")
        send("key", "--delay", "130", "1", "1", "F5", "ctrl+q")
        deadline = time.monotonic() + 4
        while Path(f"/proc/{pid}").exists() and time.monotonic() < deadline:
            QTest.qWait(50)
        check(not Path(f"/proc/{pid}").exists(), "game still running")
        manual, = folder.glob("data/black-and-white/insula/*/manual.sav")
        saved = manual.read_text().split()
        check(saved[2] == "7" and saved[4] == "2", "wrong consumption or wrong phase")
        check(manual.with_name("auto.sav").is_file(), "missing exit save")
        print(json.dumps({"profile":"ci","source_sha256":hashlib.sha256(w.editor.toPlainText().encode()).hexdigest(),
                          "editor_to_scene":True,"capacity":9,"water_read_from_manual_save":7,
                          "growing":True, "normal_exit_save":True}))
    w.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        os.environ["XDG_DATA_HOME"] = str(Path(work) / "data")
        run(Path(work))
