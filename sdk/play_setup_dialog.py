"""Optional first-use dialogue for the native session tab."""
from pathlib import Path
import sys

from PySide6.QtCore import QProcess
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout,
                               QLineEdit, QVBoxLayout, QWidget)

from .center import DEFAULT, ROOT, button, note, row
from .play import INPUTS
from .play_setup import FILM_VOICES, MAX_VOICES


class WorldSetup(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Lume nouă · Black & White 1.20 și Creature Isle")
        self.setMinimumWidth(660)
        layout = QVBoxLayout(self)
        self.form = QWidget()
        layout.addWidget(self.form)
        fields = QFormLayout(self.form)
        fields.setContentsMargins(0, 0, 0, 0)
        self.file_rows = {}
        self.mode = QComboBox()
        self.mode.addItems(["Instalare și copie 20.sav", "Director cu șase fișiere"])
        fields.addRow("Sursă", self.mode)
        self.guide = note("")
        fields.addRow(self.guide)

        def path_field(label, hint, kind="folder"):
            field = QLineEdit()
            field.setAccessibleName(label)
            field.setPlaceholderText(hint)
            field.setClearButtonEnabled(True)
            select = button("Alege…", lambda: self.choose(field, kind))
            select.setAutoDefault(False)
            select.setAccessibleName("Alege " + label)
            self.file_rows[field] = row(field, select)
            fields.addRow(label, self.file_rows[field])
            return field

        self.install = path_field("Instalare", "Directorul care conține Data, Scripts și CreatureIsle")
        self.seed = path_field("Salvare CI", "Copia fișierului 20.sav din Isle 01", "20.sav")
        self.inputs = path_field("Intrări", "Director cu cele șase copii")
        self.reference = path_field("Referințe ZIP", "Lasă liber pentru terenurile și scripturile instalării", "*.zip")
        reference = parent.archive.text()
        if reference != str(DEFAULT) or DEFAULT.is_file():
            self.reference.setText(reference)
        self.dest = path_field("Lume nouă", "Director nou, în afara instalării și a salvărilor", "new")
        self.sound = QComboBox()
        self.sound.setAccessibleName("Sunet BW")
        self.sound.addItems(["Fără sunet", "Doar efecte"])
        self.sound.addItems([f"Efecte și {n} replici" for n in range(2, MAX_VOICES+1)])
        self.models = QComboBox()
        self.models.setAccessibleName("Modele BW")
        self.models.addItem("Fără modele", "none")
        self.models.addItem("Modele", "rigs")
        self.models.addItem("Modele și animații", "clips")
        fields.addRow("Black && White", row(self.sound, self.models))
        self.camera = QCheckBox("Cameră BW")
        self.camera.setChecked(parent.bw_camera.isChecked())
        self.film = QCheckBox("Film")
        self.film.setToolTip(f"Include camera și cel puțin {FILM_VOICES} replici. Necesită FFmpeg.")
        self.music = QCheckBox("Muzica filmului")
        self.effect = QCheckBox("Efect după film")
        self.effect.setToolTip("Folosește texturile și sunetele din instalarea locală.")
        self.hand = QCheckBox("Mâna din introducere")
        self.hand.setToolTip("Folosește modelul și ambele animații din Data/Misc.")
        fields.addRow("", row(self.camera, self.film, self.music))
        fields.addRow("", row(self.effect, self.hand))
        self.ffmpeg = path_field("FFmpeg", "Executabil de încredere, în afara surselor", "*")
        self.clock = QComboBox()
        self.clock.setAccessibleName("Ceas Creature Isle")
        self.clock.addItem("Fără ceas suplimentar", "none")
        self.clock.addItem("Ceas din joc CI", "display")
        self.clock.addItem("Tabele de test CI", "tables")
        self.clock.setCurrentIndex(2 if parent.timing.isChecked() else int(parent.display_time.isChecked()))
        self.foundation = QCheckBox("Fundație CI")
        self.foundation.setToolTip("Folosește AllMeshes.g3d și AllMeshes.h din CreatureIsle/Data.")
        fields.addRow("Creature Isle", row(self.clock, self.foundation))
        self.calibration = path_field("Măsurători CI", "")
        self.near = QCheckBox("Materiale de aproape pentru ambele ediții")
        self.near.setToolTip("Necesită NumPy și Pillow.")
        self.near.setChecked(parent.near.isChecked())
        fields.addRow("", self.near)
        self.status = note("Lumea rămâne locală. Fișierele alese și salvările existente se păstrează.")
        layout.addWidget(self.status)
        self.cancel = button("Anulează", self.reject)
        self.start = button("Creează lumea", self.prepare, True)
        self.start.setDefault(True)
        layout.addLayout(row(self.cancel, self.start))
        self.process = QProcess(self)
        self.process.setWorkingDirectory(str(ROOT))
        self.process.finished.connect(self.finished_setup)
        self.process.errorOccurred.connect(self.error)
        self.mode.currentIndexChanged.connect(self.update_options)
        self.clock.currentIndexChanged.connect(self.update_options)
        self.sound.currentIndexChanged.connect(self.update_options)
        self.film.toggled.connect(self.film_changed)
        self.effect.toggled.connect(self.update_options)
        self.update_options()

    def film_changed(self, on):
        if on and self.sound.currentIndex() < FILM_VOICES:
            self.sound.setCurrentIndex(FILM_VOICES)
        self.update_options()

    def update_options(self):
        flat = self.mode.currentIndex() == 1
        fields = self.form.layout()
        fields.setRowVisible(self.file_rows[self.seed], not flat)
        fields.setRowVisible(self.file_rows[self.inputs], flat)
        self.guide.setText(
            "Alege o copie cu " + ", ".join(INPUTS) + ". Instalarea este opțională dacă alegi un ZIP "
            "și nu imporți resurse suplimentare." if flat else
            "Închide jocul. Alege copia instalării cu ambele ediții și o copie a fișierului 20.sav "
            "din Creature Isle pentru identificarea obiectelor. Progresul vechi rămâne separat.")
        spoken = self.sound.currentIndex()
        if spoken < FILM_VOICES:
            self.film.setChecked(False)
        if spoken >= 3:
            self.camera.setChecked(True)
        self.camera.setEnabled(spoken < 3)
        if not self.film.isChecked():
            self.music.setChecked(False)
            self.effect.setChecked(False)
        self.music.setEnabled(self.film.isChecked())
        self.effect.setEnabled(self.film.isChecked())
        if not self.effect.isChecked():
            self.hand.setChecked(False)
        self.hand.setEnabled(self.effect.isChecked())
        fields.setRowVisible(self.file_rows[self.ffmpeg], spoken >= 2)
        clock = self.clock.currentData()
        fields.setRowVisible(self.file_rows[self.calibration], clock != "none")
        self.calibration.setPlaceholderText("Director cu ci.opening.tsv și ci.transition.tsv" if clock == "tables"
                                            else "Opțional · ci.opening.tsv și, dacă există, ci.strength.tsv")
        self.adjustSize()

    def choose(self, field, kind):
        title = field.accessibleName()
        flags = QFileDialog.Option.DontResolveSymlinks
        if kind == "folder":
            path = QFileDialog.getExistingDirectory(self, title, field.text(), flags | QFileDialog.Option.ShowDirsOnly)
        elif kind == "new":
            path, _ = QFileDialog.getSaveFileName(self, "Numele directorului nou", field.text(),
                                                  "Director nou (*)", options=flags | QFileDialog.Option.DontConfirmOverwrite)
        else:
            path, _ = QFileDialog.getOpenFileName(self, title, field.text(), f"{title} ({kind})", options=flags)
        if path:
            field.setText(path)

    def prepare(self):
        if self.process.state() != QProcess.NotRunning:
            return
        required = [self.inputs] if self.mode.currentIndex() else [self.install, self.seed]
        if self.ffmpeg.isVisible():
            required.append(self.ffmpeg)
        if self.clock.currentData() == "tables":
            required.append(self.calibration)
        for field in [*required, self.dest]:
            if not field.text().strip():
                self.status.setText("Completează câmpul „" + field.accessibleName() + "”.")
                field.setFocus()
                return
        self.output = Path(self.dest.text()).absolute()
        args = ["--clock", self.clock.currentData(), "--sound", str(self.sound.currentIndex()),
                "--models", self.models.currentData()]
        for key in ("install", "seed", "inputs", "reference", "calibration", "ffmpeg"):
            field = getattr(self, key)
            if field.isVisible() and field.text().strip():
                args.append(f"--{key}=" + field.text())
        for key, option in (("bw-camera", self.camera), ("foundation", self.foundation),
                            ("film", self.film), ("music", self.music), ("effect", self.effect),
                            ("hand", self.hand), ("near", self.near)):
            if option.isChecked():
                args.append("--" + key)
        self.form.setEnabled(False)
        self.start.setEnabled(False)
        self.cancel.setEnabled(False)
        self.status.setText("Verific fișierele și pregătesc ambele ediții. Conversia filmului poate dura.")
        self.process.start(sys.executable, ["-BEs", "-X", "utf8", "-m", "sdk.play_setup", *args,
                                            "--", str(self.output)])

    def retry(self, message):
        self.form.setEnabled(True)
        self.start.setEnabled(True)
        self.cancel.setEnabled(True)
        self.status.setText("Import oprit. " + message)

    def error(self, error):
        if error == QProcess.FailedToStart:
            self.retry(self.process.errorString())

    def finished_setup(self, code, how):
        error = bytes(self.process.readAllStandardError()).decode("utf-8", "replace")
        self.process.readAllStandardOutput()
        if code or how != QProcess.NormalExit or not self.output.is_dir():
            reason = (error.strip().splitlines() or ["Verifică fișierele alese."])[-1]
            self.retry(reason.split("error: ", 1)[-1][:500])
            return
        self.accept()

    def reject(self):
        if self.process.state() == QProcess.NotRunning:
            super().reject()
