"""Reproduce the standalone SDL3/Vulkan readback in a private Fedora SDK."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


SDK = Path.home() / ".local/share/black-and-white/platform-sdk"
SOURCE = Path(__file__).resolve().parents[1] / "platform"
KEY = "36f612dcf27f7d1a48a835e4dbfcf71c6d9f90a6"
VERSION = "3.4.20-1.fc44"
PACKAGES = {
    "sdl3.rpm": {
        "url": "https://mirrors.nxthost.com/fedora/updates/44/Everything/x86_64/Packages/s/"
               "SDL3-devel-3.4.20-1.fc44.x86_64.rpm",
        "sha256": "54cf51844bfc3e46654a553b7227eb2d1bb224fcf7490d5c774802739eea6621",
        "license": "Zlib AND MIT AND Apache-2.0 AND (Apache-2.0 OR MIT)",
    },
    "slang.tar.gz": {
        "url": "https://github.com/shader-slang/slang/releases/download/v2026.24/"
               "slang-2026.24-linux-x86_64-glibc-2.27.tar.gz",
        "sha256": "4aa3dffeaa894160ea59ef0372437474b6ee835ea533cced15258a95c59892ab",
        "license": "Apache-2.0 WITH LLVM-exception, see bundled third-party-notices",
    },
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*cmd, cwd, timeout=15, **options):
    output = subprocess.run(cmd, check=True, timeout=timeout, cwd=cwd,
                            stdout=subprocess.PIPE, **options).stdout
    return output.decode().strip()


def archives(folder, fetch):
    for name, metadata in PACKAGES.items():
        dest = SDK / name
        if not dest.exists():
            if not fetch:
                raise RuntimeError(f"missing {name}, use --fetch")
            tmp = folder / name
            run("curl", "--proto", "=https", "--proto-redir", "=https", "-fsSL",
                "--max-time", "65", metadata["url"], "-o", tmp, timeout=70, cwd=folder)
            if digest(tmp) != metadata["sha256"]:
                raise RuntimeError(f"unexpected download checksum for {name}")
            os.link(tmp, dest)
        if dest.is_symlink() or digest(dest) != metadata["sha256"]:
            raise RuntimeError(f"invalid cached {name}, inspect before replacing")
    result = run("rpmkeys", "-K", "-v", SDK / "sdl3.rpm", cwd=folder)
    if f"{KEY}: OK" not in result:
        raise RuntimeError("expected trusted Fedora 44 RPM signature")
    version = run("rpm", "-q", "--qf", "%{VERSION}-%{RELEASE}", "SDL3.x86_64", cwd=folder)
    if version != VERSION:
        raise RuntimeError(f"expected SDL3.x86_64 {VERSION}, found {version}")
    payload = subprocess.check_output(["rpm2cpio", SDK / "sdl3.rpm"], timeout=10)
    run("cpio", "-id", "--quiet", "--no-absolute-filenames", "./usr/include/SDL3/*",
        cwd=folder, input=payload)
    run("tar", "--no-same-owner", "-xzf", SDK / "slang.tar.gz", cwd=folder)


def check(folder, fetch):
    archives(folder, fetch)
    sources = {}
    for name in ("check.cpp", "check.slang"):
        shutil.copyfile(SOURCE / name, folder / name)
        sources[name] = digest(folder / name)
    compiler = "/usr/bin/c++"
    shader = ["./bin/slangc", "check.slang", "-target", "spirv", "-entry", "main", "-o", "check.spv"]
    build = [compiler, "-std=c++23", "-I", "usr/include", "check.cpp", "-l:libSDL3.so.0", "-o", "check"]
    run(*shader, cwd=folder)
    spirv = folder / "check.spv"
    if spirv.read_bytes()[:4] != bytes.fromhex("03022307"):
        raise RuntimeError("missing SPIR-V header")
    run(*build, cwd=folder)
    version, backend, device, driver, count = run("./check", cwd=folder).splitlines()
    if (version, backend, count) != ("3004020", "vulkan", "16"):
        raise RuntimeError("unexpected runtime, backend or pixel count")
    return {
        "scope": "standalone synthetic offscreen check, Fedora x86_64",
        "packages": PACKAGES, "rpm_signature_verified": KEY,
        "runtime_sdl3": VERSION, "sdl_version_number": int(version),
        "compiler": run(compiler, "--version", cwd=folder).splitlines()[0],
        "slangc": run("./bin/slangc", "-version", cwd=folder, stderr=subprocess.STDOUT),
        "commands": [shader, build, ["./check"]],
        "source_sha256": sources, "spirv_sha256": digest(spirv),
        "spirv_bytes": spirv.stat().st_size, "executable_sha256": digest(folder / "check"),
        "gpu_backend": backend, "device": device, "sdl_driver_version": driver,
        "format": "RGBA8_UNORM", "green_clear_magenta_compute": True,
        "pixels_checked": 16, "pixels_matching": int(count),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="download missing pinned packages")
    args = parser.parse_args()
    os.umask(0o077)
    SDK.mkdir(parents=True, mode=0o700, exist_ok=True)
    for var in ("DISPLAY", "WAYLAND_DISPLAY", "LD_LIBRARY_PATH", "LD_PRELOAD", "CPATH", "CPLUS_INCLUDE_PATH"):
        os.environ.pop(var, None)
    os.environ.update(LC_ALL="C", SDL_VIDEO_DRIVER="offscreen", __GL_SHADER_DISK_CACHE="0",
                      MESA_SHADER_CACHE_DISABLE="true")
    try:
        with tempfile.TemporaryDirectory(dir=SDK) as directory:
            os.environ["TMPDIR"] = directory
            print(json.dumps(check(Path(directory), args.fetch), indent=2))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(f"SDK check failed ({error})")
