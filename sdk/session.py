"""Run one offline session transaction, optionally displaying it in the exported client."""
import argparse
import base64
from contextlib import contextmanager
import difflib
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import zlib

LIMIT = 1048576


def read(path, limit=LIMIT):
    attrs = path.lstat()
    if not stat.S_ISREG(attrs.st_mode) or not 0 < attrs.st_size <= limit:
        raise ValueError(f"{path.name}: expected a nonempty regular file within the size limit")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) != attrs.st_size or b"\0" in data:
        raise ValueError(f"{path.name}: changed or contains NUL")
    return data


def load(path):
    try:
        data = read(path)
    except FileNotFoundError:
        return None
    except ValueError as exc:
        raise ValueError(f"invalid save: {exc}") from exc
    if not data.startswith(b"save 1\napi 1\n") or not data.endswith(b"\nend\n"):
        raise ValueError("incomplete or unknown save, keep the original and restore on a copy")
    return data


def previous(path):
    return path.with_name(path.name + ".previous")


@contextmanager
def lock(path):
    """The OS releases this advisory lock on exit, including a killed writer."""
    name = path.with_name(path.name + ".lock")
    if name.is_symlink() or (name.exists() and not name.is_file()):
        raise ValueError("unsafe lock file")
    with name.open("a+b") as handle:
        try:
            if os.name == "nt":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_NB | fcntl.LOCK_EX)
        except OSError as exc:
            raise ValueError("save busy in another window") from exc
        yield


def _write(path, data, *, new):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, prefix=".session-") as stream:
        tmp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            if new:
                # A non-cooperating creator cannot be overwritten by a first save.
                os.link(tmp, path)
            else:
                os.replace(tmp, path)
        finally:
            stream.close()
            tmp.unlink(missing_ok=True)
    if os.name == "posix":
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def commit(path, expected, updated):
    path.parent.mkdir(parents=True, exist_ok=True)
    with lock(path):
        if load(path) != expected:
            raise ValueError("save changed in another window, reload before reapplying")
        if expected == updated:
            return
        if expected is not None:
            backup = previous(path)
            if backup.is_symlink() or (backup.exists() and not backup.is_file()):
                raise ValueError("unsafe backup path")
            if backup.exists():
                existing = load(backup)
                # Retain unknown or damaged backups. Never replace an unrelated file.
                if existing != expected:
                    archive = backup.with_name(backup.name + "." + hashlib.sha256(existing).hexdigest())
                    if not archive.exists():
                        _write(archive, existing, new=True)
                    elif load(archive) != existing:
                        raise ValueError("backup history conflict")
            _write(backup, expected, new=not backup.exists())
        _write(path, updated, new=expected is None)


def run_core(kernel, plan, body):
    p = subprocess.run([kernel], input=plan + body, capture_output=True, timeout=10)
    if p.returncode or not p.stdout.startswith(b"save 1\n" + plan) or not p.stdout.endswith(b"\nend\n"):
        raise ValueError(p.stderr.decode("utf-8", "replace").strip() or "missing kernel response")
    return p.stdout


def run_client(client, directory, body, *, flags=(), measure=False, wine=False, env=None):
    """Send only a fixed-size batch. Reject missing, repeated or malformed replies."""
    with tempfile.TemporaryDirectory(prefix="sdk-") as folder:
        path = Path(folder)/"input.txt"
        path.write_bytes(body)
        paths = [str(directory.resolve()), str(path.resolve())]
        if wine:
            paths = ["Z:" + p for p in paths]
        args = [*client, *flags, "--", "--session", *paths]
        if measure:
            args.append("--measure")
        p = subprocess.run(args, capture_output=True, timeout=35, env=env)
    text = (p.stdout + b"\n" + p.stderr).decode("utf-8", "replace")
    state = [s[6:] for s in text.splitlines() if s.startswith("STATE ")]
    reports = [s[9:] for s in text.splitlines() if s.startswith("OBSERVED ")]
    if p.returncode or "ERROR:" in text or len(state) != 1 or len(reports) != 1:
        details = [s for s in text.splitlines() if not s.startswith(("STATE ", "OBSERVED "))]
        raise ValueError(f"client exit {p.returncode}: " + "\n".join(details)[-1200:])
    return base64.b64decode(state[0], validate=True), json.loads(reports[0])


def saved_plan(saved):
    plan, separator, _ = saved[7:].partition(b"world sample.counter ")
    if not separator or len(plan) > 16384:
        raise ValueError("unknown save structure")
    return plan


