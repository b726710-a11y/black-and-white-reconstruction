"""Exercise the native session byte store with separate processes and synthetic data."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
LINUX = sys.platform.startswith("linux")
LIMIT = 4 * 1024 * 1024
HELPER = r'''
#include "digest.hpp"
#include "slot.hpp"
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <iterator>

#ifdef __linux__
// Fault injection is linked into this probe only, never the runtime.
extern "C" int __real_fsync(int);
extern "C" int __wrap_fsync(int fd) {
    auto action = std::getenv("SLOT_TEST_FAULT");
    struct stat status{};
    if (action && *action && !fstat(fd, &status) && S_ISREG(status.st_mode)) {
        static int staged = 0;
        ++staged;
        std::string fault(action);
        if (fault == "interrupt") std::_Exit(91);
        if (fault == "full" || (fault == "backup-full" && staged == 2)) {
            errno = ENOSPC;
            return -1;
        }
        if (staged == 1 && fault == "replace") {
            std::ofstream("external") << "another writer";
            std::filesystem::rename("external", "slot");
        }
        if (staged == 1 && fault == "replace-backup") {
            std::ofstream("external") << "another writer";
            std::filesystem::rename("external", "slot.previous");
        }
        if (staged == 1 && fault == "swap-lock") {
            std::filesystem::rename("slot.lock", "old.lock");
            std::ofstream("slot.lock") << "other";
        }
        if (staged == 1 && fault == "edit-temp") {
            std::ofstream("/proc/self/fd/" + std::to_string(fd)) << "bad";
        }
        if (staged == 1 && fault == "swap-temp") {
            auto path = std::filesystem::read_symlink("/proc/self/fd/" + std::to_string(fd));
            std::filesystem::rename(path, "displaced");
            std::filesystem::create_symlink("external", path);
        }
    }
    return __real_fsync(fd);
}
extern "C" int __real_renameat2(int, const char *, int, const char *, unsigned);
extern "C" int __wrap_renameat2(int from, const char *src, int to, const char *dst, unsigned flags) {
    auto action = std::getenv("SLOT_TEST_FAULT");
    if (action && std::string(action) == "late-create") std::ofstream("slot") << "someone else";
    if (action && std::string(action) == "before-publish" && std::string(dst) == "slot")
        std::_Exit(92);
    return __real_renameat2(from, src, to, dst, flags);
}
#endif

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
int wmain(int argc, wchar_t **argv) {
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
#else
int main(int argc, char **argv) {
#endif
    if (argc != 3) return 3;
    try {
        std::filesystem::path path(argv[1]);
        std::string op = std::filesystem::path(argv[2]).string();
        if (op == "read") {
            auto result = live::read_slot(path);
            if (!result) return 4;
            std::cout << *result;
        } else {
            std::string input(std::istreambuf_iterator<char>(std::cin), {});
            if (op == "digest") {
                std::cout << live::digest(input);
                return 0;
            }
            std::optional<std::string> expected, recovery;
            if (op == "save") expected = live::read_slot(path);
            else if (op == "restore") {
                expected = live::read_slot(path, true);
                recovery = live::read_slot(std::filesystem::path(path) += ".previous");
                if (!recovery) return 4;
            }
            else if (op != "new") expected = op;
            live::commit_slot(path, expected, input, recovery);
        }
    } catch (const std::runtime_error &error) {
        std::cerr << error.what();
        return 2;
    }
    return 0;
}
'''


class RuntimeSlot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build = tempfile.TemporaryDirectory()
        cls.addClassCleanup(build.cleanup)
        source = Path(build.name) / "probe.cpp"
        source.write_text(HELPER, encoding="utf-8")
        cls.probe = source.with_suffix(".exe" if os.name == "nt" else "")
        flags = ["-Wl,--wrap=fsync,--wrap=renameat2"] if LINUX else ["-municode"]
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Wpedantic", "-Werror",
                        "-I", ROOT / "runtime", source, *flags, "-o", cls.probe],
                       timeout=30, check=True)

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.directory = Path(work.name)
        self.slot = self.directory / "slot"
        self.previous = self.directory / "slot.previous"

    def call(self, operation, data=b"", *, path="slot", code=0, fault=""):
        result = subprocess.run([self.probe, path, operation], cwd=self.directory,
                                input=data, capture_output=True, timeout=5,
                                env=dict(os.environ, SLOT_TEST_FAULT=fault))
        self.assertEqual(result.returncode, code, result.stderr)
        if code == 2:
            self.assertRegex(result.stderr, rb"\A[a-z ]{1,40}\Z")
            return result.stderr
        self.assertFalse(result.stderr)
        return result.stdout

    def test_binary_digest_padding_and_multiblock(self):
        for size in (0, 1, 55, 56, 63, 64, 65, 119, 120, 256, 4097):
            with self.subTest(size=size):
                payload = (bytes(range(256)) * 17)[:size]
                self.assertEqual(self.call("digest", payload), hashlib.sha256(payload).hexdigest().encode())

    def test_missing_unicode_path_and_binary_resume(self):
        path = Path("Profil nou") / "Încercări" / "lume ă.state"
        self.call("read", path=path, code=4)
        self.assertEqual(list(self.directory.iterdir()), [])
        state = b"abc\0\r\n\xff"
        self.call("new", state, path=path)
        self.assertEqual(self.call("read", path=path), state)
        self.call("save", b"second", path=path)
        self.assertEqual(self.call("read", path=str(path) + ".previous"), state)

    def test_backup_rotation_retry_and_restore_to_copy(self):
        self.call("new", b"one")
        self.call("one", b"two")
        self.call("two", b"two")
        self.assertEqual(self.previous.read_bytes(), b"one")
        self.call("two", b"three")
        self.assertEqual(self.previous.read_bytes(), b"two")
        self.call("new", self.call("read", path="slot.previous"), path="copy")
        self.assertEqual(self.call("read", path="copy"), b"two")
        self.assertEqual(self.call("read"), b"three")
        self.assertFalse(list(self.directory.glob("*.tmp")))

    def test_recovery_keeps_verified_backup_until_next_normal_save(self):
        self.previous.write_bytes(b"good")
        for damage in (b"corrupt", b"", None):
            with self.subTest(damage=damage):
                if damage is None:
                    self.slot.unlink()
                else:
                    self.slot.write_bytes(damage)
                self.call("restore", b"resumed")
                self.assertEqual(self.slot.read_bytes(), b"resumed")
                self.assertEqual(self.previous.read_bytes(), b"good")
        self.call("save", b"later")
        self.assertEqual(self.previous.read_bytes(), b"resumed")
        self.previous.write_bytes(b"")
        self.call("save", b"latest")
        self.assertEqual(self.previous.read_bytes(), b"later")

    @unittest.skipUnless(LINUX, "Linux fault injection")
    def test_interrupted_recovery_never_promotes_corruption(self):
        self.previous.write_bytes(b"good")
        self.slot.write_bytes(b"corrupt")
        self.call("restore", b"resumed", fault="before-publish", code=92)
        self.assertEqual(self.previous.read_bytes(), b"good")
        self.assertEqual(self.slot.read_bytes(), b"corrupt")
        self.assertEqual(self.call("restore", b"resumed", fault="replace-backup", code=2),
                         b"slot changed")
        self.assertEqual(self.previous.read_bytes(), b"another writer")
        self.assertEqual(self.slot.read_bytes(), b"corrupt")

    def test_stale_writers_cannot_clobber_the_newer_revision(self):
        self.call("new", b"first")
        self.call("first", b"second")
        for expect in ("new", "first"):
            self.assertEqual(self.call(expect, b"first", code=2), b"slot changed")
        self.assertEqual(self.slot.read_bytes(), b"second")
        self.assertEqual(self.previous.read_bytes(), b"first")

    def test_size_limits_both_directions(self):
        good = b"x" * LIMIT
        self.call("new", good)
        self.assertEqual(self.call("read"), good)
        for invalid in (b"", good + b"x"):
            self.assertEqual(self.call("save", invalid, code=2), b"slot size")
            self.assertEqual(self.slot.read_bytes(), good)
            (self.directory / "invalid").write_bytes(invalid)
            self.assertEqual(self.call("read", path="invalid", code=2), b"slot size")
        self.assertFalse(self.previous.exists())

    def test_busy_writer_is_rejected_then_released(self):
        self.call("new", b"first")
        with (self.directory / "slot.lock").open("r+b") as lock:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertEqual(self.call("first", b"second", code=2), b"slot busy")
            self.assertEqual(self.call("read"), b"first")
        self.call("first", b"second")
        self.assertEqual(self.call("read"), b"second")

    def test_reject_directory_hardlink_and_pipe(self):
        (self.directory / "dir").mkdir()
        self.call("read", path="dir", code=2)
        self.slot.write_bytes(b"first")
        os.link(self.slot, self.directory / "other")
        self.call("read", code=2)
        self.call("first", b"second", code=2)
        self.assertEqual(self.slot.read_bytes(), b"first")
        if LINUX:
            os.mkfifo(self.directory / "pipe")
            self.call("read", path="pipe", code=2)

    @unittest.skipUnless(LINUX, "symlink creation requires Windows privileges")
    def test_symlinks_include_ancestors_and_sidecars(self):
        victim = self.directory / "untouched"
        victim.write_bytes(b"private")
        self.slot.symlink_to(victim)
        self.call("read", code=2)
        self.call("private", b"second", code=2)
        self.slot.unlink()
        self.slot.symlink_to("dangling")
        self.call("read", code=2)
        self.call("new", b"first", code=2)
        self.slot.unlink()
        (self.directory / "linked").symlink_to(self.directory)
        self.call("new", b"first", path="linked/slot", code=2)
        self.previous.symlink_to(victim)
        self.call("new", b"first", code=2)
        self.previous.unlink()
        self.assertFalse(self.slot.exists())
        self.slot.write_bytes(b"first")
        for name in ("slot.lock", "slot.previous"):
            sibling = self.directory / name
            sibling.unlink(missing_ok=True)
            sibling.symlink_to(victim)
            self.call("first", b"second", code=2)
            self.assertTrue(sibling.is_symlink())
            sibling.unlink()
        self.assertEqual(victim.read_bytes(), b"private")
        self.assertEqual(self.slot.read_bytes(), b"first")

    @unittest.skipUnless(LINUX, "Linux fsync injection")
    def test_enospc_cleans_stages_and_protects_both_revisions(self):
        self.call("new", b"one")
        self.call("one", b"two")
        for fault in ("full", "backup-full"):
            self.assertEqual(self.call("two", b"three", fault=fault, code=2), b"slot write")
            self.assertEqual(self.slot.read_bytes(), b"two")
            self.assertEqual(self.previous.read_bytes(), b"one")
            self.assertFalse(list(self.directory.glob("*.tmp")))

    @unittest.skipUnless(LINUX, "Linux fsync injection")
    def test_abrupt_exit_leaves_usable_slot_and_releases_lock(self):
        self.call("new", b"one")
        self.call("one", b"two", fault="interrupt", code=91)
        self.assertEqual(self.call("read"), b"one")
        self.call("one", b"two")
        self.assertEqual(self.call("read"), b"two")
        self.assertEqual(self.previous.read_bytes(), b"one")

    @unittest.skipUnless(LINUX, "Linux fsync injection")
    def test_external_replacement_during_write(self):
        self.call("new", b"one")
        self.assertEqual(self.call("one", b"two", fault="replace", code=2), b"slot changed")
        self.assertEqual(self.slot.read_bytes(), b"another writer")
        self.assertFalse(self.previous.exists())

    @unittest.skipUnless(LINUX, "Linux fsync injection")
    def test_staged_file_substitution_cannot_publish_symlink(self):
        self.call("new", b"one")
        self.call("one", b"two", fault="swap-temp", code=2)
        self.assertFalse(self.slot.is_symlink())
        self.assertEqual(self.slot.read_bytes(), b"one")

    @unittest.skipUnless(LINUX, "Linux fsync injection")
    def test_substituted_lock_or_changed_temporary_prevents_commit(self):
        self.call("new", b"one")
        for fault in ("edit-temp", "swap-lock"):
            self.assertEqual(self.call("one", b"two", fault=fault, code=2), b"slot changed")
            self.assertEqual(self.slot.read_bytes(), b"one")
            self.assertFalse(self.previous.exists())

    @unittest.skipUnless(LINUX, "Linux rename injection")
    def test_first_save_cannot_replace_a_late_creator(self):
        self.assertEqual(self.call("new", b"one", fault="late-create", code=2), b"slot publish")
        self.assertEqual(self.slot.read_bytes(), b"someone else")
        self.assertFalse(list(self.directory.glob("*.tmp")))


if __name__ == "__main__":
    unittest.main()
