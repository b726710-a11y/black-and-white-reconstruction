"""One offline loader for the creator tools and the runtime exporter."""

from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
import hashlib
import io
from itertools import islice
import json
import math
import os
from pathlib import Path
import re
import stat
import struct
import tempfile
import time
import unicodedata
import zipfile
import zlib

API = 1
PROFILES = ("bw120", "ci")
MAX_PACKAGES = 32
MAX_FILES = 32
MAX_BYTES = 4 << 20
MAX_SET_BYTES = 16 << 20
MANIFEST = "manifest.json"
IDENTIFIER = re.compile(r"[a-z][a-z0-9-]*(?:\.[a-z][a-z0-9-]*)+")
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}")
RESERVED = re.compile(r"(?:con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])(?:\..*)?", re.I)
URI = "data:application/octet-stream;base64,"


class PackageError(ValueError):
    """The input cannot be used as an API 1 package or configuration."""


def _check(condition, where, reason):
    if not condition:
        raise PackageError(f"{where}: {reason}")


def _json(raw, where):
    def pairs(items):
        result = {}
        for key, value in items:
            _check(key not in result, where, f"duplicate JSON key {key!r}")
            result[key] = value
        return result

    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs)
    except PackageError:
        raise
    except json.JSONDecodeError as exc:
        raise PackageError(f"{where}:{exc.lineno}:{exc.colno}: {exc.msg}") from exc
    except (ValueError, RecursionError) as exc:
        raise PackageError(f"{where}: invalid UTF-8 JSON ({exc})") from exc


