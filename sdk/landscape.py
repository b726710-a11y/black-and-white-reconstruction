"""Load local terrain from a read-only ZIP, or test a synthetic block with data mods."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import time
import zipfile

from . import packages, terrain

SOURCES = {"bw120": (7, "BW120/Land1.lnd"), "ci": (8, "CreatureIsle/Isle01.lnd")}
HEADER = struct.Struct("<8s6I")


def _source(path, member):
    if path.stat().st_size > 96 << 20:
        raise ValueError("archive exceeds the reference budget")
    with zipfile.ZipFile(path) as archive:
        files = [entry for entry in archive.infolist() if entry.filename == member]
        if len(files) != 1:
            raise ValueError("expected exactly one " + member)
        entry = files[0]
        if (entry.flag_bits & 1 or entry.compress_type not in (0, 8)
                or not 0 < entry.file_size <= terrain.MAX_BYTES):
            raise ValueError("unsupported terrain archive entry")
        return archive.read(entry)


def atlas(raw):
    """Extract distant BC2 tiles only. Decoding the mesh never imports Pillow."""
    from PIL import Image
    page_count = struct.unpack_from("<I", raw, 1048)[0]
    if not 1 <= page_count <= 32:
        raise ValueError("expected 1..32 distant texture pages")
    pages = []
    cursor = terrain.HEADER
    for _ in range(page_count):
        # The four-byte block size occupies the position of the DDS signature.
        start = cursor + 16
        end = start + 65664
        if (end > len(raw) or struct.unpack_from("<I", raw, start)[0] != 65664
                or raw[start+84:start+88] != b"DXT3"
                or struct.unpack_from("<II", raw, start+12) != (256, 256)):
            raise ValueError("expected a complete 256 by 256 BC2 page")
        with Image.open(BytesIO(b"DDS " + raw[start+4:end]), formats=("DDS",)) as image:
            if image.size != (256, 256):
                raise ValueError("unexpected texture dimensions")
            pages.append(image.convert("RGBA"))
        cursor = end
    # Block addresses and the page boundary were already verified by terrain.decode.
    occupied = [(index//32, index%32, number-1)
                for index, number in enumerate(raw[4:1028]) if number]
    xs, zs, _ = zip(*occupied)
    width = (max(xs)-min(xs)+1)*64
    height = (max(zs)-min(zs)+1)*64
    dest = Image.new("RGBA", (width, height))
    left, top = min(xs), min(zs)
    for bx, bz, index in occupied:
        block = cursor + terrain.STRIDE*index
        layer, u, v = struct.unpack_from("<I8xII", raw, block+2496)
        if layer >= len(pages) or u not in range(0, 256, 64) or v not in range(0, 256, 64):
            raise ValueError("tile outside texture page")
        tile = pages[layer].crop((u, v, u+64, v+64)).transpose(Image.Transpose.TRANSPOSE)
        dest.paste(tile, ((bx-left)*64, (bz-top)*64))
    return width, height, dest.tobytes()


def _layer(profile, mods, choices, allowed):
    if profile not in SOURCES:
        raise ValueError("invalid terrain profile")
    if not mods and not choices:
        return {}, 0, None
    resolved = packages.resolve(mods, profile, choices)
    changed = resolved["trace"].keys()
    if not changed & {"sample.terrain", "sample.beacon"} or not changed <= allowed:
        raise ValueError("the terrain adapter only accepts " + ", ".join(sorted(allowed)))
    objects = resolved["objects"]
    heights = terrain.coordinates(objects.get("sample.terrain", {}))
    beacon = terrain.coordinate(objects["sample.beacon"]["coord"]) if "sample.beacon" in objects else None
    return heights, objects.get("sample.objective", {}).get("collect", 0), beacon


def resolve_session(profile, mods=(), choices=None):
    """Get matching terrain, collection rule and beacon from one package snapshot."""
    return _layer(profile, mods, choices, {"sample.terrain", "sample.objective", "sample.beacon"})


def resolve_layer(profile, mods=(), choices=None, *, session=False):
    """The two-value adapter cannot represent a beacon."""
    allowed = {"sample.terrain", "sample.objective"} if session else {"sample.terrain"}
    heights, collect, _ = _layer(profile, mods, choices, allowed)
    return heights, collect


def altitudes(profile, mods=(), choices=None):
    return resolve_layer(profile, mods, choices)[0]


def prepare(archive, profile, mods=(), choices=None):
    edits = altitudes(profile, mods, choices)
    raw = None if archive is None else _source(Path(archive), SOURCES[profile][1])
    return from_ground(raw, profile, edits)


def from_ground(raw, profile, edits=None, *, beacon=None):
    """Build the display from the supplied LND bytes, or the synthetic SDK grid."""
    if profile not in SOURCES:
        raise ValueError("invalid terrain profile")
    version = SOURCES[profile][0]
    if raw is None:
        grid = terrain.synthetic()
        width, height, pixels = 0, 0, b""
    else:
        grid = terrain.decode(raw)
        width, height, pixels = atlas(raw)
    mesh = grid.geometry(overrides=edits)
    if beacon is not None and (profile != "bw120" or beacon not in mesh.dry_cells):
        raise ValueError("BW beacon requires a dry grid point after terrain edits")
    output = bytearray(HEADER.pack(b"BWVIEW01", version, len(mesh.vertices), len(mesh.triangles),
                                   len(mesh.dry_cells), width, height))
    indices = {}
    for i, (x, y, z) in enumerate(mesh.vertices):
        indices[x,z] = i
        output.extend(struct.pack("<fff", x, y, z))
    for face in mesh.triangles:
        output.extend(struct.pack("<III", *face))
    for xz, altitude in mesh.dry_cells.items():
        output.extend(struct.pack("<II", indices[xz], altitude))
    output.extend(pixels)
    output.extend(sha256(output).digest())
    return bytes(output)


def extended_path(name):
    """Use a fully qualified extended-length path only for private cleanup on Windows."""
    if name.startswith("\\\\?\\"):
        return name
    if name.startswith("\\\\"):
        return "\\\\?\\UNC\\" + name[2:]
    return "\\\\?\\" + name


@contextmanager
def viewer_directory():
    # Godot may leave Windows shader cache files pending deletion at process exit.
    # Only retry this freshly created tree. Never retry rendering or input errors.
    temp = os.path.abspath(tempfile.mkdtemp(prefix="landscape-"))
    cleanup = extended_path(temp) if os.name=="nt" else temp
    try:
        yield Path(temp)
    finally:
        for delay in (0, .05, .1, .2, .4, .8):
            if delay:
                time.sleep(delay)
            try:
                shutil.rmtree(cleanup)
                break
            except OSError as exc:
                if getattr(exc,"winerror",None) not in (5,32,33,145) or delay==.8:
                    raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="user-provided two-profile ZIP, omitted for synthetic data")
    parser.add_argument("--client", type=Path, required=True, help="trusted Godot export executable")
    parser.add_argument("--mod", type=Path, action="append", default=[], help="terrain package directory or ZIP")
    parser.add_argument("--choose", action="append", default=[], metavar="FIELD=ID")
    parser.add_argument("--profile", default="bw120", choices=tuple(SOURCES), help="start here and apply mods only here")
    parser.add_argument("--verify", action="store_true", help="check the exported renderer and return")
    parser.add_argument("--headless", action="store_true", help="verify CPU geometry without a display")
    args = parser.parse_args()
    try:
        choices = dict(item.rsplit("=", 1) for item in args.choose)
        if len(choices) != len(args.choose):
            raise ValueError("duplicate choice")
        with viewer_directory() as temp:
            folder = str(temp)
            for profile in SOURCES:
                edits = (args.mod, choices) if profile == args.profile else ((), {})
                (temp/(profile+".bwmesh")).write_bytes(prepare(args.archive, profile, *edits))
            cmd = [args.client.resolve()]
            if args.headless:
                cmd.append("--headless")
            cmd.extend(["--audio-driver", "Dummy", "--", "--terrain", temp, args.profile])
            verify = args.verify or args.headless
            if verify:
                cmd.append("--verify")
            env = dict(os.environ, HOME=folder, XDG_DATA_HOME=str(temp/"data"),
                       XDG_CONFIG_HOME=str(temp/"config"), XDG_CACHE_HOME=str(temp/"cache"))
            if os.name == "nt":
                env.update(USERPROFILE=folder, APPDATA=str(temp/"data"), LOCALAPPDATA=str(temp/"cache"))
            if verify:
                result = subprocess.run(cmd, env=env, capture_output=True, timeout=50)
                output = (result.stdout + result.stderr).decode("utf-8", "replace")
                if result.returncode or "ERROR:" in output or "TERRAIN_OK " not in output:
                    raise ValueError(f"viewer failed ({result.returncode}): {output[-1800:]}")
            else:
                subprocess.run(cmd, env=env, check=True)
        if verify:
            print(output.strip())
    except (ValueError, OSError, subprocess.SubprocessError, zipfile.BadZipFile, ImportError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
