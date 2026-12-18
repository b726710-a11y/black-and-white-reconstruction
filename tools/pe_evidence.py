"""Collect conflicting boundary evidence for the two pinned private image plans."""
import argparse
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
from typing import NamedTuple

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.pe_plan import DIGESTS,intervals,require,text_range,verified
from tools.pe_results import read_private,check_pass


class Dispatch(NamedTuple):
    guard:int
    jump:int
    table:int
    default:int
    targets:tuple
    indices:bytes

    @property
    def end(self):
        return self.table+4*len(self.targets)+len(self.indices)


def dispatches(raw,base):
    """Match a contiguous bounds check and dispatch. Confirm register data flow."""
    pattern=(rb"\x83([\xf8-\xff])(.)(?:\x77(.)|\x0f\x87(.{4}))"
             rb"(?:\x33\xd2\x8a\x90(.{4}))?\xff\x24(.)(.{4})")
    for m in re.finditer(pattern,raw,re.S):
        reg=m[1][0]-0xf8
        if reg==4 or (m[5] is not None and reg!=0):
            continue
        index=2 if m[5] is not None else reg
        if m[6][0]!=0x85+8*index:
            continue
        cases=m[2][0]+1
        table=int.from_bytes(m[7],"little")
        off=table-base
        branch=3 if m[3] else 4
        outside=m.end(branch)+int.from_bytes(m[branch],"little",signed=True)
        if not (cases<=128 and m.end()<=outside<off<len(raw)):
            continue
        slots=cases
        indices=b""
        if m[5] is not None:
            mapping=int.from_bytes(m[5],"little")-base
            if mapping<=off or mapping+cases>len(raw) or (mapping-off)%4:
                continue
            slots=(mapping-off)//4
            indices=bytes(raw[mapping:mapping+cases])
            if slots>cases or set(indices)!=set(range(slots)):
                continue
        if off+4*slots>len(raw):
            continue
        addresses=struct.unpack_from("<%dI"%slots,raw,off)
        if all(base+m.end()<=address<table for address in addresses):
            yield Dispatch(base+m.start(),base+m.end()-7,table,base+outside,addresses,indices)


def tables(raw,base):
    for table in dispatches(raw,base):
        yield table.table,len(table.targets),len(table.indices or table.targets)


def evidence(profile,image,folder):
    binary,symbols=DIGESTS[profile]
    raw=verified(image,12<<20,binary)
    lo,hi=text_range(raw)
    plan={a:(b,name) for a,b,_,name in intervals(
        verified(folder/"symbols.txt",32<<20,symbols).decode(),lo,hi)}
    pe=struct.unpack_from("<I",raw,60)[0]
    start=pe+24+struct.unpack_from("<H",raw,pe+20)[0]
    sec=next(p for p in range(start,start+40*struct.unpack_from("<H",raw,pe+6)[0],40)
             if raw[p:p+8].rstrip(b"\0")==b".text")
    off=struct.unpack_from("<I",raw,sec+20)[0]
    blocks=list(tables(raw[off:off+hi-lo],lo))
    remaining=read_private(folder/"remaining.tsv",8192).decode().splitlines()
    extended=read_private(folder/"extended.tsv",8192).decode().splitlines()
    normalized=check_pass(folder/"normalized",{r[:8] for r in remaining})
    retries=check_pass(folder/"extended",{r[:8] for r in extended})
    disputed=[int(key,16) for key,(status,_) in (normalized|retries).items()
              if status=="failed" and not plan[int(key,16)][1].startswith("_$E_")]
    require(len(disputed)==(1 if profile=="bw120" else 4),"different disputed inventory")
    candidates=read_private(folder/"candidate.tsv",8192).decode().splitlines()
    outcomes=check_pass(folder/"candidate",{r[:8] for r in candidates})
    alternatives=[(int(r[:8],16),int(r[9:17],16)) for r in candidates
                  if outcomes[r[:8]][0] in ("emitted","review")]
    inside=0
    dispatches=[]
    for address in disputed:
        matches=[(slots,cases) for table,slots,cases in blocks if table<=address<table+4*slots]
        if matches:
            require(len(matches)==1,"overlapping dispatch tables")
            dispatches.append(matches[0])
            continue
        choices=[(a,b) for a,b in alternatives if a<address<b and b==plan[address][0]]
        require(len(choices)==1,"missing alternate interval")
        a,b=choices[0]
        require(lo<=a<address<b<=hi and b-a<=512,"candidate bounds")
        # Decode a bounded alternate interval as bytes, never as a process.
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"interval.bin"
            path.write_bytes(raw[off+a-lo:off+b-lo])
            result=subprocess.run(["objdump","-D","-b","binary","-m","i386","-w",path],
                                  capture_output=True,timeout=4)
        require(not result.returncode,"independent disassembly failed")
        pos=0
        covered=False
        for line in result.stdout.splitlines():
            match=re.match(rb"^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} )+)\s*\t(.+)$",line)
            if not match:
                continue
            require(int(match[1],16)==pos and b"(bad)" not in match[3],"incomplete decode")
            size=len(match[2].split())
            if a+pos<address<a+pos+size:
                covered=True
                break
            pos+=size
        require(covered,"start is not inside the alternate instruction")
        inside+=1
    return dict(profile=profile,disputed=len(disputed),inside_alternate_instruction=inside,
                table_hypotheses=sorted(dispatches),changed_symbols=0,source_reconstructed=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=DIGESTS)
    parser.add_argument("image",type=Path)
    parser.add_argument("folder",type=Path)
    print(json.dumps(evidence(**vars(parser.parse_args()))))