def _encode(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def _text(value, where, length=128):
    _check(isinstance(value, str) and 0 < len(value) <= length and value.strip()
           and value.isprintable(), where, f"expected 1..{length} printable characters")


def _keys(data, where, required, optional=()):
    _check(isinstance(data, dict), where, "expected object")
    missing = sorted(set(required) - data.keys())
    extra = sorted(data.keys() - set(required) - set(optional))
    _check(not missing, where, f"missing {missing!r}")
    _check(not extra, where, f"unknown keys {extra!r}")


def _integer(value, where, low, high):
    _check(type(value) is int and low <= value <= high, where,
           f"expected integer {low}..{high}, got {value!r}")


def _relative(name):
    _text(name, "path", 180)
    parts = name.split("/")
    _check(len(parts) <= 6 and unicodedata.normalize("NFC", name) == name,
           name, "expected an NFC relative path of at most 6 components")
    for part in parts:
        _check(part and not part.startswith((".", " ")) and not part.endswith((".", " "))
               and not RESERVED.fullmatch(part) and not re.search(r'[<>:"\\|?*]', part)
               and len(part.encode()) <= 200, name, "unsafe or hidden path")


def _check_regular_attributes(info, where):
    # A Windows junction can report a directory mode under lstat().
    forbidden = stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM
    _check(not getattr(info, "st_file_attributes", 0) & forbidden, where, "hidden, system or reparse-point entry")


def _read(source):
    """Snapshot file contents once. ZIP members never become extraction paths."""
    source = Path(source)
    files, aliases, folders = {}, {}, set()
    total = entries = 0

    def add(name, is_dir, size, opener):
        nonlocal entries, total
        entries += 1
        _check(entries <= MAX_FILES, source, f"more than {MAX_FILES} entries")
        _relative(name)
        _check(name not in files and name not in folders, name, "duplicate entry")
        parts = name.split("/")
        for i in range(1, len(parts) + 1):
            part = "/".join(parts[:i])
            _check(aliases.setdefault(part.casefold(), part) == part, name, "case collision")
        if is_dir:
            _check(size == 0, name, "data in directory entry")
            folders.add(name)
            return
        total += size
        _check(total <= MAX_BYTES and size > 0, name, f"empty or exceeds {MAX_BYTES} bytes per package")
        with opener() as handle:
            data = handle.read(size + 1)
        _check(len(data) == size, name, "file size changed")
        files[name] = data

    def walk(directory):
        # Stop enumerating at the entry budget, including in very large folders.
        with os.scandir(directory) as children:
            for child in children:
                path = Path(child.path)
                info = child.stat(follow_symlinks=False)
                name = path.relative_to(source).as_posix()
                _check_regular_attributes(info, name)
                if stat.S_ISDIR(info.st_mode):
                    add(name, True, 0, None)
                    walk(path)
                else:
                    _check(stat.S_ISREG(info.st_mode), name, "expected regular file, links forbidden")
                    add(name, False, info.st_size, lambda: path.open("rb"))

    info = source.lstat()
    _check_regular_attributes(info, source)
    if stat.S_ISDIR(info.st_mode):
        walk(source)
    else:
        _check(stat.S_ISREG(info.st_mode) and info.st_size <= MAX_BYTES + 65536,
               source, "expected directory or bounded ordinary ZIP, links forbidden")
        try:
            with zipfile.ZipFile(source) as archive:
                for item in archive.infolist():
                    name = item.filename
                    kind = stat.S_IFMT(item.external_attr >> 16)
                    _check(item.orig_filename == name and not item.flag_bits & 1
                           and not item.external_attr & (stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM)
                           and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                           and kind in (0, stat.S_IFDIR if item.is_dir() else stat.S_IFREG),
                           name, "unsupported ZIP member, links and encryption forbidden")
                    add(name.removesuffix("/"), item.is_dir(), item.file_size,
                        lambda: archive.open(item))
        except (zipfile.BadZipFile, NotImplementedError, EOFError, zlib.error, UnicodeError) as exc:
            raise PackageError(f"{source}: invalid ZIP ({exc})") from exc
    # ZIP directory records are optional. Check implicit parents regardless of member order.
    for name in files:
        parts = name.split("/")
        for i in range(1, len(parts)):
            parent = "/".join(parts[:i])
            _check(parent not in files, name, f"directory conflicts with file {parent!r}")
    for folder in folders:
        _check(any(name.startswith(folder + "/") for name in files), folder, "unused directory")
    return files


def _digest(files):
    digest = hashlib.sha256()
    for path, data in sorted(files.items()):
        name = path.encode()
        digest.update(struct.pack(">II", len(name), len(data)))
        digest.update(name)
        digest.update(data)
    return digest.hexdigest()


def _geometry(raw, where):
    """Accept an exact static glTF subset without a resource resolver."""
    data = _json(raw, where)
    tables = ("scenes", "nodes", "meshes", "buffers", "bufferViews", "accessors")
    _keys(data, where, ("asset", "scene", *tables))
    _check(data["asset"] == {"version": "2.0"}, where, "expected glTF 2.0")
    _integer(data["scene"], where + "/scene", 0, 0)
    for key in tables:
        _check(isinstance(data[key], list) and len(data[key]) == 1, where + "/" + key, "expected one item")
    scene, node, mesh, buffer, view, accessor = (data[key][0] for key in tables)
    _keys(scene, where, ("nodes",))
    _check(isinstance(scene["nodes"], list) and len(scene["nodes"]) == 1, where, "expected one scene node")
    _integer(scene["nodes"][0], where, 0, 0)
    _keys(node, where, ("mesh",), ("name",))
    _integer(node["mesh"], where, 0, 0)
    if "name" in node:
        _text(node["name"], where + "/nodes/0/name")
    _keys(mesh, where, ("primitives",))
    _check(isinstance(mesh["primitives"], list) and len(mesh["primitives"]) == 1, where, "expected one primitive")
    primitive = mesh["primitives"][0]
    _keys(primitive, where, ("attributes",), ("mode",))
    _integer(primitive.get("mode", 4), where, 4, 4)
    _keys(primitive["attributes"], where, ("POSITION",))
    _integer(primitive["attributes"]["POSITION"], where, 0, 0)
    _keys(buffer, where, ("uri", "byteLength"))
    uri = buffer["uri"]
    _check(isinstance(uri, str) and uri.startswith(URI), where, "only an inline base64 buffer is allowed")
    try:
        binary = base64.b64decode(uri[len(URI):], validate=True)
    except (ValueError, binascii.Error) as exc:
        raise PackageError(f"{where}: invalid inline base64") from exc
    _check(uri == URI + base64.b64encode(binary).decode("ascii"), where, "expected canonical base64")
    _keys(view, where, ("buffer", "byteLength"), ("target", "byteOffset"))
    _integer(view["buffer"], where, 0, 0)
    _integer(view.get("target", 34962), where, 34962, 34962)
    _keys(accessor, where, ("bufferView", "componentType", "count", "type", "min", "max"), ("byteOffset",))
    _integer(accessor["bufferView"], where, 0, 0)
    for record in (view, accessor):
        _integer(record.get("byteOffset", 0), where, 0, 0)
    _integer(accessor["componentType"], where, 5126, 5126)
    count = accessor["count"]
    _integer(count, where + "/count", 3, 65535)
    _check(accessor["type"] == "VEC3" and count % 3 == 0 and len(binary) == 12 * count,
           where, "expected tightly packed float32 POSITION triangles")
    for record in (buffer, view):
        _integer(record["byteLength"], where + "/byteLength", len(binary), len(binary))
    bounds = {"min": [math.inf] * 3, "max": [-math.inf] * 3}
    for xyz in struct.iter_unpack("<fff", binary):
        for i, value in enumerate(xyz):
            _check(math.isfinite(value) and abs(value) <= 1e6, where, "nonfinite or excessive position")
            bounds["min"][i] = min(bounds["min"][i], value)
            bounds["max"][i] = max(bounds["max"][i], value)
    for key, actual in bounds.items():
        values = accessor[key]
        _check(isinstance(values, list) and len(values) == 3
               and all(type(v) in (float, int) and -1e6 <= v <= 1e6
                       and math.isclose(v, a, rel_tol=1e-6, abs_tol=1e-7)
                       for v, a in zip(values, actual)), where + "/" + key, "incorrect geometry bounds")


def _identifier(name, where):
    _text(name, where, 96)
    _check(IDENTIFIER.fullmatch(name), where, "expected a lowercase dotted ID")


def _version(version, where):
    _text(version, where, 32)
    _check(VERSION.fullmatch(version), where, "expected stable MAJOR.MINOR.PATCH")


def _matches(version, constraint):
    if not constraint.startswith("^"):
        return version == constraint
    current = tuple(map(int, version.split(".")))
    minimum = tuple(map(int, constraint[1:].split(".")))
    prefix = 1 if minimum[0] else 2 if minimum[1] else 3
    return current >= minimum and current[:prefix] == minimum[:prefix]


def _image(raw, where):
    """Bounded PNG with 8-bit RGB(A) pixels, no metadata or interlace."""
    _check(raw.startswith(b"\x89PNG\r\n\x1a\n"), where, "expected PNG signature")
    offset, compressed, stride, height = 8, bytearray(), None, None
    while offset + 12 <= len(raw):
        length, tag = struct.unpack_from(">I4s", raw, offset)
        end = offset + 12 + length
        _check(end <= len(raw), where, "truncated PNG chunk")
        body = raw[offset + 8:end - 4]
        crc, = struct.unpack_from(">I", raw, end - 4)
        _check(crc == zlib.crc32(tag + body), where, "wrong PNG checksum")
        if tag == b"IHDR" and offset == 8 and length == 13:
            width, height, bits, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", body)
            _check(1 <= width <= 1024 and 1 <= height <= 1024 and bits == 8 and color in (2, 6)
                   and (compression, filtering, interlace) == (0, 0, 0), where, "expected RGB(A)8 PNG up to 1024x1024")
            stride = 1 + width * (3 if color == 2 else 4)
        elif tag == b"IDAT" and stride:
            compressed.extend(body)
        elif tag == b"IEND" and compressed and length == 0 and end == len(raw):
            expected = stride * height
            decoder = zlib.decompressobj()
            try:
                pixels = decoder.decompress(compressed, expected + 1)
            except zlib.error as exc:
                raise PackageError(f"{where}: invalid PNG data") from exc
            _check(len(pixels) == expected and decoder.eof and not decoder.unused_data
                   and all(f <= 4 for f in pixels[::stride]), where, "invalid PNG scanlines")
            return
        else:
            raise PackageError(f"{where}: unsupported PNG chunk or ordering {tag!r}")
        offset = end
    raise PackageError(f"{where}: missing PNG end")


def _sound(raw, where):
    """Canonical PCM WAV header followed by integral frames."""
    _check(len(raw) >= 44, where, "truncated WAV")
    riff, size, fmt, block, codec, channels, hz, rate, align, bits, data, length = struct.unpack_from(
        "<4sI8sIHHIIHH4sI", raw)
    _check((riff, size, fmt, block, codec, data) == (b"RIFF", len(raw) - 8, b"WAVEfmt ", 16, 1, b"data")
           and channels in (1, 2) and 8000 <= hz <= 96000 and align == channels * 2 and bits == 16
           and rate == hz * align and length == len(raw) - 44 and length > 0 and length % align == 0,
           where, "expected canonical PCM16 mono or stereo WAV at 8..96 kHz")


def _translations(raw, where):
    _check(len(raw) <= 65536, where, "translations exceed 64 KiB")
    data = _json(raw, where)
    _keys(data, where, ("locale", "messages"))
    _text(data["locale"], where + "/locale", 6)
    _check(re.fullmatch(r"[a-z]{2,3}(?:-[A-Z]{2})?", data["locale"]), where, "expected locale like ro-RO")
    messages = data["messages"]
    _check(isinstance(messages, dict) and 1 <= len(messages) <= 256, where, "expected 1..256 messages")
    for key, value in messages.items():
        _identifier(key, where + "/messages")
        _text(value, where + "/messages/" + key, 512)


FIELDS = {
    "sample.counter": ("step", "model"),
    "sample.reward": ("event", "amount"),
    "sample.media": ("image", "audio", "translations"),
    "sample.objective": ("collect",),
    "sample.beacon": ("coord",),
    "sample.terrain": (),  # Dynamic world coordinate fields validated by sdk.terrain.
}
RESOURCES = {
    "model": ("model.gltf", _geometry),
    "image": ("image.png", _image),
    "audio": ("audio.wav", _sound),
    "translations": ("translations.json", _translations),
}


def _change(change, where, files, used):
    _keys(change, where, ("op", "id"), ("fields",))
    operation, oid = change["op"], change["id"]
    _identifier(oid, where + "/id")
    _check(oid in FIELDS, where, f"unknown object {oid!r}")
    _check(operation in ("add", "patch", "replace", "disable"), where, "unsupported operation")
    if operation == "disable":
        _check("fields" not in change, where, "disable takes no fields")
        return
    fields = change.get("fields")
    if oid == "sample.terrain":
        from .terrain import coordinates

        _check(fields, where + "/fields", "expected at least one altitude")
        try:
            coordinates(fields)
        except ValueError as exc:
            raise PackageError(f"{where}/fields: {exc}") from exc
        return
    required = () if operation == "patch" or oid == "sample.media" else FIELDS[oid]
    _keys(fields, where + "/fields", required, FIELDS[oid])
    _check(fields, where, "empty fields")
    for field, value in fields.items():
        location = f"{where}/fields/{field}"
        if field in ("step", "amount"):
            _integer(value, location, 1, 1000 if field == "step" else 100)
        elif field == "collect":
            _integer(value, location, 1, 3)
        elif field == "coord":
            from .terrain import coordinate

            try:
                coordinate(value)
            except ValueError as exc:
                raise PackageError(f"{location}: {exc}") from exc
        elif field == "event":
            _check(value == "counter.changed", location, "expected counter.changed")
        elif field in RESOURCES:
            name, validator = RESOURCES[field]
            suffix = Path(name).suffix
            _relative(value)
            _check(value.endswith(suffix) and value in files, location, f"missing {suffix} {value!r}")
            used.add(value)
            validator(files[value], value)


@dataclass
class _Package:
    manifest: dict
    files: dict[str, bytes]

    @property
    def id(self):
        return self.manifest["id"]

    def inventory(self):
        return {key: self.manifest[key] for key in ("id", "version", "state_version")} | {
            "sha256": _digest(self.files)
        }


def _validate(files):
    _check(MANIFEST in files, MANIFEST, "expected manifest at package root")
    _check(len(files[MANIFEST]) <= 65536, MANIFEST, "manifest exceeds 64 KiB")
    data = _json(files[MANIFEST], MANIFEST)
    _keys(data, MANIFEST, ("id", "version", "api", "state_version", "profiles", "author",
                           "license", "permissions", "dependencies", "changes"))
    _identifier(data["id"], MANIFEST + "#/id")
    _version(data["version"], MANIFEST + "#/version")
    _integer(data["api"], MANIFEST + "#/api", API, API)
    _integer(data["state_version"], MANIFEST + "#/state_version", 1, 2147483647)
    for field in ("author", "license"):
        _text(data[field], MANIFEST + "#/" + field)
    _check(data["permissions"] == [], MANIFEST + "#/permissions", "data packages have no permissions")
    profiles = data["profiles"]
    _check(isinstance(profiles, list) and profiles and all(p in PROFILES for p in profiles)
           and len(profiles) == len(set(profiles)), MANIFEST + "#/profiles", "expected bw120 and/or ci")
    dependencies = data["dependencies"]
    _check(isinstance(dependencies, list) and len(dependencies) <= MAX_PACKAGES, MANIFEST, "bad dependencies")
    seen = set()
    for i, dep in enumerate(dependencies):
        where = f"{MANIFEST}#/dependencies/{i}"
        _keys(dep, where, ("id", "version"), ("optional",))
        _identifier(dep["id"], where + "/id")
        _check(dep["id"] not in seen and dep["id"] != data["id"], where, "duplicate or self dependency")
        seen.add(dep["id"])
        _text(dep["version"], where + "/version", 33)
        _version(dep["version"].removeprefix("^"), where + "/version")
        _check(type(dep.get("optional", False)) is bool, where + "/optional", "expected boolean")
    changes = data["changes"]
    _check(isinstance(changes, list) and 1 <= len(changes) <= len(FIELDS), MANIFEST, "bad changes length")
    used = {MANIFEST}
    seen.clear()
    for i, change in enumerate(changes):
        where = f"{MANIFEST}#/changes/{i}"
        _change(change, where, files, used)
        _check(change["id"] not in seen, where, "one change per object and package")
        seen.add(change["id"])
    for oid in ("sample.beacon", "sample.objective"):
        if oid in seen:
            _check(profiles == ["bw120"], MANIFEST, f"{oid} requires the bw120 profile only")
    _check(files.keys() == used, MANIFEST, f"unreferenced files {sorted(files.keys() - used)!r}")
    return _Package(data, files)


def _load(source):
    try:
        return _validate(_read(source))
    except (PackageError, OSError) as exc:
        raise PackageError(f"{source}: {exc}") from exc


def validate(source):
    """Validate a single package before considering other active packages."""
    return _load(source).manifest


def _order(paths, profile):
    _check(profile in PROFILES, "profile", f"expected one of {PROFILES}")
    by_id, referenced = {}, set()
    total = 0
    for source in paths:
        package = _load(source)
        total += sum(map(len, package.files.values()))
        _check(total <= MAX_SET_BYTES, profile, f"set exceeds {MAX_SET_BYTES} bytes")
        _check(package.id not in by_id, source, f"duplicate package {package.id}")
        by_id[package.id] = package
        referenced.update(dep["id"] for dep in package.manifest["dependencies"])
    _check(by_id, profile, "no packages selected")

    ordered, ancestors, plan = [], {}, []

    def visit(name, chain):
        route = " -> ".join((*chain, name))
        _check(name not in chain, route, "dependency cycle")
        if name in ancestors:
            return
        package = by_id[name]
        _check(profile in package.manifest["profiles"], route, f"unsupported profile {profile}")
        required = set()
        for dep in sorted(package.manifest["dependencies"], key=lambda item: item["id"]):
            target = dep["id"]
            entry = {"from": name, "to": target, "constraint": dep["version"],
                     "optional": dep.get("optional", False)}
            path = f"{route} -> {target}"
            if target not in by_id:
                _check(entry["optional"], path, f"missing required package {dep['version']}")
                plan.append(entry | {"resolved": None})
                continue
            actual = by_id[target].manifest["version"]
            _check(_matches(actual, dep["version"]), path, f"requires {dep['version']}, found {actual}")
            visit(target, (*chain, name))
            plan.append(entry | {"resolved": actual})
            required.add(target)
            required.update(ancestors[target])
        ancestors[name] = required
        ordered.append(package)

    # Start with top-level consumers to retain the full path in diagnostics.
    for name in sorted(by_id.keys() - referenced) + sorted(by_id.keys() & referenced):
        visit(name, ())
    return ordered, ancestors, plan


def _resolve(paths, profile, choices):
    ordered, ancestors, plan = _order(paths, profile)
    decisions = {} if choices is None else choices
    _check(isinstance(decisions, dict) and all(isinstance(k, str) and isinstance(v, str)
           for k, v in decisions.items()), "choices", "expected field to package ID mapping")
    used = {}
    groups, trace, objects, resources = {}, {}, {}, {}

    def choose(key, candidates):
        if len(candidates) == 1:
            return next(iter(candidates))
        options = ", ".join(f"{name} ({origin})" for name, origin in candidates.items())
        winner = decisions.get(key)
        _check(winner in candidates, key, f"conflicting writes from {options}. Choose {key}=ID")
        used[key] = winner
        return winner

    for package in ordered:
        for index, change in enumerate(package.manifest["changes"]):
            source = f"{MANIFEST}#/changes/{index}"
            groups.setdefault(change["id"], []).append((package, change, source))

    for oid, operations in groups.items():
        adds = [op for op in operations if op[1]["op"] == "add"]
        _check(len(adds) == 1, oid, f"expected one add provider, found {[a[0].id for a in adds]}")
        origin = adds[0][0].id
        alternatives, patches = {}, {}
        history = []
        for package, change, source in operations:
            op = change["op"]
            if op != "add":
                _check(origin in ancestors[package.id], f"{package.id}/{source}",
                       f"{oid} requires a dependency on {origin}")
            if op == "patch":
                for field in change["fields"]:
                    patches.setdefault(field, []).append((package, change, source))
            elif op != "add":
                alternatives[package.id] = source

        if alternatives and patches:
            alternatives["@patches"] = ", ".join(
                f"{pkg.id}/{src}" for pkg, change, src in operations if change["op"] == "patch")
        mode = choose(oid + ".*", alternatives) if alternatives else "@patches"
        winners = {}
        if mode == "@patches":
            for field, variants in patches.items():
                values = set()
                sources = {}
                for package, change, source in variants:
                    value = change["fields"][field]
                    # Equal relative filenames can refer to different bytes.
                    values.add((value, _digest({value: package.files[value]}) if field in RESOURCES else None))
                    sources[package.id] = f"{source}/fields/{field}"
                if len(values) > 1:
                    winners[field] = choose(f"{oid}.{field}", sources)

        owners, current = {}, None
        for package, change, source in operations:
            op = change["op"]
            fields = change.get("fields", {})
            selected = op == "add" or package.id == mode or (op == "patch" and mode == "@patches")
            applied = []
            if selected:
                if op != "patch":
                    current = None if op == "disable" else {}
                    owners.clear()
                for key, value in fields.items():
                    if op == "patch" and winners.get(key, package.id) != package.id:
                        continue
                    current[key] = value
                    owners[key] = package.id
                    if key in RESOURCES:
                        resources[(oid, key)] = package.files[value]
                    applied.append(key)
            history.append({"package": package.id, "source": source, "op": op,
                            "fields": fields, "applied": applied, "disabled": selected and op == "disable"})
        if current is not None:
            objects[oid] = current
        trace[oid] = {"origin": origin, "history": history, "final": current, "owners": owners}

    if "sample.objective" in objects:
        _check(objects.keys() & {"sample.terrain", "sample.beacon"}, "sample.objective",
               "requires active sample.terrain or sample.beacon")
    _check(decisions == used, "choices", f"unused decisions {sorted(decisions.keys() - used.keys())!r}")
    config = {"api": API, "profile": profile, "packages": [p.inventory() for p in ordered],
              "choices": used}
    fingerprint = hashlib.sha256(json.dumps(config, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    result = config | {"config_sha256": fingerprint, "objects": objects, "trace": trace, "dependencies": plan,
                       "reload": "Restart the application with the new runtime directory."}
    if "sample.terrain" in objects:
        result["terrain_usage"] = "Apply absolute altitude overrides through the landscape adapter."
    if "sample.media" in objects:
        result["media_usage"] = "Validated and staged only. The runtime has no media consumer yet."
    return result, resources


def _sources(paths):
    _check(not isinstance(paths, (str, bytes, os.PathLike)), "paths", "expected a sequence of package paths")
    sources = list(islice(paths, MAX_PACKAGES + 1))
    _check(len(sources) <= MAX_PACKAGES, "paths", f"at most {MAX_PACKAGES} packages")
    return sources


def resolve(paths, profile, choices=None):
    """Return a JSON-ready inspection plan. Discovery order carries no priority."""
    return _resolve(_sources(paths), profile, choices)[0]


def _destination(dest, sources):
    target = Path(dest)
    _check(not target.exists() and not target.is_symlink(), target, "destination already exists")
    for source in sources:
        _check(not target.resolve().is_relative_to(Path(source).resolve()), target,
               "destination cannot be inside a source package")
    return target


def publish_windows(stage, target):
    """Windows rename never replaces a destination. Wait at most 630 ms for handles."""
    for delay in (0, .01, .02, .04, .08, .16, .32):
        if delay:
            time.sleep(delay)
        if os.path.lexists(target):
            raise FileExistsError(17, "File exists", target)
        try:
            stage.rename(target)
            return
        except OSError as exc:
            # Access denied or a sharing/lock violation can be transient after close.
            if getattr(exc, "winerror", None) not in (5, 32, 33) or delay == .32:
                raise


def _publish(target, files, prepare=None):
    """Validate all data before exposing a new directory. Never replace existing output."""
    with tempfile.TemporaryDirectory(prefix=".sdk-", dir=target.parent) as temp:
        stage = Path(temp) / "data"
        stage.mkdir()
        for name, raw in files.items():
            _relative(name)
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as handle:
                handle.write(raw)
        if prepare:
            prepare(stage)
        if os.name == "nt":
            publish_windows(stage, target)
        else:
            target.mkdir()  # Reserve this name, including against a concurrent writer.
            try:
                stage.rename(target)
            except OSError:
                target.rmdir()
                raise


def export_runtime(paths, profile, dest, choices=None):
    """Materialize the exact bytes selected by resolution, independent of the source tree."""
    from .bridge import write_plan

    paths = _sources(paths)
    target = _destination(dest, paths)
    result, resources = _resolve(paths, profile, choices)
    for oid in ("sample.beacon", "sample.objective"):
        _check(oid not in result["trace"], oid, "requires the native play session")
    counter = result["objects"].get("sample.counter")
    _check(counter, "sample.counter", "a runtime requires an active counter")
    # Keep the inspector's relative source path intact.
    output = {}
    for oid, fields in result["objects"].items():
        runtime_fields = dict(fields)
        for key in fields.keys() & RESOURCES.keys():
            name, _ = RESOURCES[key]
            output[name] = resources[(oid, key)]
            runtime_fields[key] = name
        result["objects"][oid] = runtime_fields
    output["runtime.json"] = _encode(result)
    _publish(target, output, lambda stage: write_plan(stage, result))
    return result


def install(source, dest):
    """Install a fresh immutable-by-convention copy into a new directory."""
    target = _destination(dest, [source])
    package = _load(source)
    _publish(target, package.files)
    return package.inventory()


def pack(source, dest):
    """Create a deterministic, unencrypted, ordinary ZIP including only referenced files."""
    target = _destination(dest, [source])
    package = _load(source)
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for name, raw in sorted(package.files.items()):
            item = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(item, raw)
    with target.open("xb") as handle:
        try:
            handle.write(data.getvalue())
            handle.flush()
        except OSError:
            handle.close()
            target.unlink()
            raise
    return package.inventory()


def _triangle(height):
    _integer(height, "height", 1, 1000)
    binary = struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, height, 0)
    return _encode({
        "asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "TestShape"}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "mode": 4}]}],
        "buffers": [{"uri": URI + base64.b64encode(binary).decode("ascii"), "byteLength": len(binary)}],
        "bufferViews": [{"buffer": 0, "byteLength": len(binary), "target": 34962}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3",
                       "min": [0, 0, 0], "max": [1, height, 0]}],
    })


def _asset(path, field="model"):
    path = Path(path)
    name, validator = RESOURCES[field]
    ext = Path(name).suffix
    info = path.lstat()
    _check_regular_attributes(info, path)
    _check(stat.S_ISREG(info.st_mode) and path.suffix == ext, path, f"expected regular {ext}")
    with path.open("rb") as handle:
        raw = handle.read(MAX_BYTES + 1)
    _check(len(raw) <= MAX_BYTES, path, "resource exceeds package budget")
    validator(raw, str(path))
    return raw


def _save(files, manifest, target):
    files[MANIFEST] = _encode(manifest)
    _check(sum(map(len, files.values())) <= MAX_BYTES, target, "exceeds package budget")
    package = _validate(files)
    _publish(target, files)
    return package.inventory()


def _manifest(package_id, author, license, patch):
    if patch is not None:
        _identifier(patch, "patch")
    return {
        "id": package_id, "version": "1.0.0", "api": API, "state_version": 1,
        "profiles": list(PROFILES), "author": author, "license": license, "permissions": [],
        "dependencies": [{"id": patch, "version": "^1.0.0", "optional": False}] if patch else [],
        "changes": [],
    }


def create(dest, package_id, *, author, license, step=None, height=None, model=None, patch=None,
           image=None, audio=None, translations=None, reward=None):
    """Create an independent counter or a field patch depending on its provider."""
    target = _destination(dest, [model] if model else [])
    _check(height is None or model is None, target, "select either height or a model")
    files, fields = {}, {}
    if step is not None or not patch:
        fields["step"] = 2 if step is None else step
    if model is not None or height is not None or not patch:
        fields["model"] = "model.gltf"
        files["model.gltf"] = _asset(model) if model is not None else _triangle(1 if height is None else height)
    manifest = _manifest(package_id, author, license, patch)
    if fields:
        manifest["changes"].append({"op": "patch" if patch else "add", "id": "sample.counter", "fields": fields})
    if reward is not None:
        manifest["changes"].append({"op": "add", "id": "sample.reward",
                                    "fields": {"event": "counter.changed", "amount": reward}})
    media = {}
    for key, path in (("image", image), ("audio", audio), ("translations", translations)):
        if path is not None:
            name, _ = RESOURCES[key]
            files[name] = _asset(path, key)
            media[key] = name
    if media:
        manifest["changes"].append({"op": "add", "id": "sample.media", "fields": media})
    return _save(files, manifest, target)


def duplicate(source, dest, *, package_id=None, version=None, state_version=None,
              step=None, height=None, model=None, amount=None, author=None, license=None):
    """Edit a validated source on a new copy, retaining unnamed fields and resources."""
    target = _destination(dest, [source])
    package = _load(source)
    manifest = package.manifest
    for key, value in (("id", package_id), ("version", version), ("state_version", state_version),
                       ("author", author), ("license", license)):
        if value is not None:
            manifest[key] = value
    editable = {change["id"]: change["fields"] for change in manifest["changes"] if "fields" in change}
    if step is not None or height is not None or model is not None:
        _check("sample.counter" in editable, source, "no editable sample.counter")
        fields = editable["sample.counter"]
        if step is not None:
            fields["step"] = step
        if model is not None or height is not None:
            _check(height is None or model is None, target, "select either height or a model")
            name = fields.setdefault("model", "model.gltf")
            package.files[name] = _asset(model) if model is not None else _triangle(height)
    if amount is not None:
        _check("sample.reward" in editable, source, "no editable sample.reward")
        editable["sample.reward"]["amount"] = amount
    return _save(package.files, manifest, target)


def create_terrain(dest, package_id, fields, *, author, license, patch=None, profile=None, collect=0, beacon=None):
    """Create a terrain layer or patch. A BW beacon needs no artificial altitude change."""
    _integer(collect, "collect", 0, 3)
    target = _destination(dest, [])
    manifest = _manifest(package_id, author, license, patch)
    if profile is not None:
        manifest["profiles"] = [profile]
    op = "patch" if patch else "add"
    if beacon is None or fields != {}:
        manifest["changes"].append({"op": op, "id": "sample.terrain", "fields": fields})
    if beacon is not None:
        manifest["changes"].append({"op": op, "id": "sample.beacon", "fields": {"coord": beacon}})
    if collect:
        manifest["changes"].append({"op": op, "id": "sample.objective", "fields": {"collect": collect}})
    return _save({}, manifest, target)
