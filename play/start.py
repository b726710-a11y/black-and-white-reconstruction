#!/usr/bin/python3
"""Launch one installed game offline in a private Xwayland window on Fedora."""
import argparse
from contextlib import contextmanager
import errno
import fcntl
import os
import re
from pathlib import Path
import secrets
import select
import signal
import struct
import subprocess
import sys
import tempfile
import time
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from lab.verify import LAB
from play import media


STATE = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "black-and-white/play"
NAMES = {"bw120": "Black & White 1.20", "ci": "Creature Isle"}


@contextmanager
def locked(directory):
    if directory.is_symlink():
        raise RuntimeError("Profilul trebuie păstrat într-un director local.")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (directory / "session.lock").open("a") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Această ediție este deja deschisă.") from exc
        yield


@contextmanager
def child(command, log, pipe=False):
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE if pipe else log, stderr=log)
    try:
        yield process
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        if pipe:
            process.stdout.close()


def unmount(directory, log):
    # A terminated FUSE server can disconnect while auto_unmount is in flight.
    try:
        if not directory.is_mount():
            return
    except OSError as exc:
        if exc.errno != errno.ENOTCONN:
            raise
    result = subprocess.run(["/usr/bin/fusermount", "-u", "-z", directory],
                            timeout=5, stdout=log, stderr=log)
    if result.returncode and directory.is_mount():
        result.check_returncode()


@contextmanager
def mounted(profile, folder, log, project=None):
    directory = folder / "media"
    directory.mkdir()
    command = ["/usr/bin/python3", "-I", HERE / "start.py", profile, "--mount", directory]
    if project is not None:
        from mods.package import encode
        pinned = folder / "scenario.json"
        pinned.write_bytes(encode(project))
        command.extend(["--scenario", pinned])
    with child(command, log) as proc:
        try:
            end = time.monotonic() + 55
            while not directory.is_mount():
                if proc.poll() is not None or time.monotonic() > end:
                    raise RuntimeError("Nu pot citi instalarea. Verifică mediul de instalare și imaginile din laborator.")
                time.sleep(0.1)
            yield directory
        finally:
            unmount(directory, log)


def write_auth(path):
    # FamilyWild and a blank display number cover the two isolated hostnames.
    # This cookie only authenticates to the new nested server.
    with path.open("xb") as stream:
        stream.write(struct.pack("!H", 65535))
        for field in (b"", b"", b"MIT-MAGIC-COOKIE-1", secrets.token_bytes(16)):
            stream.write(struct.pack("!H", len(field)) + field)


@contextmanager
def display(folder, log):
    if not os.environ.get("WAYLAND_DISPLAY"):
        raise RuntimeError("Deschide jocul într-o sesiune KDE Wayland.")
    auth = folder / "auth"
    write_auth(auth)
    args = ["/usr/bin/Xwayland", "-displayfd", "1", "-nolisten", "tcp", "-auth", auth,
            "-noreset", "-geometry", "1024x768", "-decorate"]
    with child(args, log, pipe=True) as server:
        if not select.select([server.stdout], [], [], 12)[0]:
            raise RuntimeError("Afișajul separat nu răspunde.")
        number = server.stdout.readline(10).strip()
        if not number.isdigit():
            raise RuntimeError("Nu am putut deschide fereastra Xwayland.")
        number = number.decode("ascii")
        (folder / "display").write_text(":" + number)
        yield number, auth, server


def sandbox(profile, source, directory, number, auth, pulse=None):
    # No host X11/Wayland, network, home, session bus or physical disks.
    env = dict(PATH="/usr/bin", HOME="/home/lab", DISPLAY=":" + number,
               XAUTHORITY="/tmp/auth", WINEPREFIX="/home/lab/prefix",
               WINEDEBUG="-all,err+all", WINEDLLOVERRIDES="mscoree,mshtml=", LANG="C.UTF-8")
    args = ["/usr/bin/bwrap", "--unshare-all", "--die-with-parent", "--new-session",
            "--clearenv", "--hostname", "eden", "--tmpfs", "/tmp", "--tmpfs", "/home",
            "--dir", "/home/lab", "--dev", "/dev", "--proc", "/proc"]
    for path in ("/usr", "/etc/alternatives", "/etc/ld.so.cache", "/etc/fonts",
                 "/etc/pulse", "/sys", "/tmp/.X11-unix/X" + number):
        args += ["--ro-bind", path, path]
    for device in ("/dev/dri", "/dev/nvidia0", "/dev/nvidiactl", "/dev/nvidia-modeset",
                   "/dev/nvidia-uvm", "/dev/nvidia-uvm-tools"):
        if Path(device).exists():
            args += ["--dev-bind", device, device]
    # A Pulse socket can also carry capture streams. Only the interactive
    # launcher passes it explicitly. Lab runs have neither this socket nor ALSA.
    if pulse is not None and pulse.is_socket():
        args += ["--ro-bind", pulse, "/tmp/sound"]
        env["PULSE_SERVER"] = "unix:/tmp/sound"
        if os.environ.get("PULSE_SINK"):
            env["PULSE_SINK"] = os.environ["PULSE_SINK"]
    for name, value in env.items():
        args += ["--setenv", name, value]
    for name in ("bin", "lib", "lib64"):
        args += ["--symlink", "usr/" + name, "/" + name]
    for name in ("hosts", "passwd", "group"):
        args += ["--ro-bind", auth.parent / name, "/etc/" + name]
    return args + [
        "--ro-bind", auth, "/tmp/auth", "--ro-bind", auth.parent / "wine.sh", "/opt/wine.sh",
        "--ro-bind", source / "disc", "/media/disc",
        "--ro-bind", LAB / "discs" / (profile + ".iso"), "/media/optical.iso",
        "--overlay-src", source / "game", "--overlay", directory / "upper", directory / "work",
        "/media/game", "--bind", directory / "prefix", "/home/lab/prefix",
        "--chdir", "/home/lab", "--", "/usr/bin/bash", "/opt/wine.sh", profile]


