"""Offline x64 build. Produces a standalone CLI, and optional Godot release clients."""
import argparse
from hashlib import file_digest
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
LOCK = json.loads((ROOT / "toolchain.json").read_text())


def stage_client(project):
    """Keep local editor state, export presets and addons out of the release."""
    project.mkdir()
    for name in ("kernel.gdextension", "main.gd", "landscape.gd", "play.gd", "resident.gd",
                 "play_check.gd", "music.gd", "sounds.gd", "detail.gd", "intro_rig.gd", "intro_movie.gd",
                 "play_surface.gdshader", "sea.gdshader", "intro_trail.gd", "intro_trail.gdshader",
                 "intro_hand.gd", "free_hand.gd", "main.tscn", "project.godot"):
        shutil.copyfile(ROOT/"client"/name, project/name)


def sha(path):
    with open(path, "rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def verify(path, expected):
    if sha(path) != expected:
        raise ValueError(f"{path.name} SHA-256 differs from the toolchain lock")


def preset(index, label, template):
    return f'''[preset.{index}]
name="{label}"
platform="{"Linux" if label == "Linux" else "Windows Desktop"}"
runnable=true
export_filter="all_resources"
include_filter=""
exclude_filter=""
export_path=""
script_export_mode=2
[preset.{index}.options]
custom_template/release={json.dumps(template.as_posix(), ensure_ascii=False)}
binary_format/architecture="x86_64"
binary_format/embed_pck=true
application/modify_resources=false
codesign/enable=false
'''


def compiler_flags(compiler, windows):
    """Keep the Windows-native Zig driver separate from the existing MinGW flags."""
    if Path(compiler).stem.casefold() == "zig":
        if not windows:
            raise ValueError("the optional Zig driver targets Windows x64 only")
        return [str(Path(compiler).resolve()), "c++", "-target", "x86_64-windows-gnu", "-g0"], []
    return [compiler], ["-static", "-Wl,--no-insert-timestamp"] if windows else []


def source_revision():
    """Only mark clean checkouts. Source archives can still be built offline."""
    project = ROOT.parent
    if not (project/".git").exists() or not shutil.which("git"):
        return None

    def git(*args):
        return subprocess.check_output(["git", "-C", project, *args], timeout=10).decode().strip()

    if git("status", "--porcelain", "--untracked-files=normal"):
        return None
    return git("rev-parse", "--verify", "HEAD")


def build(dest, compiler, toolchain=None, cross=None):
    if sys.maxsize < 2**32:
        raise ValueError("This build requires a 64-bit host")
    dest = dest.resolve()
    revision = source_revision()
    dest.mkdir(parents=True)
    env = dict(os.environ, HOME=str(dest), XDG_DATA_HOME=str(dest/"data"),
               XDG_CACHE_HOME=str(dest/"cache"), XDG_CONFIG_HOME=str(dest/"config"))
    if os.name == "nt":
        env.update(USERPROFILE=str(dest), APPDATA=str(dest/"data"), LOCALAPPDATA=str(dest/"cache"))

    def run(*cmd, cwd=dest):
        seconds = 210 if len(cmd)>1 and cmd[1]=="c++" else 90
        p = subprocess.run(cmd, cwd=cwd, env=env, text=True, errors="replace", timeout=seconds,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if p.returncode or "ERROR:" in p.stdout or "SCRIPT ERROR:" in p.stdout:
            raise RuntimeError(f"{cmd[0]} returned {p.returncode}\n{p.stdout[-3200:]}")
        return p.stdout

    targets = {"Windows": compiler} if os.name == "nt" else {"Linux": compiler}
    if cross and os.name != "nt":
        targets["Windows"] = cross
    builds = {}
    for label, cxx in targets.items():
        win = label == "Windows"
        out = dest / label
        out.mkdir()
        binary = out / ("kernel.exe" if win else "kernel")
        driver, link = compiler_flags(cxx, win)
        if len(driver)>1:
            identity = "Zig " + run(driver[0],"version").strip() + " x86_64-windows-gnu"
        else:
            identity = run(cxx, "--version").splitlines()[0]
        flags = [*driver, "-std=c++20", "-O2", "-Wall", "-Wextra", "-Wpedantic", ROOT/"kernel.cpp", *link]
        run(*flags, ROOT/"main.cpp", "-o", binary)
        builds[label] = {"compiler":identity, "kernel":sha(binary)}
        if toolchain:
            engine = ROOT.parent/"engine"
            reader = out / ("chl-engine.exe" if win else "chl-engine")
            run(*driver, "-std=c++20", "-O2", "-ffp-contract=off", "-Wall", "-Wextra", "-Wpedantic",
                *link, engine/"main.cpp", engine/"reader.cpp", engine/"script.cpp",
                *(["-lshell32"] if win else []), "-o", reader)
            builds[label]["reader"] = sha(reader)
    if toolchain:
        toolchain = toolchain.resolve()
        release = (toolchain/"templates/version.txt").read_text().strip().removesuffix(".stable")
        hashes = LOCK["releases"][release]["sha256"]
        suffix = "win64.exe" if os.name == "nt" else "linux.x86_64"
        editor = toolchain / f"Godot_v{release}-stable_{suffix}"
        verify(editor, hashes[editor.name])
        run(editor, "--headless", "--dump-gdextension-interface")
        verify(dest/"gdextension_interface.h", hashes["gdextension_interface.h"])
        run(editor, "--headless", "--dump-extension-api")
        sizes = json.loads((dest/"extension_api.json").read_text())["builtin_class_sizes"]
        for config in ("float_64", "double_64"):
            layout = next(row["sizes"] for row in sizes if row["build_configuration"] == config)
            table = {row["name"]:row["size"] for row in layout}
            if table["String"] != 8 or table["StringName"] != 8:
                raise ValueError("Engine layout mismatch")
        project = dest/"project"
        stage_client(project)
        # Both release editors can abort if this static class is first registered
        # during the editor's filesystem scan. Load it at engine startup instead.
        (project/".godot").mkdir()
        (project/".godot/extension_list.cfg").write_bytes(b"res://kernel.gdextension\n")
        presets = ""
        for i, (label, cxx) in enumerate(targets.items()):
            win = label == "Windows"
            relpath = "templates/" + ("windows_release_x86_64.exe" if win else "linux_release.x86_64")
            template = toolchain / relpath
            verify(template, hashes[relpath])
            presets += preset(i, label, template)
            lib = project/("session.dll" if win else "session.so")
            driver, link = compiler_flags(cxx, win)
            extra = link if win else ["-fPIC"]
            if win and len(driver)>1:
                # Zig emits a short embedded session.pdb path even at -g0.
                # Godot cannot rename this PDB during Windows editor import.
                extra = ["-s"]
            # The terminal and graphical clients link the same VM objects.
            # Keep link maps and intermediates in the private build tree.
            flags = [*driver, "-std=c++20", "-O2", "-Wall", "-Wextra",
                     "-ffp-contract=off", "-pthread", "-I", dest]
            objects = []
            for source in (ROOT/"live.cpp", engine/"reader.cpp", engine/"script.cpp"):
                obj = dest/(label+"-"+source.stem+".o")
                run(*flags, *([] if win else ["-fPIC"]), "-c", source, "-o", obj)
                objects.append(obj)
            maps = [] if len(driver)>1 else ["-Wl,-Map,"+label+"-session.map"]
            run(*flags, "-shared", *extra, ROOT/"kernel.cpp", ROOT/"godot.cpp",
                *objects, *maps, "-o", lib)
            cli = dest/label/("live.exe" if win else "live")
            run(*flags, ROOT/"live_main.cpp", *objects, *link, "-o", cli)
            builds[label].update(godot=release, template=sha(template), extension=sha(lib), live=sha(cli))
        (project/"export_presets.cfg").write_text(presets, encoding="utf-8")
        run(editor, "--headless", "--import", cwd=project)
        for label in targets:
            win = label == "Windows"
            exe = dest/label/("session.exe" if win else "session.x86_64")
            run(editor, "--headless", "--export-release", label, exe, cwd=project)
            lib = exe.with_name("session.dll" if win else "session.so")
            verify(lib, builds[label]["extension"])
            for notice in ("LICENSE.txt", "COPYRIGHT.txt"):
                verify(toolchain/notice, hashes[notice])
                shutil.copyfile(toolchain/notice, exe.with_name("GODOT_" + notice))
            builds[label]["export"] = sha(exe)
    if revision and source_revision() == revision:
        for record in builds.values():
            record["revision"] = revision
    (dest/"build.json").write_text(json.dumps(builds, indent=2) + "\n")
    return builds


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("destination", type=Path, help="new directory")
    ap.add_argument("--compiler", default="g++")
    ap.add_argument("--toolchain", type=Path, help="extracted editor and templates directory")
    ap.add_argument("--cross", help="optional Windows x64 MinGW g++ on Linux")
    options = ap.parse_args()
    print(json.dumps(build(options.destination, options.compiler, options.toolchain, options.cross), indent=2))
