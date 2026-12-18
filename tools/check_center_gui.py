"""Send events only to a test instance of the Center inside a trusted extracted kit."""
import argparse
import json
from pathlib import Path
import platform
import sys
import tempfile
import time

from PySide6.QtCore import QProcess, QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QLineEdit


def require(ok, message):
    if not ok:
        raise ValueError(message)


def wait_until(predicate):
    deadline=time.monotonic()+15
    while not predicate():
        require(time.monotonic()<deadline, "widget or process did not finish")
        QTest.qWait(20)


def tree(folder):
    return {p.relative_to(folder):None if p.is_dir() else p.read_bytes() for p in folder.rglob("*")}


def check(kit, work):
    sys.path.insert(0,str(kit))
    from sdk import center
    import check_recovery
    require(center.ROOT==kit and Path(check_recovery.__file__).resolve().parent==kit,
            "test must run against the requested kit")
    backend=QApplication.platformName()
    if sys.platform=="win32":
        require(backend=="windows","native Qt platform required")
    engine = kit/("Windows/chl-engine.exe" if sys.platform=="win32" else "Linux/chl-engine")
    require(engine.is_file(),"missing native reader")
    ui=center.Center(work/"no-input.zip")
    ui.show()
    QTest.qWait(120)

    def tab(index):
        bar=ui.tabs.tabBar()
        QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(index).center())
        require(ui.tabs.currentIndex()==index,"tab did not open")

    def click(widget,output=None,fail=False):
        require(widget.isVisible() and widget.isEnabled(),"control unavailable")
        selected=[]
        if output:
            def choose():
                dialog=QApplication.activeModalWidget()
                if not isinstance(dialog,QFileDialog):
                    return
                field=dialog.findChild(QLineEdit,"fileNameEdit")
                if not field:
                    dialog.reject()
                    return
                field.setText(str(output))
                selected.append(output)
                QTest.keyClick(field,Qt.Key_Return)

            QTimer.singleShot(150,choose)
        QTest.mouseClick(widget,Qt.LeftButton)
        if output:
            require(selected==[output],"file dialog failed")
        wait_until(lambda:ui.controls.isEnabled() and ui.process.state()==QProcess.NotRunning)
        message=ui.status.toPlainText()
        if fail:
            require(message.startswith("Eroare.") and ui.process.exitCode()!=0, "expected refusal")
        else:
            require(message.startswith(("Profil ","Slot ")) and ui.process.exitCode()==0, message[:250])

    results=[]
    for index,name in enumerate(("bw120","ci")):
        check_recovery.check(kit,engine,work,name)
        ui.profile.setFocus()
        QTest.keyClick(ui.profile, Qt.Key_End if index else Qt.Key_Home)
        require(ui.profile.currentData()==name and not ui.tree.text() and not ui.slot.text(),
                "profile isolation")
        source=work/name
        before=tree(source)
        ui.archive.setText(str(work/(name+".zip")))
        tab(1)
        ui.slot.setText(str(source/"Saved Games"/"20"/"Script_20.sav"))
        click(ui.check)
        tab(2)
        ui.tree.setText(str(source))
        click(ui.tree_check)
        archive=work/(name+" copie.bwprofile")
        click(ui.tree_backup,archive)
        require(archive.is_file(),"missing backup")
        ui.tree.setText(str(archive))
        restored=work/(name+" revenire")
        click(ui.tree_restore,restored)
        require(tree(restored)==before,"restored directory differs")
        ui.tree.setText(str(restored))
        click(ui.tree_compare,archive)
        require("Profil identic" in ui.status.toPlainText(),"restored profile comparison failed")
        missing=restored/"Saved Games"/"20"/"20.sav"
        data=missing.read_bytes()
        missing.unlink()
        extra=restored/"Modificări.txt"
        extra.write_text("test")
        changed=tree(restored)
        click(ui.tree_compare,archive)
        require("Profil diferit" in ui.status.toPlainText() and
                "Saved Games/20/20.sav" in ui.status.toPlainText() and
                extra.name in ui.status.toPlainText() and tree(restored)==changed,
                "comparison missed a difference or changed a file")
        extra.unlink()
        missing.write_bytes(data)
        damaged=work/(name+" invalid.bwprofile")
        damaged.write_bytes(archive.read_bytes()[:-1])
        click(ui.tree_compare,damaged,fail=True)
        ui.tree.setText(str(damaged))
        invalid=work/(name+" refuzat")
        click(ui.tree_restore,invalid,fail=True)
        require(not invalid.exists() and tree(source)==tree(restored)==before, "unsafe failed restore")
        tab(0)
        own=ui.grab().toImage()
        require(not own.isNull() and own.width()>400 and own.height()>250,"missing widget frame")
        results.append(dict(profile=name,slot=True,backup=True,restore=True,compare=True,invalid_refused=True,
                            frame=[own.width(),own.height()]))
    ui.raise_()
    ui.activateWindow()
    ui.tabs.setFocus()
    require(QTest.qWaitForWindowActive(ui,2000), "center needs keyboard focus after closing the file dialog")
    QTest.keyClick(ui.tabs, Qt.Key_4, Qt.ControlModifier)
    QTest.qWait(80)
    require(ui.tabs.currentIndex()==3 and ui.bw_camera.isVisible() and not ui.bw_camera.isChecked(),
            "native launch tab or camera import option unavailable")
    ui.bw_camera.setFocus()
    QTest.keyClick(ui.bw_camera, Qt.Key_Space)
    ui.timing.click()
    ui.display_time.click()
    require(ui.bw_camera.isChecked() and ui.display_time.isChecked() and not ui.timing.isChecked(),
            "the independent BW clock changed the CI clock")
    tab(0)
    tab(3)
    require(ui.bw_camera.isChecked() and ui.play_button.isEnabled() and ui.play_edit.isEnabled(),
            "returning to play lost the import option or blocked the editor")
    require(not ui.bw_versions.isVisible(), "unexpected world selector without prepared alternatives")
    choices=[]
    for n in (2,3,4,5,6,7,12,12):
        film=len(choices)==7
        world=work/f"Local BW {n}{' + film' if film else ''}"
        speech=world/"audio"/"speech"
        speech.mkdir(parents=True)
        (world/"bw120.camera").touch()
        if film:
            (world/"intro.ogv").touch()
        for cue in [57,58,60,59,63,61,62,64,65,66,67,68][:n]:
            (speech/f"7-{cue}.wav").touch()
        choices.append(world)
    ui.world.setText(str(choices[0]))
    incomplete=work/"Gap"
    (incomplete/"audio"/"speech").mkdir(parents=True)
    (incomplete/"bw120.camera").touch()
    for i in (57,58,60,59,61):
        (incomplete/"audio"/"speech"/f"7-{i}.wav").touch()
    ui.set_bw_worlds([*choices,choices[0],work/"absent",incomplete])
    require(ui.bw_versions.isVisible() and not ui.bw_versions.isEnabled() and
            ui.bw_versions.count()==8, "CI exposed the BW dialogue controls or invalid worlds")
    ui.profile.setCurrentIndex(0)
    ui.player.setEditText("An")
    ui.play_mod.setText("test.zip")
    ui.bw_versions.setFocus()
    QTest.keyClick(ui.bw_versions,Qt.Key_End)
    require(ui.bw_versions.currentText()=="BW · 12 replici + film" and
            ui.world.text()==str(choices[-1]) and ui.player.currentText()=="An" and
            ui.play_mod.text()=="test.zip", "BW selection lost the player or mod")
    QTest.keyClick(ui.bw_versions, Qt.Key_Up)
    require(ui.bw_versions.currentText()=="BW · 12 replici" and ui.world.text()==str(choices[-2]),
            "cannot return to dialogue without film")
    ui.world.setText(str(work/"manual"))
    require(ui.bw_versions.currentIndex()==-1, "manual selection kept the previous voice label")
    QTest.keyClick(ui.bw_versions,Qt.Key_Home)
    require(ui.world.text()==str(choices[0]), "cannot return to the original BW world")
    for path in (choices[0],choices[-1]):
        for part in ("ci.display.ms","ci.opening.tsv","ci.strength.tsv","ci.chl","ci.txt",
                     "ci.edt","ci.bwmesh","ci.lnd","20.sav"):
            (path/part).touch()
    (choices[-1]/"ci.foundation").touch()
    ui.set_ci_worlds([choices[0],choices[-1],incomplete,choices[-1]])
    require(not ui.ci_versions.isVisible() and ui.bw_versions.isVisible(),"CI selector appeared in BW")
    ui.profile.setCurrentIndex(1)
    require(ui.ci_versions.isVisible() and ui.ci_versions.isEnabled() and ui.ci_versions.count()==2
            and ui.ci_versions.currentIndex()==0 and not ui.bw_versions.isVisible() and
            not ui.hand_view.isEnabled(), "CI cannot choose a prepared foundation")
    ui.play_mod.setText("test-ci.zip")
    ui.ci_versions.setFocus()
    QTest.keyClick(ui.ci_versions,Qt.Key_End)
    require(ui.ci_versions.currentText()=="CI · Cu fundație" and ui.world.text()==str(choices[-1])
            and ui.player.currentText()=="An" and ui.play_mod.text()=="test-ci.zip", "CI selection lost a setting")
    ui.world.setText(str(work/"manual-ci"))
    require(ui.ci_versions.currentIndex()==-1, "manual selection kept a CI label")
    QTest.keyClick(ui.ci_versions,Qt.Key_Home)
    require(ui.world.text()==str(choices[0]),"cannot return to the original CI world")
    ui.profile.setCurrentIndex(0)
    require(ui.bw_versions.isVisible() and ui.bw_versions.currentIndex()==0 and
            ui.hand_view.isEnabled() and not ui.ci_versions.isVisible(),"switching back lost the BW controls")
    ui.close()
    require(not ui.isVisible(),"center did not close")
    return dict(system=platform.system(),backend=backend,automated=True,human=False,
                dialogs="Qt",editions=results, independent_camera_clocks=True, bw_variants=8)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit",type=Path)
    args=parser.parse_args()
    QApplication.setAttribute(Qt.AA_DontUseNativeDialogs)
    app=QApplication([])
    with tempfile.TemporaryDirectory(prefix="Centru încercare ") as work:
        print(json.dumps(check(args.kit.resolve(),Path(work))))
