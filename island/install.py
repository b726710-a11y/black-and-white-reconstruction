#!/usr/bin/python3
"""Install the self-contained original example in the user's KDE account."""
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
MARK = "X-Insula-Izvoarelor=true"


def install(home: Path):
    folder = home / ".local/lib/black-and-white/insula"
    app = folder / "insula"
    icon = folder / "insula.svg"
    menu = home / ".local/share/applications/ro.insula.livada.desktop"
    desktop = home / "Desktop/Insula izvoarelor.desktop"
    editor = folder / "editor.py"
    edit_menu = menu.with_name("ro.insula.atelier.desktop")
    edit_desktop = desktop.with_name("Atelier de livezi.desktop")
    source = HERE.parent / "build/island/insula"
    if not os.access(source, os.X_OK):
        raise RuntimeError("Compilează mai întâi executabilul din island/.")
    if any(c in str(folder) for c in '"$%' + chr(96) + '\\\r\n'):
        raise ValueError("Cale incompatibilă cu un lansator KDE.")
    entry = f"""[Desktop Entry]
Type=Application
Name=Insula izvoarelor
GenericName=Joc 3D nativ
Comment=Plantează și îngrijește livada în scena originală de test pentru motorul CHL
Exec="{app}"
Icon={icon}
Terminal=false
StartupNotify=false
Categories=Game;Simulation;
Keywords=Livada;CHL;Insula;
Actions=CHL8;Editor;
{MARK}

[Desktop Action CHL8]
Name=Joacă varianta cu scripturi CHL 8
Exec="{app}" --ci

[Desktop Action Editor]
Name=Pregătește o provocare
Exec=/usr/bin/python3 -I "{editor}"
""".encode()
    edit_entry = f"""[Desktop Entry]
Type=Application
Name=Atelier de livezi
GenericName=Editor de provocări pentru Insula izvoarelor
Comment=Schimbă regulile, salvează provocarea și joacă în 3D
Exec=/usr/bin/python3 -I "{editor}"
Icon={icon}
Terminal=false
StartupNotify=false
Categories=Game;Simulation;
Keywords=Livada;Insula;Atelier;Moduri;
{MARK}
""".encode()
    for path in (menu, desktop, edit_menu, edit_desktop):
        if path.is_symlink() or (path.exists() and MARK not in path.read_text().splitlines()):
            raise RuntimeError(f"Scurtătură străină la {path}")
    if folder.is_symlink() or (folder.exists() and any(folder.iterdir()) and
                               not (folder / ".insula").is_file()):
        raise RuntimeError(f"Director ocupat la {folder}")
    items = [(folder / ".insula", MARK.encode(), 0o600), (app, source.read_bytes(), 0o700),
             (icon, (HERE / "insula.svg").read_bytes(), 0o644),
             (editor, (HERE / "editor.py").read_bytes(), 0o600),
             (edit_menu, edit_entry, 0o644), (edit_desktop, edit_entry, 0o700),
             (menu, entry, 0o644), (desktop, entry, 0o700)]
    with tempfile.TemporaryDirectory() as test:
        for item, content in ((menu,entry),(edit_menu,edit_entry)):
            entry_file = Path(test) / item.name
            entry_file.write_bytes(content)
            subprocess.run(["desktop-file-validate", entry_file], timeout=5, check=True)
    for path, data, mode in items:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as temp:
            prepared = Path(temp) / path.name
            prepared.write_bytes(data)
            prepared.chmod(mode)
            os.replace(prepared, path)
        if path.read_bytes() != data:
            raise OSError(f"Citirea de control a eșuat la {path}")
    return app, menu, desktop


if __name__ == "__main__":
    for output in install(Path.home()):
        print(output)
