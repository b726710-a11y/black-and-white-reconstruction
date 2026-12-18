"""Public checks use only generated fixtures."""
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

from . import package, model, terrain, compiler


def grid_bytes():
    pairs = [(x,z) for x in range(2, 6) for z in range(2, 6)]
    data = bytearray(1052 + 20 + len(pairs)*2520)
    struct.pack_into("<I", data, 0, len(pairs)+1)
    struct.pack_into("<6I", data, 1028, 0, 0, 2520, 0, 0, 1)
    struct.pack_into("<I", data, 1068, 4)
    for i, (x,z) in enumerate(pairs, 1):
        data[4+32*x+z] = i
        start = 1072 + 2520*(i-1)
        struct.pack_into("<IffII", data, start+2312, i, 160*x, 160*z, x, z)
        for j in range(289):
            data[start+j*8+4] = 15
    return bytes(data)


class TerrainTests(unittest.TestCase):
    def test_base_and_optional_terrain_roots(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            game = root/"Game"
            land = game/"DATA/landscape"
            land.mkdir(parents=True)
            (land/"LAND1.LND").write_bytes(grid_bytes())
            self.assertEqual(terrain.load("island",game),terrain.load("island",land))
            with self.assertRaisesRegex(ValueError,"Creature Isle"):
                terrain.load("ci-arch",game)
            addon = game/"creatureisle/Data/Landscape"
            addon.mkdir(parents=True)
            file = addon/"MPM_3P_2.lnd"
            file.write_bytes(grid_bytes())
            grid = terrain.load("ci-arch",game)
            project = model.starter("ci-arch",grid)
            self.assertIn(b"CreatureIsle\\Data\\Landscape\\mpm_3p_2.lnd",compiler.render(project,grid))
            self.assertEqual(package.read(self.save_bundle(root,project,grid)),project)
            file.rename(root/"outside")
            file.symlink_to(root/"outside")
            with self.assertRaises(ValueError):
                terrain.load("ci-arch",game)

    @staticmethod
    def save_bundle(root,project,grid):
        archive = root/"map.zip"
        archive.write_bytes(package.bundle(project,grid))
        return archive

    def test_cells(self):
        data = bytearray(grid_bytes())
        data[1072+6] = 0x40
        data[1072+12] = 2
        grid = terrain.parse(data)
        self.assertEqual(len(grid.cells), 4094)
        self.assertNotIn((320,320), grid.cells)
        self.assertNotIn((320,330), grid.cells)
        self.assertEqual(grid.slope(400,400,40), 0)
        self.assertEqual(grid.slope(330,330,20), 256)
        self.assertEqual(grid.cells[950,950], 15)

    def test_invalid_blocks(self):
        original = grid_bytes()
        for data in (b"", original[:-1], bytes(1052), original[:1071]):
            with self.assertRaises(ValueError):
                terrain.parse(data)
        for offset in (0, 4+2*32+2, 1036, 1068, 1072+2312):
            data = bytearray(original)
            data[offset] = 0
            with self.assertRaises(ValueError):
                terrain.parse(data)

    def test_local_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)/"Landscape"
            directory.mkdir()
            path = directory/terrain.LANDS["island"]
            path.write_bytes(grid_bytes())
            self.assertEqual(len(terrain.load("island",directory).cells),4096)
            path = path.rename(directory/path.name.lower())
            self.assertEqual(len(terrain.load("island",directory).cells),4096)
            path.rename(Path(tmp)/"other")
            path.symlink_to(Path(tmp)/"other")
            with self.assertRaises(ValueError):
                terrain.load("island",directory)


