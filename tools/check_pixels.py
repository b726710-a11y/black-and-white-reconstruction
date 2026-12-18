"""Compare reference and regenerated GLB streams and the viewer's live RGBA atlas."""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import struct
import sys
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sdk import landscape
from tools.check_terrain import INPUTS, read, require


def parts(blob):
    magic, version, size, count, tag = struct.unpack_from("<4sIII4s", blob)
    require((magic, version, size, tag) == (b"glTF",2,len(blob),b"JSON"), "invalid GLB")
    require(count <= 65536 and count + 28 <= size, "GLB metadata size")
    info = json.loads(blob[20:20+count])
    limit, label = struct.unpack_from("<I4s", blob, count+20)
    require(label == b"BIN\0" and limit == size-count-28, "GLB payload size")
    sections = []
    for view in info["bufferViews"]:
        start, length = view.get("byteOffset",0), view["byteLength"]
        require(view["buffer"] == 0 and start >= 0 and length > 0 and start+length <= limit,
                "invalid buffer view")
        sections.append(blob[count+28+start:count+28+start+length])
    require(len(sections)==5 and info["images"][0]["bufferView"] == 4, "expected four arrays and PNG")
    with Image.open(BytesIO(sections.pop()), formats=("PNG",)) as image:
        require(max(image.size)<=2048, "texture size limit")
        texture = (image.width, image.height, image.convert("RGBA").tobytes())
    return sections, texture


def verify(archive, reference, generated):
    baseline = json.loads(read(reference.parent/"report/terrain.json", 1<<20))
    for profile, member in INPUTS.items():
        name = Path(member).stem + ".glb"
        blob = read(reference/name, 32<<20)
        raw = landscape._source(archive, member)
        require(sha256(blob).hexdigest()==baseline[member]["sha256_glb"], "wrong reference GLB")
        require(sha256(raw).hexdigest()==baseline[member]["sha256_lnd"], "wrong reference terrain")
        expected, pixels = parts(blob)
        actual, image = parts(read(generated/name, 32<<20))
        require(actual == expected, "position, normal, UV or index bytes differ")
        require(image == pixels, "PNG pixels differ")
        viewer = landscape.prepare(archive, profile)
        _, _, nv, nt, dry, width, height = landscape.HEADER.unpack_from(viewer)
        require(viewer[32:32+12*nv] == expected[0], "viewer positions differ")
        require(viewer[32+12*nv:32+12*(nv+nt)] == expected[3], "viewer indices differ")
        require((width,height,viewer[32+12*(nv+nt)+8*dry:-32]) == pixels, "viewer RGBA differs")
        print(profile, "matched original arrays, decoded pixels and viewer inputs")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("regenerated", type=Path)
    args = parser.parse_args()
    verify(args.archive, args.reference, args.regenerated)
