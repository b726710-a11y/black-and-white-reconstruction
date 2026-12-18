"""Start the private XP overlay and operate its read-only CD drive through local sockets."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import sys
import time
from contextlib import contextmanager


LAB = Path.home() / ".local/share/black-and-white/Black-and-White-Lab"
DISCS = {"base": "discs/bw120.iso", "ci": "discs/ci.iso"}
TITLE = "Black and White Lab - Windows XP"
BLOCK_CLASS = Path("/sys/class/block")
OPTICAL_NAME = re.compile(r"sr(?:0|[1-9][0-9]*)")
# Linux <linux/cdrom.h>. Only query the tray/media state.
CDROM_DRIVE_STATUS, CDSL_CURRENT, CDS_DISC_OK = 0x5326, 0x7fffffff, 4


def physical_disc():
    """Accept only a single Linux SCSI CD-ROM, never a path supplied by a caller."""
    try:
        devices = [node for node in BLOCK_CLASS.iterdir() if OPTICAL_NAME.fullmatch(node.name)]
        if not devices:
            raise RuntimeError("Nu există o unitate CD/DVD. Conectează una și introdu discul.")
        if len(devices) != 1:
            raise RuntimeError("Sunt mai multe unități CD/DVD. Lasă conectată doar unitatea dorită.")
        node = devices[0]
        if ((node / "partition").exists() or (node / "device/type").read_text().strip() != "5"
                or (node / "dev").read_text().strip() != "11:" + node.name[2:]):
            raise RuntimeError("Dispozitivul nu este o unitate optică verificată.")
        path = Path("/dev") / node.name
        device = path.lstat()
        if not stat.S_ISBLK(device.st_mode) or device.st_rdev != os.makedev(11, int(node.name[2:])):
            raise RuntimeError("Dispozitivul nu corespunde unității CD/DVD.")
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        try:
            if not os.path.samestat(device, os.fstat(fd)):
                raise RuntimeError("Unitatea CD/DVD s-a schimbat. Încearcă din nou.")
            if fcntl.ioctl(fd, CDROM_DRIVE_STATUS, CDSL_CURRENT) != CDS_DISC_OK:
                raise RuntimeError("Introdu discul în unitatea CD/DVD și așteaptă să fie gata.")
        finally:
            os.close(fd)
    except PermissionError as error:
        raise RuntimeError("Utilizatorul nu are acces de citire la unitatea CD/DVD.") from error
    except OSError as error:
        raise RuntimeError("Nu pot accesa unitatea CD/DVD. Verifică unitatea și discul.") from error
    return path


def qemu_args(folder):
    # The pre-installation copy is read only and is never the target of an IDE write.
    return [
        "/usr/bin/qemu-system-x86_64", "-name", "Black-and-White-Lab",
        "-machine", "pc-i440fx-9.2,accel=kvm,vmport=off,hpet=off",
        "-cpu", "host", "-smp", "2", "-m", "512", "-rtc", "base=localtime,driftfix=slew",
        "-boot", "order=c,strict=on",
        "-drive", "file=xp-lab.qcow2,if=ide,index=0,format=qcow2,media=disk",
        "-drive", "if=none,id=disc,media=cdrom,readonly=on",
        "-device", "ide-cd,drive=disc,bus=ide.0,unit=1,id=cdrom",
        "-nic", "none", "-vga", "qxl", "-display", "none",
        "-spice", f"unix=on,addr={folder}/view.sock,disable-ticketing=on,disable-copy-paste=on,disable-agent-file-xfer=on",
        "-qmp", f"unix:{folder}/qmp.sock,server=on,wait=off",
        "-serial", "none", "-parallel", "none", "-monitor", "none",
        "-audiodev", "spice,id=audio", "-device", "AC97,addr=4,audiodev=audio",
        "-usb", "-device", "usb-tablet",
        "-pidfile", str(folder / "lab.pid"),
    ]


def query(stream, command, **arguments):
    stream.write(json.dumps({"execute": command, "arguments": arguments}).encode() + b"\n")
    while True:
        reply = json.loads(stream.readline())
        if "error" in reply:
            raise RuntimeError(reply["error"]["desc"])
        if "return" in reply:
            return reply["return"]


def connect(folder, start):
    link = socket.socket(socket.AF_UNIX)
    link.settimeout(4)
    try:
        link.connect(str(folder / "qmp.sock"))
    except (FileNotFoundError, ConnectionRefusedError):
        link.close()
        if not start:
            return None
        for name in ("xp-before.qcow2", "xp-lab.qcow2"):
            if not (folder / name).is_file() or (folder / name).is_symlink():
                raise RuntimeError("Lipsește discul privat al laboratorului.")
        subprocess.run(["/usr/bin/systemd-run", "--user", "--collect", "--quiet",
                        "--unit=black-and-white-xp", "--property=Type=exec",
                        "--property=UMask=0077", "--working-directory=" + str(folder),
                        *qemu_args(folder)], check=True, timeout=10)
        for _ in range(50):
            time.sleep(.1)
            link = connect(folder, False)
            if link:
                return link
        raise RuntimeError("Pornirea Windows XP a eșuat. Verifică jurnalul black-and-white-xp.")
    return link


@contextmanager
def control(folder, start):
    link = connect(folder, start)
    if link is None:
        yield None
        return
    with link, link.makefile("rwb", buffering=0) as stream:
        if "QMP" not in json.loads(stream.readline()):
            raise RuntimeError("Consola QEMU nu răspunde.")
        query(stream, "qmp_capabilities")
        if query(stream, "query-name").get("name") != "Black-and-White-Lab":
            raise RuntimeError("Mașina virtuală nu aparține proiectului.")
        yield stream


def medium(folder, stream):
    """Read the selected medium and tray together. An open tray may still have an image."""
    for row in query(stream, "query-block"):
        if row.get("qdev") != "cdrom":
            continue
        tray_open = row.get("tray_open")
        if not isinstance(tray_open, bool):
            raise RuntimeError("Nu pot confirma poziția tăvii CD/DVD.")
        if not row.get("inserted"):
            return "empty", None, tray_open
        item = row["inserted"]
        if item.get("ro") is True:
            for name, path in DISCS.items():
                if item["file"] == str(folder / path):
                    return name, None, tray_open
            path = Path(item["file"])
            if (item.get("drv") == "raw" and path.parent == Path("/dev")
                    and OPTICAL_NAME.fullmatch(path.name)):
                return "physical", path, tray_open
        raise RuntimeError("Unitatea conține un disc necunoscut.")
    raise RuntimeError("Unitatea optică lipsește.")


def drive(folder, stream):
    return medium(folder, stream)[0]


def change(folder, stream, selected, expected_physical=None):
    physical = None
    if selected == "physical":
        physical = physical_disc()
        if expected_physical is not None and physical != expected_physical:
            raise RuntimeError("Unitatea CD/DVD s-a schimbat. Încearcă din nou.")
    current, device, tray_open = medium(folder, stream)
    if (selected, physical) == (current, device):
        if selected == "empty" or not tray_open:
            return
        query(stream, "blockdev-close-tray", id="cdrom")
    elif selected == "empty":
        query(stream, "eject", id="cdrom")
    else:
        path = physical if physical else folder / DISCS[selected]
        if not physical and (not path.is_file() or path.is_symlink()):
            raise RuntimeError("Lipsește imaginea discului ales.")
        query(stream, "blockdev-change-medium", id="cdrom", filename=str(path), format="raw",
              **{"read-only-mode": "read-only"})
    current, device, tray_open = medium(folder, stream)
    if (current, device) != (selected, physical):
        raise RuntimeError("Schimbarea discului nu a fost confirmată.")
    if selected != "empty" and tray_open:
        raise RuntimeError("Tava CD/DVD a rămas deschisă.")


def acquire(lock):
    """Allow overlapping desktop and status invocations to finish in order."""
    deadline = time.monotonic() + 2
    while True:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except BlockingIOError:
            if time.monotonic() >= deadline:
                raise RuntimeError("Lansatorul este ocupat. Încearcă din nou în câteva secunde.") from None
            time.sleep(.025)


def run(folder, status, selected):
    # Do this before creating the lock or contacting QEMU. Revalidate at insertion.
    physical = physical_disc() if selected == "physical" else None
    os.umask(0o077)
    if folder.is_symlink() or folder.stat().st_uid != os.getuid() or folder.stat().st_mode & 0o077:
        raise RuntimeError("Directorul privat al laboratorului nu este protejat.")
    with (folder / "launcher.lock").open("a") as lock:
        acquire(lock)
        with control(folder, not status) as stream:
            if stream is None:
                print(json.dumps({"state": "off"}))
                return
            state = query(stream, "query-status")["status"]
            if selected:
                change(folder, stream, selected, physical)
            connected = bool(query(stream, "query-spice").get("channels"))
            if status:
                disc, _, tray_open = medium(folder, stream)
                print(json.dumps(dict(state=state, disc=disc, tray_open=tray_open, viewer=connected)))
            elif not connected:
                subprocess.run(["/usr/bin/systemd-run", "--user", "--collect", "--quiet",
                                "--unit=bw-xp-view", "--property=Type=exec", "/usr/bin/remote-viewer",
                                "--title", TITLE, "--zoom=120", "--auto-resize=never",
                                "spice+unix://" + str(folder / "view.sock")], check=True, timeout=8)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--disc", choices=[*DISCS, "physical", "empty"])
    mode.add_argument("--status", action="store_true")
    args = parser.parse_args()
    try:
        run(LAB, args.status, args.disc)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        if not args.status and os.environ.get("DISPLAY"):
            subprocess.Popen(["/usr/bin/kdialog", "--title", TITLE, "--error", str(error)])
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
