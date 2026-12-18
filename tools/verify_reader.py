"""Verify the extracted reader using only the bundled, generated test cases."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

SUITES=("world","level","schedule","ci","stage","handoff","static","local","point","placement",
        "join","placement105")
EVIDENCE="sdk-queued-reader.json"


def expected_rows(proof,name):
    if name in ("world","level","join"):
        return proof[name]
    fields=("probes","sha256") if name=="schedule" else ("profile","probes","sha256")
    return {key:proof[name][key] for key in fields}


def compare(proof,name,observed):
    if observed!=expected_rows(proof,name):
        raise ValueError(f"{name} results differ from the packaged evidence")
    rows=observed if isinstance(observed,list) else [observed]
    return sum(row["probes"] for row in rows)


def verified_file(path,root,sums):
    if path.is_symlink() or not path.is_file() or path.resolve().parent!=path.parent:
        raise ValueError(f"Expected a regular package file for {path.name}")
    digest=sha256(path.read_bytes()).hexdigest()
    if digest!=sums.get(path.relative_to(root).as_posix()):
        raise ValueError(f"Package checksum mismatch for {path.name}")
    return digest


def verify(root):
    if sys.platform not in ("linux","win32"):
        raise ValueError("This reader ships Linux and Windows binaries only")
    # Use fixed local entry points. Never execute strings from evidence.
    sums={}
    for line in (root/"SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest,name=line.split("  ",1)
        if name in sums:
            raise ValueError("Duplicate checksum record")
        sums[name]=digest
    binary="reader.exe" if sys.platform=="win32" else "reader-linux"
    reader=root/binary
    digest=verified_file(reader,root,sums)
    verified_file(root/EVIDENCE,root,sums)
    proof=json.loads((root/EVIDENCE).read_bytes())
    if digest!=proof["hosts"][int(binary=="reader.exe")]["sha256"]:
        raise ValueError("Reader does not match the recorded build")
    for folder in ("tools","sdk"):
        for path in (root/folder).glob("*.py"):
            verified_file(path,root,sums)
    scripts=[root/"tools"/f"check_{name}.py" for name in SUITES]
    for script in scripts:
        verified_file(script,root,sums)
    counts={}
    for name,script in zip(SUITES,scripts):
        result=subprocess.run([sys.executable,"-IB","-X","utf8",script,reader],cwd=root,
                              stdout=subprocess.PIPE,timeout=40,check=True)
        counts[name]=compare(proof,name,json.loads(result.stdout))
    if sum(counts.values())!=proof["identical_checks"]:
        raise ValueError("Total differs from the recorded result")
    return dict(revision=proof["revision"],binary=binary,sha256=digest,python_platform=sys.platform,
                suites=counts,passed=sum(counts.values()),inputs="generated",
                interactive=False,native_windows_attested=False)


if __name__=="__main__":
    try:
        print(json.dumps(verify(Path(__file__).resolve().parents[1]),indent=2))
    except (OSError,ValueError,TypeError,KeyError,IndexError,subprocess.SubprocessError) as error:
        raise SystemExit(f"Reader check failed. {error}") from error
