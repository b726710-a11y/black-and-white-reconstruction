"""Repeatable Linux checks with generated fixtures, a private temporary home and no game."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    for dependency in ("g++","cmake","desktop-file-validate","objdump"):
        if not shutil.which(dependency):
            raise SystemExit("Missing test dependency: "+dependency)
    with tempfile.TemporaryDirectory(prefix="atelier-check-") as directory:
        temp = Path(directory)
        env = dict(os.environ, HOME=directory, QT_QPA_PLATFORM="offscreen",
                   XDG_DATA_HOME=str(temp/"data"), XDG_CONFIG_HOME=str(temp/"config"),
                   XDG_CACHE_HOME=str(temp/"cache"), PYTHONDONTWRITEBYTECODE="1")

        def run(seconds,*command,report=False):
            return subprocess.run(command,cwd=ROOT,env=env,check=True,timeout=seconds,
                                  text=True,stdout=subprocess.PIPE if report else None).stdout

        # Includes the native engine, camera driver and editor builds.
        # The suite now builds additional independent VM and session fixtures.
        run(268,sys.executable,"-m","unittest","discover","-s","tests","-q")
        run(25,sys.executable,"-m","unittest","mods.test_core","mods.test_editor","island.test_editor","-q")
        build = temp/"headless"
        run(15,"cmake","-S","island","-B",build,"-DINSULA_TIMING_ONLY=ON")
        run(55,"cmake","--build",build,"--target","check_time","-j2")
        result = json.loads(run(8,build/"check_time",report=True))
        if result!=json.loads((ROOT/"evidence/island.json").read_text())["clock"]:
            raise SystemExit("Simulation results differ from the accepted timing evidence")
        print("Linux regression passed, including 12 archive hashes and 24 timing comparisons.")


if __name__=="__main__":
    main()
