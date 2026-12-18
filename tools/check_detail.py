"""Exercise per-resident mesh selection in an exported client using two SDK shapes."""
import argparse
import base64
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk import packages
from tools.check_level import level_bytes
from tools.check_world import editor as pose,landscape
from tools.resident_detail_probe import execute
from tools.fade_probe import execute as fade
from tools.start_events import require
from tools.ci_resident_probe import program as residents
from tools.ci_visibility_probe import program as switches
from tools.property_probe import bits
from tools.world_probe import run


def shapes(root):
    low,high=(root/name for name in ("bază.gltf","mai multe vârfuri.gltf"))
    low.write_bytes((Path(__file__).resolve().parents[1]/"sdk/fixtures/base/model.gltf").read_bytes())
    model=json.loads(low.read_bytes())
    buffer=model["buffers"][0]
    raw=base64.b64decode(buffer["uri"].split(",",1)[1])+struct.pack("<9f",1,0,0, 1,1,0, 0,1,0)
    buffer["uri"]=packages.URI+base64.b64encode(raw).decode("ascii")
    buffer["byteLength"]=model["bufferViews"][0]["byteLength"]=len(raw)
    model["accessors"][0]["count"]=6
    high.write_text(json.dumps(model),encoding="ascii")
    for i,mesh in enumerate((low,high)):
        packages.create(root/f"example-{i}",f"org.example.detail{i}",author="Test",license="CC0-1.0",
                        step=1,model=mesh)
    return low,high


def mixed_detail():
    kinds=(36,78,83)*3+(36,83)
    def commands(emit,sample):
        for service in (114,27):
            emit(5,0,service)
            emit(3,1)
        emit(5,0,122)
        emit(2,6,1)
        emit(5,0,29)
        for slot in range(1,len(kinds)+1):
            emit(2,6,slot%2)
            emit(2,7,bits(float(slot)),2)
            emit(5,0,283)
        emit(2,6,0)
        emit(5,0,29)
        for service in (123,28,115):
            emit(5,0,service)
    return residents(None,residents=kinds,commands=commands)[0]


