"""Produce a fresh, reviewed source tree from tracked objects at HEAD."""
import argparse
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MODULES = ("__init__.py", "atelier.svg", "atelier.qss", "model.py", "compiler.py", "package.py",
           "terrain.py", "canvas.py", "cli.py", "editor.py", "launch.py", "test_core.py", "test_editor.py")
PUBLIC = ("README.md", "AGENTS.md", "CONTRIBUTING.md", "STATUS.json", ".gitignore", "requirements.txt",
          ".github/workflows/linux.yml","docs/ANTI-REGRESSION.md",
          "docs/BIBLIA.md", "docs/NEXT-SESSION.md", "examples/portul-din-zori.json",
          "examples/golful-de-chihlimbar.json",
          "examples/creasta-de-jad.json",
          "examples/insula-norilor.json",
          "examples/valea-salciilor.json",
          "examples/rasarit-la-golf.json",
          "examples/stancile-reci.json",
          "examples/campia-cu-izvoare.json",
          "examples/laguna-de-corali.json",
          "examples/arcul-de-piatra.json",
          "examples/reciful-verde.json",
          "examples/insula-mare.json",
          )


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT,timeout=10)


def export(target):
    revision = git("rev-parse","HEAD").decode("ascii").strip()
    files = {f"mods/{name}":f"mods/{name}" for name in MODULES}
    files.update({name:f"community/{name}" for name in PUBLIC})
    texts = {}
    for dest, name in files.items():
        entry = git("ls-tree",revision,"--",name)
        if not entry.startswith(b"100644 blob "):
            raise ValueError(f"Only tracked text files are permitted. Check {name}")
        data = git("show",f"{revision}:{name}")
        text = data.decode("utf-8")
        if len(data)>128*1024 or any(t in text for t in ("\x00",str(Path.home()),"/mnt/","PRIVATE KEY")):
            raise ValueError(f"Review public file {name}")
        texts[dest] = data
    target.mkdir(mode=0o700)
    for name,data in texts.items():
        file = target/name
        file.parent.mkdir(parents=True,exist_ok=True)
        with file.open("xb") as out:
            out.write(data)
    print(revision, len(files), target)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target",type=Path)
    export(parser.parse_args().target)
