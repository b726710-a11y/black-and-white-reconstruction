#!/usr/bin/env python3
"""Compilează un script propriu și verifică structura fișierului CHL pe Fedora."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import re
import subprocess
import time
from tempfile import TemporaryDirectory

from check_authoring import PINS, digest, run, sources
from chl_stats import stats
from inventory import check_output


def with_cache_retry(action, *args):
    # git restore locks the shared bare index even for independent output directories.
    for attempt in range(5):
        try:
            return action(*args)
        except RuntimeError as err:
            if "index.lock" not in str(err) or attempt == 4:
                raise
            time.sleep(0.1 * (attempt + 1))


def destination(path):
    if path.name in ("", ".", "..", ".git") or path.is_symlink() or path.exists():
        raise ValueError("Alege un director de ieșire nou. Destinația există deja sau este invalidă.")
    if not path.parent.is_dir():
        raise ValueError("Creează mai întâi directorul părinte al destinației.")
    target = path.parent.resolve() / path.name
    try:
        check_output(target)
    except ValueError:
        raise ValueError("Alege o destinație nouă, privată, în afara Git.") from None
    for folder in target.parents:
        if (folder / "HEAD").exists() and (folder / "objects").is_dir():
            raise ValueError("Alege o destinație privată în afara Git.")
    return target


def check_text(path):
    if path.is_symlink() or not path.is_file() or path.suffix.lower() not in {".asm", ".txt"}:
        raise ValueError("Alege un fișier obișnuit .asm sau .txt, fără legătură simbolică.")
    data = path.read_bytes()
    try:
        text = data.decode("utf-8")
    except UnicodeError:
        raise ValueError("Salvează sursa în UTF-8.") from None
    if not text.strip() or "\0" in text or text.startswith("\ufeff"):
        raise ValueError("Sursa trebuie să fie text UTF-8 nevid, fără BOM sau caractere NUL.")
    if path.suffix.lower() == ".asm":
        # The upstream assembler silently skips some text before the first section.
        section = None
        active = False
        for number, line in enumerate(text.splitlines(), 1):
            token = line.split("//", 1)[0].strip()
            if not token or token.startswith("SOURCE "):
                continue
            if token in {".DATA", ".GLOBALS", ".SCRIPTS", ".AUTORUN"}:
                if active:
                    raise ValueError(f"Lipsește END înainte de linia {number}.")
                section = token
            elif not section or token.startswith(".") or (
                    section == ".GLOBALS" and not token.startswith("global ")):
                raise ValueError(f"Linia {number} conține o directivă ASM necunoscută.")
            elif section == ".SCRIPTS":
                if token.startswith("begin "):
                    if active:
                        raise ValueError(f"Lipsește END înainte de linia {number}.")
                    active = True
                elif not active:
                    raise ValueError(f"Instrucțiune în afara unui script la linia {number}.")
                elif token == "END":
                    active = False
        if active:
            raise ValueError("Lipsește END la finalul scriptului.")
    return data


def compare_roundtrip(first, second, stats):
    """Only ignore each instruction's 32-bit source line field, never an operand."""
    if first == second:
        return {"classification": "exact", "changed_bytes": 0}
    if len(first) != len(second):
        return {"classification": "different_lengths", "length_delta": len(second)-len(first)}
    changed = sum(a != b for a, b in zip(first, second))
    other = {"classification": "other", "changed_bytes": changed}
    version = stats["chl_version"]
    if version not in (7, 8) or first[:8] != b"LHVM" + version.to_bytes(4, "little"):
        return other
    # In the pinned tools, versions 7 and 8 store global names as C strings.
    globals_count = int.from_bytes(first[8:12], "little")
    if globals_count != stats["global_slots"]:
        return other
    start = 12
    for _ in range(globals_count):
        start = first.find(b"\x00", start) + 1
        if start == 0:
            return other
    count = int.from_bytes(first[start:start+4], "little")
    start += 4
    end = start + 20 * count
    if (count != stats["instructions"] or end > len(first)
            or first[:start] != second[:start] or first[end:] != second[end:]):
        return other
    for offset in range(start, end, 20):
        if first[offset:offset+16] != second[offset:offset+16]:
            return other
    return {"classification": "source_lines_only", "changed_bytes": changed}


