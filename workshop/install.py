#!/usr/bin/python3
"""Install the local KDE launcher for this source tree."""
import os
from pathlib import Path
import subprocess
import tempfile


def install():
    folder = Path(__file__).resolve().parent
    destination = Path.home() / ".local/share/applications/black-and-white-atelier.desktop"
    destination.parent.mkdir(exist_ok=True, parents=True)
    if destination.is_symlink() or (destination.exists() and
            "X-Atelier-CHL=true" not in destination.read_text().splitlines()):
        raise RuntimeError("Există deja un alt lansator cu acest nume.")
    if any(c in str(folder) for c in '"$%`\\\r\n'):
        raise ValueError("Calea nu poate fi folosită direct în lansator.")
    content = f"""[Desktop Entry]
Type=Application
Name=black and white • Atelier CHL
GenericName=Editor de scripturi
Comment=Editare, compilare și inspecție locală pentru scripturi proprii CHL 7 și 8
Exec=/usr/bin/python3 "{folder}/atelier.py"
Icon={folder}/atelier.svg
Terminal=false
StartupNotify=true
Categories=Development;IDE;
Keywords=ASM;CHL;Atelier;Creature Isle;
X-Atelier-CHL=true
"""
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        path = Path(temp) / destination.name
        path.write_text(content, encoding="utf-8")
        path.chmod(0o644)
        subprocess.run(["desktop-file-validate", path], check=True, timeout=5)
        os.replace(path, destination)
    print(destination)


if __name__ == "__main__":
    install()
