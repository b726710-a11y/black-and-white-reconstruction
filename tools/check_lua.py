"""Fixed original rule only. This experiment does not accept or run user scripts."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sdk import packages, session

PROBE = r"""
local env = {}
local rule = assert(load([[
    return function(event, state, amount)
        if event == 'counter.changed' then return state + amount end
        return state
    end
]], 'sample.reward', 't', env))()
local observed = assert(load('return io, os, require, debug, package, load', 'probe', 't', env))
local services = table.pack(observed())
assert(services.n == 6)
for i = 1, services.n do assert(services[i] == nil) end
assert(rule('ignored', 13, 3) == 13)
local cycle = assert(load('while true do end', 'quota-test', 't', env))
debug.sethook(function() error('budget') end, '', 10000)
local ok, failure = pcall(cycle)
debug.sethook()
assert(not ok and string.find(failure, 'budget'))
print(rule('counter.changed', assert(tonumber(arg[1])), assert(tonumber(arg[2]))))
"""


def compare(kernel, lua="lua"):
    version = subprocess.run([lua, "-v"], timeout=3, capture_output=True, check=True, text=True)
    result = {"domain":"sdk", "lua":(version.stdout+version.stderr).splitlines()[0],
              "limit":"Only a fixed trusted rule and an instruction hook. No memory isolation, mod sandbox or arbitrary Lua support.",
              "profiles":{}}
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        program = folder/"probe.lua"
        program.write_text(PROBE)
        for profile in ("bw120", "ci"):
            dest = folder/profile
            config = packages.export_runtime([ROOT/"sdk/fixtures/base", ROOT/"sdk/fixtures/bonus"],
                                              profile, dest)
            amount = config["objects"]["sample.reward"]["amount"]
            slot = folder/(profile+".state")
            prior = 0
            values = []
            for item in ("a add","b add","c add"):
                record = session.transact(kernel, dest, slot, [item])
                p = subprocess.run([lua,"-E",program,str(prior),str(amount)], check=True,
                                   cwd=folder, timeout=3, capture_output=True, text=True)
                if int(p.stdout) != record["reward"]:
                    raise ValueError("rule differs from kernel")
                prior = record["reward"]
                values.append(prior)
            result["profiles"][profile] = {"values":values,"matches":True}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", required=True, type=Path)
    parser.add_argument("--lua", default="lua")
    args = parser.parse_args()
    print(json.dumps(compare(args.core.resolve(), args.lua), indent=2))
