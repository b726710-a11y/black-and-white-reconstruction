"""Cross-check exported packages, the public C ABI and persisted commands."""
import ctypes
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile
import zlib

from sdk import packages


ROOT = Path(__file__).resolve().parents[1]
BASE, BONUS = (ROOT / "sdk/fixtures" / name for name in ("base", "bonus"))


class PortableContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.work = Path(temp.name)
        library = cls.work / "probe.so"
        subprocess.run(["g++", "-std=c++20", "-fPIC", "-shared", ROOT / "runtime/kernel.cpp",
                        "-o", library], check=True, timeout=20)
        cls.exchange = ctypes.CDLL(str(library)).sdk_exchange_v1
        size = ctypes.c_size_t
        cls.exchange.argtypes = [ctypes.c_uint32, ctypes.c_char_p, size, ctypes.c_void_p,
                                 size, ctypes.POINTER(size)]
        cls.exchange.restype = ctypes.c_int
        cls.plan = cls.export("standard", [BASE, BONUS])

    @classmethod
    def export(cls, name, sources, choices=None):
        output = cls.work / name
        packages.export_runtime(sources, "ci", output, choices)
        return (output / "runtime.plan").read_bytes()

    def call(self, saved=b"", commands=b"", plan=None, error=None):
        request = (self.plan if plan is None else plan) + saved + b"commands\n" + commands
        dest = ctypes.create_string_buffer(8192 + len(saved) + 2 * len(commands))
        written = ctypes.c_size_t()
        status = self.exchange(1, request, len(request), dest, len(dest), ctypes.byref(written))
        payload = dest.raw[:written.value]
        self.assertEqual(status, 3 if error is not None else 0, (len(saved), payload[:80]))
        if error is not None:
            self.assertTrue(payload.startswith(b"error "), payload)
            self.assertIn(error, payload)
            self.assertNotIn(b"save 1\n", payload)
        return payload

    def test_completed_id_corruption_cannot_reapply_a_command(self):
        saved = self.call(commands=b"x add\n")
        self.assertEqual(self.call(saved, b"x add\n"), saved)
        # Replaying either command yields the same counters and RNG, but a different deduplication set.
        altered = saved.replace(b"x add\n", b"y add\n")
        self.assertNotEqual(altered, saved)
        self.call(altered, b"x add\n", error=b"save checksum")
        self.assertEqual(self.call(saved, b"x add\n"), saved)

    def test_plan_typo_is_rejected_before_start(self):
        altered = self.plan.replace(b"rules 2 3\n", b"rules 9 3\n")
        self.assertNotEqual(altered, self.plan)
        self.call(commands=b"x add\n", plan=altered, error=b"plan checksum")

    def test_every_nonempty_truncated_save_fails_closed(self):
        saved = self.call(commands=b"crc add\nend queue 2\nledger tick 1\n")
        self.assertEqual(self.call(saved), saved)
        # No save block denotes a new session. Hosts must check for empty files separately.
        for cut in range(1, len(saved)):
            self.call(saved[:cut], b"new add\n", error=b"")
        self.assertIn(b"world sample.counter 4 6 2 ", self.call(saved, b"finish tick 1\n"))

    def test_same_rules_but_different_conflict_winner_requires_restore(self):
        sources = [BASE, BONUS]
        for name, step in (("left", 4), ("right", 4), ("third", 6)):
            source = self.work / name
            packages.create(source, "org.test." + name, patch="org.sample.base", step=step,
                            author="test", license="LicenseRef-Unassigned")
            sources.append(source)
        field = "sample.counter.step"
        first = self.export("first", sources, {field: "org.test.left"})
        other = self.export("other", sources, {field: "org.test.right"})
        self.assertIn(b"rules 4 3\n", first)
        self.assertIn(b"rules 4 3\n", other)
        saved = self.call(commands=b"delayed queue 8\n", plan=first)
        self.call(saved, b"deliver tick 8\n", plan=other, error=b"configuration")
        disabled = self.export("disabled", [BASE])
        self.call(saved, b"deliver tick 8\n", plan=disabled, error=b"configuration")
        restored = self.export("restored", reversed(sources), {field: "org.test.left"})
        self.assertEqual(first, restored)
        self.assertEqual(self.call(saved, b"deliver tick 8\n", restored),
                         self.call(commands=b"delayed queue 8\ndeliver tick 8\n", plan=first))

    def test_full_history_still_resumes_and_recognizes_old_ids(self):
        saved = b""
        for start in range(0, 4096, 256):
            commands = b"".join(b"id%d add\n" % n for n in range(start, start + 256))
            saved = self.call(saved, commands)
        self.assertIn(b"world sample.counter 8192 12288 0 ", saved)
        self.assertEqual(self.call(saved, b"id0 add\nid4095 add\n"), saved)
        self.call(saved, b"id4096 add\n", error=b"history limit")
        self.assertEqual(self.call(saved), saved)

    def test_unknown_module_state_and_schema_cannot_be_silently_discarded(self):
        saved = self.call(commands=b"advance add\n")
        body = saved.rsplit(b"crc ", 1)[0].replace(b"ledger\n", b"state future.extension 11\nledger\n")
        extended = body + b"crc %08x\nend\n" % zlib.crc32(body)
        self.call(extended, b"again add\n", error=b"replay")
        incompatible = self.work / "different schema"
        packages.duplicate(BONUS, incompatible, state_version=999)
        plan = self.export("future", [incompatible, BASE])
        self.call(saved, b"again add\n", plan=plan, error=b"configuration")
        self.assertEqual(self.call(saved), saved)

    def test_nul_byte_is_not_an_end_of_input_marker(self):
        self.call(commands=b"advance add\n\x00extra add\n", error=b"command ID")
        self.call(commands=b"advance add\x00ignored\n", error=b"operation")

    def test_short_output_buffer_preserves_the_callers_bytes(self):
        for commands, error in ((b"x add\n", None), (b"x add\nx tick 1\n", b"conflict")):
            expected = self.call(commands=commands, error=error)
            request = self.plan + b"commands\n" + commands
            sentinel = b"?" * len(expected)
            dest = ctypes.create_string_buffer(sentinel, len(sentinel))
            written = ctypes.c_size_t()
            status = self.exchange(1, request, len(request), dest, len(dest)-1, ctypes.byref(written))
            self.assertEqual(status, 2)
            self.assertEqual(written.value, len(expected))
            self.assertEqual(dest.raw, sentinel)


class PortableArchive(unittest.TestCase):
    def test_file_cannot_also_be_an_implicit_parent_directory(self):
        manifest = packages.validate(BASE)
        name = "manifest.json/model.gltf"
        manifest["changes"][0]["fields"]["model"] = name
        files = [("manifest.json", json.dumps(manifest)), (name, (BASE / "model.gltf").read_bytes())]
        with tempfile.TemporaryDirectory() as work:
            for index, entries in enumerate((files, reversed(files))):
                archive = Path(work) / f"set{index}.zip"
                output = Path(work) / f"installed{index}"
                with zipfile.ZipFile(archive, "w") as package:
                    for member, data in entries:
                        package.writestr(member, data)
                with self.subTest(index=index):
                    with self.assertRaises(packages.PackageError):
                        packages.validate(archive)
                    with self.assertRaises(packages.PackageError):
                        packages.install(archive, output)
                    with self.assertRaises(packages.PackageError):
                        packages.export_runtime([archive], "ci", output)
                    self.assertFalse(output.exists())