def plan_diff(before, after):
    return "\n".join(difflib.unified_diff(before.decode("ascii").splitlines(),
                                          after.decode("ascii").splitlines(),
                                          fromfile="saved", tofile="active", lineterm=""))


def rebind_on_copy(core, data, old, new):
    """Identity migration of v1 reward storage to v2, never rerun under altered rules."""
    before, after = [item.splitlines() for item in (old, new)]
    if (before[1].split()[:2] != after[1].split()[:2] or before[2:4] != after[2:4]
            or len(before) != len(after)):
        raise ValueError("incompatible profile, geometry, rules or modules")
    changes = 0
    for a, b in zip(before[4:-1], after[4:-1], strict=True):
        if a == b:
            continue
        x, y = a.split(), b.split()
        if (len(x) != 5 or len(y) != 5 or x[:2] != y[:2] or
                x[2:4] != [b"1.0.0", b"1"] or y[2:4] != [b"2.0.0", b"2"]):
            raise ValueError("unrecognized module or migration")
        changes += 1
    if not changes:
        raise ValueError("different configuration with no supported migration")
    payload = b"save 1\n" + new + data[7+len(old):-17]
    candidate = payload + b"crc %08x\nend\n" % zlib.crc32(payload)
    if run_core(core, new, candidate + b"commands\n") != candidate:
        raise ValueError("migration replay mismatch")
    return candidate


def checked_sample(core, plan, result):
    """Check our sample envelope and replay its ledger before touching either file."""
    payload = result[:-17]
    if (len(result) > LIMIT or b"\0" in result or
            result[-17:] != b"crc %08x\nend\n" % zlib.crc32(payload)):
        raise ValueError("invalid sample save checksum or size")
    world = payload[len(b"save 1\n") + len(plan):].partition(b"\n")[0].split(b" ")
    if (len(world) != 6 or world[:2] != [b"world", b"sample.counter"] or
            not all(field.isdigit() and len(field) <= 20 for field in world[2:])):
        raise ValueError("invalid sample save counters")
    try:
        replay = run_core(core, plan, result + b"commands\n")
    except ValueError as exc:
        raise ValueError(f"sample save replay rejected: {exc}") from exc
    if replay != result:
        raise ValueError("sample save replay mismatch")
    return dict(counter=int(world[2]), reward=int(world[3]), tick=int(world[4]))


def transact(core, runtime, slot, commands=(), source=None, client=None, headless=False):
    if slot.suffix != ".state":
        raise ValueError("choose a separate .state file for this profile")
    plan = read(runtime/"runtime.plan", 16384)
    if b"geometry " + hashlib.sha256(read(runtime/"model.gltf", 4*LIMIT)).hexdigest().encode() + b"\n" not in plan:
        raise ValueError("geometry checksum")
    expected = load(slot)
    if source and expected is not None:
        raise ValueError("copy destination already exists")
    data = load(source) if source else expected
    if source and data is None:
        raise ValueError("source save missing")
    if data:
        past = saved_plan(data)
        if run_core(core, past, data + b"commands\n") != data:
            raise ValueError("save replay mismatch")
        if past != plan:
            try:
                if not source:
                    raise ValueError("restore the saved packages or use --copy-from on a new slot")
                data = rebind_on_copy(core, data, past, plan)
            except ValueError as exc:
                raise ValueError(f"{exc}\n{plan_diff(past, plan)}") from exc
    batch = []
    for command in commands:
        if not command or not command.isascii() or not command.isprintable():
            raise ValueError("one printable ASCII command per argument")
        batch.append(command.encode("ascii") + b"\n")
    body = (data or b"") + b"commands\n" + b"".join(batch)
    result = run_core(core, plan, body)
    summary = checked_sample(core, plan, result)
    report = {}
    if client:
        reply, report = run_client([client], runtime, body, flags=["--headless"] if headless else [])
        if reply != result:
            raise ValueError("client differs from standalone kernel, save cancelled")
    commit(slot, expected, result)
    return dict(**summary, sha256=hashlib.sha256(result).hexdigest(),
                updated=expected != result, client=report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, required=True, help="trusted kernel CLI")
    parser.add_argument("--client", type=Path, help="trusted exported application")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--slot", type=Path, required=True)
    parser.add_argument("--copy-from", type=Path)
    parser.add_argument("--command", action="append", default=[])
    args = parser.parse_args()
    try:
        print(json.dumps(transact(args.core.resolve(), args.runtime, args.slot, args.command,
                                  args.copy_from, args.client and args.client.resolve(), args.headless)))
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
