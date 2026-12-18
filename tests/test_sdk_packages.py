"""Public SDK contract, using only small original inputs."""
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
from pathlib import Path
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import zlib

from sdk import packages

FIXTURES = Path(__file__).resolve().parents[1] / "sdk" / "fixtures"
BASE = FIXTURES / "base"
BONUS = FIXTURES / "bonus"


class PackagesTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_public_contract_per_profile(self):
        for profile in ("bw120", "ci"):
            dest = self.root / profile
            result = packages.export_runtime([BONUS, BASE], profile, dest)
            self.assertEqual(result, json.loads((dest / "runtime.json").read_bytes()))
            self.assertEqual(result["profile"], profile)
            self.assertEqual([p["id"] for p in result["packages"]], ["org.sample.base", "org.sample.bonus"])
            self.assertEqual(result["objects"]["sample.counter"], {"step": 2, "model": "model.gltf"})
            self.assertEqual(result["objects"]["sample.reward"], {"event": "counter.changed", "amount": 3})
            self.assertEqual((dest / "model.gltf").read_bytes(), (BASE / "model.gltf").read_bytes())

    def make(self, name, **options):
        dest = self.root / name
        packages.create(dest, f"org.test.{name}", author="Ștefan", license="LicenseRef-Unassigned",
                        patch="org.sample.base", **options)
        return dest

    def change(self, source, **updates):
        path = source / "manifest.json"
        existing = json.loads(path.read_bytes())
        path.write_text(json.dumps(existing | updates), encoding="utf-8")

    def test_dependency_order_is_independent_of_discovery(self):
        step, model = self.make("faster", step=7), self.make("tall", height=5)
        expected = packages.resolve([step, model, BASE, BONUS], "bw120")
        for order in itertools.permutations([BASE, BONUS, step, model]):
            self.assertEqual(expected, packages.resolve(order, "bw120"))
        item = expected["trace"]["sample.counter"]
        self.assertEqual(item["origin"], "org.sample.base")
        self.assertEqual(item["owners"], {"step": "org.test.faster", "model": "org.test.tall"})
        self.assertEqual(item["final"]["step"], 7)
        self.assertEqual(item["history"][1]["source"], "manifest.json#/changes/0")
        out = self.root / "runtime"
        result = packages.export_runtime([BASE, model, step, BONUS], "bw120", out)
        self.assertEqual((model / "model.gltf").read_bytes(), (out / "model.gltf").read_bytes())
        self.assertEqual(result, expected)
        self.assertNotEqual(result["config_sha256"], packages.resolve([BASE, BONUS, step, model], "ci")["config_sha256"])

    def test_conflict_requires_an_explicit_reversible_choice(self):
        left = self.make("left", step=4, height=2)
        right = self.make("right", step=6)
        paths = [BASE, right, left]
        with self.assertRaisesRegex(packages.PackageError, r"sample\.counter\.step.*org\.test\.left.*org\.test\.right"):
            packages.resolve(paths, "ci")
        key = "sample.counter.step"
        first = packages.resolve(paths, "ci", {key: "org.test.left"})
        other = packages.resolve(paths, "ci", {key: "org.test.right"})
        self.assertEqual(first["objects"]["sample.counter"]["step"], 4)
        self.assertEqual(other["objects"]["sample.counter"]["step"], 6)
        self.assertEqual(other["trace"]["sample.counter"]["owners"]["model"], "org.test.left")
        self.assertEqual(other["trace"]["sample.counter"]["history"][1]["applied"], ["model"])
        self.assertEqual(first["packages"], other["packages"])
        self.assertNotEqual(first["config_sha256"], other["config_sha256"])
        self.assertEqual(first, packages.resolve(reversed(paths), "ci", first["choices"]))
        with self.assertRaisesRegex(packages.PackageError, "unused decisions"):
            packages.resolve([BASE, left], "ci", {key: "org.test.left"})
        with self.assertRaisesRegex(packages.PackageError, "conflicting writes"):
            packages.resolve(paths, "ci", {key: "org.test.missing"})

    def test_resource_conflicts_compare_contents_and_paths(self):
        one, two = self.make("one", height=2), self.make("two", height=3)
        paths = [one, two, BASE]
        with self.assertRaisesRegex(packages.PackageError, r"sample\.counter\.model"):
            packages.resolve(paths, "ci")
        out = self.root / "loaded"
        packages.export_runtime(paths, "ci", out, {"sample.counter.model": "org.test.two"})
        self.assertEqual((out / "model.gltf").read_bytes(), (two / "model.gltf").read_bytes())
        shutil.copyfile(two / "model.gltf", one / "model.gltf")
        self.assertIn("sample.counter", packages.resolve(paths, "ci")["objects"])

    def test_dependency_errors_have_full_chain(self):
        top = self.make("top", step=7)
        dep = lambda name, version="1.0.0": {"id": name, "version": version}
        self.change(top, dependencies=[dep("org.sample.bonus")])
        with self.assertRaisesRegex(packages.PackageError, r"org.test.top -> org.sample.bonus -> org.sample.base.*missing"):
            packages.resolve([top, BONUS], "ci")
        v2 = self.root / "second"
        packages.duplicate(BASE, v2, version="2.0.0")
        with self.assertRaisesRegex(packages.PackageError, r"org.test.top -> org.sample.bonus -> org.sample.base.*2\.0\.0"):
            packages.resolve([v2, top, BONUS], "ci")
        self.change(v2, version="1.7.2", dependencies=[dep("org.test.top")])
        with self.assertRaisesRegex(packages.PackageError, r"org.sample.base -> org.test.top -> org.sample.bonus -> org.sample.base.*cycle"):
            packages.resolve([v2, top, BONUS], "ci")
        self.change(v2, dependencies=[])
        self.assertEqual(packages.resolve([v2, top, BONUS], "ci")["objects"]["sample.counter"]["step"], 7)

    def test_optional_dependencies_and_profiles(self):
        third = self.make("third", step=1)
        self.change(third, profiles=["ci"], dependencies=[
            {"id": "org.sample.base", "version": "^1.0.0"},
            {"id": "org.sample.bonus", "version": "^0.5.2", "optional": True},
        ])
        self.assertIsNone(packages.resolve([BASE, third], "ci")["dependencies"][1]["resolved"])
        with self.assertRaisesRegex(packages.PackageError, "unsupported profile bw120"):
            packages.resolve([third, BASE], "bw120")
        with self.assertRaisesRegex(packages.PackageError, "requires"):
            packages.resolve([third, BASE, BONUS], "ci")
        self.change(third, dependencies=[])
        with self.assertRaisesRegex(packages.PackageError, "requires a dependency"):
            packages.resolve([third, BASE], "ci")
        with self.assertRaisesRegex(packages.PackageError, "duplicate package"):
            packages.resolve([BASE, BASE], "ci")

    def test_replace_disable_and_restore_without_modifying_sources(self):
        disable = self.make("disable", step=1)
        replace = self.make("replace", step=1)
        deps = [{"id": "org.sample.bonus", "version": "1.0.0"}]
        self.change(disable, dependencies=deps, changes=[{"op": "disable", "id": "sample.reward"}])
        self.change(replace, dependencies=deps, changes=[{"op": "replace", "id": "sample.reward",
                                                        "fields": {"event": "counter.changed", "amount": 5}}])
        original = packages.resolve([BASE, BONUS], "ci")
        self.assertNotIn("sample.reward", packages.resolve([disable, BASE, BONUS], "ci")["objects"])
        paths = [replace, disable, BASE, BONUS]
        with self.assertRaisesRegex(packages.PackageError, r"sample\.reward\.\*"):
            packages.resolve(paths, "ci")
        enabled = packages.resolve(paths, "ci", {"sample.reward.*": "org.test.replace"})
        self.assertEqual(enabled["objects"]["sample.reward"]["amount"], 5)
        self.assertEqual(original, packages.resolve([BASE, BONUS], "ci"))
        self.change(disable, changes=[{"op": "disable", "id": "sample.counter"}])
        with self.assertRaisesRegex(packages.PackageError, "active counter"):
            packages.export_runtime([BASE, disable, BONUS], "ci", self.root / "out")
        self.assertFalse((self.root / "out").exists())

    def test_archive_roundtrip_relative_unicode_paths_and_fingerprints(self):
        src = self.make("custom", height=4)
        (src / "Formă nouă").mkdir()
        path = "Formă nouă/triunghi înalt.gltf"
        (src / "model.gltf").rename(src / path)
        self.change(src, changes=[{"op": "patch", "id": "sample.counter", "fields": {"model": path}}])
        zip1, zip2 = self.root / "mod știință.zip", self.root / "copy.zip"
        packages.pack(src, zip1)
        packages.pack(zip1, zip2)
        self.assertEqual(zip1.read_bytes(), zip2.read_bytes())
        installed = self.root / "Instalat Mihăiță"
        before = packages.resolve([BASE, src], "ci")
        packages.install(zip2, installed)
        self.assertEqual(before, packages.resolve([BASE, installed], "ci"))
        standard = self.root / "ordinary.zip"
        with zipfile.ZipFile(standard, "w", zipfile.ZIP_DEFLATED) as z:
            for file in sorted(src.rglob("*"), reverse=True):
                z.write(file, file.relative_to(src))
        self.assertEqual(before, packages.resolve([BASE, standard], "ci"))
        runtime = self.root / "Sesiune"
        exported = packages.export_runtime([standard, BASE], "ci", runtime)
        self.assertEqual(exported["objects"]["sample.counter"]["model"], "model.gltf")
        self.assertEqual(exported["trace"]["sample.counter"]["final"]["model"], path)
        self.assertEqual(exported["config_sha256"], before["config_sha256"])
        self.assertNotIn(str(self.root), json.dumps(exported))
        self.assertEqual((src / path).read_bytes(), (runtime / "model.gltf").read_bytes())

    def test_failed_or_concurrent_output_cannot_replace_existing_data(self):
        destination = self.root / "new"
        with patch("sdk.bridge.write_plan", side_effect=ValueError("not supported")):
            with self.assertRaisesRegex(ValueError, "not supported"):
                packages.export_runtime([BASE], "ci", destination)
        self.assertEqual(list(self.root.iterdir()), [])
        destination.mkdir()
        (destination / "keep").write_text("unchanged")
        for operation in (packages.install, packages.duplicate, packages.pack):
            with self.assertRaisesRegex(packages.PackageError, "already exists"):
                operation(BASE, destination)
        with self.assertRaisesRegex(packages.PackageError, "already exists"):
            packages.export_runtime([BASE], "ci", destination)
        self.assertEqual((destination / "keep").read_text(), "unchanged")
        with self.assertRaisesRegex(packages.PackageError, "inside a source"):
            packages.pack(destination, destination / "mod.zip")

    def test_hidden_or_executable_files_and_links_are_not_data(self):
        copy = self.root / "package"
        packages.install(BASE, copy)
        for name in (".hint", "payload.gd", "loader.so", "native.dll", "textures.png", "NUL.json"):
            with self.subTest(name=name):
                (copy / name).write_bytes(b"unexpected")
                with self.assertRaises(packages.PackageError):
                    packages.validate(copy)
                (copy / name).unlink()
        if sys.platform != "win32":
            (copy / "model.gltf").unlink()
            (copy / "model.gltf").symlink_to(BASE / "model.gltf")
            with self.assertRaisesRegex(packages.PackageError, "links forbidden"):
                packages.validate(copy)

    def test_zip_unsafe_members_and_budgets_are_refused(self):
        link = zipfile.ZipInfo("link")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        for member in ("../escape", "/absolute", "a\\b.gltf", "C:/file", "CON.txt", ".hidden/info",
                       "MANIFEST.JSON", "trailing./test", " .x", "x:y", link):
            with self.subTest(member=member):
                path = self.root / "invalid.zip"
                with zipfile.ZipFile(path, "w") as archive:
                    archive.write(BASE / "manifest.json", "manifest.json")
                    archive.writestr(member, b"x")
                with self.assertRaises(packages.PackageError):
                    packages.install(path, self.root / "installed")
                self.assertFalse((self.root / "installed").exists())
                self.assertFalse((self.root / "escape").exists())
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("payload.gltf", b"0" * (packages.MAX_BYTES + 1))
        with self.assertRaisesRegex(packages.PackageError, "exceeds"):
            packages.validate(path)

    def test_invalid_manifest_is_rejected_with_context(self):
        copy = self.root / "package"
        packages.install(BASE, copy)
        original = packages.validate(copy)
        invalids = (
            {"id": "No whitespace"}, {"id": "../etc"}, {"version": "0.01.1"}, {"version": "1.x"},
            {"api": True}, {"api": 2}, {"permissions": ["native"]}, {"code": "ignored"},
            {"state_version": False}, {"author": ""}, {"profiles": ["ci", "ci"]},
            {"changes": [{"op": "unknown", "id": "sample.counter"}]},
            {"changes": [{"op": "patch", "id": "sample.counter", "fields": {"step": False}}]},
            {"changes": [{"op": "patch", "id": "sample.counter", "fields": {"step": 1001}}]},
            {"changes": [{"op": "patch", "id": "sample.counter", "fields": {"script": "unused"}}]},
            {"changes": [{"op": "patch", "id": "sample.reward", "fields": {"event": "custom"}}]},
        )
        for invalid in invalids:
            with self.subTest(invalid=invalid):
                self.change(copy, **(original | invalid))
                with self.assertRaisesRegex(packages.PackageError, r"manifest\.json"):
                    packages.validate(copy)
        path = copy / "manifest.json"
        path.write_text('{\n "id": }')
        with self.assertRaisesRegex(packages.PackageError, r"manifest\.json:2:8"):
            packages.validate(copy)
        path.write_text('{"api":1,"api":1}')
        with self.assertRaisesRegex(packages.PackageError, "duplicate JSON"):
            packages.validate(copy)

    def test_only_bounded_inline_geometry_is_accepted(self):
        copy = self.root / "shape"
        packages.install(BASE, copy)
        path = copy / "model.gltf"
        valid = path.read_bytes()
        for section, key, value in (
            ("buffers", "uri", "https://invalid.invalid/data"),
            ("buffers", "uri", "../private.bin"),
            ("buffers", "uri", packages.URI + "bad"),
            ("buffers", "byteLength", 44),
            ("nodes", "script", "code"),
            ("accessors", "count", 6),
            ("accessors", "max", [1, 2, 0]),
            ("accessors", "byteOffset", 2),
            ("accessors", "componentType", 5123),
            ("bufferViews", "target", True),
        ):
            with self.subTest(key=key):
                data = json.loads(valid)
                data[section][0][key] = value
                path.write_text(json.dumps(data))
                with self.assertRaisesRegex(packages.PackageError, "model.gltf"):
                    packages.validate(copy)
        data = json.loads(valid)
        data["images"] = [{"uri": "external.png"}]
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(packages.PackageError, "unknown keys"):
            packages.validate(copy)

    def test_clean_public_cli_offline_create_edit_install_export(self):
        # A separate Python process with no site packages or project tree.
        public = self.root / "SDK"
        sdk = public / "sdk"
        sdk.mkdir(parents=True)
        for name in ("__init__.py", "__main__.py", "packages.py", "bridge.py"):
            shutil.copyfile(BASE.parents[1] / name, sdk / name)

        def run(*args, expected=0):
            result = subprocess.run([sys.executable, "-ES", "-m", "sdk", *args], cwd=public,
                                    timeout=8, text=True, capture_output=True)
            self.assertEqual(result.returncode, expected, result.stderr)
            if expected:
                return result.stderr
            return json.loads(result.stdout)

        run("create", "--id", "org.exemplu.date", "--step", "8", "--height", "3",
            "--output", "Inițial", "--author", "Alex", "--license", "LicenseRef-Unassigned")
        before = run("validate", "Inițial")
        run("duplicate", "Inițial", "-o", "În lucru", "--step", "12", "--version", "2.0.0", "--state-version", "2")
        run("pack", "În lucru", "-o", "împachetat.zip")
        run("install", "împachetat.zip", "-o", "instalat")
        self.assertIn("already exists", run("install", "împachetat.zip", "-o", "instalat", expected=2))
        preview = run("preview", "instalat", "--profile", "ci", "--inspect", "sample.counter")
        self.assertEqual(preview["final"]["step"], 12)
        plan = run("export", "instalat", "--profile", "ci", "-o", "sesiune țară")
        self.assertEqual(plan["packages"][0]["state_version"], 2)
        self.assertEqual(plan["objects"]["sample.counter"]["step"], 12)
        self.assertEqual(before, run("validate", "Inițial"))
        self.assertEqual(json.loads((public / "sesiune țară" / "model.gltf").read_bytes())["accessors"][0]["max"], [1, 3, 0])

    def test_two_installers_cannot_overwrite_one_another(self):
        target = self.root / "shared"

        def install(source):
            try:
                return packages.install(source, target)
            except (FileExistsError, packages.PackageError):
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(install, [BASE, BONUS], timeout=5))
        self.assertEqual(outcomes.count(None), 1)
        self.assertEqual(packages.validate(target)["id"], (outcomes[0] or outcomes[1])["id"])
        self.assertEqual(list(self.root.iterdir()), [target])

    def test_optional_media_imports_are_validated_and_staged_explicitly(self):
        def chunk(tag, data):
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

        image = self.root / "pixel.png"
        audio = self.root / "sample.wav"
        locale = self.root / "română.json"
        image.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
                          + chunk(b"IDAT", zlib.compress(b"\x00\x01\x02\x03")) + chunk(b"IEND", b""))
        audio.write_bytes(struct.pack("<4sI8sIHHIIHH4sIh", b"RIFF", 38, b"WAVEfmt ", 16, 1, 1,
                                      44100, 88200, 2, 16, b"data", 2, 0))
        locale.write_text('{"locale":"ro-RO","messages":{"test.counter":"Contor în lucru"}}', encoding="utf-8")
        folder, dest = self.root / "source", self.root / "runtime"
        inputs = dict(image=image, audio=audio, translations=locale)
        packages.create(folder, "org.creator.media", author="Tester", license="LicenseRef-Unassigned", **inputs)
        result = packages.export_runtime([folder], "ci", dest)
        self.assertIn("staged only", result["media_usage"])
        for key, file in inputs.items():
            with self.subTest(key=key):
                self.assertEqual((dest / result["objects"]["sample.media"][key]).read_bytes(), file.read_bytes())
                file.write_bytes(file.read_bytes() + b"bad")
                with self.assertRaises(packages.PackageError):
                    packages.create(self.root / "invalid", "org.creator.bad", author="Tester",
                                    license="LicenseRef-Unassigned", **{key: file})
                self.assertFalse((self.root / "invalid").exists())

    def test_authors_can_generate_the_shipped_fixtures_through_public_api(self):
        for name, options in (("base", {"step": 2, "height": 1}),
                              ("bonus", {"patch": "org.sample.base", "reward": 3})):
            with self.subTest(name=name):
                output = self.root / name
                packages.create(output, "org.sample." + name, author="SDK acceptance fixtures",
                                license="LicenseRef-Unassigned", **options)
                self.assertEqual(packages.validate(output), packages.validate(FIXTURES / name))
                self.assertEqual({p.name: p.read_bytes() for p in output.iterdir()},
                                 {p.name: p.read_bytes() for p in (FIXTURES / name).iterdir()})

    def test_limit_rejects_excess_sources_before_publishing(self):
        def excessive():
            for _ in range(packages.MAX_PACKAGES + 1):
                yield BASE
            self.fail("loader consumed data past its entry budget")

        for invoke in (lambda: packages.resolve(excessive(), "ci"),
                       lambda: packages.export_runtime(excessive(), "ci", self.root / "output")):
            with self.assertRaisesRegex(packages.PackageError, "at most"):
                invoke()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_archive_rejects_hidden_dos_flags_and_directory_aliases(self):
        path = self.root / "hidden.zip"
        for flag in (stat.FILE_ATTRIBUTE_HIDDEN, stat.FILE_ATTRIBUTE_SYSTEM):
            info = zipfile.ZipInfo("manifest.json")
            info.external_attr = flag
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr(info, (BASE / "manifest.json").read_bytes())
                archive.write(BASE / "model.gltf", "model.gltf")
            with self.assertRaisesRegex(packages.PackageError, "unsupported ZIP"):
                packages.validate(path)
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("Data/a", b"x")
            archive.writestr("data/b", b"y")
        with self.assertRaisesRegex(packages.PackageError, "case collision"):
            packages.validate(path)
