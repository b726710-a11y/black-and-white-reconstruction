"""Reproduce the portable editor verification using only a temporary source export."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from play import start
from tools.export_modkit import export


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify(scratch, kit, land):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", XDG_DATA_HOME=str(scratch/"data"),
               XDG_CONFIG_HOME=str(scratch/"settings"), PYTHONNOUSERSITE="1")
    env.pop("PYTHONPATH",None)

    def cli(*args):
        return subprocess.run([sys.executable,"-m","mods.cli","--landscapes",str(land),*args],
                              cwd=kit,env=env,timeout=10,check=True,stdout=subprocess.PIPE)

    evidence = json.loads((ROOT/"evidence/mod-workshop.json").read_text())
    for example in evidence["bw120"]:
        recipe = kit/"examples"/Path(example["recipe"]).name
        archive = scratch/recipe.with_suffix(".zip").name
        cli("pack",recipe,archive)
        require(hashlib.sha256(archive.read_bytes()).hexdigest()==example["zip_sha256"],
                "Unexpected changes to tested ZIP")
        checked = cli("check",archive)
        require(checked.stdout.decode().strip().endswith(example["zip_sha256"]),"Incorrect ZIP digest in CLI")
        cli("unpack",archive,scratch/recipe.name)
        require((scratch/recipe.name).read_bytes()==recipe.read_bytes(),"Changed recipe")
        print(example["map"],"verified")
    cli("new","delta",scratch/"starter.json")
    require((scratch/"starter.json").read_bytes()==(kit/"examples/portul-din-zori.json").read_bytes(),
            "Default map changed")
    subprocess.run([sys.executable, "-c", """
from pathlib import Path
import sys
from mods.editor import Editor,load,W,LOCAL,LANDS
from mods import package
if LOCAL or len(LANDS)!=12:
    raise RuntimeError("Unexpected portable build")
app = W.QApplication([])
ui = Editor(lambda name: load(name,Path(sys.argv[1])))
ui.show()
app.processEvents()
if ui.play_button.isVisible():
    raise RuntimeError("Workstation-only action")
for name in LANDS:
    if not ui.open_project(land=name):
        raise RuntimeError(ui.message.text())
    app.processEvents()
    if not ui.export_button.isEnabled() or package.unbundle(package.bundle(ui.project,ui.grid))!=ui.project:
        raise RuntimeError(name)
for path in sorted(Path("examples").glob("*.json")):
    ui.example(path.name)
    if ui.path or ui.project!=package.read(path) or not ui.export_button.isEnabled():
        raise RuntimeError(path)
ui.close()
print("Portable editor verified on twelve local terrains and templates")
""",str(land)],cwd=kit,env=env,timeout=24,check=True)


def main():
    with tempfile.TemporaryDirectory(prefix="eden-community-",dir=os.environ["XDG_RUNTIME_DIR"]) as tmp:
        folder = Path(tmp)
        kit = folder/"kit"
        export(kit)
        with (folder/"mount.log").open("wb") as stream, start.mounted("ci",folder,stream) as view:
            verify(folder,kit,view/"game")
    require(not folder.exists(),"Temporary session remains")


if __name__=="__main__":
    main()
