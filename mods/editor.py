"""Desktop editor for original, shareable Skirmish maps."""
import argparse
from copy import deepcopy
import os
from pathlib import Path
import subprocess
import sys

from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from . import package
from .canvas import Canvas, LABELS, Qt, icon
from .model import starter, piece, TRIBES, POWERS, LIMITS
from .terrain import LANDS, LOCAL, load

HERE = Path(__file__).resolve().parent
EXAMPLES = HERE.parent/("community/examples" if LOCAL else "examples")
LAND_NAMES = dict(zip(LANDS, ("Delta", "Golfurile", "Creasta", "Insula", "Valea",
                              "Aurora", "Stâncile", "Câmpia", "Golfuri CI", "Arcul CI",
                              "Reciful CI", "Insula CI"), strict=True))
FIELDS = {
    "tribe": ("Trib", TRIBES), "power": ("Miracol", POWERS),
    "people": ("Locuitori", (2, 16, 1)), "food": ("Hrană", (0, 8000, 100)),
    "wood": ("Lemn", (0, 3000, 100)), "trees": ("Arbori", (3, 32, 1)),
    "species": ("Tip arbore", (1, 9, 1)),
}
ERRORS = (ValueError, OSError, subprocess.SubprocessError, ImportError)


def label(text, name=""):
    widget = W.QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setObjectName(name)
    return widget


def button(text, fn, name="", tip=""):
    widget = W.QPushButton(text)
    widget.setObjectName(name)
    widget.clicked.connect(lambda: fn())
    widget.setToolTip(tip)
    return widget


def box(name, horizontal=False, margin=12, spacing=8):
    frame = W.QWidget()
    frame.setObjectName(name)
    layout = (W.QHBoxLayout if horizontal else W.QVBoxLayout)(frame)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(spacing)
    return frame, layout


def side(parent, width):
    scroll = W.QScrollArea()
    scroll.setFixedWidth(width)
    scroll.setWidgetResizable(True)
    body, layout = box("side", margin=16)
    scroll.setWidget(body)
    parent.addWidget(scroll)
    return layout


