"""Small editable projects and reproducible, data-only archives."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import tempfile
import zipfile

from .compiler import render
from .model import from_data, plain
from .terrain import check

MAX_PROJECT = 48 * 1024
MAX_BUNDLE = 256 * 1024


def _unique(rows):
    obj = dict(rows)
    check(len(obj)==len(rows), "Proiectul conține chei duplicate.")
    return obj


def encode(project):
    project.validate()
    return (json.dumps(project.data(), ensure_ascii=False, indent=2, sort_keys=True)+"\n").encode()


def decode(raw):
    check(0 < len(raw) <= MAX_PROJECT, "Dimensiune de proiect invalidă.")
    try:
        return from_data(json.loads(raw.decode("utf-8"), object_pairs_hook=_unique))
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise ValueError("JSON invalid. Alege un proiect de hartă.") from error


def filename(project):
    slug = re.sub("[^a-zA-Z0-9]+","_",plain(project.title)).strip("_")[:22] or "Map"
    digest = hashlib.sha256(encode(project)).hexdigest()[:8]
    return f"A_{slug}_{digest}.txt"


def bundle(project, terrain=None):
    text = render(project,terrain)
    path = "Scripts/Playgrounds/"+filename(project)
    target = "Black & White 1.20"
    note = (f"{project.title} / {project.author}\r\n\r\n"
            f"{target} | Skirmish\r\n"
            f"Copy only {path} into your existing installation, keeping this relative path.\r\n"
            "If the file already exists, keep your copy. Choose the new map in Skirmish.\r\n"
            "To uninstall, remove only the file you added. Keep project.json to edit the map.\r\n"
            "Requires your own game and its installed terrain. No game files included.\r\n")
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, data in [("project.json", encode(project)), (path, text), ("README.txt",note.encode())]:
            file = zipfile.ZipInfo(name, (2000,1,1,0,0,0))
            file.create_system = 3
            file.external_attr = 0o100644 << 16
            archive.writestr(file,data)
    result = output.getvalue()
    check(len(result)<=MAX_BUNDLE, "Pachetul este prea mare.")
    return result


def unbundle(raw):
    check(0 < len(raw)<=MAX_BUNDLE, "Pachet prea mare sau gol.")
    # Never extract. Decode only a small, uncompressed recipe. Rebuild everything
    # else from allowed parameters, rejecting any extra bytes or alternate files.
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            rows = archive.infolist()
            check(len(rows)==3 and rows[0].filename=="project.json" and
                  all(r.compress_type==zipfile.ZIP_STORED and not r.flag_bits and
                      r.compress_size==r.file_size for r in rows) and
                  rows[0].file_size<=MAX_PROJECT, "Structură ZIP incompatibilă.")
            project = decode(archive.read(rows[0]))
    except (zipfile.BadZipFile, RuntimeError, EOFError, UnicodeError, NotImplementedError) as error:
        raise ValueError("Pachet deteriorat sau incompatibil.") from error
    check(bundle(project)==raw, "Pachet modificat. Deschide proiectul JSON și exportă din nou.")
    return project


def read_with_digest(path):
    path = Path(path)
    check(not path.is_symlink() and path.is_file(), "Alege un fișier obișnuit.")
    with path.open("rb") as stream:
        raw = stream.read(MAX_BUNDLE+1)
    if path.suffix.lower()==".zip":
        project = unbundle(raw)
    else:
        check(path.suffix.lower()==".json", "Sunt acceptate fișiere .json și .zip.")
        project = decode(raw)
    return project,hashlib.sha256(raw).hexdigest()


def read(path):
    return read_with_digest(path)[0]


def write(path, data, *, replace=False):
    """Atomic writes, no silent overwrite when creating a new file."""
    path = Path(path)
    check(not path.is_symlink(), "Nu salva printr-o legătură simbolică.")
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        stage = Path(tmp)/"new"
        stage.write_bytes(data)
        stage.chmod(0o600)
        if replace:
            os.replace(stage,path)
        else:
            os.link(stage,path)
