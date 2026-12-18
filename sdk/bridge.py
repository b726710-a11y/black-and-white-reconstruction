"""Canonical ASCII input for the portable v1 API. Only called after package resolution."""
import hashlib
import zlib
from pathlib import Path


def write_plan(dest, result):
    dest = Path(dest)
    objects = result["objects"]
    step = objects["sample.counter"]["step"]
    reward = objects.get("sample.reward", {}).get("amount", 0)
    geometry = hashlib.sha256((dest / "model.gltf").read_bytes()).hexdigest()
    lines = ["api 1", f"profile {result['profile']} {result['config_sha256']}",
             f"geometry {geometry}", f"rules {step} {reward}"]
    for entry in result["packages"]:
        lines.append("module {id} {version} {state_version} {sha256}".format(**entry))
    plan = ("\n".join(lines) + "\n").encode("ascii")
    (dest / "runtime.plan").write_bytes(plan + b"check %08x\n" % zlib.crc32(plan))
