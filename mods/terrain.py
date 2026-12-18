"""Local placement checks. No textures, models or landscape bytes in workshop files."""
from dataclasses import dataclass
from functools import lru_cache
import math
from pathlib import Path
import struct

# Logical identifiers are the only landscape data stored in the editable format.
LANDS = {
    "delta": "Multi_Player/MPM_2P_1.lnd",
    "coves": "Multi_Player/MPM_3P_1.lnd",
    "ridge": "Multi_Player/MPM_4P_1.lnd",
    "island": "Land1.lnd",
    "valley": "Land2.lnd",
    "dawn": "Land3.lnd",
    "cliffs": "Land4.lnd",
    "plains": "Land5.lnd",
    "ci-bays": "mpm_2p_2.lnd",
    "ci-arch": "mpm_3p_2.lnd",
    "ci-reef": "mpm_4p_2.lnd",
    "ci-island": "CreatureIsles/Isle01.lnd",
}

LOCAL = (Path(__file__).resolve().parents[1] / "play/mod_adapter.py").is_file()


def check(test, why):
    if not test:
        raise ValueError(why)


def landscape_path(land):
    check(land in LANDS, "Teren necunoscut.")
    folder = "CreatureIsle/" if land.startswith("ci-") else ""
    return folder+"Data/Landscape/"+LANDS[land]


@dataclass
class Terrain:
    cells: dict  # world coordinate pair at 10-unit intervals -> dry altitude

    def __post_init__(self):
        check(bool(self.cells), "Terenul nu are celule uscate.")
        x, z = zip(*self.cells)
        self.bounds = min(x)-45, min(z)-45, max(x)+45, max(z)+45

    def slope(self, x, z, radius):
        heights = []
        for u, v in offsets(radius):
            h = self.cells.get((x+u, z+v))
            if h is None:
                return 256
            heights.append(h)
        return max(heights)-min(heights)

    def smooth(self, count):
        """Locate flat, separated clearings. Stable tie-breaks across machines."""
        points = sorted((self.slope(x, z, 50), x, z) for x, z in self.cells if x%20==z%20==0)
        chosen = []
        for slope, x, z in points:
            if slope > 44:
                break
            if all(math.hypot(x-a,z-b) >= 210 for a,b in chosen):
                chosen.append((x,z))
                if len(chosen) == count:
                    break
        return chosen


@lru_cache(maxsize=32)
def offsets(radius):
    line = range(-radius,radius+1,10)
    return [(x,z) for x in line for z in line if x*x+z*z <= radius*radius]


def parse(data):
    """Read structural LND metadata and retain only dry grid cells used to plan placement."""
    check(1052 <= len(data) <= 16*1024**2, "Dimensiune LND invalidă.")
    total, = struct.unpack_from("<I",data)
    _, _, stride, _, _, textures = struct.unpack_from("<6I", data, 1028)
    check(2 <= total <= 256 and stride == 2520 and textures <= 256, "Antet LND incompatibil.")
    pos = 1052
    for _ in range(textures):
        check(pos+20 <= len(data), "Antet de textură incomplet.")
        size, = struct.unpack_from("<I",data,pos+16)
        check(size >= 4, "Lungime de textură invalidă.")
        pos += 16 + size
    check(pos+(total-1)*stride <= len(data), "Blocuri de teren incomplete.")
    cells = {}
    seen = set()
    for block in range(1,total):
        idx, ax, az, bx, bz = struct.unpack_from("<IffII", data, pos+2312)
        check(bx<32 and bz<32 and (bx,bz) not in seen and idx==block and
              data[4+32*bx+bz]==idx and (ax,az)==(bx*160,bz*160), "Index de teren invalid.")
        seen.add((bx,bz))
        # The 17th row and column overlap the next block.
        for u in range(16):
            for v in range(16):
                offset = pos+8*(u*17+v)
                altitude, water = data[offset+4], data[offset+6]&0x70
                if not water and altitude >= 5:
                    cells[(bx*160+10*u,bz*160+10*v)] = altitude
        pos += stride
    return Terrain(cells)


def load(land, folder=None):
    check(land in LANDS, "Teren necunoscut.")
    terrain = LANDS[land]
    if folder is not None:
        base = Path(folder).resolve(strict=True)
        if any(p.name.casefold()=="data" and p.is_dir() for p in base.iterdir()):
            terrain = landscape_path(land)
        path = base
        for component in terrain.split("/"):
            matches = [p for p in path.iterdir() if p.name.casefold()==component.casefold()]
            if not matches and land.startswith("ci-"):
                raise ValueError("Pentru acest teren alege instalarea Black & White cu Creature Isle.")
            check(len(matches)==1, f"Verifică fișierul {terrain} din directorul ales.")
            path = matches[0].resolve(strict=True)
            check(path.is_relative_to(base), "Terenul trebuie să se afle în directorul ales.")
        check(path.is_file() and path.stat().st_size <= 16*1024**2,
              "Alege directorul Data/Landscape din instalarea locală.")
        with path.open("rb") as stream:
            return parse(stream.read(16*1024**2+1))
    check(LOCAL, "Alege directorul Data/Landscape cu --landscapes.")
    from play.mod_adapter import landscape
    return parse(landscape(landscape_path(land)))
