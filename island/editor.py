"""Small offline editor for the native orchard game's data-only challenges."""
import argparse
import hashlib
import os
from pathlib import Path
import sys
import tempfile

from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

HERE = Path(__file__).resolve().parent
APP = HERE/"insula"
if not APP.is_file():
    APP = HERE.parent/"build/island/insula"

SAMPLES = {
    "Livada de acasă": (10, 4, 5, 6, 1, 1),
    "Ploaie de vară": (6, 6, 3, 3, 2, 3),
    "Secetă pe coastă": (4, 5, 8, 4, 3, 1),
    "O singură sămânță": (2, 1, 2, 3, 2, 1),
}
FIELDS = [
    ("Rezervor", 2, 30, " apă"), ("Obiectiv", 1, 6, " coșuri"),
    ("Creșterea pomului", 1, 60, " s"), ("Interval la moară", 1, 60, " s"),
    ("Cost pe udare", 1, 30, " apă"), ("Apă adăugată", 1, 30, " apă"),
]


def encode(values):
    if (len(values)!=6 or any(type(v) is not int or v<lo or v>hi
                              for v,(_,lo,hi,_) in zip(values,FIELDS))
            or max(values[-2:])>values[0]):
        raise ValueError("Costul udării și alimentarea trebuie să încapă în rezervor.")
    return ("LIVADA1 "+" ".join(map(str,values))+"\n").encode("ascii")


def load(path):
    if path.suffix!=".livada" or path.is_symlink() or not path.is_file():
        raise ValueError("Alege un fișier obișnuit cu extensia .livada.")
    with path.open("rb") as stream:
        raw = stream.read(65)
    try:
        values = tuple(int(s) for s in raw.split()[1:])
        if raw==encode(values):
            return values
    except ValueError:
        pass
    raise ValueError("Provocarea are un format invalid.")


def write(path, data, replace=False):
    if path.suffix!=".livada" or path.is_symlink():
        raise ValueError("Salvează într-un fișier .livada obișnuit.")
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        stage=Path(tmp)/"challenge.livada"
        stage.write_bytes(data)
        stage.chmod(0o600)
        if replace:
            os.replace(stage,path)
        else:
            os.link(stage,path)


def label(text,style=""):
    w=W.QLabel(text)
    w.setTextFormat(C.Qt.PlainText)
    w.setObjectName(style)
    return w


