"""Independent check of two pinned linear translations with emulated x86 and synthetic data.

Optional analysis environment only. The guest has one checked jump, one complete
whitelisted initializer, a data span and a private stack. No PE loader, host API,
user memory, files, executable data, import resolution or instruction fallback.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from unicorn import (Uc,UcError,UC_ARCH_X86,UC_MODE_32,UC_PROT_READ,UC_PROT_WRITE,UC_PROT_EXEC,
                     UC_HOOK_MEM_READ,UC_HOOK_MEM_WRITE)
from unicorn import x86_const as x86
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.pe_plan import DIGESTS,intervals,require,text_range,verified
from tools.pe_results import initializer,lower_pair,read_private
from tools.pe_initializers import DRIVER,compose,render


def emulate(start,wrapper,body,code,lo,data,via_wrapper):
    require(len(wrapper)==5 and wrapper[0]==0xe9 and
            start+5+int.from_bytes(wrapper[1:],"little",signed=True)==body and
            0<start+5<=body<=start+4096,"unexpected wrapper target")
    initializer(code)
    require(0<len(data)<=1<<20,"invalid data size")
    guest=Uc(UC_ARCH_X86,UC_MODE_32)
    stack,stop=0x74000000,0x77000000
    sp=stack+3072
    hi=lo+len(data)
    def region(first,last,access):
        base=first&~4095
        end=(last+4095)&~4095
        require(0<base<end<2**32 and not base<=stop<end,"invalid region")
        guest.mem_map(base,end-base,access)
    fault=[]
    def access(vm,kind,address,size,value,unused):
        if not (lo<=address<address+size<=hi or stack<=address<address+size<=sp+4):
            fault.append(True)
            vm.emu_stop()
    try:
        region(start,body+len(code),UC_PROT_READ|UC_PROT_EXEC)
        region(stack,stack+4096,UC_PROT_READ|UC_PROT_WRITE)
        region(lo,hi,UC_PROT_READ|UC_PROT_WRITE)
        guest.mem_write(start,wrapper)
        guest.mem_write(body,code)
        guest.mem_write(lo,data)
        guest.mem_write(sp,struct.pack("<I",stop))
        regs=(x86.UC_X86_REG_EAX,x86.UC_X86_REG_EBX,x86.UC_X86_REG_ECX,
              x86.UC_X86_REG_EDX,x86.UC_X86_REG_ESI,x86.UC_X86_REG_EDI,x86.UC_X86_REG_EBP)
        for i,reg in enumerate(regs):
            guest.reg_write(reg,(i+1)*0x1010101+int(via_wrapper))
        guest.reg_write(x86.UC_X86_REG_ESP,sp)
        guest.reg_write(x86.UC_X86_REG_EFLAGS,2)
        guest.hook_add(UC_HOOK_MEM_READ|UC_HOOK_MEM_WRITE,access)
        guest.emu_start(start if via_wrapper else body,stop,timeout=4000000,count=2_000_000)
        require(not fault and guest.reg_read(x86.UC_X86_REG_EIP)==stop and
                guest.reg_read(x86.UC_X86_REG_ESP)==sp+4,"out of bounds or incomplete emulation")
        return bytes(guest.mem_read(lo,len(data)))
    except UcError as error:
        raise ValueError("unmapped access or invalid emulation") from error


def check_pair(start,wrapper,body,code,cpp,lo,hi):
    require(0<hi-lo<=1<<20,"invalid comparison span")
    inputs=[bytes(((i>>shift)&255) if shift is not None else (i^255)&255
                  for i in range(lo,hi)) for shift in (0,8,16,24,None)]
    with tempfile.TemporaryDirectory(prefix="effects-") as work:
        source=Path(work)/"test.cpp"
        binary=Path(work)/"compare"
        source.write_text(cpp+DRIVER)
        subprocess.run(["g++","-std=c++20","-O1",source,"-o",binary],timeout=28,
                       capture_output=True,check=True)
        reference=subprocess.run([binary],input=b"".join(inputs),timeout=7,
                                 check=True,capture_output=True).stdout
    for via_wrapper in (False,True):
        result=b"".join(emulate(start,wrapper,body,code,lo,data,via_wrapper) for data in inputs)
        require(result==reference,"emulation differs from compiled transform")
    return dict(matching_runs=2*len(inputs),bytes_per_run=hi-lo,
                synthetic_sha256=sha256(reference).hexdigest())


def check(profile,image,folder):
    raw=verified(image,12<<20,DIGESTS[profile][0])
    symbols=verified(folder/"symbols.txt",32<<20,DIGESTS[profile][1])
    first,last=text_range(raw)
    plan={a:(a,b) for a,b,_,name in intervals(symbols.decode(),first,last) if name.startswith("_$E_")}
    buf=read_private(folder/"linear.tsv",2<<20)
    keys={int(row[:8],16) for row in buf.splitlines()[:2]}
    require(len(keys)==2 and keys<=plan.keys(),"wrong initializer pair")
    ops=lower_pair(raw,plan,keys)
    require(buf=="".join(f"{p:08x}\t{line}\n" for p,line in ops).encode(),"changed private listing")
    cpp,low,high,_=render(compose(ops[1:]))
    start,body=sorted(keys)
    pe=struct.unpack_from("<I",raw,60)[0]
    table=pe+24+struct.unpack_from("<H",raw,pe+20)[0]
    sec=next(p for p in range(table,table+40*struct.unpack_from("<H",raw,pe+6)[0],40)
             if raw[p:p+8].rstrip(b"\0")==b".text")
    bias=struct.unpack_from("<I",raw,sec+20)[0]-first
    result=check_pair(start,raw[start+bias:start+bias+5],body,raw[body+bias:plan[body][1]+bias],cpp,low,high)
    return dict(profile=profile,**result,compiled_source_sha256=sha256(cpp.encode()).hexdigest(),
                scope="Memory effects with forward copies and separate stack",
                program_launched=False,full_equivalence=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=DIGESTS)
    parser.add_argument("image",type=Path)
    parser.add_argument("folder",type=Path)
    print(json.dumps(check(**vars(parser.parse_args()))))
