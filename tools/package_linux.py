"""Package only explicitly reviewed editor sources, scenarios and the original native game."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mods import package
from tools.export_modkit import export, git


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def native(dest, expected):
    binary = (ROOT/"build/island/insula").read_bytes()
    if digest(binary)!=expected:
        raise ValueError("Recheck this native build before packaging it.")
    contents = {"insula":binary}
    for name in ("editor.py","insula.svg","README.md"):
        contents[name] = git("show","HEAD:island/"+name)
    for name in ("acasa","ploaie","samanta","seceta"):
        file = name+".livada"
        contents["provocari/"+file] = git("show","HEAD:examples/insula/"+file)
    prefix = "Insula-izvoarelor-"+json.loads(git("show","HEAD:STATUS.json"))["native_demo"]["version"]
    with (dest/(prefix+"-linux-x86_64.tar.gz")).open("xb") as target:
        with gzip.GzipFile(filename="",fileobj=target,mode="wb",mtime=0) as compressed:
            with tarfile.open(fileobj=compressed,mode="w") as archive:
                for name,raw in contents.items():
                    if any(term in raw for term in (bytes(Path.home()),b"/mnt/",b"PRIVATE KEY")):
                        raise ValueError("Review native file "+name)
                    entry = tarfile.TarInfo(prefix+"/"+name)
                    entry.mode = 0o755 if name=="insula" else 0o644
                    entry.size = len(raw)
                    archive.addfile(entry,io.BytesIO(raw))


def build(dest):
    if git("status","--porcelain","--untracked-files=no"):
        raise ValueError("Commit or review pending changes first.")
    status = json.loads(git("show","HEAD:STATUS.json"))
    evidence = json.loads(git("show","HEAD:evidence/mod-workshop.json"))
    demo = json.loads(git("show","HEAD:evidence/island.json"))
    dest.mkdir(mode=0o700)
    native(dest,demo["binary_sha256"])
    with tempfile.TemporaryDirectory() as work:
        kit = Path(work)/"kit"
        export(kit)
        name = "Atelier-harti-"+status["map_editor"]["version"]
        with zipfile.ZipFile(dest/(name+".zip"),"x") as archive:
            for path in sorted(kit.rglob("*")):
                if path.is_file():
                    entry = zipfile.ZipInfo(name+"/"+path.relative_to(kit).as_posix())
                    entry.external_attr = 0o100644 << 16
                    archive.writestr(entry,path.read_bytes())
        recipes = {p.name for p in (kit/"examples").glob("*.json")}
        for row in evidence["bw120"]:
            file = Path(row["recipe"]).name
            recipes.remove(file)
            recipe = kit/"examples"/file
            project = package.read(recipe)
            raw = package.bundle(project)
            if digest(raw)!=row["zip_sha256"] or project.land!=row["land"]:
                raise ValueError("Recheck the map in game before packaging "+file)
            group = "Necesita-teren-Creature-Isle" if project.land.startswith("ci-") else "Baza"
            target = dest/"Harti-Skirmish"/group
            target.mkdir(parents=True,exist_ok=True)
            package.write(target/(recipe.stem+".zip"),raw)
        if recipes:
            raise ValueError("Untested recipes in this release.")
    (dest/"CITESTE.md").write_bytes(git("show","HEAD:docs/PREDARE-LINUX.md"))
    (dest/"VERSIUNI.txt").write_text(
        "Black and White · "+git("rev-parse","HEAD").decode("ascii")+
        "Atelier de hărți · "+status["map_editor"]["standalone_revision"]+"\n")
    entries = [f"{digest(p.read_bytes())}  {p.relative_to(dest)}\n"
               for p in sorted(dest.rglob("*")) if p.is_file()]
    (dest/"SHA256SUMS").write_text("".join(entries))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    build(parser.parse_args().directory)
