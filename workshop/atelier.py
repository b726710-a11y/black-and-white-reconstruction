#!/usr/bin/python3
"""Offline editor for original, standalone text and assembly sources."""
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from PySide6 import QtCore as C, QtGui as G, QtWidgets as W


ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "build/native/chl-engine"
ISLAND = ROOT / "build/island/insula"
HOME = Path.home() / ".local/share/black-and-white/workshop"
PROFILES = {"bw120": 7, "ci": 8}
ICON = str(ROOT / "workshop/atelier.svg")
STYLE = """
QMainWindow, #root {background:#f4f3ed;}
QWidget {font: 10.5pt 'Open Sans'; color:#20332d;}
QLabel#title {font-size:20pt; font-weight:700; letter-spacing:-1px;}
QLabel#heading {font-weight:700; font-size:11pt;}
QLabel#muted {color:#566a61; font-size:9.5pt;}
QLabel#status {background:#e5ebe0; color:#274438; border-radius:6px; padding:10px;}
QLabel#status[error="true"] {background:#fce5dc; color:#8a311e;}
QPushButton, QComboBox {background:#fff; border:1px solid #c8d0c8; border-radius:6px; padding:7px 12px;}
QPushButton:hover, QComboBox:hover {background:#e4eedc;}
QPushButton:focus, QComboBox:focus {border:1px solid #2c755c;}
QPushButton:disabled, QComboBox:disabled {color:#85928c; background:#e9e9e3;}
QPushButton#primary {color:#fbfff2; background:#175339; border-color:#175339; font-weight:700;}
QPushButton#primary:hover {background:#26704f;}
QPushButton#primary:disabled {background:#86998f; border-color:#86998f;}
QComboBox {padding-right:22px;}
QComboBox::drop-down {border:0; width:24px;}
QComboBox QAbstractItemView {background:white; selection-background-color:#175339; selection-color:white;}
QPlainTextEdit {border:0; border-radius:8px; padding:12px; background:#132c27; color:#e4eee6;
                selection-background-color:#355e54; selection-color:white; font:11pt 'Source Code Pro';}
QPlainTextEdit#details {background:white; border:1px solid #d6dcd3; color:#243b32; font-size:10pt;}
QTabWidget::pane {border:0;}
QTabBar::tab {background:transparent; padding:7px 10px; border-bottom:2px solid #d3dad3;}
QTabBar::tab:selected {font-weight:600; color:#16482e; border-color:#247450;}
QSplitter::handle {background:transparent;}
"""


