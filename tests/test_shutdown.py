"""Launcher lifecycle on synthetic child processes only."""
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from contextlib import nullcontext, redirect_stderr
from unittest.mock import Mock, patch
from play import start


class Shutdown(unittest.TestCase):
    def test_exit_codes_and_profile_lock_release(self):
        for profile in start.NAMES:
            with tempfile.TemporaryDirectory() as name, patch.object(start, "STATE", Path(name)), \
                    patch.object(start.signal, "signal"), patch.object(start.os, "umask"), \
                    patch("sys.argv", ["start.py", profile]):
                for code, result in [(0, "normal"), (130, "interrupted"), (1, RuntimeError("Wine 7"))]:
                    output = io.StringIO()
                    with patch.object(start, "play", side_effect=[result]), redirect_stderr(output):
                        self.assertEqual(start.main(), code)
                    if code == 130:
                        self.assertIn("Salvarea nu a fost verificată", output.getvalue())
                    with start.locked(start.STATE / profile):
                        pass

    def test_display_crash_is_not_user_interruption(self):
        wine, server = Mock(), Mock()
        wine.poll.return_value = None
        server.poll.return_value = 9
        wine.wait.return_value = 0
        with self.assertRaisesRegex(RuntimeError, "Xwayland.*9"):
            start.wait_for_wine(wine, server)

    def test_launch_path_after_display_closes(self):
        for outcome in (0,7,"timeout"):
            with self.subTest(outcome=outcome),tempfile.TemporaryDirectory() as name:
                root=Path(name)
                server=Mock()
                server.poll.return_value=0
                wine=Mock()
                wine.poll.return_value=None
                wine.wait.return_value=outcome
                if outcome=="timeout":
                    wine.wait.side_effect=subprocess.TimeoutExpired("wine",15)
                with patch.dict(start.os.environ,XDG_RUNTIME_DIR=name), \
                        patch.object(start,"mounted",return_value=nullcontext(root)), \
                        patch.object(start,"display",return_value=nullcontext(("100",root,server))), \
                        patch.object(start,"sandbox",return_value=["unused"]), \
                        patch.object(start,"child",return_value=nullcontext(wine)):
                    if outcome==0:
                        self.assertEqual(start.play("bw120",root,io.BytesIO()),"interrupted")
                    else:
                        with self.assertRaisesRegex(RuntimeError,"7" if outcome==7 else "15"):
                            start.play("bw120",root,io.BytesIO())
                wine.wait.assert_called_once_with(timeout=15)
                self.assertFalse(list(root.glob("eden-*")))

    def supervise(self,code,closed=False,timeout=False):
        wine,server=Mock(),Mock()
        wine.poll.side_effect=[None,code]
        wine.returncode=code
        wine.wait.side_effect=subprocess.TimeoutExpired("wine",15) if timeout else None
        wine.wait.return_value=code
        server.poll.return_value=0 if closed else None
        with patch.object(start.time,"sleep"):
            result=start.wait_for_wine(wine,server)
        if closed:
            wine.wait.assert_called_once_with(timeout=15)
        return result

    def test_normal(self):
        self.assertEqual(self.supervise(0),"normal")

    def test_error(self):
        with self.assertRaisesRegex(RuntimeError,"7"):
            self.supervise(7)

    def test_window_then_error(self):
        with self.assertRaisesRegex(RuntimeError,"7"):
            self.supervise(7,True)

    def test_window_then_timeout(self):
        with self.assertRaisesRegex(RuntimeError,"15"):
            self.supervise(0,True,True)

    def test_requested_closure(self):
        self.assertEqual(self.supervise(0,True),"interrupted")

    def test_early_fatal_with_large_log_and_split_prefix(self):
        for prefix in (0,65532):
            data=b" "*(prefix or 1)+b"\nwine: Unhandled page fault on read access\r\n"+b"r"*1200000+b"\nWine exit 0\n"
            with self.assertRaisesRegex(RuntimeError,"Wine"):
                start.check_wine_output(io.BytesIO(data))

    def test_bounded_reads_ignore_nonfatal_and_unrelated_text(self):
        class Bounded(io.BytesIO):
            def read(self,n=-1):
                if not 0<n<=65536:
                    raise AssertionError("unbounded read")
                return super().read(n)
        start.check_wine_output(Bounded(b"ordinary: wine: Unhandled exception\n"+b"x"*1300000+b"\nWine exit 0\n"))
