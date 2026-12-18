#!/usr/bin/env python3
"""Linux x86_64. Run from the repository root or pass its path as the first argument."""
import base64
import hashlib
import json
import struct
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

CPP = r"""
#include "timing.hpp"
#include <cstdio>
#include <initializer_list>

static void check_clock() {
    for (unsigned fps : {24u, 30u, 60u, 90u, 120u, 144u}) {
        chl::Clock clock;
        unsigned total = 0;
        std::uint64_t prev = 0;
        for (unsigned i = 1; i <= 10 * fps; ++i) {
            const std::uint64_t now = 1000000000ULL * i / fps;
            total += clock.frames(now - prev);
            prev = now;
        }
        std::printf("CLOCK %u %u\n", fps, total);
    }
    chl::Clock stalled;
    std::printf("CLOCK stall %u\n", stalled.frames(500000000ULL));
    std::fflush(stdout);
}
#ifdef EXTENSION
#include "gdextension_interface.h"
static void init(void *, GDExtensionInitializationLevel level) {
    if (level == GDEXTENSION_INITIALIZATION_SCENE) check_clock();
}
static void done(void *, GDExtensionInitializationLevel) {}
extern "C" GDExtensionBool clock_probe_init(
    GDExtensionInterfaceGetProcAddress get_proc, GDExtensionClassLibraryPtr,
    GDExtensionInitialization *out) {
    if (!get_proc || !out) return 0;
    out->minimum_initialization_level = GDEXTENSION_INITIALIZATION_SCENE;
    out->initialize = init;
    out->deinitialize = done;
    out->userdata = nullptr;
    return 1;
}
#else
int main() { check_clock(); }
#endif
"""
DESCRIPTOR = """[configuration]
entry_symbol = "clock_probe_init"
compatibility_minimum = "4.7"
[libraries]
linux.x86_64 = "res://clock_probe.so"
"""
def make_mesh(dest, height):
    raw = struct.pack("<9f", 0,0,0, 1,0,0, 0,height,0)
    uri = "data:application/octet-stream;base64," + base64.b64encode(raw).decode("ascii")
    model = {
        "asset":{"version":"2.0"}, "scene":0, "scenes":[{"nodes":[0]}],
        "nodes":[{"mesh":0, "name":"TestShape"}],
        "meshes":[{"primitives":[{"attributes":{"POSITION":0},"mode":4}]}],
        "buffers":[{"uri":uri,"byteLength":len(raw)}],
        "bufferViews":[{"buffer":0,"byteLength":len(raw), "target":34962}],
        "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3",
                      "min":[0,0,0],"max":[1,height,0]}]
    }
    dest.write_text(json.dumps(model))

GDSCRIPT = """extends SceneTree

func mesh_height(path):
    var doc = GLTFDocument.new()
    var state = GLTFState.new()
    if doc.append_from_file(path, state) != OK:
        return -1.0
    var tree = doc.generate_scene(state)
    if tree == null:
        return -2.0
    var meshes = tree.find_children("*", "MeshInstance3D", true, false)
    if tree is MeshInstance3D:
        meshes.append(tree)
    var h = -3.0
    if meshes.size() == 1 and meshes[0].mesh != null:
        var arr = meshes[0].mesh.surface_get_arrays(0)
        if arr.size() > 0 and arr[Mesh.ARRAY_VERTEX].size() == 3:
            h = 0.0
            for v in arr[Mesh.ARRAY_VERTEX]:
                h = maxf(h, v.y)
    tree.free()
    return h

func _initialize():
    var path = "res://clock_probe.gdextension"
    if not GDExtensionManager.is_extension_loaded(path):
        var status = GDExtensionManager.load_extension(path)
        if status != GDExtensionManager.LOAD_STATUS_OK:
            push_error("Extension load status %d" % status)
            quit(2)
            return
    if not GDExtensionManager.is_extension_loaded(path):
        quit(3)
        return
    var args = OS.get_cmdline_user_args()
    for i in [0, 1, 0]:
        var h = mesh_height(args[i])
        if not is_equal_approx(h, float(i + 1)):
            push_error("Unexpected height %s" % h)
            quit(4)
            return
        print("HEIGHT ", int(h))
    quit(0)
"""
def main():
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise SystemExit("Platform required: Linux x86_64")
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    src = root / "engine" / "timing.hpp"
    data = src.read_bytes()
    print("timing.hpp SHA-256", hashlib.sha256(data).hexdigest())
    engine = shutil.which(os.getenv("GODOT", "godot")) or shutil.which("godot4")
    compiler = shutil.which("g++")
    if not engine or not compiler:
        raise SystemExit("Requires Godot 4.7+ editor and g++ with C++20")
    with tempfile.TemporaryDirectory(prefix="clock-probe-") as work:
        d = Path(work)
        env = dict(os.environ, HOME=work, XDG_CACHE_HOME=str(d/"cache"),
                   XDG_DATA_HOME=str(d/"data"), XDG_CONFIG_HOME=str(d/"config"))
        def run(*cmd):
            res = subprocess.run(cmd, cwd=work, env=env, text=True, timeout=40,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if res.returncode or "SCRIPT ERROR:" in res.stdout or "ERROR:" in res.stdout:
                raise RuntimeError(res.stdout)
            return res.stdout
        print("Godot", run(engine, "--version").strip())
        print(run(compiler, "--version").splitlines()[0])
        run(engine, "--headless", "--dump-gdextension-interface")
        (d/"timing.hpp").write_bytes(data)
        (d/"probe.cpp").write_text(CPP)
        (d/"clock_probe.gdextension").write_text(DESCRIPTOR)
        (d/"probe.gd").write_text(GDSCRIPT)
        (d/"project.godot").write_text('config_version=5\n[application]\nconfig/name="Clock Probe"\n')
        run(compiler, "-std=c++20", "-O2", "probe.cpp", "-o", "probe")
        run(compiler, "-std=c++20", "-O2", "-fPIC", "-shared", "-DEXTENSION",
            "probe.cpp", "-o", "clock_probe.so")
        standalone = run(str(d/"probe"))
        with tempfile.TemporaryDirectory(prefix="data-only-") as outside:
            files = [Path(outside)/name for name in ("a.gltf", "b.gltf")]
            for index, file in enumerate(files):
                make_mesh(file, index + 1)
            godot = run(engine, "--headless", "--path", work, "--script", "res://probe.gd",
                        "--", *map(str, files))
            heights = [s for s in godot.splitlines() if s.startswith("HEIGHT ")]
            if heights != ["HEIGHT 1","HEIGHT 2","HEIGHT 1"]:
                raise RuntimeError(godot)
            print("PASS external glTF A-B-A, observed heights 1, 2, 1")
        expected = [f"CLOCK {rate} 600" for rate in (24,30,60,90,120,144)]
        expected.append("CLOCK stall 12")
        for label, raw in (("native", standalone), ("godot", godot)):
            rows = [x for x in raw.splitlines() if x.startswith("CLOCK ")]
            if rows != expected:
                raise RuntimeError(f"{label} mismatch\n{raw}")
        print(*expected, sep="\n")
        print("PASS 7/7 standalone and GDExtension. Synthetic time inputs only.")

if __name__ == "__main__":
    main()
