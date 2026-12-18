"""The shipped C API and CLI, with real packages and no engine installation."""
import ctypes
from pathlib import Path
import subprocess
import tempfile
import unittest
import zlib

from sdk.packages import export_runtime

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "sdk/fixtures"


class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.work = Path(temp.name)
        cls.cli = cls.work / "kernel"
        cls.lib = cls.work / "kernel.so"
        flags = ["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", str(ROOT / "runtime/kernel.cpp")]
        subprocess.run(flags + [ROOT / "runtime/main.cpp", "-o", cls.cli], check=True, timeout=25)
        subprocess.run(flags + ["-shared", "-fPIC", "-o", cls.lib], check=True, timeout=25)
        cls.plans = {}
        for profile in ("bw120", "ci"):
            dest = cls.work / ("Profil cu spații " + profile)
            export_runtime([FIXTURES/"bonus", FIXTURES/"base"], profile, dest)
            cls.plans[profile] = (dest / "runtime.plan").read_bytes()

    def invoke(self, batch=b"", state=b"", profile="bw120", error=None):
        data = self.plans[profile] + state + b"commands\n" + batch
        result = subprocess.run([self.cli], input=data, capture_output=True, timeout=4)
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
            self.assertEqual(result.stdout, b"")
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout

    def test_batch_once_across_complete_restart(self):
        for profile in self.plans:
            save = self.invoke(b"a add\nb queue 3\nc queue 3\nd tick 2\na add\n", profile=profile)
            self.assertIn(b"world sample.counter 2 3 2 ", save)
            self.assertIn(b"pending 3 b\npending 3 c\n", save)
            self.assertEqual(self.invoke(b"a add\n", save, profile), save)
            resumed = self.invoke(b"e tick 1\n", save, profile)
            self.assertIn(b"world sample.counter 6 9 3 ", resumed)
            self.assertNotIn(b"pending", resumed)
            self.assertEqual(resumed, self.invoke(b"a add\nb queue 3\nc queue 3\nd tick 2\ne tick 1\n", profile=profile))

    def test_failed_transactions_do_not_return_a_save(self):
        save = self.invoke(b"seen add\n")
        self.invoke(b"new add\nseen tick 10\n", save, error=b"conflict")
        self.invoke(b"", save, "ci", error=b"configuration")
        broken = save.replace(b"sample.counter 2 3 ", b"sample.counter 9 9 ")
        self.invoke(b"", broken, error=b"save checksum")
        body = broken.rsplit(b"crc ", 1)[0]
        self.invoke(b"", body + b"crc %08x\nend\n" % zlib.crc32(body), error=b"replay")
        self.invoke(b"", save[:-5], error=b"save")
        self.invoke(b"u code\n", error=b"operation")
        self.invoke(b"u tick -1\n", error=b"number")
        self.invoke(b"x add\n" * 257, error=b"batch")
        self.invoke(b"u add\n" + b"x"*1048576, error=b"limit")

    def test_public_abi(self):
        call = ctypes.CDLL(str(self.lib)).sdk_exchange_v1
        size = ctypes.c_size_t
        call.argtypes = [ctypes.c_uint32, ctypes.c_char_p, size, ctypes.c_void_p, size, ctypes.POINTER(size)]
        call.restype = ctypes.c_int
        request = self.plans["ci"] + b"commands\nuser add\n"
        written = size()
        expected = self.invoke(b"user add\n", profile="ci")
        for version, cap, status in [(2, 0, 1), (1, 0, 2), (1, len(expected), 0)]:
            out = ctypes.create_string_buffer(cap)
            self.assertEqual(call(version, request, len(request), out, cap, ctypes.byref(written)), status)
            if version == 1:
                self.assertEqual(written.value, len(expected))
            if cap:
                self.assertEqual(out.raw, expected)
