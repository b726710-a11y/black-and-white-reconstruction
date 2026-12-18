"""Exercise music and positional audio in the built reader and Godot client."""
import argparse
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import wave
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.check_level import level_bytes
from tools import bw_worker_probe
from tools.check_world import editor as pose,landscape
from tools.presentation_probe import program
from tools.world_probe import run
from tools.start_events import require


def tone(path,channels):
    with wave.open(str(path),"wb") as file:
        file.setnchannels(channels)
        file.setsampwidth(2)
        file.setframerate(22050)
        samples=(int(9000*math.sin(math.tau*440*i/22050)) for i in range(22050))
        file.writeframes(b"".join(struct.pack("<h",v)*channels for v in samples))


def check(engine,client,editor=None,project=None):
    with tempfile.TemporaryDirectory(prefix="audio-probe-") as directory:
        root=Path(directory)
        level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
        level.write_bytes(level_bytes("bw120"))
        camera.write_bytes(pose("bw120"))
        terrain.write_bytes(landscape())
        sound=root/"probă sunet.wav"
        report=root/"comenzi muzică.json"
        env=dict(os.environ,HOME=directory,USERPROFILE=directory,
                 XDG_CACHE_HOME=str(root/"cache"),XDG_DATA_HOME=str(root/"data"),
                 XDG_CONFIG_HOME=str(root/"config"),APPDATA=str(root/"appdata"),
                 LOCALAPPDATA=str(root/"local"))
        def verify(command,kind,batch,bindings,expected):
            report.write_text(json.dumps(batch),encoding="ascii")
            saved=(report.read_bytes(),sound.read_bytes())
            cmd=[*command,"--headless","--audio-driver","Dummy","--",f"--{kind}-preview",
                 report,*(item for key in bindings for item in (str(key),sound)),"--verify"]
            p=subprocess.run(cmd,cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                             timeout=8,text=True,errors="replace")
            require((report.read_bytes(),sound.read_bytes())==saved,"preview changed input")
            prefix=kind.upper()+"_"
            lines=[s for s in p.stdout.splitlines() if s.startswith(prefix)]
            require("ERROR:" not in p.stdout and "leaked" not in p.stdout and
                    (p.returncode==0 and lines==[prefix+"PASS "+expected] if expected else
                     p.returncode==4 and len(lines)==1 and lines[0].startswith(prefix+"ERROR ")),
                    p.stdout[-1000:])
        def preview(command,track,batch,success=True):
            verify(command,"music",batch,[track],f"{track} 2 3 5" if success else None)
        for variant in (0,1):
            tone(sound,variant+1)
            data,_=program(variant,True)
            state=run(engine,"bw120",data,"probe-scene","auto",level,camera,terrain,
                      "--session=0000,dialogue")
            preview([client],53+variant,state)
            if editor:
                preview([editor,"--path",project],53+variant,state)
        preview([client],53,state,False)
        preview([client],54,dict(state,profile="ci"),False)
        rows=state["presentation_commands"]
        preview([client],54,dict(state,presentation_commands=rows[::-1]),False)
        preview([client],54,dict(state,presentation_commands=rows[:3]+rows[2:]),False)
        preview([client],54,dict(state,presentation_commands=rows[:-1],music_request=54),False)
        raw,_=bw_worker_probe.program("bw120",**bw_worker_probe.CASES[301])
        fx=bw_worker_probe.execute(engine,level,camera,terrain,raw)
        rows=fx["sound_commands"]
        keys=[56,46,49]
        require([row[2] for row in rows]==keys+[56],"wrong order of positional sounds")
        verify([client],"sound",fx,keys,"24 24 4 3")
        if editor:
            verify([editor,"--path",project],"sound",fx,keys,"24 24 4 3")
        # A second update must advance the cursor once. Repeating the
        # update is tested in the client before inspecting the mixer.
        first=[23,*rows[0][1:]]
        verify([client],"sound",dict(fx,sound_commands=[first,*rows]),keys,"23 24 5 3")
        invalid=([*rows,first], rows*9, [[*rows[0][:4],0x7fc00000,*rows[0][5:]],*rows[1:]],
                 [[*rows[0][:3],0,*rows[0][4:]],*rows[1:]], [*rows, [24,1,49]])
        for batch in invalid:
            verify([client],"sound",dict(fx,sound_commands=batch),keys,None)
        verify([client],"sound",dict(fx,profile="ci"),keys,None)
        verify([client],"sound",fx,keys[:-1],None)
        verify([client],"sound",fx,[*keys,56],None)
        sound.write_bytes(sound.read_bytes()[:-2])
        preview([client],54,state,False)
        verify([client],"sound",fx,keys,None)
        return dict(tracks=2,editor=bool(editor),export=True,rejections=6,
                    sound_bindings=3,sound_rejections=len(invalid)+4,
                    mixer="Dummy",audible_output_verified=False,original_audio_verified=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","client"):
        p.add_argument(name,type=Path)
    p.add_argument("--editor",type=Path)
    p.add_argument("--project",type=Path)
    opt=p.parse_args()
    if bool(opt.editor)!=bool(opt.project):
        p.error("Supply both --editor and --project")
    print(json.dumps(check(**{key:value.resolve() if value else None for key,value in vars(opt).items()})))