class Editor(W.QMainWindow):
    def __init__(self, loader=load, storage=None, integrated=LOCAL):
        super().__init__()
        self.loader = loader
        self.storage = storage or Path(os.environ.get("XDG_DATA_HOME", Path.home()/".local/share")) / "black-and-white/mods"
        self.integrated = integrated
        self.project = self.grid = self.saved = self.path = None
        self.past, self.future = [], []
        self.setWindowIcon(G.QIcon(str(HERE/"atelier.svg")))
        self.setStyleSheet((HERE/"atelier.qss").read_text())
        self.setWindowTitle("Atelier de hărți")
        available = self.screen().availableGeometry()
        self.resize(min(1240, available.width()-16), min(800, available.height()-50))
        self.setMinimumSize(980, 610)
        body, layout = box("body", margin=0, spacing=0)
        self.setCentralWidget(body)
        bar, head = box("bar", True, 13)
        logo = label("")
        logo.setPixmap(self.windowIcon().pixmap(38, 38))
        head.addWidget(logo)
        head.addWidget(label("Atelier de hărți", "logo"))
        head.addStretch()
        self.new_button = button("Nouă", self.choose, tip="Alege un teren pentru o hartă nouă  ·  Ctrl+N")
        head.addWidget(self.new_button)
        examples = W.QPushButton("Exemple")
        menu = W.QMenu(examples)
        for caption, name in (
            ("Portul din zori", "portul-din-zori.json"),
            ("Golful de chihlimbar", "golful-de-chihlimbar.json"),
            ("Creasta de jad", "creasta-de-jad.json"),
            ("Insula norilor", "insula-norilor.json"),
            ("Valea salciilor", "valea-salciilor.json"),
            ("Răsărit la golf", "rasarit-la-golf.json"),
            ("Stâncile reci", "stancile-reci.json"),
            ("Câmpia cu izvoare", "campia-cu-izvoare.json"),
            ("Laguna de corali   ·   CI", "laguna-de-corali.json"),
            ("Arcul de piatră   ·   CI", "arcul-de-piatra.json"),
            ("Reciful verde   ·   CI", "reciful-verde.json"),
            ("Insula mare   ·   CI", "insula-mare.json"),
        ):
            action = menu.addAction(caption)
            action.triggered.connect(lambda checked=False, file=name: self.example(file))
        examples.setMenu(menu)
        head.addWidget(examples)
        head.addWidget(button("Deschide", self.browse, tip="Deschide un proiect JSON sau un pachet ZIP  ·  Ctrl+O"))
        self.save_button = button("Salvează", self.save, tip="Salvează proiectul  ·  Ctrl+S\nSalvează o copie  ·  Ctrl+Shift+S")
        self.export_button = button("Exportă ZIP", self.export, tip="Creează un pachet pentru alți jucători  ·  Ctrl+E")
        self.play_button = button("▶  Joacă", self.play, "play", "Deschide Skirmish cu această hartă  ·  F5")
        for b in (self.save_button, self.export_button, self.play_button):
            head.addWidget(b)
        self.play_button.setVisible(integrated)
        layout.addWidget(bar)

        self.workspace, row = box("body", True, 0, 0)
        layout.addWidget(self.workspace, 1)
        left = side(row, 218)
        left.addWidget(label("PROIECT", "section"))
        self.title, self.author = W.QLineEdit(), W.QLineEdit()
        for field, name, maximum in ((self.title, "Titlu", 36), (self.author, "Autor", 26)):
            left.addWidget(label(name))
            field.setAccessibleName(name)
            field.setMaxLength(maximum)
            field.editingFinished.connect(self.rename)
            left.addWidget(field)
        left.addSpacing(10)
        left.addWidget(label("ADAUGĂ PE HARTĂ", "section"))
        self.tools = {}
        for kind, name in LABELS.items():
            b = button(name, lambda k=kind: self.tool(k if self.canvas.tool!=k else ""), "piece")
            b.setIcon(icon(kind))
            b.setIconSize(C.QSize(32, 32))
            b.setCheckable(True)
            left.addWidget(b)
            self.tools[kind] = b
        left.addStretch()
        tip = label("Trage un simbol ca să îl muți. Folosește rotița pentru zoom și butonul drept pentru deplasare.", "small")
        tip.setWordWrap(True)
        left.addWidget(tip)

        center, col = box("body", margin=0, spacing=0)
        row.addWidget(center, 1)
        nav, actions = box("tools", True, 9, 5)
        self.land_name = label("", "head")
        actions.addWidget(self.land_name)
        actions.addStretch()
        self.undo = button("↶", lambda: self.step(False), tip="Anulează  ·  Ctrl+Z")
        self.redo = button("↷", lambda: self.step(True), tip="Refă  ·  Ctrl+Y")
        self.scale = button("100%", lambda: self.canvas.reset(), tip="Încadrează harta")
        for b in (self.undo, self.redo, button("−", lambda: self.canvas.zoom(.8)), self.scale,
                  button("+", lambda: self.canvas.zoom(1.25))):
            actions.addWidget(b)
        col.addWidget(nav)
        self.canvas = Canvas()
        self.canvas.select.connect(self.select)
        self.canvas.put.connect(self.place)
        self.canvas.moved.connect(self.move_item)
        self.canvas.zoomed.connect(lambda n: self.scale.setText(f"{n}%"))
        col.addWidget(self.canvas, 1)

        right = side(row, 240)
        self.summary = label("", "section")
        right.addWidget(self.summary)
        self.items = W.QListWidget()
        self.items.setAccessibleName("Obiecte pe hartă")
        self.items.setIconSize(C.QSize(23, 23))
        self.items.setMinimumHeight(124)
        self.items.currentRowChanged.connect(self.select)
        right.addWidget(self.items, 1)
        right.addSpacing(6)
        self.details = label("", "head")
        right.addWidget(self.details)
        self.position = label("", "small")
        right.addWidget(self.position)
        form = W.QFormLayout()
        form.setFieldGrowthPolicy(W.QFormLayout.AllNonFixedFieldsGrow)
        self.fields, self.form = {}, form
        for key, (name, spec) in FIELDS.items():
            if isinstance(spec[0], int):
                widget = W.QSpinBox()
                widget.setRange(*spec[:2])
                widget.setSingleStep(spec[2])
                widget.setKeyboardTracking(False)
                signal = widget.valueChanged
            else:
                widget = W.QComboBox()
                widget.addItems(spec)
                signal = widget.currentTextChanged
            signal.connect(lambda value, k=key: self.property_change(k, value))
            widget.setAccessibleName(name)
            form.addRow(name, widget)
            self.fields[key] = widget
        right.addLayout(form)
        self.delete = button("Șterge obiectul", self.remove, "trash", "Elimină selecția  ·  Delete")
        right.addWidget(self.delete)

        self.foot, bottom = box("foot", True, 12)
        self.message = label("Se pregătește terenul local…", "message")
        self.message.setWordWrap(True)
        bottom.addWidget(self.message, 1)
        if not integrated:
            bottom.addWidget(button("Instalare…", self.change_folder,
                                    tip="Schimbă directorul cu terenuri  ·  Ctrl+L"))
            G.QShortcut(G.QKeySequence("Ctrl+L"), self).activated.connect(self.change_folder)
        self.coords = label("", "small")
        self.canvas.hover.connect(self.coords.setText)
        bottom.addWidget(self.coords)
        layout.addWidget(self.foot)
        for key, fn in [
            ("Ctrl+N", self.choose), ("Ctrl+O", self.browse), ("Ctrl+S", self.save),
            ("Ctrl+Shift+S", lambda: self.save(True)), ("Ctrl+E", self.export),
            ("Ctrl+Z", lambda: self.step(False)), ("Ctrl+Y", lambda: self.step(True)),
            ("Ctrl+Shift+Z", lambda: self.step(True)), ("Delete", self.remove),
            ("Esc", lambda: self.tool("")), ("Ctrl+Q", self.close), ("F5", self.play)
        ]:
            G.QShortcut(G.QKeySequence(key), self).activated.connect(fn)
        self.workspace.setEnabled(False)
        for b in (self.save_button, self.export_button, self.play_button):
            b.setEnabled(False)

    def notify(self, text, warn=False):
        self.message.setText(text)
        self.foot.setProperty("warn", warn)
        self.foot.style().unpolish(self.foot)
        self.foot.style().polish(self.foot)

    def update_state(self):
        if not self.project:
            return
        self.setWindowTitle(f"{self.project.title}{' *' if self.project != self.saved else ''} · Atelier de hărți")
        self.undo.setEnabled(bool(self.past))
        self.redo.setEnabled(bool(self.future))
        valid = ready = False
        try:
            self.project.validate()
            valid = True
            self.project.ready(self.grid)
            ready = True
            source = "   ·   teren din Creature Isle" if self.project.land.startswith("ci-") else ""
            self.notify("Black & White 1.20   /   Skirmish"+source)
        except ValueError as exc:
            self.notify(str(exc), True)
        self.save_button.setEnabled(valid)
        self.export_button.setEnabled(ready)
        self.play_button.setEnabled(ready and self.integrated)
        return ready

    def refresh(self, index):
        self.title.setText(self.project.title)
        self.author.setText(self.project.author)
        self.land_name.setText(LAND_NAMES[self.project.land])
        self.land_name.setToolTip(LANDS[self.project.land])
        self.canvas.change(self.project, self.grid)
        self.canvas.tool = ""
        for key, b in self.tools.items():
            b.setChecked(False)
            n = len(self.project.select(key))
            b.setEnabled(n < LIMITS[key])
            b.setToolTip(f"{n} din {LIMITS[key]} pe hartă")
        self.summary.setText(f"OBIECTE   /   {len(self.project.items)}")
        with C.QSignalBlocker(self.items):
            self.items.clear()
            for i, item in enumerate(self.project.items, 1):
                self.items.addItem(W.QListWidgetItem(icon(item.kind), f"{i:02}    {LABELS[item.kind]}"))
        self.select(index)
        self.update_state()

    def select(self, index):
        if not self.project:
            return
        if self.canvas.tool:
            self.tool("")
        self.canvas.focus = index
        self.canvas.update()
        with C.QSignalBlocker(self.items):
            self.items.setCurrentRow(index)
        it = self.project.items[index] if index >= 0 else None
        self.details.setText(LABELS[it.kind] if it else "Alege un obiect")
        self.position.setText(f"X   {it.x}      Z   {it.z}" if it else "Pe hartă sau din listă")
        self.delete.setVisible(it is not None)
        for key, widget in self.fields.items():
            visible = it is not None and key in it.options
            self.form.setRowVisible(widget, visible)
            if visible:
                with C.QSignalBlocker(widget):
                    if isinstance(widget, W.QSpinBox):
                        widget.setValue(it.options[key])
                    else:
                        widget.setCurrentText(it.options[key])

    def tool(self, kind):
        if not self.project:
            return
        for key, b in self.tools.items():
            b.setChecked(key == kind)
        self.canvas.tool = kind
        self.canvas.setFocus()
        self.canvas.update()
        if kind:
            self.notify(f"{LABELS[kind]}   ·   Apasă pe un loc liber. Verde indică o poziție permisă. Esc anulează.")
        else:
            self.update_state()

    def remember(self):
        self.past.append((deepcopy(self.project), self.canvas.focus))
        del self.past[:-64]
        self.future.clear()

    def step(self, forward):
        self.finish_edits()
        src, dst = (self.future, self.past) if forward else (self.past, self.future)
        if src:
            dst.append((self.project, self.canvas.focus))
            self.project, index = src.pop()
            self.refresh(index)

    def finish_edits(self):
        # With keyboard tracking disabled Ctrl+S or F5 can precede focus-out.
        field = self.focusWidget()
        if isinstance(field, W.QSpinBox) and field in self.fields.values():
            field.interpretText()
        self.rename()

    def rename(self):
        if not self.project:
            return
        names = self.title.text(), self.author.text()
        if (self.project.title, self.project.author) != names:
            self.remember()
            self.project.title, self.project.author = names
            self.update_state()

    def property_change(self, key, value):
        idx = self.canvas.focus
        if idx >= 0 and self.project.items[idx].options.get(key) != value:
            self.remember()
            self.project.items[idx].options[key] = value
            self.update_state()

    def place(self, kind, x, z):
        it = piece(kind, x, z)
        issue = self.project.placement(it, self.grid)
        if issue:
            return self.notify(issue+" Alege alt loc sau apasă Esc.", True)
        self.remember()
        self.project.items.append(it)
        self.refresh(len(self.project.items)-1)

    def move_item(self, index, x, z):
        it = self.project.items[index]
        issue = self.project.placement(piece(it.kind, x, z), self.grid, it)
        if issue:
            return self.notify(issue+" Am păstrat poziția inițială.", True)
        if (it.x, it.z) != (x, z):
            self.remember()
            it.x, it.z = x, z
            self.refresh(index)

    def remove(self):
        idx = self.canvas.focus
        if idx >= 0:
            self.remember()
            self.project.items.pop(idx)
            self.refresh(-1)

    def confirm(self):
        self.finish_edits()
        if self.project == self.saved:
            return True
        q = W.QMessageBox
        answer = q.question(self, "Modificări nesalvate", "Salvezi modificările înainte de a continua?",
                            q.Save | q.Discard | q.Cancel, q.Save)
        return answer == q.Discard or (answer == q.Save and self.save())

    def closeEvent(self, event):
        if not self.confirm():
            event.ignore()

    def change_folder(self):
        if self.integrated:
            return
        folder = W.QFileDialog.getExistingDirectory(self,"Alege Black & White 1.20 sau Data/Landscape")
        if not folder:
            return
        def loader(land):
            return load(land,Path(folder))
        if self.project is None:
            previous,self.loader = self.loader,loader
            if not self.open_project():
                self.loader = previous
            return
        self.finish_edits()
        try:
            grid = loader(self.project.land)
        except ERRORS as error:
            self.notify(f"Am păstrat instalarea curentă. {error}",True)
            return
        self.loader,self.grid = loader,grid
        self.canvas.reset()
        self.refresh(self.canvas.focus)

    def choose(self):
        names = [f"{LAND_NAMES[k]}   ·   {v.split('/')[-1]}" for k, v in LANDS.items()]
        name, ok = W.QInputDialog.getItem(self, "Hartă nouă", "Teren pentru noua așezare", names, 0, False)
        if ok and self.confirm():
            self.open_project(land=list(LANDS)[names.index(name)])

    def browse(self):
        path, _ = W.QFileDialog.getOpenFileName(self, "Deschide harta", str(self.storage),
                                                "Hărți (*.json *.zip)")
        if path and self.confirm():
            self.open_project(Path(path))

    def example(self, file):
        if self.confirm():
            self.open_project(EXAMPLES/file)

    def open_project(self, path=None, land="delta"):
        W.QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            project = package.read(path) if path else None
            grid = self.loader(project.land if project else land)
            if project is None:
                project = starter(land, grid)
            elif path.suffix.lower() == ".zip":
                project.ready(grid)
        except ERRORS as error:
            self.notify(f"Nu pot deschide harta. {error}", True)
            return False
        finally:
            W.QApplication.restoreOverrideCursor()
        self.path = (path if path and path.suffix.lower()==".json"
                     and not path.resolve().is_relative_to(EXAMPLES.resolve()) else None)
        self.grid, self.project = grid, project
        self.saved = deepcopy(project)
        self.past.clear()
        self.future.clear()
        self.workspace.setEnabled(True)
        self.canvas.reset()
        self.refresh(0 if project.items else -1)
        return True

    def destination(self, export):
        ext = ".zip" if export else ".json"
        name = "Exportă pachetul" if export else "Salvează proiectul"
        folder = self.storage / ("exports" if export else "projects")
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        default = folder / (Path(package.filename(self.project)).stem+ext)
        text, _ = W.QFileDialog.getSaveFileName(
            self, name, str(default), f"Hartă (*{ext})", options=W.QFileDialog.DontConfirmOverwrite)
        if not text:
            return None
        path = Path(text)
        if not path.suffix:
            path = path.with_suffix(ext)
        if path.suffix.lower() != ext:
            raise ValueError(f"Alege un nume cu extensia {ext}.")
        if path.resolve().is_relative_to(EXAMPLES.resolve()):
            raise ValueError("Păstrează exemplele originale. Alege alt director.")
        if path.exists():
            q = W.QMessageBox
            if q.question(self, name, f"Înlocuiești fișierul {path.name}?", q.Yes | q.No, q.No) != q.Yes:
                return None
            return path, True
        return path, False

    def save(self, copy=False):
        self.finish_edits()
        if not self.project:
            return False
        try:
            data = package.encode(self.project)
            if self.path and not copy:
                try:
                    same = package.read(self.path) == self.saved
                except ERRORS:
                    same = False
                if not same:
                    self.notify("Fișierul a fost schimbat sau mutat. Salvează o copie cu Ctrl+Shift+S.", True)
                    return False
            target = self.destination(False) if copy or not self.path else (self.path, True)
            if not target:
                return False
            path, replace = target
            package.write(path, data, replace=replace)
            self.path, self.saved = path, deepcopy(self.project)
            self.update_state()
            self.notify(f"Proiect salvat în {path}")
            return True
        except ERRORS as exc:
            self.notify(str(exc), True)
            return False

    def export(self):
        self.finish_edits()
        if not self.update_state():
            return
        try:
            result = package.bundle(self.project, self.grid)
            dest = self.destination(True)
            if dest:
                path, replace = dest
                package.write(path, result, replace=replace)
                self.notify(f"Pachet pregătit în {path}")
        except ERRORS as exc:
            self.notify(str(exc), True)

    def play(self):
        self.finish_edits()
        if not self.integrated or not self.update_state():
            return
        try:
            root = self.storage/"play"
            root.mkdir(mode=0o700, parents=True, exist_ok=True)
            test = root/(Path(package.filename(self.project)).stem+".json")
            package.write(test, package.encode(self.project), replace=True)
            script = HERE.parent/"play/start.py"
            subprocess.Popen([sys.executable, "-I", str(script), "bw120", "--desktop", "--scenario", str(test)],
                             stdin=subprocess.DEVNULL, start_new_session=True)
            self.notify(f"Prima dată creează un profil, ieși după introducere și apasă din nou Joacă. "
                        f"În Skirmish alege {test.stem}, Start Game și Go!")
        except ERRORS as exc:
            self.notify(str(exc), True)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--landscapes", type=Path, help="Game folder or Data/Landscape")
    parser.add_argument("project", nargs="?", type=Path)
    opt = parser.parse_args()
    app = W.QApplication([sys.argv[0]])
    app.setApplicationName("Atelier de hărți")
    folder = opt.landscapes
    if not LOCAL and not folder:
        folder = W.QFileDialog.getExistingDirectory(None, "Alege Black & White 1.20 sau Data/Landscape")
        if not folder:
            return 0
    window = Editor(loader=lambda name: load(name, folder), integrated=LOCAL and not folder)
    window.show()
    C.QTimer.singleShot(0, lambda: window.open_project(opt.project))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
