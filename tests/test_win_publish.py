"""Reproduce transient Windows directory locks without requiring a Windows host."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from sdk import landscape, packages
from tools import check_creator


def failure(code):
    exc = PermissionError("locked")
    exc.winerror = code
    return exc


class DirectoryPublication(unittest.TestCase):
    def test_deep_shader_cache_paths(self):
        long = "C:\\Temp\\" + "subdir\\"*40
        prefix = "\\\\?\\"
        self.assertEqual(landscape.extended_path(long),prefix+long)
        self.assertEqual(landscape.extended_path(prefix+long),prefix+long)
        self.assertEqual(landscape.extended_path(r"\\server\share\test"),prefix+r"UNC\server\share\test")

    def test_exported_viewer_cleans_up_without_suppressing_failures(self):
        with patch("time.sleep"), patch("tempfile.mkdtemp",return_value="isolated"), \
                patch("shutil.rmtree") as cleanup:
            cleanup.side_effect = [failure(145), failure(32), None]
            with self.assertRaisesRegex(ValueError,"client"):
                with landscape.viewer_directory() as path:
                    self.assertEqual(path,Path("isolated").absolute())
                    raise ValueError("client")
            self.assertEqual(cleanup.call_count,3)
            for code,count in ((112,1),(145,6)):
                cleanup.reset_mock()
                cleanup.side_effect = failure(code)
                with self.assertRaises(PermissionError):
                    with landscape.viewer_directory():
                        pass
                self.assertEqual(cleanup.call_count,count)

    def test_shader_cache_cleanup_finishes_before_reporting_success(self):
        with patch("time.sleep"), patch("shutil.rmtree", side_effect=[failure(145), None]) as rm:
            check_creator.remove_scratch(Path("scratch"))
            self.assertEqual(rm.call_count, 2)
        with patch("time.sleep"), patch("shutil.rmtree", side_effect=failure(145)):
            with self.assertRaises(PermissionError):
                check_creator.remove_scratch(Path("scratch"))

    def test_wait_for_a_transient_windows_handle(self):
        source = Mock()
        source.rename.side_effect = [failure(5), failure(32), failure(33), None]
        with tempfile.TemporaryDirectory() as work, patch("time.sleep") as sleep:
            target = Path(work)/"Mod nou"
            packages.publish_windows(source, target)
            self.assertEqual(source.rename.call_count, 4)
            self.assertEqual(sleep.call_count, 3)

    def test_stop_if_another_window_has_created_the_target(self):
        with tempfile.TemporaryDirectory() as work:
            target = Path(work)/"output"
            source = Mock()
            source.rename.side_effect = failure(5)
            with patch("time.sleep", side_effect=lambda delay: target.mkdir()):
                with self.assertRaises(FileExistsError):
                    packages.publish_windows(source, target)
            self.assertTrue(target.is_dir())
            source.rename.assert_called_once_with(target)

    def test_surface_unrelated_or_persistent_errors(self):
        with tempfile.TemporaryDirectory() as work, patch("time.sleep") as sleep:
            for code in (112, 5):
                source = Mock()
                error = failure(code)
                source.rename.side_effect = error
                with self.assertRaises(PermissionError) as caught:
                    packages.publish_windows(source, Path(work)/"out")
                self.assertIs(caught.exception, error)
                if code == 112:
                    sleep.assert_not_called()
                else:
                    self.assertGreater(source.rename.call_count, 1)
                    self.assertLess(sum(c.args[0] for c in sleep.call_args_list), 1)
