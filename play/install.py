#!/usr/bin/python3
"""Install the two private launchers from the permanent project directory."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from play.start import NAMES


MARKER = "X-Eden-Wine=true"


def install(home):
    if any(c in str(HERE) for c in '"$%' + chr(96) + '\\\r\n'):
        raise ValueError("Cale incompatibilă cu un lansator KDE.")
    outputs = {}
    for profile, name in NAMES.items():
        entry = f"""[Desktop Entry]
Type=Application
Name={name}
GenericName=Joc local pe Fedora
Comment=Pornește {name} offline, cu salvările tale de pe Fedora
Exec=/usr/bin/python3 -I "{HERE}/start.py" {profile} --desktop
Icon={HERE}/{profile}.svg
Terminal=false
StartupNotify=false
Categories=Game;StrategyGame;
Keywords=Black;White;Creature;Isle;Eden;
{MARKER}
"""
        desktop = "Black and White" if profile == "bw120" else name
        outputs[home / "Desktop" / (desktop + ".desktop")] = (entry, 0o700)
        outputs[home / f".local/share/applications/eden-{profile}.desktop"] = (entry, 0o644)
    for path in outputs:
        if path.is_symlink() or (path.exists() and MARKER not in path.read_text().splitlines()):
            raise RuntimeError(f"Există deja o altă scurtătură la {path}.")
    for path, (entry, mode) in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as temp:
            prepared = Path(temp) / path.name
            prepared.write_text(entry)
            prepared.chmod(mode)
            subprocess.run(["desktop-file-validate", prepared], check=True, timeout=5)
            os.replace(prepared, path)
    return list(outputs)


if __name__ == "__main__":
    for path in install(Path.home()):
        print(path)
