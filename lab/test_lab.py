"""Exercise the actual QMP drive controls on a paused empty machine, without Windows or game files."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import stat
import sys
import subprocess
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import install
import launcher


class OpticalTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="optical-test-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.block = self.root / "block"
        self.block.mkdir()
        fake = patch.object(launcher, "BLOCK_CLASS", self.block)
        fake.start()
        self.addCleanup(fake.stop)

    def test_missing_ambiguous_disk_and_partition_do_not_contact_qemu(self):
        for name in ("sda", "sda1", "sr0p1", "nvme0n1"):
            (self.block / name).mkdir()
        with patch.object(launcher, "control") as control, patch.object(Path, "lstat") as device:
            with self.assertRaisesRegex(RuntimeError, "Nu există"):
                launcher.run(self.root, False, "physical")
            node = self.block / "sr0"
            (node / "device").mkdir(parents=True)
            (node / "dev").write_text("11:0")
            (node / "device/type").write_text("0")
            with self.assertRaisesRegex(RuntimeError, "verificată"):
                launcher.run(self.root, False, "physical")
            (node / "device/type").write_text("5")
            (node / "partition").touch()
            with self.assertRaisesRegex(RuntimeError, "verificată"):
                launcher.run(self.root, False, "physical")
            (self.block / "sr1").mkdir()
            with self.assertRaisesRegex(RuntimeError, "mai multe"):
                launcher.run(self.root, False, "physical")
            device.assert_not_called()
            control.assert_not_called()
            self.assertFalse((self.root / "launcher.lock").exists())

    def test_cli_physical_failure_and_non_intrusive_status(self):
        errors, output = io.StringIO(), io.StringIO()
        with (patch.object(launcher, "LAB", self.root),
              patch.dict(os.environ, {"DISPLAY": ""}),
              patch.object(launcher, "connect", return_value=None) as connect,
              patch.object(launcher, "physical_disc", wraps=launcher.physical_disc) as inspect,
              redirect_stderr(errors), redirect_stdout(output)):
            with patch.object(sys, "argv", ["launcher.py", "--disc", "physical"]):
                self.assertEqual(launcher.main(), 2)
                self.assertIn("Nu există o unitate CD/DVD", errors.getvalue())
                connect.assert_not_called()
            with patch.object(sys, "argv", ["launcher.py", "--status"]):
                self.assertEqual(launcher.main(), 0)
                self.assertIn('"off"', output.getvalue())
                connect.assert_called_once_with(self.root, False)
            inspect.assert_called_once_with()

    def test_device_identity_access_and_tray(self):
        node = self.block / "sr2"
        (node / "device").mkdir(parents=True)
        (node / "dev").write_text("11:2\n")
        (node / "device/type").write_text("5\n")
        device = SimpleNamespace(st_mode=stat.S_IFBLK, st_rdev=os.makedev(11, 2),
                                 st_ino=42, st_dev=11)
        with (patch.object(Path, "lstat", return_value=device),
              patch.object(os, "open", return_value=101) as opened,
              patch.object(os, "fstat", return_value=device),
              patch.object(os, "close") as closed,
              patch.object(launcher.fcntl, "ioctl", return_value=4) as ioctl):
            self.assertEqual(launcher.physical_disc(), Path("/dev/sr2"))
            opened.assert_called_once_with(Path("/dev/sr2"), os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
            ioctl.assert_called_once_with(101, launcher.CDROM_DRIVE_STATUS, launcher.CDSL_CURRENT)
            closed.assert_called_once_with(101)
            ioctl.return_value = 1
            with self.assertRaisesRegex(RuntimeError, "Introdu"):
                launcher.physical_disc()
            self.assertEqual(closed.call_count, 2)
            opened.side_effect = PermissionError()
            with self.assertRaisesRegex(RuntimeError, "acces de citire"):
                launcher.physical_disc()
            for device.st_mode, device.st_rdev in [(stat.S_IFBLK, os.makedev(8, 1)),
                                                   (stat.S_IFLNK, os.makedev(11, 2))]:
                with self.assertRaisesRegex(RuntimeError, "corespunde"):
                    launcher.physical_disc()
            self.assertEqual(opened.call_count, 3)

    def test_read_only_selection_and_status(self):
        path = Path("/dev/sr2")
        stream = object()
        row = dict(qdev="cdrom", tray_open=False, inserted=dict(file=str(path), drv="raw", ro=True))
        with (patch.object(launcher, "physical_disc", return_value=path) as inspect,
              patch.object(launcher, "query") as query):
            query.side_effect = [[dict(qdev="cdrom", tray_open=True)], {}, [row]]
            launcher.change(self.root, stream, "physical")
            self.assertEqual(query.call_args_list[1].kwargs, {
                "id": "cdrom", "filename": "/dev/sr2", "format": "raw", "read-only-mode": "read-only"})
            self.assertEqual(query.call_args_list[1].args, (stream, "blockdev-change-medium"))
            query.side_effect = None
            query.return_value = [row]
            inspect.reset_mock()
            self.assertEqual(launcher.drive(self.root, stream), "physical")
            inspect.assert_not_called()
            for name, ro in (("/dev/sr2", False), ("/dev/sda", True), ("/dev/sr2p1", True)):
                row["inserted"].update(file=name, ro=ro)
                with self.assertRaisesRegex(RuntimeError, "necunoscut"):
                    launcher.drive(self.root, stream)
            query.reset_mock()
            with self.assertRaisesRegex(RuntimeError, "schimbat"):
                launcher.change(self.root, stream, "physical", Path("/dev/sr1"))
            query.assert_not_called()

    def test_unconfirmed_tray_never_counts_as_a_successful_mount(self):
        row = dict(qdev="cdrom", inserted=dict(file=str(self.root / launcher.DISCS["base"]), ro=True))
        with patch.object(launcher, "query", return_value=[row]) as query:
            with self.assertRaisesRegex(RuntimeError, "poziția"):
                launcher.change(self.root, object(), "base")
            row["tray_open"] = True
            with self.assertRaisesRegex(RuntimeError, "deschisă"):
                launcher.change(self.root, object(), "base")
            self.assertEqual([call.args[1] for call in query.call_args_list],
                             ["query-block", "query-block", "blockdev-close-tray", "query-block"])

    def test_menu_installs_only_in_temp_home(self):
        with patch.object(Path, "home", return_value=self.root), redirect_stdout(io.StringIO()):
            install.install()
        for path in (self.root / "Desktop/Black and White Lab.desktop",
                     self.root / ".local/share/applications/black-and-white-lab.desktop"):
            content = path.read_text()
            for name in ("physical", "base", "ci", "empty"):
                self.assertEqual(content.count("--disc " + name), 1)


class LabTests(unittest.TestCase):
    def test_overlapping_calls_wait_then_report_a_busy_launcher(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            output = io.StringIO()
            with (folder / "launcher.lock").open("a") as owner, redirect_stdout(output):
                launcher.acquire(owner)
                with patch.object(time, "monotonic", side_effect=[1, 4]):
                    with self.assertRaisesRegex(RuntimeError, "ocupat"):
                        launcher.run(folder, True, None)
                with patch.object(time, "sleep", side_effect=lambda delay: owner.close()) as retry:
                    launcher.run(folder, True, None)
                retry.assert_called_once()
                self.assertIn('"off"', output.getvalue())

    def test_isolated_cd_controls(self):
        with tempfile.TemporaryDirectory(prefix="bw-test-", dir="/tmp") as work:
            folder = Path(work)
            (folder/"discs").mkdir()
            for n, filename in enumerate(launcher.DISCS.values()):
                (folder/filename).write_bytes(bytes([n]) * 4096)
                (folder/filename).chmod(0o400)
            subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "xp-lab.qcow2", "8M"],
                           cwd=folder, check=True, timeout=5)
            with launcher.control(folder, False) as stream:
                self.assertIsNone(stream)
            args = launcher.qemu_args(folder)
            self.assertEqual(args[args.index("-nic") + 1], "none")
            self.assertIn("AC97,addr=4,audiodev=audio", args)
            self.assertIn("unix=on", args[args.index("-spice") + 1])
            self.assertIn("disable-copy-paste=on", args[args.index("-spice") + 1])
            instance = subprocess.Popen([*args, "-S"], cwd=folder, umask=0o077)
            try:
                for _ in range(50):
                    if (folder/"qmp.sock").is_socket() or instance.poll() is not None:
                        break
                    time.sleep(.05)
                self.assertIsNone(instance.poll())
                with launcher.control(folder, False) as stream:
                    self.assertIsNotNone(stream)
                    self.assertEqual(launcher.drive(folder, stream), "empty")
                    launcher.change(folder, stream, "base")
                    launcher.query(stream, "blockdev-open-tray", id="cdrom")
                output = io.StringIO()
                with redirect_stdout(output):
                    launcher.run(folder, True, None)
                state = json.loads(output.getvalue())
                self.assertEqual(state["disc"], "base")
                self.assertIs(state["tray_open"], True)
                with launcher.control(folder, False) as stream:
                    self.assertEqual(launcher.medium(folder, stream), ("base", None, True))
                    launcher.change(folder, stream, "base")
                    self.assertEqual(launcher.medium(folder, stream), ("base", None, False))
                    for disc in ("base", "base", "ci", "empty"):
                        launcher.change(folder, stream, disc)
                        self.assertEqual(launcher.drive(folder, stream), disc)
                    (folder/launcher.DISCS["base"]).unlink()
                    with self.assertRaises(RuntimeError):
                        launcher.change(folder, stream, "base")
                    launcher.query(stream, "quit")
                self.assertEqual(instance.wait(timeout=5), 0)
            finally:
                if instance.poll() is None:
                    instance.terminate()
                    instance.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