def check(engine,client,editor=None,project=None,frame=False,display_driver="wayland",ci_report=None):
    with tempfile.TemporaryDirectory(prefix="detail-check-") as directory:
        root=Path(directory)
        level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
        level.write_bytes(level_bytes("bw120"))
        camera.write_bytes(pose("bw120"))
        terrain.write_bytes(landscape())
        low,high=shapes(root)
        report=root/"lot comenzi.json"
        env=dict(os.environ,HOME=directory,USERPROFILE=directory,
                 XDG_CACHE_HOME=str(root/"cache"),XDG_DATA_HOME=str(root/"data"),
                 XDG_CONFIG_HOME=str(root/"config"),APPDATA=str(root/"appdata"),
                 LOCALAPPDATA=str(root/"local"))
        def preview(command,batch,success=True,render=False):
            report.write_text(json.dumps(batch),encoding="ascii")
            paths=report,low,high
            saved=[p.read_bytes() for p in paths]
            args=["--display-driver",display_driver,"--resolution","960x540"] if render else ["--headless"]
            cmd=[*command,*args,"--audio-driver","Dummy","--","--detail-preview",*paths,
                 "--verify-frame" if render else "--verify"]
            try:
                p=subprocess.run(cmd,cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                 timeout=10,text=True,errors="replace")
            except subprocess.TimeoutExpired as exc:
                output=(exc.stdout or b"").decode("utf-8","replace")
                stage="after frame" if "DETAIL_FRAME " in output else "before frame confirmation"
                raise RuntimeError(f"{command[0]} timed out {stage}\n{output[-1200:]}") from exc
            require(saved==[x.read_bytes() for x in paths],"preview changed input")
            lines=[s for s in p.stdout.splitlines() if s.startswith(("DETAIL_","FADE_"))]
            expected=["FADE_FRAME 3"] if render and batch.get("fade_queries") else []
            if render:
                expected.append("DETAIL_FRAME 960x540")
            expected.append("DETAIL_PASS "+",".join(f"{h}={6 if flag else 3}"
                                                     for h,flag in batch["resident_detail"]))
            require("ERROR:" not in p.stdout and (p.returncode==0 and lines==expected if success else
                    p.returncode==4 and lines==["DETAIL_ERROR invalid report or geometry"]),p.stdout[-1200:])
        for variant in (0,1,2,3):
            _,state=execute(engine,level,camera,terrain,variant)
            preview([client],state,render=frame)
            if editor:
                preview([editor,"--path",project],state,render=frame)
        _,overlay=fade(engine,level,camera,terrain,0)
        preview([client],overlay,render=frame)
        if editor:
            preview([editor,"--path",project],overlay,render=frame)
        preview([client],dict(overlay,fade_queries=overlay["fade_queries"][1:]),False)
        preview([client],dict(overlay,detail_mode7_handles=[1]),False)
        preview([client],dict(state,profile="ci"),False)
        preview([client],dict(state,resident_detail=[[1,0]]),False)
        rows=state["detail_commands"]
        for bad in ([2,1,53,1],[3,1,53,2],[3,1,52,1],[3,0,49,1]):
            preview([client],dict(state,detail_commands=rows+[bad]),False)
        level.write_bytes(level_bytes("ci"))
        camera.write_bytes(pose("ci"))
        for raw in (mixed_detail(),switches(395)[0],switches(396)[0]):
            ci=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,
                   "--session=0000,dialogue,trace")
            if "influence_visible" not in ci:
                require(ci["resident_detail"]==[[i,i%2] for i in range(1,12)],"mixed selection")
            preview([client],ci,render=frame)
            if editor:
                preview([editor,"--path",project],ci,render=frame)
        preview([client],dict(ci,profile="bw120"),False)
        preview([client],dict(ci,detail_mode7_handles=[1]),False)
        preview([client],dict(ci,widescreen=1),False)
        preview([client],dict(ci,influence_visible=1),False)
        preview([client],dict(ci,presentation_commands=ci["presentation_commands"][1:]),False)
        preview([client],dict(ci,detail_commands=[[3,*row[1:]] for row in ci["detail_commands"]]),False)
        preview([client],dict(ci,detail_commands=ci["detail_commands"]+[[2,4,52,1]],
                              resident_detail=ci["resident_detail"]+[[4,1]]),False)
        if ci_report:
            batch=json.loads(ci_report.read_bytes())
            require(batch.get("profile")=="ci" and len(batch["resident_detail"])==11 and
                    batch.get("influence_visible")==0 and batch.get("widescreen")==1,
                    "expected an open CI widescreen batch with eleven detail requests")
            preview([client],batch,render=frame)
            if editor:
                preview([editor,"--path",project],batch,render=frame)
        malformed=json.loads(high.read_bytes())
        malformed["accessors"][0]["count"]=3
        high.write_text(json.dumps(malformed),encoding="ascii")
        preview([client],state,False)
        high.write_bytes(low.read_bytes())
        preview([client],state,False)
        return dict(cases=8,ci_report=bool(ci_report),meshes=2,editor=bool(editor),export=True,rejections=17,
                    test_pixels=frame,original_rendering_verified=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","client"):
        p.add_argument(name,type=Path)
    p.add_argument("--editor",type=Path)
    p.add_argument("--project",type=Path)
    p.add_argument("--ci-report",type=Path,help="Also inspect an external eleven-resident CI report")
    p.add_argument("--frame",action="store_true",help="Render on a dedicated Linux test display")
    p.add_argument("--display-driver",choices=("wayland","x11"),default="wayland",
                   help="Driver for --frame, including x11 for an isolated Xwayland server")
    opt=p.parse_args()
    if not opt.frame and opt.display_driver!="wayland":
        p.error("--display-driver x11 requires --frame")
    if bool(opt.editor)!=bool(opt.project):
        p.error("Supply both --editor and --project")
    print(json.dumps(check(**{key:value.resolve() if isinstance(value,Path) else value
                              for key,value in vars(opt).items()})))