def compile_source(profile, root, source, output):
    name, pin, version = PINS[profile]
    src = with_cache_retry(sources, name, pin, root, False)
    classes, work = root / "classes", root / "work"
    classes.mkdir()
    work.mkdir()
    box = ["bwrap", "--unshare-all", "--die-with-parent", "--clearenv", "--setenv", "PATH",
           "/usr/bin", "--setenv", "HOME", "/tmp", "--setenv", "LANG", "C.UTF-8",
           "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/lib", "/lib",
           "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--ro-bind", src, "/src"]
    for path in ("/usr", "/etc/java", "/etc/alternatives", "/etc/crypto-policies"):
        box.extend(["--ro-bind", path, path])
    java = sorted("/src/" + str(p.relative_to(src)) for p in src.rglob("*.java"))
    run(box + ["--bind", classes, "/classes", "javac", "-J-Xmx256m", "-proc:none",
               "--release", "11", "-encoding", "UTF-8", "-d", "/classes", *java])
    cli = box + ["--ro-bind", classes, "/classes", "--bind", work, "/work", "--chdir", "/work",
                 "java", "-Xmx256m", "-cp", "/classes:/src", "it.ld.bw.chl.Main"]
    mounted = "/input/source" + source.suffix
    mode = "compile" if source.suffix == ".txt" else "assemble"
    if mode == "compile":
        (work / "project.txt").write_text(f"source {mounted}\n", encoding="utf-8")
        args = ["-compile", "-p", "project.txt"]
    else:
        args = ["-asmchl", "-i", mounted]
    try:
        run(cli[:1] + ["--ro-bind", source, mounted] + cli[1:] + args + ["-o", "script.chl"])
        run(cli + ["-chlasm", "-i", "script.chl", "-o", "roundtrip.asm"])
        run(cli + ["-asmchl", "-i", "roundtrip.asm", "-o", "again.chl"])
    except RuntimeError as err:
        lines = [s for s in str(err).splitlines() if s.strip() and not s.startswith("\tat ")]
        detail = re.sub(r"[\x00-\x1f\x7f]", "", lines[-1])[:350] if lines else ""
        raise ValueError("Compilarea sau conversia ASM a eșuat. " + detail) from None
    binary, assembly, again = work / "script.chl", work / "roundtrip.asm", work / "again.chl"
    try:
        counters = with_cache_retry(stats, profile, [binary])
    except ValueError as err:
        raise ValueError(f"Validarea structurală CHL a eșuat. {err}") from None
    if not counters["scripts"] or not counters["instructions"]:
        raise ValueError("Sursa nu conține un script cu instrucțiuni.")
    report = {
        "profile": profile, "chl_version": version, "tool_commit": pin, "mode": mode,
        "source_sha256": digest(source), "script_sha256": digest(binary),
        "script_bytes": binary.stat().st_size, "roundtrip_sha256": digest(assembly),
        "reassembly_sha256": digest(again), "reassembly_exact": binary.read_bytes() == again.read_bytes(),
        "comparison": compare_roundtrip(binary.read_bytes(), again.read_bytes(), counters),
        "stats": counters,
    }
    result = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    # Publish all three outputs together with Linux RENAME_NOREPLACE, including races on empty folders.
    with TemporaryDirectory(dir=output.parent, prefix=".atelier-") as stage:
        for path in (binary, assembly):
            (Path(stage) / path.name).write_bytes(path.read_bytes())
        (Path(stage) / "report.json").write_text(result, encoding="utf-8")
        rename = ctypes.CDLL(None, use_errno=True).renameat2
        if rename(-100, os.fsencode(stage), -100, os.fsencode(output), 1):
            raise OSError(ctypes.get_errno(), "Publicarea fără suprascriere a eșuat")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, choices=PINS, help="Profilul utilitarului CHL")
    parser.add_argument("--output", required=True, type=Path, help="Director privat nou în afara Git")
    parser.add_argument("source", type=Path, help="Sursă proprie .txt sau .asm")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        target = destination(args.output)
        data = check_text(args.source)
        with TemporaryDirectory() as work:
            root = Path(work).resolve()
            source = root / ("source" + args.source.suffix.lower())
            source.write_bytes(data)
            print(compile_source(args.profile, root, source, target), end="")
    except ValueError as err:
        parser.exit(2, f"{err}\n")
    except subprocess.TimeoutExpired:
        parser.exit(2, "Un pas a depășit limita de 20 de secunde.\n")
    except (OSError, RuntimeError) as err:
        parser.exit(2, f"Verifică destinația, sursele locale, Java și Bubblewrap. {err}\n")


if __name__ == "__main__":
    main()
