"""Small local Fedora probe. Print only selected metadata and independent smoke results."""
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile

PROBE = """#include <numeric>
#include <array>
#include <version>
#include <iostream>
#if __cplusplus <= 202002L
#error Expected C++23 mode
#endif
int main() {
    std::array values{1,2,3,4};
    const int sum = std::accumulate(values.begin(), values.end(), 0);
    std::cout << sum << '\\n';
    return sum == 10 ? 0 : 1;
}
"""


def run(*args, cwd=None):
    env = dict(os.environ, LC_ALL="C", CCACHE_DISABLE="1")
    for key in ("DISPLAY", "WAYLAND_DISPLAY"):
        env.pop(key, None)
    try:
        job = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True,
                             stdin=subprocess.DEVNULL, timeout=5)
        return job.stdout.strip() if job.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def compile_check():
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "sum.cpp"
        source.write_text(PROBE, encoding="utf-8")
        compiled = run("c++", "-std=c++23", "sum.cpp", "-o", "sum", cwd=folder) is not None
        result = run("./sum", cwd=folder) if compiled else None
        return {"command": "c++ -std=c++23 sum.cpp -o sum", "compiled": compiled,
                "execution_attempted": compiled, "sum_is_10_and_exit_zero": result == "10"}


def vulkan():
    summary = run("vulkaninfo", "--summary")
    if not summary:
        return None
    version = re.search(r"Vulkan Instance Version:\s*([0-9.]+)", summary)
    devices = [dict(re.findall(r"^\s*(apiVersion|deviceName|driverName|driverInfo)\s*= (.+)$",
                               section, re.MULTILINE))
               for section in re.split(r"^GPU\d+:", summary, flags=re.MULTILINE)[1:]]
    return {"instance_version": version[1] if version else None, "devices": devices}


def main():
    packages = ("SDL3", "SDL3-devel", "slang", "vulkan-loader", "vulkan-loader-devel",
                "vulkan-headers", "mesa-vulkan-drivers")
    versions = {}
    for tool in ("c++", "cmake", "ninja", "clang++", "x86_64-w64-mingw32-g++", "slangc"):
        value = run(tool, "--version")
        versions[tool] = value.splitlines()[0] if value and "/" not in value.splitlines()[0] else None
    cpu = Path("/proc/cpuinfo").read_text(encoding="utf-8")
    smoke = compile_check()
    result = {
        "os": platform.freedesktop_os_release()["PRETTY_NAME"],
        "kernel": platform.release(),
        "arch": platform.machine(),
        "cpu": next((s.split(":", 1)[1].strip() for s in cpu.splitlines() if s.startswith("model name")), None),
        "version_commands": versions,
        "on_path": {name: shutil.which(name) is not None for name in (*versions, "cl.exe", "clang-cl")},
        "rpm_x86_64": {name: run("rpm", "-q", "--qf", "%{VERSION}-%{RELEASE}", name + ".x86_64")
                       for name in packages},
        "rpm_slang_summary": run("rpm", "-q", "--qf", "%{SUMMARY}", "slang.x86_64"),
        "pkg_config_sdl3": run("pkg-config", "--modversion", "sdl3"),
        "vulkaninfo_summary": vulkan(),
        "cxx23_smoke": smoke,
        "windows_native_tested": False,
        "rendering_tested": False,
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if smoke["sum_is_10_and_exit_zero"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