def play(profile, directory, log, project=None):
    for name in ("upper", "work", "prefix"):
        path = directory / name
        if path.is_symlink():
            raise RuntimeError("Directorul de joc trebuie să fie local.")
        path.mkdir(mode=0o700, exist_ok=True)
    runtime = Path(os.environ["XDG_RUNTIME_DIR"])
    with tempfile.TemporaryDirectory(prefix="eden-", dir=runtime) as tmp:
        folder = Path(tmp)
        uid, gid = os.getuid(), os.getgid()
        (folder / "passwd").write_text(f"lab:x:{uid}:{gid}:Lab:/home/lab:/bin/bash\n")
        (folder / "group").write_text(f"lab:x:{gid}:\n")
        # Bash may read the tail only after the game quits. Pin a per-session copy.
        (folder / "wine.sh").write_bytes((HERE / "wine.sh").read_bytes())
        # The LAN library also resolves the PC name in single-player mode.
        (folder / "hosts").write_text("127.0.0.1 localhost\n127.0.1.1 eden\n::1 localhost\n")
        with mounted(profile, folder, log, project) as source, display(folder, log) as (n, auth, server):
            command = sandbox(profile, source, directory, n, auth, runtime / "pulse/native")
            if project is not None:
                from mods.package import filename
                (folder / "map-name").write_text(filename(project))
                command.append("skirmish")
            with child(command, log) as wine:
                return wait_for_wine(wine,server)


def wait_for_wine(wine,server):
    """Distinguish a normal exit, a window close, and a failed shutdown."""
    interrupted=False
    while (code:=wine.poll()) is None:
        display_status=server.poll()
        if display_status is not None:
            interrupted=True
            try:
                code=wine.wait(timeout=15)
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError("Wine nu s-a oprit în 15 secunde după închiderea ferestrei.") from exc
            if display_status and not code:
                raise RuntimeError(f"Xwayland a ieșit cu codul {display_status}.")
            break
        time.sleep(0.3)
    if code:
        raise RuntimeError(f"Wine a ieșit cu codul {code}.")
    return "interrupted" if interrupted else "normal"


def check_wine_output(stream):
    """The desktop wrapper may exit successfully after its child crashed."""
    # Keep one byte of context before any split prefix. A line can be arbitrarily long.
    stream.seek(0)
    fatal=re.compile(br"[\r\n]wine: unhandled (?:page fault|exception)",re.I)
    tail=b"\n"
    while block:=stream.read(65536):
        data=tail+block
        if fatal.search(data):
            raise RuntimeError("Jocul s-a închis după o eroare internă raportată de Wine.")
        tail=data[-32:]


def session_dir(profile, skirmish=False):
    if skirmish:
        if (STATE / "skirmish").is_symlink():
            raise ValueError("Profilul Skirmish trebuie să fie local.")
        return STATE / "skirmish" / profile
    return STATE / profile


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=NAMES)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--desktop", action="store_true")
    parser.add_argument("--mount", help=argparse.SUPPRESS)
    parser.add_argument("--scenario", type=Path, help="Proiect sau pachet de hartă Skirmish")
    args = parser.parse_args()
    profile = args.profile
    project = None
    try:
        directory = session_dir(profile, args.scenario is not None)
        if args.scenario is not None:
            from mods.package import read
            project = read(args.scenario)
            project.ready()
            if profile != 'bw120':
                raise ValueError("Hărțile Skirmish sunt disponibile doar pentru Black & White 1.20.")
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if args.mount:
        media.mount(profile, args.mount, project)
        return 0
    if args.check:
        try:
            media.load_fuse()
            files = media.Files().prepare(profile, project)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.SubprocessError) as error:
            print(f"{NAMES[profile]} · verificare eșuată · {error}", file=sys.stderr)
            return 1
        print(f"{NAMES[profile]} · {len(files.items)} fișiere de instalare și disc verificate")
        if project is not None:
            from mods.package import filename
            print("Hartă validată · " + filename(project))
        return 0
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        with locked(directory), (directory / "last.log").open("w+b") as log:
            outcome=play(profile, directory, log, project)
            check_wine_output(log)
            if outcome=="interrupted":
                print("Sesiune întreruptă prin închiderea ferestrei. Salvarea nu a fost verificată.",file=sys.stderr)
                return 130
    except (OSError, RuntimeError, subprocess.SubprocessError, KeyError) as error:
        message = f"{error}\n\nJurnal local în {directory / 'last.log'}"
        print(message, file=sys.stderr)
        if args.desktop:
            subprocess.run(["/usr/bin/kdialog", "--title", NAMES[profile], "--error", message])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