class Syntax(G.QSyntaxHighlighter):
    rules = [(re.compile(r"\b(begin|start|end|script|run|if|else|while|then|global|constant)\b"), "#d3ed7b"),
             (re.compile(r"(?<!\w)\.?[A-Z][A-Z_0-9]+\b"), "#8dd9fa"),
             (re.compile(r"\b[0-9]+(?:\.[0-9]+)?\b"), "#ffd291"),
             (re.compile(r'".*?"'), "#f8b2ae"), (re.compile(r"//.*"), "#96ad9d")]

    def highlightBlock(self, text):
        for regex, colour in self.rules:
            for m in regex.finditer(text):
                a, b = [len(text[:i].encode("utf-16-le")) // 2 for i in m.span()]
                self.setFormat(a, b - a, G.QColor(colour))


def label(text, kind="muted"):
    result = W.QLabel(text)
    result.setObjectName(kind)
    result.setTextFormat(C.Qt.PlainText)
    return result


def view():
    pane = W.QPlainTextEdit()
    pane.setObjectName("details")
    pane.setReadOnly(True)
    return pane


def simple_read(path, limit=1024**2):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise ValueError("Alege un fișier obișnuit, de maximum 1 MiB.")
    return path.read_text(encoding="utf-8-sig")


class Workshop(W.QMainWindow):
    def __init__(self, workspace=HOME):
        super().__init__()
        self.work = workspace
        self.work.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.lock = C.QLockFile(str(self.work / ".atelier.lock"))
        self.lock.setStaleLockTime(0)
        if not self.lock.tryLock(0):
            raise RuntimeError("Atelierul este deschis deja sau directorul este indisponibil.")
        self.setWindowTitle("black and white • Atelier CHL")
        self.setWindowIcon(G.QIcon(ICON))
        self.resize(1060, 665)
        self.setMinimumSize(845, 510)
        arrow = (ROOT / "workshop/arrow.svg").as_posix()
        self.setStyleSheet(STYLE + 'QComboBox::down-arrow {image:url("' + arrow + '");}')
        self.key = None
        self.dirty = False
        self.result = None
        self.pending = None
        self.process = C.QProcess(self)
        self.process.setWorkingDirectory(str(ROOT))
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.process_error)
        self.timer = C.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.save)
        shell = W.QWidget()
        shell.setObjectName("root")
        self.setCentralWidget(shell)
        layout = W.QVBoxLayout(shell)
        layout.setContentsMargins(23, 18, 23, 18)
        layout.setSpacing(13)
        top = W.QHBoxLayout()
        logo = W.QLabel()
        logo.setPixmap(G.QIcon(ICON).pixmap(44, 44))
        top.addWidget(logo)
        top.addWidget(label("Atelier CHL", "title"))
        top.addSpacing(9)
        top.addWidget(label("black and white"))
        top.addStretch()
        self.target = W.QComboBox()
        self.target.addItem("Black & White   ·   CHL 7", "bw120")
        self.target.addItem("Creature Isle   ·   CHL 8", "ci")
        self.mode = W.QComboBox()
        self.mode.addItem("Script  .txt", "txt")
        self.mode.addItem("Asamblare  .asm", "asm")
        top.addWidget(self.target)
        top.addWidget(self.mode)
        layout.addLayout(top)
        controls = W.QHBoxLayout()
        self.actions = []
        for title, slot, key in [
                ("Deschide", self.open_file, "Ctrl+O"),
                ("Salvează o copie", self.save_copy, "Ctrl+Shift+S"),
                ("Exemplu", self.example, "Ctrl+E"),
                ("Inspectează CHL", self.inspect, "Ctrl+I"),
                ("Compilează   Ctrl+Enter", self.build, "Ctrl+Return")]:
            button = W.QPushButton(title)
            button.clicked.connect(slot)
            button.setShortcut(key)
            button.setToolTip(key)
            if slot == self.inspect:
                controls.addStretch()
            controls.addWidget(button)
            self.actions.append(button)
        self.actions[-1].setObjectName("primary")
        layout.addLayout(controls)
        split = W.QSplitter()
        split.setHandleWidth(15)
        split.setChildrenCollapsible(False)
        layout.addWidget(split, 1)
        left = W.QWidget()
        col = W.QVBoxLayout(left)
        col.setContentsMargins(0, 0, 0, 0)
        head = W.QHBoxLayout()
        head.addWidget(label("Sursă editabilă", "heading"))
        head.addStretch()
        self.draft = label("")
        head.addWidget(self.draft)
        col.addLayout(head)
        self.editor = W.QPlainTextEdit()
        self.editor.setLineWrapMode(W.QPlainTextEdit.NoWrap)
        self.editor.setTabStopDistance(self.editor.fontMetrics().horizontalAdvance(" ") * 4)
        self.highlighter = Syntax(self.editor.document())
        col.addWidget(self.editor)
        self.where = label("")
        col.addWidget(self.where)
        split.addWidget(left)
        right = W.QWidget()
        col = W.QVBoxLayout(right)
        col.setContentsMargins(0, 0, 0, 0)
        self.tabs = W.QTabWidget()
        self.summary, self.assembly, self.raw = view(), view(), view()
        for tab, title in zip((self.summary, self.assembly, self.raw), ("Rezultat", "ASM", "JSON")):
            self.tabs.addTab(tab, title)
        self.motor = W.QWidget()
        machine = W.QVBoxLayout(self.motor)
        machine.setContentsMargins(0, 6, 0, 0)
        tools = W.QHBoxLayout()
        self.decompile = W.QPushButton("Decompilează")
        self.decompile.clicked.connect(lambda: self.launch_engine("decompile"))
        self.execute = W.QPushButton("Rulează   F5")
        self.execute.clicked.connect(lambda: self.launch_engine("run"))
        self.run_key = G.QShortcut(G.QKeySequence("F5"), self, self.execute.click)
        self.use_source = W.QPushButton("Editează")
        self.use_source.clicked.connect(self.edit_source)
        for button in (self.decompile, self.execute, self.use_source):
            tools.addWidget(button)
        machine.addLayout(tools)
        self.engine_view = view()
        machine.addWidget(self.engine_view, 1)
        examples = W.QHBoxLayout()
        self.control_example = W.QPushButton("Exemplu cu buclă")
        self.control_example.clicked.connect(lambda: self.load_sample("control"))
        self.call_example = W.QPushButton("Livada")
        self.call_example.clicked.connect(lambda: self.load_sample("orchard"))
        self.island = W.QPushButton("Joacă în 3D")
        self.island.clicked.connect(lambda: self.launch_engine("island"))
        for button in (self.control_example, self.call_example, self.island):
            examples.addWidget(button)
        machine.addLayout(examples)
        self.tabs.addTab(self.motor, "Motor")
        col.addWidget(self.tabs)
        actions = W.QHBoxLayout()
        self.use_asm = W.QPushButton("Editează ASM")
        self.use_asm.clicked.connect(self.edit_assembly)
        actions.addWidget(self.use_asm)
        self.folder = W.QPushButton("Director rezultat")
        self.folder.clicked.connect(self.open_output)
        actions.addWidget(self.folder)
        history = W.QPushButton("Istoric")
        history.setToolTip("Deschide directorul cu toate ciornele și compilările")
        history.clicked.connect(lambda: G.QDesktopServices.openUrl(C.QUrl.fromLocalFile(str(self.work))))
        actions.addWidget(history)
        col.addLayout(actions)
        split.addWidget(right)
        split.setSizes([590, 420])
        self.status = label("", "status")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.save_key = G.QShortcut(G.QKeySequence.Save, self, self.save)
        self.editor.textChanged.connect(self.changed)
        self.editor.cursorPositionChanged.connect(self.position)
        self.target.currentIndexChanged.connect(self.switch)
        self.mode.currentIndexChanged.connect(self.switch)
        self.switch()

    def position(self):
        cursor = self.editor.textCursor()
        self.where.setText(f"Linia {cursor.blockNumber()+1}    ·    Coloana {cursor.positionInBlock()+1}    ·    UTF-8")

    def say(self, text, error=False):
        self.status.setText(text[:320])
        self.status.setProperty("error", error)
        self.status.style().polish(self.status)

    def clear_output(self):
        self.result = None
        self.script_hash = None
        self.engine_view.setPlainText(
            "Compilează o sursă proprie, apoi alege Decompilează sau Rulează.\n\n"
            "Încearcă Livada, compilează cu Ctrl+Enter și apasă F5 pentru a porni apoi jocul 3D.")
        self.island.setEnabled(False)
        self.decompile.setEnabled(False)
        self.execute.setEnabled(False)
        self.use_source.setEnabled(False)
        self.folder.setEnabled(False)
        self.use_asm.setEnabled(False)
        self.assembly.clear()
        self.raw.clear()
        self.tabs.setCurrentIndex(0)
        self.summary.setPlainText(
            "Compilează sursa pentru a verifica structura CHL și a vedea forma ASM.\n\n"
            "Poți inspecta și un fișier .chl fără a-i executa instrucțiunile. "
            "Selectează întâi profilul potrivit.\n\n"
            "Fiecare compilare reușită primește un director separat.")

    def changed(self):
        if not self.dirty:
            self.clear_output()
        self.dirty = True
        self.draft.setText("Se salvează…")
        self.timer.start(500)
        self.say("Modificări locale. Compilează din nou pentru un rezultat actual.")

    def path(self):
        return self.work / f"{self.key[0]}.{self.key[1]}"

    def save(self):
        self.timer.stop()
        if not self.dirty:
            return True
        data = self.editor.toPlainText().encode()
        target = C.QSaveFile(str(self.path()))
        if (not target.open(C.QIODevice.WriteOnly) or target.write(data) != len(data)
                or not target.commit()):
            self.draft.setText("Nesalvat")
            self.say("Nu am putut salva ciorna. Salvează o copie înainte de a continua.", True)
            return False
        self.dirty = False
        self.draft.setText("Ciornă salvată")
        return True

    def switch(self):
        old = self.key
        new = self.target.currentData(), self.mode.currentData()
        try:
            if old and not self.save():
                raise ValueError("Ciorna curentă nu a putut fi salvată.")
            self.key = new
            fresh = not self.path().exists()
            path = ROOT / f"examples/authoring/original.{new[1]}" if fresh else self.path()
            text = simple_read(path, 8 * 1024**2)
        except (ValueError, OSError) as exc:
            self.key = old
            if old is None:
                raise RuntimeError(str(exc)) from exc
            for combo, value in zip((self.target, self.mode), old):
                with C.QSignalBlocker(combo):
                    combo.setCurrentIndex(combo.findData(value))
            self.say(str(exc), True)
            return
        with C.QSignalBlocker(self.editor):
            self.editor.setPlainText(text)
        self.position()
        self.clear_output()
        self.draft.setText("Exemplu original" if fresh else "Ciornă salvată")
        self.say("Fiecare profil și tip de sursă are propria ciornă. Fișierele deschise rămân intacte.")

    def replace_text(self, text):
        cursor = self.editor.textCursor()
        cursor.select(G.QTextCursor.Document)
        cursor.insertText(text)
        self.editor.moveCursor(G.QTextCursor.Start)

    def example(self):
        self.replace_text(simple_read(ROOT / f"examples/authoring/original.{self.key[1]}"))

    def load_sample(self, name):
        self.mode.setCurrentIndex(self.mode.findData("txt"))
        if self.key[1] == "txt":
            self.replace_text(simple_read(ROOT / f"examples/authoring/{name}.txt"))
            self.editor.setFocus()
            self.say("Compilează cu Ctrl+Enter, apoi apasă F5. Ctrl+Z revine la ciornă.")

    def edit_source(self):
        text = self.engine_view.toPlainText()
        self.mode.setCurrentIndex(self.mode.findData("txt"))
        if self.key[1] == "txt":
            self.replace_text(text)
            self.editor.setFocus()
            self.say("Sursa recuperată este în ciornă. Ctrl+Z revine la textul precedent.")

    def open_file(self):
        name, _ = W.QFileDialog.getOpenFileName(self, "Încarcă în ciornă", str(self.work), "Sursă (*.txt *.asm)")
        if not name:
            return
        path = Path(name)
        try:
            text = simple_read(path)
            ix = self.mode.findData(path.suffix[1:].lower())
            if ix < 0:
                raise ValueError("Extensia trebuie să fie .txt sau .asm.")
            self.mode.setCurrentIndex(ix)
            if self.mode.currentIndex() == ix:
                self.replace_text(text)
        except (OSError, ValueError) as exc:
            self.say(str(exc), True)

    def save_copy(self):
        name, _ = W.QFileDialog.getSaveFileName(self, "Salvează sub un nume nou",
                str(self.work / f"sursa.{self.key[1]}"), f"Sursă (*.{self.key[1]})",
                options=W.QFileDialog.DontConfirmOverwrite)
        if not name:
            return
        try:
            if not Path(name).suffix:
                name += "." + self.key[1]
            with Path(name).open("x", encoding="utf-8") as file:
                file.write(self.editor.toPlainText())
            self.say("Copia a fost salvată.")
        except FileExistsError:
            self.say("Numele este ocupat. Alege un nume nou.", True)
        except OSError as exc:
            self.say(str(exc), True)

    def inspect(self):
        name, _ = W.QFileDialog.getOpenFileName(self, "Alege fișierul de verificat", str(self.work), "CHL (*.chl *.CHL)")
        if name:
            self.launch(Path(name))

    def build(self):
        self.launch(None)

    def launch(self, source):
        if self.pending or not self.save():
            return
        self.clear_output()
        self.summary.setPlainText("Se verifică sursa și profilul…")
        args = ["--profile", self.key[0]]
        dest = None
        if source is None:
            data = self.editor.toPlainText().encode()
            if not data.strip():
                self.say("Scrie o sursă înainte de compilare.", True)
                self.summary.clear()
                return
            try:
                stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
                run = Path(tempfile.mkdtemp(prefix=f"{self.key[0]}-{stamp}-", dir=self.work))
                source = run / f"original.{self.key[1]}"
                source.write_bytes(data)
            except OSError as exc:
                self.say(str(exc), True)
                self.summary.clear()
                return
            dest = run / "rezultat"
            args.extend(["--output", str(dest)])
        tool = "author.py" if dest else "chl_stats.py"
        self.pending = (tool, dest)
        self.busy(True)
        self.say("Lucrez local, cu accesul la rețea dezactivat pentru uneltele Java.")
        self.process.start("/usr/bin/timeout", ["-k", "2s", "55s", sys.executable,
                                                 str(ROOT / "tools" / tool), *args, str(source)])

    def busy(self, active):
        self.editor.setReadOnly(active)
        for widget in (*self.actions, self.target, self.mode, self.motor):
            widget.setEnabled(not active)
        self.use_asm.setEnabled(bool(self.result) and not active)

    def launch_engine(self, action):
        if self.pending or not self.result:
            return
        self.tabs.setCurrentWidget(self.motor)
        self.use_source.setEnabled(False)
        try:
            if not os.access(ENGINE, os.X_OK):
                raise ValueError("Motorul lipsește. Consultă docs/MOTOR-CHL.md pentru compilare.")
            source = self.result / "script.chl"
            if source.is_symlink() or not source.is_file() or source.stat().st_size > 16 * 1024**2:
                raise ValueError("Fișier CHL invalid sau prea mare.")
            data = source.read_bytes()
            if hashlib.sha256(data).hexdigest() != self.script_hash:
                raise ValueError("Fișier modificat după compilare. Compilează din nou.")
            if action == "island":
                if not os.access(ISLAND, os.X_OK):
                    raise ValueError("Lipsește scena 3D. Consultă docs/INSULA.md.")
                ok, _ = C.QProcess.startDetached(str(ISLAND), ["--script", self.key[0], str(source)])
                if not ok:
                    raise ValueError("Nu am putut deschide Insula izvoarelor.")
                self.say("Am pornit Insula izvoarelor cu scriptul compilat.")
                return
        except (OSError, ValueError) as exc:
            self.engine_view.setPlainText(str(exc))
            self.say("Motorul nu a pornit. Verifică fila Motor.", True)
            return
        self.pending = (action, None)
        self.busy(True)
        self.engine_view.clear()
        self.say("Se verifică scriptul compilat…")
        self.process.start("/usr/bin/timeout", ["-k", "1s", "3s", str(ENGINE), action, self.key[0]])
        self.process.write(data)
        self.process.closeWriteChannel()

    def engine_finished(self, action, code, err, raw):
        try:
            if code:
                raise ValueError(err[:500] or f"Proces încheiat cu codul {code}.")
            if action == "decompile":
                source = raw.decode("utf-8")
                self.engine_view.setPlainText(source)
                self.use_source.setEnabled(source.startswith("begin script "))
                self.say("Am recuperat expresiile din CHL fără execuție.")
            else:
                result = json.loads(raw)
                if result["chl_version"] != PROFILES[self.key[0]]:
                    raise ValueError("Profil incompatibil.")
                rows = [f"CHL {result['chl_version']}   ·   {result['steps']} instrucțiuni executate", ""]
                rows.extend(f"{name} = {value}" for name, value in result["locals"].items())
                call = result.get("callee")
                if call:
                    rows += ["", f"Ultimul apel încheiat · {call['name']}"]
                    rows.extend(f"{k} = {v}" for k, v in call["locals"].items())
                    if call["name"] == "Collect":
                        water = call["locals"].get("waterYield", 0)
                        goal = result["locals"].get("groves", 0)
                        valid = water in range(2, 31) and goal in range(1, 7)
                        self.island.setEnabled(valid)
                        rows += ["", "Poți porni scena cu Joacă în 3D." if valid else
                                 "Scena cere valori întregi pentru waterYield (2–30) și groves (1–6)."]
                if not result["locals"]:
                    rows.append(f"Ultima valoare scoasă din stivă = {result['last']}")
                self.engine_view.setPlainText("\n".join(rows))
                self.say("Execuție locală încheiată. Fila Motor arată valorile finale.")
        except (ValueError, KeyError, TypeError) as exc:
            self.engine_view.setPlainText(str(exc))
            self.say("Operația s-a oprit. Verifică fila Motor.", True)

    def process_error(self, code):
        if code == C.QProcess.FailedToStart:
            self.finished(2)

    def finished(self, code, *_):
        if not self.pending:
            return
        action, dest = self.pending
        self.pending = None
        self.busy(False)
        err = bytes(self.process.readAllStandardError()).decode(errors="replace").strip()
        raw = bytes(self.process.readAllStandardOutput())
        if action in ("decompile", "run"):
            self.engine_finished(action, code, err, raw)
            return
        try:
            if code:
                raise ValueError(err[:3000] or f"Proces încheiat cu codul {code}.")
            result = json.loads(raw)
            stats = result["stats"] if dest else result
            version = PROFILES[self.key[0]]
            if stats["profile"] != self.key[0] or stats["chl_version"] != version:
                raise ValueError("Profil incompatibil.")
            lines = [f"CHL {version}   /   " + ("compilat" if dest else "inspectat"), ""]
            for field, title in (("scripts","Scripturi"), ("global_slots","Poziții globale"),
                                 ("instructions","Instrucțiuni"), ("native_calls","Apeluri native"),
                                 ("distinct_opcodes","Operații distincte"), ("control_notices","Notificări de control")):
                lines.append(f"{title:<25} {stats[field]:>7}")
            if dest:
                if hashlib.sha256((dest / "script.chl").read_bytes()).hexdigest() != result["script_sha256"]:
                    raise ValueError("Amprenta rezultatului diferă.")
                lines += ["", f"Dimensiune   {result['script_bytes']} octeți",
                          "Reasamblare identică   " + ("da" if result["reassembly_exact"] else "nu")]
                diff = result["comparison"]
                if diff["classification"] == "source_lines_only":
                    lines.append(f'Diferă doar numerele de linie ({diff["changed_bytes"]} octeți).')
                elif diff["classification"] != "exact":
                    lines.append("Există diferențe suplimentare. Verifică raportul JSON.")
                self.assembly.setPlainText((dest / "roundtrip.asm").read_text(encoding="utf-8", errors="replace"))
                self.result = dest
                self.script_hash = result["script_sha256"]
                self.engine_view.setPlainText(
                    "Decompilează recuperează expresiile din script.chl. Rulează execută "
                    "scriptul propriu în motorul local, fără acces la funcțiile jocului.")
                self.decompile.setEnabled(True)
                self.execute.setEnabled(True)
                self.folder.setEnabled(True)
                self.use_asm.setEnabled(True)
            lines += ["", ("În fila Motor poți decompila sau rula scriptul propriu." if dest
                           else "Control structural. Instrucțiunile nu au fost executate.")]
            self.summary.setPlainText("\n".join(lines))
            self.raw.setPlainText(json.dumps(result, indent=2, ensure_ascii=False))
            self.say("Compilarea s-a încheiat. Fișierele sunt în directorul rezultatului." if dest
                     else "Fișierul a fost inspectat fără modificări.")
        except (ValueError, KeyError, TypeError, OSError) as exc:
            self.summary.setPlainText(str(exc))
            self.say("Operația s-a oprit. Verifică mesajul din Rezultat.", True)

    def edit_assembly(self):
        text = self.assembly.toPlainText()
        if not text:
            return
        self.mode.setCurrentIndex(self.mode.findData("asm"))
        if self.key[1] == "asm":
            self.replace_text(text)
            self.editor.setFocus()
            self.say("Forma ASM se află în ciornă. Ctrl+Z recuperează conținutul precedent.")

    def open_output(self):
        if self.result and not G.QDesktopServices.openUrl(C.QUrl.fromLocalFile(str(self.result))):
            self.say(str(self.result), True)

    def closeEvent(self, event):
        if self.pending:
            self.say("Așteaptă încheierea verificării înainte de închidere.")
            event.ignore()
        elif not self.save():
            event.ignore()
        else:
            self.lock.unlock()
            event.accept()


if __name__ == "__main__":
    os.umask(0o077)
    app = W.QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName("Atelier CHL")
    app.setDesktopFileName("black-and-white-atelier")
    try:
        workshop = Workshop()
    except (RuntimeError, OSError) as error:
        W.QMessageBox.warning(None, "Atelier CHL", str(error))
        sys.exit(2)
    workshop.show()
    sys.exit(app.exec())