class Preview(W.QWidget):
    def __init__(self):
        super().__init__()
        self.values=SAMPLES["Livada de acasă"]
        self.setFixedHeight(144)
        self.setAccessibleName("Previzualizare pentru primele udări")

    def paintEvent(self,event):
        p=G.QPainter(self)
        p.setRenderHint(G.QPainter.Antialiasing)
        p.setPen(C.Qt.NoPen)
        def fill(color):
            p.setBrush(G.QColor(color))
        def disk(x,y,r,color):
            fill(color)
            p.drawEllipse(C.QPointF(x,y),r,r)
        try:
            capacity,goal,grow,interval,cost,refill=self.values
            w=self.width()
            fill("#153f42")
            p.drawRoundedRect(self.rect(),16,16)
            disk(w-65,44,26,"#ffca73")
            p.setClipRect(0,0,w,109)
            for x,y,r,color in ((w*.9,241,185,"#386959"),(w*.58,291,233,"#5a895e"),
                                (w*.12,332,269,"#74a669")):
                disk(x,y,r,color)
            p.setClipping(False)
            for i in range(6):
                x=(w-82)*(i+.5)/6
                full=i<goal
                active=full and (i+1)*cost<=capacity
                p.fillRect(C.QRectF(x-2,56,5,39),G.QColor("#fad299" if full else "#578375"))
                disk(x,52,22,"#95c578" if full else "#39665d")
                disk(x+11,59,15,"#75a95d" if full else "#39665d")
                if full:
                    for a,b in [(-8,-2),(8,-7),(3,10)]:
                        disk(x+a,52+b,5,"#f67750" if active else "#fcdfa2")
                disk(x,96,5,"#78ede3" if active else "#406956")
            p.setPen(G.QColor("#fcf2d5"))
            able=min(goal,capacity//cost)
            p.drawText(C.QRectF(0,111,w,27),C.Qt.AlignCenter,
                       f"Udări posibile imediat   {able} / {goal}     ·     Prima recoltă în {grow} s")
        finally:
            p.end()


class Editor(W.QWidget):
    def __init__(self, storage=None):
        super().__init__()
        self.storage=storage or Path(os.environ.get("XDG_DATA_HOME",Path.home()/".local/share"))/"black-and-white/insula/provocari"
        self.setWindowTitle("Atelier de livezi")
        self.setWindowIcon(G.QIcon(str(HERE/"insula.svg")))
        self.setStyleSheet("""
            QWidget { color:#154043; font-size:15px; }
            QWidget#page { background:#faf8ef; }
            QLabel#title { font-size:26px; font-weight:700; }
            QLabel#section { color:#47796f; font-size:13px; font-weight:bold; }
            QLabel#status { font-size:14px; color:#336b5f; }
            QPushButton, QSpinBox, QComboBox { background:#fffef9; border:1px solid #c9d6cb;
              border-radius:7px; padding:8px; }
            QPushButton { padding:9px 14px; font-weight:600; }
            QPushButton:hover { background:#e1eee0; }
            QPushButton#play { color:#fff9e6; background:#126351; }
            QPushButton#play:hover { background:#227d66; }
            QPushButton#play:disabled, QPushButton:disabled { background:#eeeae2; color:#9b978f; }
        """)
        self.setObjectName("page")
        self.resize(690,545)
        root=W.QVBoxLayout(self)
        root.setContentsMargins(25,21,25,21)
        root.setSpacing(12)
        top=W.QHBoxLayout()
        top.addWidget(label("Atelier de livezi","title"))
        top.addStretch()
        self.samples=W.QComboBox()
        self.samples.setAccessibleName("Modele de provocări")
        self.samples.addItems(SAMPLES)
        self.samples.addItem("Personalizat")
        self.samples.model().item(len(SAMPLES)).setEnabled(False)
        self.samples.activated.connect(self.sample)
        top.addWidget(self.samples)
        root.addLayout(top)
        self.preview=Preview()
        root.addWidget(self.preview)
        root.addWidget(label("REGULILE RUNDEI","section"))
        form=W.QGridLayout()
        form.setHorizontalSpacing(12)
        self.controls=[]
        for i,(name,lo,hi,suffix) in enumerate(FIELDS):
            w=W.QSpinBox()
            w.setRange(lo,hi)
            w.setSuffix(suffix)
            w.setMinimumWidth(102)
            w.setAccessibleName(name)
            w.setKeyboardTracking(False)
            w.valueChanged.connect(self.update_preview)
            self.controls.append(w)
            form.addWidget(label(name),i//2,3*(i%2))
            form.addWidget(w,i//2,3*(i%2)+1)
        form.setColumnStretch(0,1)
        form.setColumnStretch(3,1)
        form.setColumnMinimumWidth(2,10)
        root.addLayout(form)
        self.status=label("","status")
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(42)
        root.addWidget(self.status)
        actions=W.QHBoxLayout()
        self.open_btn=W.QPushButton("Deschide")
        self.save_btn=W.QPushButton("Salvează")
        self.play_btn=W.QPushButton("▶   Joacă în 3D")
        self.play_btn.setObjectName("play")
        for w,fn,key in ((self.open_btn,self.open,"Ctrl+O"),(self.save_btn,self.save,"Ctrl+S"),
                         (self.play_btn,self.play,"F5")):
            w.clicked.connect(fn)
            w.setToolTip(key)
            G.QShortcut(G.QKeySequence(key),self).activated.connect(
                lambda button=w: self.shortcut(button))
        G.QShortcut(G.QKeySequence("Ctrl+Q"),self).activated.connect(self.close)
        actions.addWidget(self.open_btn)
        actions.addWidget(self.save_btn)
        actions.addStretch()
        actions.addWidget(self.play_btn)
        root.addLayout(actions)
        self.apply_values(next(iter(SAMPLES.values())))

    def finish_edits(self):
        field=self.focusWidget()
        if isinstance(field,W.QSpinBox) and field in self.controls:
            field.interpretText()

    def shortcut(self,button):
        # Re-evaluate the current input before looking at button.enabled.
        self.finish_edits()
        button.click()

    def values(self):
        return tuple(w.value() for w in self.controls)

    def apply_values(self,values):
        encode(values)
        for w,value in zip(self.controls,values):
            with C.QSignalBlocker(w):
                w.setValue(value)
        self.saved=values
        self.update_preview()

    def update_preview(self):
        values=self.values()
        self.controls[1].setSuffix(" coș" if values[1]==1 else " coșuri")
        self.samples.setCurrentIndex(next((i for i,v in enumerate(SAMPLES.values()) if v==values),len(SAMPLES)))
        self.preview.values=values
        self.preview.update()
        self.setWindowTitle("Atelier de livezi"+(" *" if values!=self.saved else ""))
        try:
            encode(values)
            self.status.setText("Salvează provocarea pentru alți jucători sau începe o rundă. Fiecare set de reguli are propriile salvări.")
            ok=True
        except ValueError as exc:
            self.status.setText(str(exc))
            ok=False
        self.save_btn.setEnabled(ok)
        self.play_btn.setEnabled(ok)

    def confirm(self):
        self.finish_edits()
        if self.values()==self.saved:
            return True
        q=W.QMessageBox
        reply=q.question(self,"Provocare modificată","Salvezi regulile înainte de a continua?",
                         q.Save|q.Discard|q.Cancel,q.Save)
        return reply==q.Discard or (reply==q.Save and self.save())

    def sample(self,index):
        if 0<=index<len(SAMPLES) and self.confirm():
            self.apply_values(tuple(SAMPLES.values())[index])
        else:
            self.update_preview()

    def closeEvent(self,event):
        if not self.confirm():
            event.ignore()

    def open(self):
        path,_=W.QFileDialog.getOpenFileName(self,"Deschide provocarea",str(self.storage),"Provocări (*.livada)")
        if path:
            try:
                values=load(Path(path))
                if self.confirm():
                    self.apply_values(values)
            except (OSError,ValueError) as exc:
                self.status.setText(str(exc))

    def save(self):
        try:
            data=encode(self.values())
            self.storage.mkdir(mode=0o700,parents=True,exist_ok=True)
            out,_=W.QFileDialog.getSaveFileName(self,"Salvează provocarea",str(self.storage/"livada.livada"),
                       "Provocări (*.livada)",options=W.QFileDialog.DontConfirmOverwrite)
            if not out:
                return False
            path=Path(out)
            if not path.suffix:
                path=path.with_suffix(".livada")
            replace=path.exists()
            q=W.QMessageBox
            if replace and q.question(self,"Salvează",f"Înlocuiești {path.name}?",q.Yes|q.No,q.No)!=q.Yes:
                return False
            write(path,data,replace)
            self.saved=self.values()
            self.update_preview()
            self.status.setText(f"Am salvat provocarea în {path}")
            return True
        except (OSError,ValueError) as exc:
            self.status.setText(str(exc))
            return False

    def play(self):
        try:
            data=encode(self.values())
            snapshot=self.storage/"runde"/(hashlib.sha256(data).hexdigest()+".livada")
            snapshot.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            write(snapshot,data,True)
            ok,_=C.QProcess.startDetached(str(APP),["--livada",str(snapshot)])
            self.status.setText("Am pornit Insula izvoarelor." if ok else "Nu pot porni jocul. Verifică instalarea.")
        except (OSError,ValueError) as exc:
            self.status.setText(str(exc))


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("challenge",nargs="?",type=Path)
    args=parser.parse_args()
    app=W.QApplication([sys.argv[0]])
    editor=Editor()
    if args.challenge:
        try:
            editor.apply_values(load(args.challenge))
        except (OSError,ValueError) as exc:
            editor.status.setText(str(exc))
    editor.show()
    return app.exec()


if __name__=="__main__":
    sys.exit(main())
