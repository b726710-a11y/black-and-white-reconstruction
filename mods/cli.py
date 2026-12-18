"""Build or verify a community map. No game process is launched."""
import argparse
import hashlib
import subprocess
from pathlib import Path
import sys

from . import package
from .model import starter
from .terrain import load, LANDS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--landscapes", type=Path, help="Game folder or Data/Landscape")
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("new","check","pack","unpack"):
        p = sub.add_parser(name)
        if name=="new":
            p.add_argument("land",choices=LANDS)
        else:
            p.add_argument("input",type=Path)
        if name!="check":
            p.add_argument("output",type=Path)
    opt = parser.parse_args()
    try:
        if opt.action=="new":
            grid=load(opt.land,opt.landscapes)
            obj=starter(opt.land,grid)
        else:
            obj,source_hash=package.read_with_digest(opt.input)
            grid=load(obj.land,opt.landscapes)
        obj.ready(grid)
        if opt.action=="check":
            digest = source_hash
        else:
            data = package.bundle(obj,grid) if opt.action=="pack" else package.encode(obj)
            suffix = ".zip" if opt.action=="pack" else ".json"
            if opt.output.suffix.lower()!=suffix:
                raise ValueError(f"Expected {suffix} output.")
            package.write(opt.output,data)
            digest = hashlib.sha256(data).hexdigest()
        print(obj.title, "·", package.filename(obj), "·", len(obj.items), "· SHA-256",digest)
        return 0
    except (ValueError,OSError,ImportError,subprocess.SubprocessError) as err:
        print(f"Map error: {err}",file=sys.stderr)
        return 2


if __name__=="__main__":
    sys.exit(main())
