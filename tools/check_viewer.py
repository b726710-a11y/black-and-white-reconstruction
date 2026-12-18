"""Check both profile routes of a trusted installed SDK using tiny generated terrain files."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import struct
import subprocess
import sys
import tempfile
import zipfile


def fixture(altitude):
    header = bytearray(1052)
    struct.pack_into("<I",header,0,2)
    header[4+32+2] = 1
    struct.pack_into("<I8xI",header,1036,2520,1)
    page = bytearray(65664)
    struct.pack_into("<8I",page,0,65664,124,0x81007,256,256,65536,0,0)
    struct.pack_into("<II4s",page,76,32,4,b"DXT3")
    struct.pack_into("<I",page,108,0x1000)
    page[128:] = (b"\xff"*8+struct.pack("<HHI",0x2d20+altitude,0x07ff,0))*4096
    grid = bytearray(2520)
    struct.pack_into("<IffII",grid,2312,1,160.,320.,1,2)
    for i in range(17):
        for j in range(17):
            grid[(i*17+j)*8+4] = altitude+min(i,j)
    return header+bytes(16)+page+grid


def verify(kit):
    client = kit/("Windows/session.exe" if sys.platform=="win32" else "Linux/session.x86_64")
    rows = {}
    with tempfile.TemporaryDirectory(prefix="Probă randare ") as work:
        source = Path(work)/"Teren propriu.zip"
        with zipfile.ZipFile(source,"x",compression=8) as archive:
            archive.writestr("BW120/Land1.lnd",fixture(10))
            archive.writestr("CreatureIsle/Isle01.lnd",fixture(15))
        original = source.read_bytes()
        for start,other in (("bw120","ci"),("ci","bw120")):
            proc = subprocess.run([sys.executable,"-BEs","-X","utf8","-m","sdk.landscape",
                                   "--profile",start,"--archive",source,"--client",client,"--verify"],
                                  capture_output=True,timeout=60,cwd=kit)
            out = proc.stdout.decode("utf-8","replace")
            reports = [json.loads(s[11:]) for s in out.splitlines() if s.startswith("TERRAIN_OK ")]
            if proc.returncode or len(reports)!=1 or not reports[0]["rendered"]:
                raise RuntimeError(proc.stderr[-1000:].decode("utf-8","replace") or "no rendered result")
            seq = reports[0]["sequence"]
            if ([x["profile"] for x in seq]!=[start,other,start]
                    or seq[0]["digest"]!=seq[2]["digest"] or seq[0]["digest"]==seq[1]["digest"]
                    or not all(x["atlas"]==[64,64] and x["visible_samples"]>=25 and x["vertices"]==289
                               and x["triangles"]==512 for x in seq) or source.read_bytes()!=original):
                raise ValueError("unexpected rendered route, empty frame or changed source")
            rows[start] = {"passed":True,"geometry_sha256":seq[0]["digest"],
                           "viewport":seq[0]["viewport"],"sequence":[x["profile"] for x in seq]}
    return {"domain":"sdk","origin":"original","platform":platform.system(),
            "export_sha256":hashlib.sha256(client.read_bytes()).hexdigest(),"profiles":rows,
            "limit":"Generated one-block geometry and constant BC2 pages. No game files or human review."}


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit",type=Path)
    print(json.dumps(verify(parser.parse_args().kit.resolve(strict=True)),indent=2))
