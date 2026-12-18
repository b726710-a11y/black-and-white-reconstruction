"""Open a prepared world, or import a private copy for the duration of a play session."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile
import unicodedata
import zipfile
import zlib

from . import play, slots


def data_home():
    base = Path(os.environ.get("LOCALAPPDATA", Path.home())) if os.name == "nt" else Path.home()/".local/share"
    return base/"black-and-white"/"native"


def player_slot(player=""):
    """Keep the original saves and give each named player a portable path."""
    name = unicodedata.normalize("NFC", player.strip())
    if not name:
        return data_home() / "saves"
    if (len(name) > 24 or len(name.encode("utf-8")) > 40 or
            any(not (c.isalnum() or c in " ._-'") for c in name) or not any(c.isalnum() for c in name)):
        raise ValueError("Folosește un nume de jucător de până la 24 de litere sau cifre.")
    # Hex also keeps names that only differ in case separate on Windows.
    return data_home() / "players" / ("p-" + name.encode().hex()) / "saves"


def players():
    root = data_home() / "players"
    if not root.is_dir() or root.is_symlink():
        return []
    result = []
    for folder in root.iterdir():
        if folder.is_symlink() or not folder.name.startswith("p-"):
            continue
        try:
            name = bytes.fromhex(folder.name[2:]).decode()
            path = player_slot(name)
            if path.parent == folder and path.is_dir() and not path.is_symlink():
                result.append(name)
        except ValueError:
            continue
    return sorted(result, key=lambda x: (x.casefold(), x))


def run(client, source, saves, profile, *, reference=None, mod=None, timing=False, near=False, display=False,
        bw_camera=False):
    """Only the kit's executable may be launched. No binaries from a data directory."""
    if profile not in ("bw120", "ci"):
        raise ValueError("invalid profile")
    client = Path(client).resolve(strict=True)
    source = slots.direct(Path(source))
    saves = Path(saves)
    if not client.is_file() or not source.is_dir() or not saves.is_absolute():
        raise ValueError("select the private inputs and an absolute save directory")
    if saves.resolve().is_relative_to(source) or source.is_relative_to(saves.resolve()):
        raise ValueError("keep saves separate from inputs")
    saves.mkdir(mode=0o700, parents=True, exist_ok=True)
    saves = slots.direct(saves)

    with tempfile.TemporaryDirectory(prefix=".import-", dir=saves.parent) as temp:
        prepared = all((source/f"{name}.bwmesh").is_file() for name in ("bw120", "ci"))
        if prepared and not mod and not near and not timing and not display and (
                not bw_camera or (source/"bw120.camera").is_file()):
            world = source
        else:
            if not reference:
                raise ValueError("select a reference ZIP to prepare the islands")
            if prepared:
                # Preserve the selected world's game data and appearance on
                # import. A terrain edit alone must not change the CI clock.
                if not display and not timing:
                    display = (source/"ci.display.ms").is_file()
                    timing = not display and all((source/name).is_file() for name in play.CI_TIMING)
                near = near or all((source/(name+".near.png")).is_file() for name in ("bw120", "ci"))
                bw_camera = bw_camera or (source/"bw120.camera").is_file()
            world = play.prepare(reference, source, Path(temp)/"world", profile=profile,
                                 mods=(mod,) if mod else (), ci_timing=timing, near=near, ci_display=display,
                                 bw_camera=bw_camera)
        return subprocess.call([client, "--", "--play", world, saves, profile], cwd=client.parent)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--saves", type=Path)
    group.add_argument("--player", default="")
    parser.add_argument("--profile", default="bw120", choices=("bw120", "ci"))
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--mod", type=Path)
    parser.add_argument("--ci-timing", action="store_true")
    parser.add_argument("--ci-display", action="store_true")
    parser.add_argument("--bw-camera", action="store_true")
    parser.add_argument("--near", action="store_true")
    args = parser.parse_args()
    client = Path(__file__).resolve().parents[1] / ("Windows/session.exe" if os.name == "nt" else "Linux/session.x86_64")
    try:
        return run(client, args.source, args.saves or player_slot(args.player), args.profile, reference=args.archive,
                   mod=args.mod, timing=args.ci_timing, near=args.near, display=args.ci_display,
                   bw_camera=args.bw_camera)
    except (ValueError, OSError, ImportError, zipfile.BadZipFile, zlib.error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
