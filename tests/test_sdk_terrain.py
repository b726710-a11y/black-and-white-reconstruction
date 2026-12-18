"""Independent terrain checks. All data is generated in memory."""
import itertools
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from mods import terrain as editor
from sdk import packages, terrain


def landscape(blocks=((1, 2),), altitude=20):
    """Minimal LND geometry, with deliberately stale seam copies."""
    data = bytearray(1052 + 2520 * len(blocks))
    struct.pack_into("<I", data, 0, len(blocks) + 1)
    struct.pack_into("<I", data, 1036, 2520)
    for index, (bx, bz) in enumerate(blocks):
        data[4 + bx * 32 + bz] = index + 1
        start = 1052 + index * 2520
        struct.pack_into("<IffII", data, start + 2312, index + 1, 160 * bx, 160 * bz, bx, bz)
        for u in range(17):
            for v in range(17):
                data[start + (u * 17 + v) * 8 + 4] = altitude if max(u, v) < 16 else 254
    return data


class TerrainTest(unittest.TestCase):
    def test_absolute_coordinates_and_non_authoritative_seam_copy(self):
        data = landscape(((1, 2), (2, 2)))
        data[1052 + 2520 + 4] = 60
        mesh = terrain.decode(data).geometry()
        self.assertEqual(len(mesh.vertices), 33 * 17)
        self.assertEqual(len(mesh.triangles), 1024)
        self.assertIsNone(mesh.height(0, 0))
        self.assertEqual(mesh.height(320, 320), 60 * 0.67)
        self.assertEqual(mesh.height(310, 320), 20 * 0.67)
        self.assertAlmostEqual(mesh.height(315, 320), 40 * 0.67)
        self.assertAlmostEqual(mesh.height(325, 320), 40 * 0.67)
        self.assertEqual(mesh.pick(320, 320).cell, (320, 320))
        self.assertEqual(mesh.height(480, 320), 0.0)
        self.assertIsNone(mesh.height(480.01, 320))
        self.assertEqual(mesh.dry_cells, editor.parse(data).cells)

    def test_both_diagonals_choose_the_same_triangle_as_height_queries(self):
        for flags, faces, queries in [
            (0x00, ((0, 3, 1), (3, 0, 2)), [(7.5, 2.5, 0, 50), (2.5, 7.5, 1, 40), (5, 5, 0, 50)]),
            (0x80, ((2, 1, 0), (1, 2, 3)), [(2.5, 2.5, 0, 25), (7.5, 7.5, 1, 65), (5, 5, 0, 40)]),
        ]:
            with self.subTest(flags=flags):
                data = landscape()
                data[1052 + 6] = flags
                for index, value in ((0, 10), (17, 50), (1, 30), (18, 90)):
                    data[1052 + index * 8 + 4] = value
                mesh = terrain.decode(data).geometry()
                self.assertEqual(mesh.triangles[:2], faces)
                for dx, dz, face, expected in queries:
                    x, z = 160 + dx, 320 + dz
                    hit = mesh.pick(x, z)
                    self.assertEqual(hit.triangle, face)
                    self.assertEqual(hit.cell, (160, 320))
                    self.assertAlmostEqual(hit.position[1], 0.67 * expected)
                    self.assertEqual(mesh.height(x, z), hit.position[1])
                    self.assertAlmostEqual(sum(hit.weights), 1.0)
                    for axis in range(3):
                        point = sum(w * mesh.vertices[i][axis] for w, i in zip(hit.weights, faces[face]))
                        self.assertAlmostEqual(point, hit.position[axis])

    def test_only_dry_vertices_are_eligible_for_placement(self):
        data = landscape()
        for index, flags in enumerate((0x10, 0x20, 0x40, 0x80)):
            data[1052 + index * 8 + 6] = flags
        data[1052 + 4 * 8 + 4] = 4
        data[1052 + 5 * 8 + 4] = 5
        decoded = terrain.decode(data)
        mesh = decoded.geometry()
        self.assertEqual(mesh.dry_cells, editor.parse(data).cells)
        self.assertEqual(len(mesh.dry_cells), 252)
        self.assertEqual(mesh.height(160, 320), 20 * 0.67)
        self.assertNotIn((160, 320), mesh.dry_cells)
        self.assertEqual(mesh.dry_cells[160, 350], 20)
        self.assertNotIn((160, 360), mesh.dry_cells)
        self.assertEqual(mesh.dry_cells[160, 370], 5)
        changed = decoded.geometry({(160, 320): 255, (160, 360): 5, (160, 370): 0})
        self.assertNotIn((160, 320), changed.dry_cells)
        self.assertEqual(changed.dry_cells[160, 360], 5)
        self.assertNotIn((160, 370), changed.dry_cells)
        self.assertEqual(mesh.vertices, decoded.geometry().vertices)

    def test_legacy_editor_fixture_and_invalid_headers(self):
        from mods.test_core import grid_bytes

        data = grid_bytes()
        self.assertEqual(terrain.decode(data).geometry().dry_cells, editor.parse(data).cells)
        for key in (0, 4 + 32 * 2 + 2, 1036, 1068, 1072 + 2312):
            broken = bytearray(data)
            broken[key] = 0
            with self.assertRaises(ValueError):
                terrain.decode(broken)
        bad_origin = landscape()
        struct.pack_into("<f", bad_origin, 1052 + 2312 + 4, 0.0)
        alias = landscape()
        alias[4] = 1
        for invalid in (bad_origin, alias, data[:1060], data[:-1], b"", bytes(1052)):
            with self.assertRaises(ValueError):
                terrain.decode(invalid)

    def test_sparse_terrain_gaps_and_finite_query_contract(self):
        mesh = terrain.decode(landscape(((1, 2), (3, 2)))).geometry()
        self.assertEqual(mesh.height(320, 320), 0.0)
        self.assertIsNone(mesh.height(330, 320))
        self.assertIsNone(mesh.pick(479.99, 320))
        self.assertEqual(mesh.height(480, 320), 20 * 0.67)
        for value in (float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                mesh.pick(value, 320)

    def test_absolute_overrides_are_bounded_and_leave_input_unchanged(self):
        model = terrain.synthetic()
        original = model.geometry()
        with self.assertRaises(TypeError):
            model.cells[160, 320] = terrain.Sample(22)
        alternate = model.geometry({(160, 320): 50})
        self.assertEqual(alternate.height(160, 320), 33.5)
        self.assertEqual(original.height(160, 320), 13.4)
        self.assertEqual(original.triangles, alternate.triangles)
        self.assertEqual(original, model.geometry())
        for invalid in ({(0, 0): 10}, {(320, 320): 20}, {(160, 320): 256}, {(160, 320): True},
                        {(160, 320): -1}, {(160, 320): 25.0}, {(160.0, 320): 50}):
            with self.assertRaises(ValueError):
                model.geometry(invalid)

    def test_public_override_packages_and_conflicts(self):
        options = dict(author="Ana", license="LicenseRef-Unassigned")
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            base, first, second, archive = [folder / label for label in ("Base", "A", "B", "Strat.zip")]
            packages.create_terrain(base, "org.example.base", {"x160_z320": 30}, **options)
            packages.create_terrain(first, "org.example.a", {"x170_z320": 40, "x160_z320": 50},
                                    patch="org.example.base", **options)
            packages.create_terrain(second, "org.example.b", {"x160_z330": 60, "x160_z320": 70},
                                    patch="org.example.base", **options)
            packages.pack(base, archive)
            sources = [archive, first, second]
            key = "sample.terrain.x160_z320"
            for profile in ("bw120", "ci"):
                with self.assertRaisesRegex(packages.PackageError, r"sample\.terrain\.x160_z320.*org.example.a.*org.example.b"):
                    packages.resolve(sources, profile)
                for winner, height in (("org.example.a", 50), ("org.example.b", 70)):
                    for order in itertools.permutations(sources):
                        plan = packages.resolve(order, profile, {key: winner})
                        overlay = terrain.coordinates(plan["objects"]["sample.terrain"])
                        self.assertEqual(overlay, {(160, 320): height, (170, 320): 40, (160, 330): 60})
                        selected = terrain.synthetic().geometry(overlay)
                        self.assertEqual(selected.height(160, 320), height * 0.67)
                        self.assertEqual(plan["trace"]["sample.terrain"]["owners"]["x160_z320"], winner)
                self.assertEqual(packages.resolve([archive], profile)["objects"]["sample.terrain"], {"x160_z320": 30})

    def test_malformed_overrides_cannot_enter_ordinary_packages(self):
        options = dict(author="Ana", license="LicenseRef-Unassigned")
        self.assertEqual(terrain.coordinates({"x0_z5110": 0, "x5110_z0": 255}), {(0, 5110): 0, (5110, 0): 255})
        with tempfile.TemporaryDirectory() as work:
            dest = Path(work) / "invalid"
            for fields in ({"x160_z320": True}, {"x160_z320": -1}, {"x160_z320": 256}, {"x160_z320": 20.0},
                           {"x160_z320": "20"}, {"x00_z0": 1}, {"x10_z070": 1}, {"x10_z21": 1},
                           {"x5120_z0": 1}, {"x0_z5120": 1}, {"x0_z0\n": 1}, {"model": 1}, {}):
                with self.subTest(fields=fields):
                    with self.assertRaisesRegex(packages.PackageError, "manifest.json#/changes/0/fields"):
                        packages.create_terrain(dest, "org.example.bad", fields, **options)
                    self.assertFalse(dest.exists())

    def test_creator_cli_uses_same_terrain_contract(self):
        with tempfile.TemporaryDirectory() as work:
            dest = Path(work) / "Spațiu de test"
            args = [sys.executable, "-m", "sdk", "create-terrain", "--author", "Ana",
                    "--license", "LicenseRef-Unassigned", "--id", "org.example.cli", "-o", str(dest)]
            options = dict(cwd=Path(__file__).resolve().parents[1], text=True, capture_output=True, timeout=8)
            bad = subprocess.run(args + ["--set", "x160_z320=50", "--set", "x160_z320=25"], **options)
            self.assertEqual(bad.returncode, 2)
            self.assertFalse(dest.exists())
            repeated = ["--profile", "bw120", "--beacon", "x160_z320", "--beacon", "x170_z320"]
            self.assertEqual(subprocess.run(args + repeated, **options).returncode, 2)
            self.assertFalse(dest.exists())
            good = subprocess.run(args + ["--set", "x160_z330=25", "--set", "x160_z320=50",
                                          "--set", "x90_z320=12"], **options)
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(json.loads(good.stdout)["id"], "org.example.cli")
            fields = packages.resolve([dest], "ci")["objects"]["sample.terrain"]
            self.assertEqual(list(fields), ["x90_z320", "x160_z320", "x160_z330"])
            self.assertEqual(terrain.coordinates(fields), {(90, 320): 12, (160, 320): 50, (160, 330): 25})

    def test_disabling_a_layer_restores_the_original_surface(self):
        options = dict(author="Ana", license="LicenseRef-Unassigned")
        with tempfile.TemporaryDirectory() as work:
            base, removal = Path(work) / "base", Path(work) / "removal"
            packages.create_terrain(base, "org.example.layer", {"x160_z320": 50}, **options)
            packages.create_terrain(removal, "org.example.disable", {"x160_z320": 60},
                                    patch="org.example.layer", **options)
            data = packages.validate(removal)
            data["changes"] = [{"op": "disable", "id": "sample.terrain"}]
            (removal / "manifest.json").write_text(json.dumps(data), encoding="utf-8")
            disabled = packages.resolve([base, removal], "ci")
            self.assertNotIn("sample.terrain", disabled["objects"])
            restored = terrain.synthetic().geometry(terrain.coordinates(disabled["objects"].get("sample.terrain", {})))
            self.assertEqual(restored, terrain.synthetic().geometry())

    def test_comparator_detects_glb_drift_using_only_generated_data(self):
        from tools.check_terrain import compare

        raw = landscape()
        mesh = terrain.decode(raw).geometry()
        vertices = b"".join(struct.pack("<fff", *point) for point in mesh.vertices)
        indices = b"".join(struct.pack("<III", *face) for face in mesh.triangles)
        header = {
            "asset": {"version": "2.0"}, "nodes": [{"mesh": 0}],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
            "buffers": [{"byteLength": len(vertices) + len(indices)}],
            "bufferViews": [
                {"buffer": 0, "byteLength": len(vertices)},
                {"buffer": 0, "byteOffset": len(vertices), "byteLength": len(indices)},
            ],
            "accessors": [
                {"bufferView": 0, "componentType": 5126, "type": "VEC3", "count": len(mesh.vertices)},
                {"bufferView": 1, "componentType": 5125, "type": "SCALAR", "count": len(mesh.triangles) * 3},
            ],
        }
        metadata = json.dumps(header).encode()
        metadata += b" " * (-len(metadata) % 4)

        def model(binary):
            return (struct.pack("<4sIII4s", b"glTF", 2, 28 + len(metadata) + len(binary), len(metadata), b"JSON")
                    + metadata + struct.pack("<I4s", len(binary), b"BIN\0") + binary)

        result = compare(raw, model(vertices + indices))
        self.assertEqual(result["centroids_checked"], 512)
        self.assertEqual(result["dry_planning_samples"], 256)
        with self.assertRaisesRegex(ValueError, "position mismatch"):
            compare(raw, model(vertices[:4] + struct.pack("<f", 0.0) + vertices[8:] + indices))
        with self.assertRaisesRegex(ValueError, "diagonal"):
            compare(raw, model(vertices + struct.pack("<III", 2, 1, 0) + indices[12:]))
        with self.assertRaisesRegex(ValueError, "header"):
            compare(raw, model(vertices + indices)[:-1])
