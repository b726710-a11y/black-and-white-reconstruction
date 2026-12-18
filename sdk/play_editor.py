"""Edit one independent altitude layer using the session's own terrain and SDK."""
from pathlib import Path
import tempfile
import zipfile
import zlib

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout,
                               QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from . import landscape, packages, slots, terrain


FILE_ERRORS = (ValueError, OSError, zipfile.BadZipFile, zlib.error)
STEP = terrain.STEP


def load_layer(source, profile):
    """Import a single complete provider, never flatten dependencies or drop other changes."""
    data = packages.validate(slots.direct(Path(source)))
    if profile not in data["profiles"]:
        raise ValueError("Modul aparține altei ediții.")
    changes = {change["id"]: change for change in data["changes"]}
    if (data["dependencies"] or any(change["op"] != "add" for change in changes.values())
            or not changes.keys() & {"sample.terrain", "sample.beacon"}
            or changes.keys() - {"sample.terrain", "sample.beacon", "sample.objective"}):
        raise ValueError("Alege un mod de teren independent, fără alte obiecte sau dependențe.")
    edits = terrain.coordinates(changes["sample.terrain"]["fields"]) if "sample.terrain" in changes else {}
    collect = changes["sample.objective"]["fields"]["collect"] if "sample.objective" in changes else 0
    beacon = terrain.coordinate(changes["sample.beacon"]["fields"]["coord"]) if "sample.beacon" in changes else None
    return data, edits, collect, beacon


def dry(cells, edits, point):
    sample = cells.get(point)
    return sample is not None and terrain.Sample(edits.get(point, sample.altitude), sample.flags).dry


