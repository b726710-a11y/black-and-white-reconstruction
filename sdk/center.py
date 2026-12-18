"""Optional Romanian desktop front end for the offline viewer, SDK and slot tools."""
import argparse
import json
import os
from pathlib import Path
import sys
import unicodedata

from PySide6.QtCore import QProcess, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication,QCheckBox,QComboBox,QFileDialog,QHBoxLayout,QLabel,
                               QLineEdit,QMainWindow,QPlainTextEdit,QPushButton,QTabWidget,
                               QVBoxLayout,QWidget)
from sdk.play_client import data_home, player_slot, players
from sdk.play_audio import OPTIONAL_SPEECH

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = Path.home() / "BW-Pentru-Chat/BW-Referinte-01.zip"


def button(text, action, primary=False):
    item = QPushButton(text)
    item.clicked.connect(action)
    item.setMinimumHeight(34)
    if primary:
        item.setObjectName("primary")
    return item


def row(*items):
    layout = QHBoxLayout()
    for item in items:
        layout.addWidget(item)
    return layout


def note(text):
    item = QLabel(text)
    item.setWordWrap(True)
    item.setTextFormat(Qt.TextFormat.PlainText)
    return item


class Center(QMainWindow):
    def __init__(self,archive=DEFAULT,edition="bw120"):
        super().__init__()
        self.setWindowTitle("Black & White  ·  Centru local")
        QShortcut(QKeySequence.StandardKey.Quit,self,activated=self.close)
        QShortcut(QKeySequence("Ctrl+1"),self,activated=lambda:self.tabs.setCurrentIndex(0))
        QShortcut(QKeySequence("Ctrl+2"),self,activated=lambda:self.tabs.setCurrentIndex(1))
        QShortcut(QKeySequence("Ctrl+3"),self,activated=lambda:self.tabs.setCurrentIndex(2))
        QShortcut(QKeySequence("Ctrl+4"),self,activated=lambda:self.tabs.setCurrentIndex(3))
        self.resize(772,502)
        self.setStyleSheet("""
            QTabWidget::pane {border:1px solid palette(mid);border-radius:5px}
            QTabBar::tab {padding:9px 16px}
            QTabBar::tab:selected {font-weight:bold;border-bottom:3px solid #289684}
            QPushButton {padding:3px 12px}
            QPushButton#primary:enabled {background:#146555;color:white;border:1px solid #187864;
                                          border-radius:5px;font-weight:bold}
            QPushButton#primary:hover {background:#0d5346}
            QPushButton#primary:focus {border:2px solid #d5aa4a}
            QLineEdit,QComboBox {min-height:29px}
        """)
        container = QWidget()
        self.setCentralWidget(container)
        page = QVBoxLayout(container)
        page.setContentsMargins(22,18,22,18)
        page.setSpacing(12)
        self.controls = QWidget()
        panel = QVBoxLayout(self.controls)
        panel.setContentsMargins(0,0,0,0)
        panel.setSpacing(14)
        title = QLabel("Black & White")
        font = title.font()
        font.setPointSize(21)
        font.setBold(True)
        title.setFont(font)
        self.profile = QComboBox()
        self.profile.setAccessibleName("Ediție")
        self.profile.addItem("Black & White 1.20","bw120")
        self.profile.addItem("Creature Isle","ci")
        self.profile.setCurrentIndex(self.profile.findData(edition))
        header = row(title,QLabel("Ediție"),self.profile)
        header.setStretch(0,1)
        panel.addLayout(header)
        self.archive = QLineEdit(str(archive))
        self.archive.setAccessibleName("Arhivă locală de referință")
        panel.addLayout(row(QLabel("Referințe"), self.archive,
                            button("Alege ZIP…",lambda:self.choose(self.archive,"Referințe","*.zip"))))
        self.tabs = QTabWidget()
        panel.addWidget(self.tabs)
        scene, progress = QWidget(), QWidget()
        self.tabs.addTab(scene,"Insule și moduri")
        self.tabs.addTab(progress,"Salvări")
        view = QVBoxLayout(scene)
        copies = QVBoxLayout(progress)
        for layout in (view,copies):
            layout.setContentsMargins(16,16,16,16)
            layout.setSpacing(12)
        self.map_name = note("")
        view.addWidget(self.map_name)
        self.mod = QLineEdit()
        self.mod.setAccessibleName("Mod de teren")
        self.mod.setPlaceholderText("Mod de teren opțional · director sau ZIP")
        self.mod.setClearButtonEnabled(True)
        view.addLayout(row(self.mod,button("Director…",self.choose_folder),
                           button("ZIP…",lambda:self.choose(self.mod,"Mod de teren","*.zip"))))
        self.viewer = button("Deschide insula",self.open_viewer,True)
        self.editor = button("Editor de pachete",lambda:self.launch("sdk",["editor"]))
        view.addLayout(row(self.viewer,self.editor))
        view.addWidget(note("În vizualizator, tastele 1 și 2 schimbă insula. Un clic pe teren arată "
                            "altitudinea. Editorul funcționează și fără arhiva de referință."))
        view.addStretch()
        copies.addWidget(note("Închide jocul. Alege fișierul Script_19.sav pentru salvarea rapidă sau "
                              "Script_20.sav pentru salvarea de la ieșire. Păstrează toate fișierele alături."))
        self.slot = QLineEdit()
        self.slot.setPlaceholderText("Fișier de salvare sau copie ZIP de verificat")
        self.slot.setAccessibleName("Salvare")
        copies.addLayout(row(self.slot,button("Alege salvarea…",lambda:self.choose(
            self.slot,"Salvare","Script_19.sav Script_20.sav *.zip"))))
        self.check = button("Verifică",lambda:self.slot_action("check"))
        self.backup = button("Creează copie ZIP…",lambda:self.slot_action("backup"),True)
        self.restore = button("Restaurează din ZIP…",lambda:self.slot_action("restore"))
        copies.addLayout(row(self.check,self.backup,self.restore))
        copies.addWidget(note("Restaurarea creează un director nou. Copia cuprinde doar slotul ales. "
                              "Păstrează separat profilul, registrul Wine și setările."))
        copies.addStretch()
        full = QWidget()
        self.tabs.addTab(full,"Profil complet")
        layout = QVBoxLayout(full)
        layout.setContentsMargins(16,16,16,16)
        layout.setSpacing(12)
        layout.addWidget(note("Închide jocul. Alege copia unui profil care conține Saved Games "
                              "și slotul 19 sau 20. Poți verifica și o arhivă .bwprofile."))
        self.tree = QLineEdit()
        self.tree.setAccessibleName("Copia profilului")
        self.tree.setPlaceholderText("Director de profil sau arhivă .bwprofile")
        layout.addLayout(row(self.tree,button("Director…",self.choose_profile),
                             button("Arhivă…",lambda:self.choose(self.tree,"Copie de profil","*.bwprofile"))))
        self.tree_check = button("Verifică",lambda:self.slot_action("check",True))
        self.tree_backup = button("Creează copie…",lambda:self.slot_action("backup",True),True)
        self.tree_restore = button("Restaurează copia…",lambda:self.slot_action("restore",True))
        self.tree_compare = button("Compară cu o copie…",lambda:self.slot_action("compare",True))
        self.tree_compare.setToolTip("Alege o arhivă .bwprofile ca reper. Ambele surse rămân intacte.")
        layout.addLayout(row(self.tree_check,self.tree_compare,self.tree_backup,self.tree_restore))
        layout.addWidget(note("Păstrează arhiva în spațiul tău privat. Conține toate fișierele din profil, "
                              "inclusiv date personale. Restaurarea creează un director nou. "
                              "Registrul Wine și fișierele externe se păstrează separat."))
        layout.addStretch()
        native = QWidget()
        self.tabs.addTab(native,"Sesiune nativă")
        play = QVBoxLayout(native)
        play.setContentsMargins(16,12,16,12)
        play.addWidget(note("Land 1 și Isle 01 sunt în lucru. Alege o lume pregătită sau creează una din "
                            "copiile tale. Poți folosi și directorul cu șase intrări împreună cu arhiva ZIP."))
        self.world = QLineEdit(str(data_home()/"world"))
        self.world.setAccessibleName("Lume sau intrări private")
        self.bw_versions = QComboBox()
        self.bw_versions.setAccessibleName("Replici Black & White")
        self.bw_versions.setPlaceholderText("Altă lume")
        self.bw_versions.setToolTip("Schimbă lumea pregătită pentru BW. Fiecare variantă are salvări proprii.")
        self.bw_versions.hide()
        self.bw_versions.activated.connect(self.select_bw_world)
        self.ci_versions = QComboBox()
        self.ci_versions.setAccessibleName("Lumi Creature Isle")
        self.ci_versions.setPlaceholderText("Altă lume CI")
        self.ci_versions.setToolTip("Schimbă numai directorul lumii. Fiecare variantă CI păstrează salvarea proprie.")
        self.ci_versions.hide()
        self.ci_versions.activated.connect(self.select_ci_world)
        self.world.textChanged.connect(self.match_bw_world)
        play.addLayout(row(QLabel("Lume"), self.world, self.bw_versions, self.ci_versions, button("Alege…", self.choose_world)))
        self.player = QComboBox()
        self.player.setAccessibleName("Profil de jucător")
        self.player.setEditable(True)
        self.player.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.player.addItems(["", *players()])
        self.player.lineEdit().setPlaceholderText("Implicit · scrie un nume pentru un profil separat")
        self.player.lineEdit().setClearButtonEnabled(True)
        # A prefix can be a new player. Popup completion also consumes the
        # first click on Play. The combo's own list remains available.
        self.player.setCompleter(None)
        self.create_world = button("Lume nouă…", self.setup_world)
        self.hand_view = button("Gesturile mâinii…", self.preview_hand)
        self.hand_view.setToolTip("Vezi 7 gesturi și 26 de piste de animație ale mâinii BW. La prima folosire alege directorul Data.")
        player_row = row(QLabel("Jucător"), self.player, self.hand_view, self.create_world)
        player_row.setStretch(1, 1)
        play.addLayout(player_row)
        self.play_mod = QLineEdit()
        self.play_mod.setAccessibleName("Mod activ în sesiunea nativă")
        self.play_mod.setPlaceholderText("Mod opțional · golește câmpul pentru jocul de bază")
        self.play_mod.setClearButtonEnabled(True)
        self.play_choose = button("Alege mod…", self.choose_play_mod)
        self.play_edit = button("Editează terenul…", self.edit_terrain)
        self.play_edit.setToolTip("Creează un mod nou sau editează o copie a celui ales. Necesită arhiva de referință.")
        play.addLayout(row(self.play_mod, self.play_choose, self.play_edit))
        self.timing = QCheckBox("Tabele de test CI")
        self.timing.setToolTip("La import, folosește ci.opening.tsv și ci.transition.tsv din directorul selectat.")
        self.display_time = QCheckBox("Ceas din joc CI")
        self.display_time.setToolTip("La import citește durata din ci.info.dat. Timpul vine din cadrele afișate.")
        self.timing.toggled.connect(lambda on: self.display_time.setChecked(False) if on else None)
        self.display_time.toggled.connect(lambda on: self.timing.setChecked(False) if on else None)
        self.near = QCheckBox("Materiale de aproape")
        self.bw_camera = QCheckBox("Cameră BW")
        self.bw_camera.setToolTip("La import, înregistrează timpul de zbor în salvări BW separate. Tasta C urmărește zborul.")
        self.near.setToolTip("Regenerează texturile locale din arhivă. Necesită NumPy și Pillow.")
        self.play_button = button("Pornește sesiunea", self.open_session, True)
        play.addLayout(row(self.bw_camera, self.display_time, self.timing, self.near, self.play_button))
        play.addWidget(note("Tab centrează un obiect. F5 salvează și F9 reia. Fiecare ediție și variantă de teren "
                            "își păstrează progresul separat."))
        play.addStretch()
        page.addWidget(self.controls,1)
        self.status = QPlainTextEdit()
        self.status.setAccessibleName("Rezultat")
        self.status.setReadOnly(True)
        self.status.setMaximumHeight(90)
        self.status.setMinimumHeight(72)
        page.addWidget(self.status)
        self.process = QProcess(self)
        self.process.setWorkingDirectory(str(ROOT))
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.error)
        self.profile.currentIndexChanged.connect(self.changed)
        self.changed()

    def changed(self):
        self.slot.clear()
        self.tree.clear()
        self.mod.clear()
        self.play_mod.clear()
        self.show_variants()
        self.hand_view.setEnabled(self.profile.currentData()=="bw120")
        island = "Isle 01" if self.profile.currentData()=="ci" else "Land 1"
        self.map_name.setText(f"{island}   ·   Teren 3D din arhiva locală. Campania se deschide separat prin Wine.")
        self.status.setPlainText(f"{self.profile.currentText()}   ·   Nicio salvare deschisă.\n"
                                 "Verificarea se face local. Doar tu alegi fișierele.")

    def choose(self,field,title,pattern):
        path,_ = QFileDialog.getOpenFileName(self,title,"",f"{title} ({pattern})")
        if path:
            field.setText(path)

    def choose_folder(self):
        path = QFileDialog.getExistingDirectory(self,"Mod de teren")
        if path:
            self.mod.setText(path)

    def choose_profile(self):
        path = QFileDialog.getExistingDirectory(self,"Director de profil")
        if path:
            self.tree.setText(path)

    def set_bw_worlds(self, paths):
        """Only list complete dialogue sets explicitly supplied by the launcher."""
        self.bw_versions.clear()
        for directory in paths:
            path = Path(directory).absolute()
            if not (path/"bw120.camera").is_file() or self.bw_versions.findData(str(path)) >= 0:
                continue
            speech = path/"audio"/"speech"
            order = [57,58] + [sample for _, sample in OPTIONAL_SPEECH]
            found = [i for i in order if (speech/f"7-{i}.wav").is_file()]
            if len(found)<2 or found != order[:len(found)]:
                continue
            label = f"BW · {len(found)} replici"
            if (path / "intro.ogv").is_file():
                label += " + film"
                if (path / "intro.bwfx").is_file():
                    label += " + efect"
                    if (path / "intro.bwhand").is_file():
                        label += " + mână"
            self.bw_versions.addItem(label, str(path))
            self.bw_versions.setItemData(self.bw_versions.count()-1, str(path), Qt.ItemDataRole.ToolTipRole)
        self.show_variants()
        self.match_bw_world(self.world.text())

    def show_variants(self):
        ci = self.profile.currentData()=="ci"
        use_ci = ci and self.ci_versions.count()>1
        self.ci_versions.setEnabled(ci)
        self.ci_versions.setVisible(use_ci)
        self.bw_versions.setEnabled(not ci)
        self.bw_versions.setVisible(not use_ci and self.bw_versions.count()>1)

    def set_ci_worlds(self, paths):
        """Only show explicit clocked CI worlds. The live client validates contents."""
        self.ci_versions.clear()
        inputs = ("ci.display.ms","ci.opening.tsv","ci.strength.tsv","ci.chl","ci.txt","ci.edt",
                  "ci.bwmesh","ci.lnd","20.sav")
        for directory in paths:
            path = Path(directory).absolute()
            if self.ci_versions.findData(str(path))>=0 or path.is_symlink():
                continue
            if any(not (path/name).is_file() or (path/name).is_symlink() for name in inputs):
                continue
            foundation = path/"ci.foundation"
            if foundation.is_symlink() or (foundation.exists() and not foundation.is_file()):
                continue
            label = "CI · Cu fundație" if foundation.is_file() else "CI · Fără fundație"
            if self.ci_versions.findText(label)>=0:
                label += " · " + path.name
            self.ci_versions.addItem(label,str(path))
            self.ci_versions.setItemData(self.ci_versions.count()-1,str(path),Qt.ItemDataRole.ToolTipRole)
        self.show_variants()
        self.match_bw_world(self.world.text())

    def match_bw_world(self, path):
        self.bw_versions.setCurrentIndex(self.bw_versions.findData(path))
        self.ci_versions.setCurrentIndex(self.ci_versions.findData(path))

    def select_ci_world(self, index):
        if 0<=index<self.ci_versions.count() and self.profile.currentData()=="ci":
            self.world.setText(self.ci_versions.itemData(index))
            self.status.setPlainText("Variantă Creature Isle cu salvări separate. Poți reveni oricând la lumea precedentă.")

    def select_bw_world(self, index):
        if index>=0 and self.profile.currentData()=="bw120":
            self.world.setText(self.bw_versions.itemData(index))
            self.status.setPlainText("Variantă BW cu salvări separate. Poți reveni oricând la lumea precedentă.")

    def choose_world(self):
        path = QFileDialog.getExistingDirectory(self,"Lume sau copii de lucru")
        if path:
            self.world.setText(path)

    def choose_play_mod(self):
        from . import landscape
        from .play_editor import FILE_ERRORS
        path,_ = QFileDialog.getOpenFileName(self,"Mod de teren","","Mod de teren (*.zip)")
        if path:
            try:
                landscape.resolve_session(self.profile.currentData(), [path])
            except FILE_ERRORS as error:
                reason = "Modul aparține altei ediții." if "unsupported profile" in str(error) else str(error)
                self.status.setPlainText(f"Eroare la alegerea modului. {reason}")
                return
            self.play_mod.setText(path)
            self.status.setPlainText("Mod selectat. Golește câmpul pentru a reveni la jocul de bază.")

    def edit_terrain(self):
        from .play_editor import FILE_ERRORS, TerrainEditor
        try:
            dialog = TerrainEditor(self, self.archive.text(), self.profile.currentData(), self.play_mod.text())
        except FILE_ERRORS as error:
            self.status.setPlainText(f"Verifică arhiva de referință și modul selectat. {error}")
            return
        if dialog.exec():
            self.play_mod.setText(str(dialog.export_path))
            self.status.setPlainText("Mod exportat și selectat. Pornește sesiunea pentru a vedea schimbările.\n"
                                     "Golește câmpul pentru a reveni la jocul de bază.")
        dialog.deleteLater()

    def setup_world(self):
        from .play_setup_dialog import WorldSetup
        dialog = WorldSetup(self)
        if dialog.exec():
            if dialog.reference.text().strip():
                self.archive.setText(dialog.reference.text())
            self.world.setText(str(dialog.output))
            # The new world already has its clock, camera and surfaces.
            for option in (self.timing, self.display_time, self.bw_camera, self.near):
                option.setChecked(False)
            message = "Lume creată pentru ambele ediții. Alege ediția și pornește sesiunea."
            if not dialog.reference.text().strip():
                message += " Pentru moduri, alege și arhiva ZIP."
            self.status.setPlainText(message + "\n" + str(dialog.output))
        dialog.deleteLater()

    def preview_hand(self):
        from .play_free_hand import FILE, preview_directory
        if self.profile.currentData() != "bw120":
            return
        dest = preview_directory() / FILE
        args = ["--preview"]
        if not dest.exists() and not dest.is_symlink():
            path = QFileDialog.getExistingDirectory(self,"Gesturi · Alege directorul Data din Black & White")
            if not path:
                return
            args.append(path)
        self.launch("sdk.play_free_hand", args)

    def open_session(self):
        if not self.world.text().strip():
            self.status.setPlainText("Alege întâi directorul cu datele locale.")
            return
        args = [self.world.text(), "--profile", self.profile.currentData()]
        name = self.player.currentText().strip()
        if name:
            try:
                player_slot(name)
            except ValueError as error:
                self.status.setPlainText(str(error))
                return
            if name.startswith("-"):
                args.append("--player=" + name)
            else:
                args.extend(["--player", name])
        if self.archive.text():
            args.extend(["--archive", self.archive.text()])
        if self.play_mod.text():
            args.extend(["--mod", self.play_mod.text()])
        if self.timing.isChecked():
            args.append("--ci-timing")
        if self.display_time.isChecked():
            args.append("--ci-display")
        if self.bw_camera.isChecked():
            args.append("--bw-camera")
        if self.near.isChecked():
            args.append("--near")
        self.launch("sdk.play_client", args)

    def open_viewer(self):
        client = ROOT/("Windows/session.exe" if os.name=="nt" else "Linux/session.x86_64")
        args = ["--archive",self.archive.text(),"--profile",self.profile.currentData(),"--client",str(client)]
        if self.mod.text():
            args.extend(["--mod",self.mod.text()])
        self.launch("sdk.landscape",args)

    def slot_action(self,action,whole=False):
        source = (self.tree if whole else self.slot).text()
        profile = self.profile.currentData()
        if whole and action=="backup" and source.lower().endswith(".bwprofile"):
            self.status.setPlainText("Pentru o copie nouă alege directorul profilului.")
            return
        if not whole and action=="backup" and source.lower().endswith(".zip"):
            self.status.setPlainText("Pentru o copie nouă alege fișierul Script_19.sav sau Script_20.sav.")
            return
        pattern = "Profil (*.bwprofile)" if whole else "Copie ZIP (*.zip)"
        if action=="restore" and not (whole and source.lower().endswith(".bwprofile")):
            source,_ = QFileDialog.getOpenFileName(self,"Copie de profil" if whole else "Copie a unui slot","",pattern)
            if not source:
                return
        if not source:
            self.status.setPlainText("Alege mai întâi o salvare.")
            return
        args = [action,profile,source,"--archive",self.archive.text()]
        if action=="compare":
            baseline,_ = QFileDialog.getOpenFileName(self,"Alege copia de referință","",pattern)
            if not baseline:
                return
            args.extend(["--against",baseline])
        elif action!="check":
            save = action=="backup"
            title = "Creează o arhivă privată" if save else "Numele directorului nou pentru restaurare"
            suffix = ".bwprofile" if whole else "-slot.zip"
            suggested = profile+suffix if save else f"{profile}-restaurat"
            output,_ = QFileDialog.getSaveFileName(self,title,str(Path.home()/suggested),
                                                    pattern if save else "Director nou (*)",
                                                    options=QFileDialog.Option.DontConfirmOverwrite)
            if not output:
                return
            args.extend(["-o",output])
        self.launch("sdk.profile" if whole else "sdk.slots",args)

    def launch(self,module,args):
        if self.process.state() != QProcess.ProcessState.NotRunning:
            return
        self.module = module
        self.controls.setEnabled(False)
        self.status.setPlainText("Verific fișierele…" if module in ("sdk.slots","sdk.profile") else
                                 "Aplicația se deschide separat. Închide fereastra ei pentru a reveni.")
        self.process.start(sys.executable,["-B","-Es","-X","utf8","-m",module,*args])

    def error(self,error):
        if error==QProcess.ProcessError.FailedToStart:
            self.status.setPlainText("Eroare la deschidere. "+self.process.errorString())
            self.controls.setEnabled(True)

    def finished(self,code,how):
        self.controls.setEnabled(True)
        if self.module == "sdk.play_client" and not code:
            chosen = unicodedata.normalize("NFC", self.player.currentText().strip())
            self.player.clear()
            self.player.addItems(["", *players()])
            self.player.setCurrentIndex(self.player.findText(chosen))
            if self.player.currentIndex() < 0:
                self.player.setEditText(chosen)
        stderr = bytes(self.process.readAllStandardError()).decode("utf-8","replace")
        output = bytes(self.process.readAllStandardOutput())
        if code or how != QProcess.ExitStatus.NormalExit:
            cause = (stderr.strip().splitlines() or ["Proces oprit."])[-1][:600]
            hint = "Verifică ediția și fișierele alese."
            if self.module == "sdk.play_free_hand":
                hint = "Verifică fișierele mâinii în directorul Data din BW 1.20 sau copia din atelier."
            for token, explanation in (
                ("close the game","Închide jocul și încearcă din nou."),
                ("File exists","Alege un nume care nu există încă."),
                ("different","Verifică dacă ediția și versiunea corespund copiei."),
                ("two distinct copies","Alege o altă copie ca reper."),
                ("damaged profile backup","Arhiva de profil este deteriorată. Păstrează originalul."),
                ("space left","Spațiu insuficient. Alege altă destinație."),
                ("missing [","Verifică ediția și dacă slotul conține toate fișierele."),
                ("choose a private location","Alege un director privat în afara profilului."),
            ):
                if token in cause:
                    hint = explanation
                    break
            self.status.setPlainText("Eroare. "+hint+"\n"+cause)
        elif self.module in ("sdk.slots","sdk.profile"):
            try:
                info = json.loads(output)
                if self.module=="sdk.profile" and "differences" in info:
                    diff=info["differences"]
                    if info["identical"]:
                        text="Profil identic cu arhiva de referință. Toate fișierele și directoarele coincid."
                    else:
                        text=(f"Profil diferit față de arhivă   ·   Lipsesc {len(diff['missing'])}"
                              f"   ·   Modificate {len(diff['changed'])}   ·   Noi {len(diff['added'])}")
                        for label,key in (("Lipsește","missing"),("Modificat","changed"),("Nou","added")):
                            text+="".join(f"\n{label}   ·   {path}" for path in diff[key])
                    text+="\nNu s-a scris nimic. Continuarea jocului rămâne de verificat."
                elif self.module=="sdk.profile":
                    names = ", ".join(info["slots"])
                    text = f"Profil   ·   {info['files']} fișiere   ·   Sloturi verificate {names}"
                    text += "\nAntete și scripturi compatibile. Starea lumii se verifică în joc."
                else:
                    text = (f"Slot {info['slot']}   ·   Pas {info['ticks']:,}   ·   {info['active_tasks']} sarcini"
                            f"   ·   {info['files']} fișiere").replace(",",".")
                    text += "\nScript compatibil. Starea lumii se verifică în joc."
                if "output" in info:
                    text += "\nCopie verificată în "+info["output"]
                self.status.setPlainText(text)
            except (ValueError,TypeError,KeyError):
                self.status.setPlainText("Eroare. Raportul primit nu confirmă rezultatul.")
        else:
            self.status.setPlainText("Fereastra s-a închis. Poți continua aici.")

    def closeEvent(self,event):
        if self.process.state()!=QProcess.ProcessState.NotRunning:
            self.status.setPlainText("Așteaptă verificarea sau închide întâi fereastra deschisă.")
            event.ignore()
        else:
            super().closeEvent(event)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path,default=DEFAULT)
    parser.add_argument("--profile",choices=("bw120","ci"),default="bw120")
    parser.add_argument("--native",action="store_true",help="open the native play tab")
    parser.add_argument("--world",type=Path,help="private play inputs")
    parser.add_argument("--bw-variant",type=Path,action="append",default=[],
                        help="also offer a prepared BW dialogue world in the native tab")
    parser.add_argument("--ci-variant",type=Path,action="append",default=[],
                        help="also offer a prepared CI world with its own clock in the native tab")
    args = parser.parse_args()
    app = QApplication([])
    center = Center(args.archive,args.profile)
    if args.world is not None:
        center.world.setText(str(args.world.absolute()))
    if args.bw_variant:
        center.set_bw_worlds(args.bw_variant)
    if args.ci_variant:
        center.set_ci_worlds(args.ci_variant)
    if args.native:
        center.tabs.setCurrentIndex(3)
    center.show()
    sys.exit(app.exec())


if __name__=="__main__":
    main()