class Maps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.grid = terrain.parse(grid_bytes())
        cls.project = model.starter("delta", cls.grid)

    def test_released_archives(self):
        root = Path(__file__).resolve().parents[1]
        kit = root/"community" if terrain.LOCAL else root
        rows = json.loads((kit/"STATUS.json").read_text())["examples"]
        self.assertEqual(len(rows),12)
        self.assertEqual({e["terrain"] for e in rows},set(terrain.LANDS))
        self.assertEqual({e["file"] for e in rows},{p.name for p in (kit/"examples").glob("*.json")})
        for row in rows:
            with self.subTest(row["file"]):
                source = kit/"examples"/row["file"]
                recipe = package.read(source)
                self.assertEqual(recipe.title,row["name"])
                self.assertEqual(recipe.land,row["terrain"])
                self.assertEqual(recipe.select("home")[0].options["people"],row["in_game_population"])
                raw = package.bundle(recipe)
                self.assertEqual(hashlib.sha256(raw).hexdigest(),row["zip_sha256"])
                self.assertEqual(package.encode(package.unbundle(raw)),source.read_bytes())

    def test_cli_reports_exact_file_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            land = directory/terrain.LANDS[self.project.land]
            land.parent.mkdir()
            land.write_bytes(grid_bytes())
            for name,raw in [("map.json",json.dumps(self.project.data()).encode()),
                             ("map.zip",package.bundle(self.project,self.grid))]:
                path = directory/name
                path.write_bytes(raw)
                out = subprocess.check_output([sys.executable,"-m","mods.cli","--landscapes",
                                               directory,"check",path],timeout=5,text=True,
                                              cwd=Path(__file__).resolve().parents[1])
                self.assertEqual(out.split()[-1],hashlib.sha256(raw).hexdigest())

    def test_roundtrip(self):
        p = self.project
        self.assertEqual(p,model.starter("delta",self.grid))
        self.assertEqual(p,package.decode(package.encode(p)))
        raw = package.bundle(p,self.grid)
        self.assertEqual(p,package.unbundle(raw))
        self.assertEqual(raw,package.bundle(package.unbundle(raw),self.grid))
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            path = "Scripts/Playgrounds/"+package.filename(p)
            self.assertEqual(z.namelist(), ["project.json",path,"README.txt"])
            self.assertEqual(z.read(path),compiler.render(p,self.grid))

    def test_render(self):
        p = deepcopy(self.project)
        p.title = "Insula de gheață"
        text = compiler.render(p,self.grid)
        self.assertIn(b'Insula de gheata',text)
        self.assertEqual(text.count(b"CREATE_VILLAGER_POS("),20)
        self.assertEqual(text.count(b"CREATE_NEW_TREE("),40)
        self.assertEqual(text.count(b"CREATE_CITADEL("),1)
        self.assertNotIn(b"\n",text.replace(b"\r\n",b""))
        self.assertNotEqual(package.filename(p),package.filename(self.project))

    def test_constraints(self):
        p, grid = deepcopy(self.project), deepcopy(self.grid)
        p.items[0].x += 10
        p.items[-1] = deepcopy(p.items[1])
        with self.assertRaises(ValueError):
            p.ready(grid)
        p = deepcopy(self.project)
        home = p.items[0]
        self.assertTrue(p.placement(model.piece("field",home.x,home.z),grid))
        self.assertTrue(p.placement(model.piece("field",0,0),grid))
        grid.cells[home.x,home.z] = 100
        with self.assertRaises(ValueError):
            p.ready(grid)
        p.items.remove(p.select("temple")[0])
        self.assertEqual(package.decode(package.encode(p)),p)
        with self.assertRaises(ValueError):
            package.bundle(p,self.grid)

    def test_untrusted_project(self):
        for key,bad in [("version",True),("title",'a"'),("title","abc\n"),
                        ("author","  "),("land","../Land1"),("items",[None]),("extra",1)]:
            obj = self.project.data()
            obj[key] = bad
            with self.assertRaises(ValueError):
                model.from_data(obj)
        for key, bad in [("people",True),("food",1.3),("power","a"),("tribe","hi"),("wood",99999)]:
            obj = self.project.data()
            obj["items"][0]["options"][key] = bad
            with self.assertRaises(ValueError):
                model.from_data(obj)
        for data in (b'{',b'{"version":1,"version":2}',b"[]"*30000,b"["*5000,b"\xff"):
            with self.assertRaises(ValueError):
                package.decode(data)

    def test_modified_archives(self):
        raw = package.bundle(self.project,self.grid)
        extra = io.BytesIO(raw)
        with zipfile.ZipFile(extra,"a") as z:
            z.writestr("../foreign",b"unexpected")
        for changed in (raw[:-12],b"x",extra.getvalue(),raw+b"!",raw.replace(b"_FIELD",b"_FIELX"),
                        raw.replace(b"Scripts/",b"../data/"),bytes(package.MAX_BUNDLE+1)):
            with self.assertRaises(ValueError):
                package.unbundle(changed)

    def test_replace(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"original.json"
            raw = package.encode(self.project)
            package.write(path,raw)
            self.assertEqual(package.read(path),self.project)
            with self.assertRaises(FileExistsError):
                package.write(path,b"other")
            link = path.with_name("link.json")
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                package.write(link,b"bad",replace=True)
            self.assertEqual(path.read_bytes(),raw)
