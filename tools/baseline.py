"""Recompute published measurements and input lists without executing upstream code."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
PIN = json.loads((ROOT / "metadata/sources.json").read_bytes())["openblack/bw1-decomp"]["commit"]
VERSIONS = ("BW1W100", "BW1W110", "BW1W120", "BW1W130", "BW1WCI")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read(cache, name, url):
    if cache:
        return (cache / name).read_bytes()
    with urlopen(url, timeout=12) as result:
        return result.read()


def declarations(source):
    result = {}
    for statement in ast.parse(source).body:
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
            key = ast.unparse(statement.targets[0])
            if key in {"config.static_libs", "config.compilers_tag"}:
                result[key[7:]] = ast.literal_eval(statement.value.value)
            elif key.startswith("config.") and key.endswith("_tag") and isinstance(statement.value, ast.Constant):
                result[key[7:]] = ast.literal_eval(statement.value)
    return result


def measures(raw):
    values = {k: v for k, v in raw.items() if not k.endswith("_percent")}
    for field in ("matched_code", "complete_code"):
        total = values["total_code"]
        if not 0 <= values[field] <= total:
            raise ValueError(f"invalid {field}")
        values[field + "_pct"] = round(values[field] * 100 / total, 2) if total else None
    return values


def inputs(data, version):
    rows = {}
    for line in data.decode().splitlines():
        digest, path = line.split()
        if path.startswith("orig/"):
            _, v, name = path.split("/")
            if v != version or name in rows or not re.fullmatch(r"[a-f0-9]{40}", digest):
                raise ValueError("unexpected upstream digest")
            rows[name] = digest
    if len(rows) != 5 or sum(k.lower().endswith(".dll") for k in rows) != 4:
        raise ValueError("unexpected manifest layout")
    return rows


def collect(cache):
    upstream = f"https://raw.githubusercontent.com/openblack/bw1-decomp/{PIN}"
    config = read(cache, "decomp-configure.py", upstream + "/configure.py")
    tags = declarations(config)
    version_libs = tags.pop("static_libs")
    compilers = tags.pop("compilers_tag")
    result = {"scope": "upstream only", "revision": PIN, "configure_sha256": sha256(config),
              "declared_tags": tags, "versions": {}}
    for version in VERSIONS:
        manifest = f"{upstream}/config/{version}/build.sha1"
        expected = read(cache, version + ".sha1", manifest)
        url = f"https://decomp.dev/openblack/bw1-decomp/{version}/{PIN}.json"
        data = read(cache, version + ".progress", url)
        report = json.loads(data)
        if report["commit"]["sha"] != PIN or version not in report["report_versions"]:
            raise ValueError("unexpected report revision or version")
        summary = {"all": measures(report["measures"])}
        for category in report["report_categories"]:
            summary[category["id"]] = measures(category["measures"])
        libs = {}
        for identifier, declaration in version_libs[version].items():
            package, _, name = declaration.partition(":")
            libs[identifier] = f"orig/libs/{package}/{name or identifier}.lib"
        result["versions"][version] = {
            "manifest": manifest, "manifest_sha256": sha256(expected),
            "inputs_sha1": inputs(expected, version), "msvc_package": compilers[version],
            "declared_static_libraries": libs, "report": url, "report_sha256": sha256(data),
            "categories": summary,
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--online", action="store_true")
    source.add_argument("--cache", type=Path)
    args = parser.parse_args()
    print(json.dumps(collect(args.cache), indent=2))
