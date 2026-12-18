"""Black-box verification of one trusted, unpacked SDK kit. No installation or game inputs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import struct
import subprocess
import sys
import tempfile
import zipfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def words(*items):
    return struct.pack(f"<{len(items)}I", *items)


def fixture(version, *, suspended=False):
    mode = version-7
    code = [(22,mode,1,6), (2,mode+1,2,1), (3,mode+1,2,2), (2,mode+1,2,2),
            (23,mode,3,0), (5,mode,0,9), (0,0,0,0)]
    if version==8:
        code[1],code[3]=(2,mode+1,7,0x3f800000),(2,mode+1,7,0x40000000)
    prefix = b"LHVM"+words(version,1)+b"V\0"+words(len(code))
    prefix += b"".join(words(*op,i+1) for i,op in enumerate(code))
    prefix += words(0,1)+b"Entry\0demo\0"+words(1,1,1)+b"X\0"+words(0,0,17,0)
    if version==8:
        prefix += words(0)+bytes(4096)
    program = prefix
    if version==8:
        program += words(2,2,0)+b"reserved\0"+words(2,0x3f800000)+b"V\0"

    def value(bits, name):
        return (b"\x02" if version==7 else words(2))+words(bits)+name+b"\0"
    header = words(0,13,13,2)+value(0,b"reserved")+value(0x80000000,b"V")
    def frame(identifier,wait):
        body = words(1)+value(0x40800000,b"X")+words(identifier,3,2,wait,1,0,0,17,1)
        return body+bytes([0,255,255,0])+words(0,7,7,1,6)
    tasks = words(2)+frame(3,4)+frame(4,0) if suspended else words(1)+frame(3,0)
    return program, prefix+header+tasks+words(19,81,4 if suspended else 3,17,217)


def check(kit, engine, work, profile):
    base = profile=="bw120"
    name,terrain = ("BW120","Land1.lnd") if base else ("CreatureIsle","Isle01.lnd")
    program, state = fixture(7 if base else 8)
    root = work/profile
    saved = root/"Saved Games"/"20"
    saved.mkdir(parents=True)
    ref = work/(profile+".zip")
    with zipfile.ZipFile(ref,"x") as archive:
        archive.writestr(name+"/Challenge.chl",program)
        archive.writestr(name+"/"+terrain,b"original geometry placeholder")
    raw = bytes(4)
    for text in ("$Revision: 183 $" if base else "$Revision: 199 $",
                 ".\\Data\\Landscape\\"+("" if base else "CreatureIsles\\")+terrain):
        raw += words(len(text)+1)+text.encode("ascii")+b"\0"
    (saved/"20.sav").write_bytes(raw+b"opaque")
    (saved/"SaveGame.inf").write_bytes(words(20)+bytes(256))
    script = saved/"Script_20.sav"
    script.write_bytes(state)
    if not base:
        for i in range(8):
            (saved/f"SavedCreature{i}").write_bytes(words(i))
    (root/"Neutilizat").mkdir()
    (root/"date goale").touch()
    (root/"fișier necunoscut").write_bytes(b"unknown")

    def run(*cmd, data=b"", status=0):
        proc = subprocess.run(cmd, input=data, capture_output=True, timeout=18, cwd=kit)
        require(proc.returncode==status, f"{cmd[0]} returned {proc.returncode}, expected {status}. "
                + proc.stderr[-550:].decode("utf-8","replace"))
        return proc.stdout
    listing = run(engine,"lift",profile,data=program)
    require(run(engine,"assemble",profile,data=listing)==program,"program mismatch")
    entry = json.loads(run(engine,"begin",profile,"17",data=program,status=3))
    require(entry["steps"]==5 and not entry["completed"] and entry["stop"]["reason"]=="unbound_sys"
            and entry["stack"]==[[3,0 if base else 0x3f800000]], "incorrect host boundary")
    require(run(engine,"rebuild-save",profile,script,data=program)==state,"script rebuild mismatch")
    cli = [sys.executable,"-BEs","-X","utf8","-m","sdk.profile"]
    backup = work/(profile+".bwprofile")
    out = work/(profile+" restaurat")
    def tree(folder):
        return {p.relative_to(folder):None if p.is_dir() else p.read_bytes() for p in folder.rglob("*")}
    before = tree(root)
    report = json.loads(run(*cli,"backup",profile,root,"--archive",ref,"-o",backup))
    after = json.loads(run(*cli,"restore",profile,backup,"--archive",ref,"-o",out))
    require(after["slots"]==report["slots"] and after["slots"]["20"]["state_roundtrip"] is True
            and tree(root)==tree(out)==before,"profile recovery mismatch")
    compare=[*cli,"compare",profile,out,"--archive",ref,"--against",backup]
    same=json.loads(run(*compare))
    require(same["identical"] and same["baseline_slots"]==report["slots"] and
            same["baseline_sha256"]==report["backup_sha256"],"restored copy differs")
    extra=out/"Fișier de test.bin"
    extra.write_bytes(b"test")
    changed=json.loads(run(*compare))
    require(not changed["identical"] and changed["differences"]==
            dict(added=[extra.name],missing=[],changed=[]),"new file not reported")
    extra.unlink()
    require(tree(root)==tree(out)==before,"comparison changed test profile")
    task = json.loads(run(engine,"probe-task",profile,"3",out/script.relative_to(root),
                          data=program,status=3))
    require(task["saved_pc"]==3 and task["task"]==3 and task["steps"]==2
            and task["stack"]==[[3,0x40800000]] and task["stop"]["reason"]=="unbound_sys"
            and not task["world_loaded"] and not task["scheduler_advanced"],
            "restored local was not read from the saved cursor")
    _,pair=fixture(7 if base else 8,suspended=True)
    waiting=work/(profile+" pereche.sav")
    waiting.write_bytes(pair)
    parent=json.loads(run(engine,"probe-task",profile,"3",waiting,data=program,status=3))
    require(parent["waiting_for"]==4 and parent["steps"]==0 and
            parent["stop"]["reason"]=="waiting_for_task" and waiting.read_bytes()==pair,
            "a suspended task incorrectly resumed")
    run(*cli,"restore",profile,backup,"--archive",ref,"-o",out,status=2)
    require(tree(out)==before,"an existing output changed")
    return {"passed":True,"entry_blocked":True,"saved_cursor_checked":True,"waiting_preserved":True,
            "program_sha256":sha256(program).hexdigest(),
            "state_sha256":sha256(state).hexdigest(),"backup_sha256":sha256(backup.read_bytes()).hexdigest(),
            "files":after["files"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit",type=Path)
    args = parser.parse_args()
    kit = args.kit.resolve(strict=True)
    host = platform.system()
    require(host in ("Linux","Windows"),"Linux or Windows required")
    reader = kit/host/("chl-engine.exe" if host=="Windows" else "chl-engine")
    with tempfile.TemporaryDirectory(prefix="Recuperare nouă ") as folder:
        results = {pr:check(kit,reader,Path(folder),pr) for pr in ("bw120","ci")}
    print(json.dumps({"domain":"sdk","origin":"original","platform":host,"arch":platform.machine(),
                      "reader_sha256":sha256(reader.read_bytes()).hexdigest(),"profiles":results,
                      "limit":"Generated fixtures only. Opaque world bytes. No campaign execution."},indent=2))


if __name__=="__main__":
    main()
