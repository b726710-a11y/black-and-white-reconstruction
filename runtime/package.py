"""Assemble a private, runtime kit by allowlist. No toolchains or local assets."""
from hashlib import file_digest
import argparse
import json
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE_VERSION = "044"
MODULES = ("__init__", "__main__", "packages", "editor", "bridge", "session", "terrain", "landscape",
           "slots", "center", "markers", "profile", "play", "play_client", "play_surface", "play_editor",
           "widescreen_info", "play_audio", "play_residents", "play_clips", "play_foundation",
           "play_intro", "play_intro_music", "play_setup", "play_setup_dialog", "play_effect", "play_hand",
           "play_free_hand")
DOCUMENTS = ("sdk/README.md", "docs/TERRAIN.md", "docs/DEPENDENCIES.md", "runtime/API.md", "docs/SESIUNE-NATIVA.md",
             "runtime/README.md", "docs/GHID-LOCAL.md", "sdk/schema/manifest.schema.json",
             "sdk/schema/translations.schema.json", "docs/SLOTS.md", "docs/NATIVE-LEVEL.md",
             "docs/IMPORT-SATENI.md")
CHECKS = ("bindings_probe", "check_center_gui", "check_level", "check_tasks", "check_world",
          "dispatch_probe", "influence_probe", "object_probe", "property_probe", "start_events",
          "time_scope", "town_probe", "world_probe", "check_creator", "check_viewer",
          "check_play_client", "check_live_session", "check_play_mod", "check_play_mod_entry",
          "check_bw_live", "check_writer_upgrade", "check_voice_upgrade", "check_detail_upgrade",
          "check_route_upgrade", "check_follow_upgrade", "check_play_goal", "check_listener_upgrade",
          "check_sea_audio", "check_intro_session", "check_movie_upgrade", "check_hand_upgrade")
NAMES = {
    "Linux": {"session.x86_64":"export", "session.so":"extension", "kernel":"kernel", "chl-engine":"reader", "live":"live"},
    "Windows": {"session.exe":"export", "session.dll":"extension", "kernel.exe":"kernel", "chl-engine.exe":"reader", "live.exe":"live"},
}


def sha(file):
    with file.open("rb") as obj:
        return file_digest(obj, "sha256").hexdigest()


def assemble(build, platform, destination):
    stamp = json.loads((build/"build.json").read_bytes())[platform]
    if "revision" in stamp:
        # A labelled kit must package the same revision as its binaries.
        def git(*args):
            return subprocess.check_output(["git", "-C", ROOT, *args], timeout=10).decode().strip()
        if (not (ROOT/".git").exists() or git("rev-parse", "--verify", "HEAD") != stamp["revision"]
                or git("status", "--porcelain", "--untracked-files=normal")):
            raise ValueError("use the clean checkout that produced this build")
    locks = json.loads((ROOT/"runtime/toolchain.json").read_bytes())
    version = stamp["godot"]
    locked = locks["releases"][version]["sha256"]
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp)/"stage"
        stage.mkdir()

        def copy(file, relative, checksum=None):
            if not stat.S_ISREG(file.lstat().st_mode):
                raise ValueError(f"{file.name}: regular file required")
            target = stage/relative
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copy(file, target)
            if checksum is not None and sha(target) != checksum:
                raise ValueError(f"{file.name}: checksum mismatch")

        for name in DOCUMENTS + tuple(f"sdk/{name}.py" for name in MODULES):
            copy(ROOT/name, name)
        for check in CHECKS:
            name = f"tools/{check}.py"
            copy(ROOT/name, name)
        copy(ROOT/"tools/check_recovery.py", "check_recovery.py")
        for name in ("base/manifest.json", "base/model.gltf", "bonus/manifest.json"):
            copy(ROOT/"sdk/fixtures"/name, Path("sdk/fixtures")/name)
        for name, key in NAMES[platform].items():
            copy(build/platform/name, Path(platform)/name, stamp[key])
        for notice in ("LICENSE.txt","COPYRIGHT.txt"):
            name = "GODOT_" + notice
            copy(build/platform/name, Path(platform)/name, locked[notice])
        starter = "start.sh" if platform == "Linux" else "start.cmd"
        copy(ROOT/"runtime"/starter, starter)
        center = starter.replace("start","center")
        copy(ROOT/"runtime"/center, center)
        # The guide is also available from the root of the extracted kit.
        guide = (stage/"docs/GHID-LOCAL.md").read_text(encoding="utf-8")
        (stage/"CITESTE.md").write_bytes(guide.replace(
            "](SESIUNE-NATIVA.md)", "](docs/SESIUNE-NATIVA.md)").encode())
        (stage/"VERSION.txt").write_bytes((
            f"Black & White + Creature Isle   /   {SOURCE_VERSION}   /   {platform} x64\n"
            "Local development build   /   partial openings\nGit " +
            stamp.get("revision", "unverified") + "\nGodot " + version + "\n").encode())
        (stage/"build.json").write_text(json.dumps({platform:stamp}, indent=2)+"\n")
        listing = [f"{sha(file)}  {file.relative_to(stage).as_posix()}\n"
                   for file in sorted(stage.rglob("*")) if file.is_file()]
        (stage/"SHA256SUMS").write_bytes("".join(listing).encode())
        stage.rename(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("platform", choices=tuple(NAMES))
    parser.add_argument("destination", type=Path)
    opts = parser.parse_args()
    assemble(opts.build, opts.platform, opts.destination)
