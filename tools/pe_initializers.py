"""Compose two audited, private PE data initializers into bounded C++20 transforms.

Never execute a PE or emit a pointer to a host address. All source, tests and
derived tables from a supplied image stay in an explicit private directory.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.pe_plan import DIGESTS,intervals,require,text_range,verified
from tools.pe_results import lower_pair,read_private

REG=r"e(?:[abcd]x|bp|si|di)"
ADDR=r"0x[0-9a-f]{8}"
MEM=rf"data(8|16|32)\[({ADDR}|esi|edi)\]"


def compose(ops,seed=None):
    """Bytes 0..255 denote literals. Larger values identify input bytes.

    Passing a seed instead performs the original sequence on concrete bytes.
    A repeat reads one unit before writing it, including in overlapping moves.
    """
    regs={k:[None]*4 for k in ("eax","ebx","ecx","edx","ebp","esi","edi")}
    memory={}
    saved=[]
    budget=1<<20

    def literal(n):
        require(0<=n<2**32,"address overflow")
        return list(n.to_bytes(4,"little"))

    def number(key):
        if key.startswith("0x"):
            return int(key,16)
        data=regs[key]
        require(all(v is not None and v<=255 for v in data),"input-dependent address or count")
        return int.from_bytes(bytes(data),"little")

    def read(key):
        if re.fullmatch(ADDR+"|0",key):
            return literal(int(key,0))
        if key in regs:
            return regs[key][:]
        m=re.fullmatch(rf"low(8|16)\(({REG})\)",key)
        if m:
            return regs[m[2]][:int(m[1])//8]
        m=re.fullmatch(MEM,key)
        require(m,"unrecognized source")
        width,at=int(m[1])//8,number(m[2])
        require(256<=at<=2**32-width,"bad read range")
        return [memory.get(i,i if seed is None else seed(i)) for i in range(at,at+width)]

    def store(key,values):
        if key in regs:
            require(len(values)==4,"short register assignment")
            regs[key]=values
            return
        m=re.fullmatch(rf"low(8|16)\(({REG})\)",key)
        if m:
            require(int(m[1])==8*len(values),"partial width mismatch")
            regs[m[2]][:len(values)]=values
            return
        m=re.fullmatch(MEM,key)
        require(m and int(m[1])==8*len(values),"bad write width")
        at=number(m[2])
        require(256<=at<=2**32-len(values) and None not in values,"bad range or unknown value")
        memory.update(enumerate(values,at))

    require(0<len(ops)<=65536 and ops[-1][1]=="return","expected complete initializer")
    for _,line in ops[:-1]:
        action=re.fullmatch(rf"(save|restore)\(({REG})\)",line)
        if action:
            name=action[2]
            if action[1]=="save":
                saved.append((name,regs[name][:]))
            else:
                require(saved and saved[-1][0]==name,"restore mismatch")
                regs[name]=saved.pop()[1]
            continue
        repeat=re.fullmatch(r"while ecx != 0 \{ (.*), ecx -= 1 \}",line)
        parts=(repeat[1] if repeat else line).split(", ")
        count=number("ecx") if repeat else 1
        require(count<=4096 and len(parts)<=3,"repetition budget")
        budget-=count*4
        require(budget>=0,"initializer work budget")
        target,source=parts[0].split(" = ")
        for _ in range(count):
            store(target,read(source))
            for part in parts[1:]:
                inc=re.fullmatch(r"(edi|esi) \+= ([124])",part)
                require(inc,"unrecognized increment")
                regs[inc[1]]=literal(number(inc[1])+int(inc[2]))
        if repeat:
            regs["ecx"]=literal(0)
    require(not saved and memory,"unbalanced or empty initializer")
    return memory


def render(memory):
    """Coalesce adjacent source ranges and equal fills using an immutable input."""
    bounds=list(memory)+[n for n in memory.values() if n>255]
    lo,hi=min(bounds),max(bounds)+1
    require(0<hi-lo<=8<<20,"data span budget")
    groups=[]
    for dest,val in sorted(memory.items()):
        fill=val<=255
        if groups:
            start,src,length,constant=groups[-1]
            if dest==start+length and fill==constant and val==(src if fill else src+length):
                groups[-1][2]+=1
                continue
        groups.append([dest,val,1,fill])
    rows="\n".join(f"    {{{dest-lo},{v if fill else v-lo},{n},{int(fill)}}},"
                   for dest,v,n,fill in groups)
    code='''// Private, image-specific normalized data transform. Use relative offsets only.
#include <algorithm>
#include <cstdint>
#include <span>
#include <vector>
namespace private_data {
using Byte=std::uint8_t;
struct Run { unsigned dest,source,count; bool fill; };
constexpr unsigned size=SIZE_HERE;
constexpr Run runs[]={
ROWS_HERE
};
bool initialize(std::span<Byte> target) {
    if (target.size()!=size) return false;
    const std::vector<Byte> initial(target.begin(),target.end());
    for (auto r:runs) {
        if (r.fill) std::fill_n(target.data()+r.dest,r.count,static_cast<Byte>(r.source));
        else std::copy_n(initial.data()+r.source,r.count,target.data()+r.dest);
    }
    return true;
}
bool dispatch(std::span<Byte> target) { return initialize(target); }
}
'''.replace("SIZE_HERE",str(hi-lo)).replace("ROWS_HERE",rows)
    return code,lo,hi,len(groups)


DRIVER=r'''
#include <iostream>
int main() {
    using namespace private_data;
    std::vector<Byte> short_buffer(size-1);
    if (dispatch(short_buffer)) return 1;
    std::vector<Byte> data(size);
    for (unsigned i=0;i<5;++i) {
        if (!std::cin.read(reinterpret_cast<char*>(data.data()),size)) return 2;
        if (!dispatch(data)) return 3;
        if (!std::cout.write(reinterpret_cast<const char*>(data.data()),size)) return 4;
    }
    return 0;
}
'''


def verify_cpp(code,ops,lo,hi):
    inputs=bytearray()
    outputs=bytearray()
    # Four address bytes distinguish all source locations. One additional
    # pattern distinguishes a constant from any matching address column.
    for shift in (0,8,16,24,None):
        def seed(at):
            return ((at>>shift)&255) if shift is not None else (at^0xff)&255
        data=bytearray(seed(i) for i in range(lo,hi))
        inputs+=data
        for address,byte in compose(ops,seed).items():
            data[address-lo]=byte
        outputs+=data
    with tempfile.TemporaryDirectory(prefix="data-check-") as work:
        source=Path(work)/"test.cpp"
        program=Path(work)/"check"
        source.write_text(code+DRIVER)
        subprocess.run(["g++","-std=c++20","-O1",source,"-o",program],
                       check=True,timeout=30,capture_output=True)
        result=subprocess.run([program],input=inputs,check=True,timeout=8,capture_output=True)
        require(outputs==result.stdout,"native byte comparison failed")
    return sha256(outputs).hexdigest()


def generate(profile,image,folder,destination):
    binary,map_digest=DIGESTS[profile]
    raw=verified(image,12<<20,binary)
    symbols=verified(folder/"symbols.txt",32<<20,map_digest)
    plan={a:(a,b) for a,b,_,label in intervals(symbols.decode(),*text_range(raw))
          if label.startswith("_$E_")}
    lines=read_private(folder/"linear.tsv",2<<20)
    rows=lines.splitlines()
    require(len(rows)>=3,"short effects listing")
    keys={int(row.split(b"\t",1)[0],16) for row in rows[:2]}
    require(keys<=plan.keys(),"not a mapped initializer pair")
    listing=lower_pair(raw,plan,keys)
    require(lines=="".join(f"{at:08x}\t{op}\n" for at,op in listing).encode(),
            "private listing differs from verified image")
    ops=listing[1:]
    changes=compose(ops)
    code,lo,hi,runs=render(changes)
    digest=verify_cpp(code,ops,lo,hi)
    output=destination.resolve()
    require(destination.is_absolute() and not output.is_relative_to(Path(__file__).resolve().parents[1]),
            "choose a private output directory outside this checkout")
    output.mkdir(mode=0o700,exist_ok=False)
    payload=code.encode()
    (output/"transform.cpp").write_bytes(payload)
    report=dict(profile=profile,source_reconstructed=False,original_executed=False,
                compared="linear memory effects",entries=2,statements=len(listing),
                touched=len(changes),runs=runs,span=hi-lo,test_patterns=5,
                synthetic_sha256=digest,cpp_sha256=sha256(payload).hexdigest())
    # Offsets and source addresses are retained in the private copy only.
    private=dict(report,base=lo,starts=sorted(keys),image_sha256=binary,
                 linear_sha256=sha256(lines).hexdigest())
    (output/"scope.json").write_text(json.dumps(private,indent=2)+"\n")
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=DIGESTS)
    for name in ("image","folder","destination"):
        parser.add_argument(name,type=Path)
    try:
        print(json.dumps(generate(**vars(parser.parse_args()))))
    except (OSError,ValueError,subprocess.SubprocessError) as error:
        parser.error(str(error))
