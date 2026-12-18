"""Use the verified original Orchard fixture or rebuild it from our own source."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/authoring/orchard.txt"
FIXTURE = ROOT / "island/fixtures/orchard.hpp"
PROFILES = ("bw120", "ci")


def header(programs):
    text = "#pragma once\n"
    for profile in PROFILES:
        data = programs[profile]
        text += "inline constexpr unsigned char " + profile + "[] = {\n"
        for start in range(0, len(data), 24):
            text += "    " + ",".join(map(str, data[start:start + 24])) + ",\n"
        text += "};\n"
    return text


def verified_fixture(source, path=FIXTURE):
    reports = json.loads((ROOT / "evidence/engine.json").read_text())["profiles"]
    text = path.read_text()
    programs = {}
    for profile in PROFILES:
        report = reports[profile]["orchard"]
        if hashlib.sha256(source).hexdigest() != report["source_sha256"]:
            raise ValueError("Orchard source changed. Reconfigure with -DINSULA_RECOMPILE_CHL=ON.")
        match = re.search(r"\b" + profile + r"\[\] = \{([0-9,\s]+)\};", text)
        if not match:
            raise ValueError("Missing embedded Orchard program")
        data = bytes(map(int, re.findall(r"\d+", match.group(1))))
        if hashlib.sha256(data).hexdigest() != report["script_sha256"]:
            raise ValueError("Orchard program changed: "+profile)
        programs[profile] = data
    if text != header(programs):
        raise ValueError("Unexpected content in Orchard fixture")
    return text


def compile_source():
    programs = {}
    with tempfile.TemporaryDirectory() as work:
        for profile in PROFILES:
            out = Path(work) / profile
            subprocess.run([sys.executable, ROOT / "tools/author.py", "--profile", profile,
                            "--output", out, EXAMPLE], stdout=subprocess.DEVNULL, check=True, timeout=40)
            programs[profile] = (out / "script.chl").read_bytes()
    return header(programs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--compile", action="store_true")
    args = parser.parse_args()
    args.output.write_text(compile_source() if args.compile else verified_fixture(EXAMPLE.read_bytes()))