class HeightMap(QWidget):
    """One pixel per owned sample. World X increases to the right, Z down."""
    picked = Signal(int, int)

    def __init__(self, cells):
        super().__init__()
        self.setAccessibleName("Hartă de altitudini")
        self.setMinimumSize(340, 340)
        self.setCursor(Qt.CursorShape.CrossCursor)
        xs, zs = zip(*cells)
        self.left, self.top = min(xs), min(zs)
        w, h = self.pixel(max(xs), max(zs))
        self.base = QImage(w + 1, h + 1, QImage.Format.Format_RGB32)
        self.base.fill(QColor("#162a38"))
        land = [QColor(50 + i*3//4, 115 + i//2, 87 + i//2).rgb() for i in range(256)]
        masked = QColor("#265579").rgb()
        for point, sample in cells.items():
            self.base.setPixel(*self.pixel(*point), land[sample.altitude] if sample.dry else masked)
        self.image = self.base
        self.selection = None
        self.beacon = None

    def pixel(self, x, z):
        return (x - self.left) // STEP, (z - self.top) // STEP

    def mark(self, edits):
        self.image = self.base.copy()
        changed = QColor("#ffc249").rgb()
        for point in edits:
            self.image.setPixel(*self.pixel(*point), changed)
        self.update()

    def frame(self):
        scale = min(self.width() / self.image.width(), self.height() / self.image.height())
        w, h = scale * self.image.width(), scale * self.image.height()
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h), scale

    def mousePressEvent(self, event):
        rect, scale = self.frame()
        if event.button() == Qt.MouseButton.LeftButton and rect.contains(event.position()):
            point = (event.position() - rect.topLeft()) / scale
            self.picked.emit(self.left + int(point.x()) * STEP, self.top + int(point.y()) * STEP)

    def paintEvent(self, event):
        rect, scale = self.frame()
        with QPainter(self) as painter:
            painter.drawImage(rect, self.image)
            if self.selection:
                x, z, side = self.selection
                u, v = self.pixel(x, z)
                box = QRectF(rect.left() + u * scale, rect.top() + v * scale, side * scale, side * scale)
                if box.width() < 9:
                    box.adjust(-4, -4, 4, 4)
                for color, width in (("#102738", 4), ("#ffffff", 2)):
                    painter.setPen(QPen(QColor(color), width))
                    painter.drawRect(box)
            if self.beacon is not None:
                u, v = self.pixel(*self.beacon)
                x, y = rect.left() + (u + .5) * scale, rect.top() + (v + .5) * scale
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.setPen(QPen(QColor("#37112e"), 2))
                painter.setBrush(QColor("#ff60b4"))
                painter.drawEllipse(QRectF(x - 5, y - 5, 10, 10))


def spin(name, maximum):
    widget = QSpinBox()
    widget.setAccessibleName(name)
    widget.setRange(0, maximum)
    return widget


class TerrainEditor(QDialog):
    def __init__(self, parent, archive, profile, source=""):
        path = slots.direct(Path(archive))
        if not path.is_file():
            raise ValueError("Alege arhiva ZIP de referință.")
        grid = terrain.decode(landscape._source(path, landscape.SOURCES[profile][1]))
        data, edits, collect, beacon = load_layer(source, profile) if source else ({}, {}, 0, None)
        if beacon is not None and not dry(grid.cells, edits, beacon):
            raise ValueError("Reperul trebuie să se afle pe uscat după editări.")
        if not grid.cells.keys() >= edits.keys():
            raise ValueError("Modul conține puncte în afara insulei alese.")
        super().__init__(parent)
        self.cells = grid.cells
        self.profile = profile
        self.source = Path(source).absolute() if source else None
        self.data = data
        self.edits = edits  # Preserve explicit heights even when equal to the current island.
        self.export_path = None
        island = "Land 1" if profile == "bw120" else "Isle 01"
        self.setWindowTitle(f"Editează terenul · {island}")
        self.resize(830, 530)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 16, 18, 16)
        title = QLabel()
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setText(f"{island}   ·   " + (self.source.name if source else "Mod nou"))
        title.setWordWrap(True)
        outer.addWidget(title)
        layout = QHBoxLayout()
        outer.addLayout(layout, 1)
        self.map = HeightMap(self.cells)
        layout.addWidget(self.map, 1)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        layout.addLayout(form)
        hint = QLabel("Alege un punct pe hartă sau introdu coordonate din 10 în 10. "
                      "Verde indică terenul disponibil pentru plasare. Galben arată modificările.")
        hint.setWordWrap(True)
        hint.setMinimumWidth(295)
        hint.setMaximumWidth(360)
        form.addRow(hint)
        coordinates = QHBoxLayout()
        self.x, self.z = spin("X", 5110), spin("Z", 5110)
        for label, field in (("X", self.x), ("Z", self.z)):
            field.setSingleStep(STEP)
            coordinates.addWidget(QLabel(label))
            coordinates.addWidget(field, 1)
        form.addRow(coordinates)
        self.area = QComboBox()
        self.area.setAccessibleName("Suprafață")
        for size in (1, 2, 3, 5, 9):
            title = {1: "Un punct", 2: "2 × 2 spre +X și +Z"}.get(size, f"{size} × {size} în jur")
            self.area.addItem(title, size)
        form.addRow("Suprafață", self.area)
        self.current = QLabel()
        form.addRow(self.current)
        self.height_value = spin("Altitudine", 255)
        form.addRow("Altitudine (0–255)", self.height_value)
        actions = QHBoxLayout()
        self.apply = QPushButton("Aplică")
        self.restore = QPushButton("Valori inițiale")
        self.restore.setToolTip("Șterge modificările din zona selectată.")
        actions.addWidget(self.apply)
        actions.addWidget(self.restore)
        form.addRow(actions)
        self.beacon = beacon
        self.map.beacon = beacon
        self.place_beacon = self.remove_beacon = None
        self.collect = None
        if profile == "bw120":
            self.beacon_status = QLabel()
            form.addRow(self.beacon_status)
            beacon_actions = QHBoxLayout()
            self.place_beacon = QPushButton()
            self.place_beacon.setToolTip("Alege un punct pe uscat pentru reperul roz.")
            self.remove_beacon = QPushButton("Elimină reperul")
            for button in (self.place_beacon, self.remove_beacon):
                button.setAutoDefault(False)
                beacon_actions.addWidget(button)
            form.addRow(beacon_actions)
            self.place_beacon.clicked.connect(self.mark_point)
            self.remove_beacon.clicked.connect(self.clear_beacon)
            self.collect = spin("Ținte distincte de bifat", 3)
            self.collect.setSpecialValueText("Dezactivat")
            self.collect.setToolTip("Alege între 1 și 3 ținte diferite de bifat în sesiune sau 0 pentru dezactivare.")
            self.collect.setValue(collect)
            form.addRow("Ținte distincte de bifat", self.collect)
        self.identifier = QLineEdit(data.get("id", f"local.{profile}.teren"))
        self.author = QLineEdit(data.get("author", "Autor local"))
        self.license = QLineEdit(data.get("license", "LicenseRef-Unassigned"))
        self.license.setMinimumWidth(self.license.fontMetrics().horizontalAdvance("LicenseRef-Unassigned") + 28)
        for label, field in (("ID pachet", self.identifier), ("Autor", self.author), ("Licență", self.license)):
            field.setAccessibleName(label)
            form.addRow(label, field)
        self.message = QLabel()
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        self.message.setWordWrap(True)
        outer.addWidget(self.message)
        bottom = QHBoxLayout()
        outer.addLayout(bottom)
        self.count = QLabel()
        bottom.addWidget(self.count, 1)
        cancel = QPushButton("Renunță")
        self.export = QPushButton("Exportă și activează…")
        self.export.setObjectName("primary")
        for button in (self.apply, self.restore, cancel, self.export):
            button.setAutoDefault(False)
        bottom.addWidget(cancel)
        bottom.addWidget(self.export)

        self.x.valueChanged.connect(self.select)
        self.z.valueChanged.connect(self.select)
        self.area.currentIndexChanged.connect(self.select)
        self.height_value.valueChanged.connect(self.refresh)
        self.map.picked.connect(self.move_to)
        self.apply.clicked.connect(self.write_area)
        self.restore.clicked.connect(self.reset_area)
        self.export.clicked.connect(self.save)
        cancel.clicked.connect(self.reject)
        self.map.mark(self.edits)
        if beacon is not None:
            start = beacon
        elif edits:
            start = min(edits)
        else:
            cx = self.map.left + self.map.base.width() * STEP / 2
            cz = self.map.top + self.map.base.height() * STEP / 2
            start = min(self.cells, key=lambda p: (not self.cells[p].dry, (p[0]-cx)**2 + (p[1]-cz)**2))
        self.move_to(*start)

    def move_to(self, x, z):
        self.x.setValue(x)
        self.z.setValue(z)
        self.select()

    def select(self):
        self.point = self.x.value(), self.z.value()
        size = self.area.currentData()
        offset = (size - 1) // 2 * STEP
        x, z = (v - offset for v in self.point)
        area = [(x + dx*STEP, z + dz*STEP) for dx in range(size) for dz in range(size)]
        self.points = area if all(p in self.cells for p in area) else []
        self.map.selection = (x, z, size) if self.points else None
        self.map.update()
        self.height_value.setEnabled(bool(self.points))
        if self.points:
            base = self.cells[self.point].altitude
            current = self.edits.get(self.point, base)
            self.current.setText(f"În punctul ales   ·   Inițial {base}   ·   Acum {current}")
            self.height_value.setValue(current)
        else:
            self.current.setText("Zona aleasă nu este pe grilă.")
        self.refresh()

    def refresh(self):
        self.count.setText(f"Puncte modificate    {len(self.edits)}")
        value = self.height_value.value()
        self.height_value.setToolTip(f"Înălțime în joc    Y = {value * terrain.RISE:.2f}")
        self.apply.setEnabled(any(value != self.edits.get(p, self.cells[p].altitude) for p in self.points))
        self.restore.setEnabled(any(p in self.edits for p in self.points))
        pending = self.points and value != self.edits.get(self.point, self.cells[self.point].altitude)
        marked = self.beacon is not None
        flooded = marked and not dry(self.cells, self.edits, self.beacon)
        if self.place_beacon is not None:
            self.place_beacon.setText("Mută reperul" if marked else "Plasează reperul")
            self.place_beacon.setEnabled(bool(self.points) and not pending and self.point != self.beacon
                                         and dry(self.cells, self.edits, self.point))
            self.remove_beacon.setEnabled(marked)
            self.beacon_status.setText(f"Reper roz   ·   X {self.beacon[0]}   ·   Z {self.beacon[1]}" if marked else
                                       "Reper opțional   ·   Alege un punct pe uscat.")
        self.export.setEnabled((bool(self.edits) or marked) and not pending and not flooded)
        if pending:
            self.message.setText("Apasă Aplică pentru a păstra altitudinea aleasă.")
        elif flooded:
            self.message.setText("Reperul a rămas în apă. Mută-l, elimină-l sau ridică terenul.")
        elif self.profile == "bw120" and not self.edits and not marked:
            self.message.setText("Plasează un reper sau schimbă o altitudine pentru a putea exporta.")
        else:
            self.message.setText("Exportul creează un ZIP nou pentru această ediție. Originalul rămâne intact.")

    def mark_point(self):
        self.set_beacon(self.point)

    def clear_beacon(self):
        self.set_beacon(None)

    def set_beacon(self, point):
        self.map.beacon = self.beacon = point
        self.map.update()
        self.refresh()

    def reset_area(self):
        self.write_area(reset=True)

    def write_area(self, *, reset=False):
        for point in self.points:
            if reset or self.height_value.value() == self.cells[point].altitude:
                self.edits.pop(point, None)
            else:
                self.edits[point] = self.height_value.value()
        self.map.mark(self.edits)
        self.select()

    def confirm_source(self):
        if not self.source:
            return True
        try:
            # A standalone terrain package contains only the validated manifest.
            # Ignore archive timestamps and JSON formatting changes.
            current = packages.validate(slots.direct(self.source))
        except FILE_ERRORS:
            current = None
        if current == self.data:
            return True
        warning = QMessageBox(self)
        warning.setWindowTitle("Verifică sursa modului")
        warning.setIcon(QMessageBox.Icon.Warning)
        warning.setText("Modul de pe disc s-a schimbat sau nu mai poate fi citit.")
        warning.setInformativeText("Exportul va folosi punctele, autorul și licența din editor. "
                                   "Modificările externe nu vor fi incluse în copia nouă.")
        export = warning.addButton("Exportă copia deschisă", QMessageBox.ButtonRole.AcceptRole)
        cancel = warning.addButton("Revino la editor", QMessageBox.ButtonRole.RejectRole)
        warning.setDefaultButton(cancel)
        warning.exec()
        confirmed = warning.clickedButton() is export
        warning.deleteLater()
        return confirmed

    def save(self):
        name, _ = QFileDialog.getSaveFileName(
            self, "Exportă un mod nou", str(Path.home() / f"teren-{self.profile}.zip"),
            "Mod de teren (*.zip)", options=QFileDialog.Option.DontConfirmOverwrite)
        if not name:
            return
        try:
            path = Path(name if name.lower().endswith(".zip") else name + ".zip")
            path = slots.direct(path.parent) / path.name
            if path.exists() or path.is_symlink():
                raise ValueError("Fișierul există deja. Alege un nume nou.")
            if self.source and path.is_relative_to(self.source):
                raise ValueError("Alege un nume nou în afara pachetului sursă.")
            if not self.confirm_source():
                return
            fields = {f"x{x}_z{z}": h for (x, z), h in sorted(self.edits.items())}
            with tempfile.TemporaryDirectory(prefix="terrain-") as temp:
                stage = Path(temp) / "layer"
                beacon = f"x{self.beacon[0]}_z{self.beacon[1]}" if self.beacon is not None else None
                packages.create_terrain(stage, self.identifier.text().strip(), fields,
                                        author=self.author.text(), license=self.license.text(),
                                        profile=self.profile, collect=self.collect.value() if self.collect else 0,
                                        beacon=beacon)
                if self.data and (self.data["version"], self.data["state_version"]) != ("1.0.0", 1):
                    copy = Path(temp) / "versioned"
                    packages.duplicate(stage, copy, version=self.data["version"], state_version=self.data["state_version"])
                    stage = copy
                packages.pack(stage, path)
        except FILE_ERRORS as error:
            self.message.setText(f"Export nereușit. {error}")
            return
        self.export_path = path
        self.accept()
