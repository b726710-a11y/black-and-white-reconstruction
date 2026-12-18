"""Install per-user KDE launchers without overwriting an unrelated shortcut."""
import os
from pathlib import Path
import subprocess
import tempfile


def install():
    script = Path(__file__).resolve().with_name("launcher.py")
    if any(c in str(script) for c in '"$%`\\\r\n'):
        raise ValueError("Cale incompatibilă cu un lansator KDE.")
    command = f'/usr/bin/python3 "{script}"'
    content = f"""[Desktop Entry]
Type=Application
Name=Black and White Lab
Comment=Deschide copia Windows XP. Folosește acțiunile din meniu pentru a alege discul.
Exec={command}
Icon=computer
Terminal=false
StartupNotify=false
Categories=Game;StrategyGame;
Actions=Base;CI;Physical;Empty;
X-Black-White-XP-Lab=true

[Desktop Action Base]
Name=Introdu discul Black & White
Exec={command} --disc base

[Desktop Action CI]
Name=Introdu discul Creature Isle
Exec={command} --disc ci

[Desktop Action Physical]
Name=Folosește discul fizic CD/DVD
Exec={command} --disc physical

[Desktop Action Empty]
Name=Scoate discul
Exec={command} --disc empty
"""
    for path in [Path.home()/".local/share/applications/black-and-white-lab.desktop",
                 Path.home()/"Desktop/Black and White Lab.desktop"]:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_symlink() or (path.exists() and
                "X-Black-White-XP-Lab=true" not in path.read_text().splitlines()):
            raise RuntimeError(f"Lansator existent în {path}")
        with tempfile.TemporaryDirectory(dir=path.parent) as temp:
            new = Path(temp) / path.name
            new.write_text(content, encoding="utf-8")
            new.chmod(0o700 if path.parent.name == "Desktop" else 0o644)
            subprocess.run(["desktop-file-validate", new], timeout=5, check=True)
            os.replace(new, path)
        print(path)


if __name__ == "__main__":
    install()
