"""Install the private workstation editor without touching the campaign entries."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MARK = "X-Eden-Workshop=true"


def install(home):
    if any(c in str(ROOT) for c in '"$%' + chr(96) + '\\\r\n'):
        raise ValueError("Cale incompatibilă cu un lansator KDE.")
    text = f"""[Desktop Entry]
Type=Application
Name=Atelier de hărți
GenericName=Editor de hărți Skirmish
Comment=Creează, testează și distribuie hărți pentru Black & White 1.20
Exec=/usr/bin/python3 -I "{ROOT}/mods/launch.py"
Icon={ROOT}/mods/atelier.svg
Terminal=false
StartupNotify=false
Categories=Game;StrategyGame;
Keywords=Black;White;Eden;Skirmish;mods;maps;
{MARK}
"""
    files = {home/"Desktop/Atelier de hărți.desktop": 0o700,
             home/".local/share/applications/eden-workshop.desktop": 0o644}
    for path in files:
        if path.is_symlink() or (path.exists() and MARK not in path.read_text().splitlines()):
            raise ValueError(f"Există o altă scurtătură la {path}.")
    for path, mode in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            stage = Path(tmp)/path.name
            stage.write_text(text)
            stage.chmod(mode)
            subprocess.run(["desktop-file-validate", stage], check=True, timeout=5)
            os.replace(stage, path)
    return list(files)


if __name__ == "__main__":
    for shortcut in install(Path.home()):
        print(shortcut)
