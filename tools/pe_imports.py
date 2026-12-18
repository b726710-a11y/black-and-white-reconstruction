"""Resolve static PE32 import forwards. No DLL loads, rebasing or guest execution."""
import struct

from tools.pe_plan import require, text_range


def slots(raw):
    text_range(raw)
    opt = struct.unpack_from("<I",raw,60)[0]+24
    size = struct.unpack_from("<H",raw,opt-4)[0]
    count = struct.unpack_from("<H",raw,opt-18)[0]
    require(size>=112 and struct.unpack_from("<I",raw,opt+92)[0]>=2,"no import directory")
    base = struct.unpack_from("<I",raw,opt+28)[0]
    regions = [struct.unpack_from("<IIII",raw,opt+size+40*i+8) for i in range(count)]

    def region(rva,n):
        choices = [(off+rva-start,off+min(length,disk))
                   for length,start,disk,off in regions
                   if start<=rva<rva+n<=start+min(length,disk)]
        require(len(choices)==1 and 0<=choices[0][0]<choices[0][1]<=len(raw),
                "invalid import range")
        return choices[0]

    def read(rva,fmt):
        return struct.unpack_from(fmt,raw,region(rva,struct.calcsize(fmt))[0])

    def name(rva):
        start,end = region(rva,1)
        stop = raw.find(b"\0",start,min(end,start+4096))
        require(stop>start and all(32<=c<127 for c in raw[start:stop]),"invalid import string")
        return raw[start:stop].decode("ascii")

    rva,n = struct.unpack_from("<II",raw,opt+104)
    require(0<n<=20*1024 and n%20==0,"invalid descriptor count")
    result = {}
    # Some pinned files count the empty descriptor, others stop immediately before it.
    for i in range(0,n+1,20):
        row = read(rva+i,"<IIIII")
        if not any(row):
            require(i>=n-20 and result,"early import terminator")
            return result
        orig,_,_,lib,first = row
        require(i<n and lib and first,"missing descriptor terminator or table")
        dll = name(lib)
        for j in range(0,4*65536,4):
            value, = read((orig or first)+j,"<I")
            region(first+j,4)
            if not value:
                break
            if value&0x80000000:
                require(value&0x7fff0000==0,"invalid import ordinal")
                label = "#"+str(value&65535)
            else:
                region(value,3)
                label = name(value+2)
            address = base+first+j
            require(address<2**32 and address not in result and len(result)<65535,
                    "ambiguous or excessive imports")
            result[address] = dll+"!"+label
        else:
            raise ValueError("unterminated import chain")
    raise ValueError("missing terminal descriptor")


def forward(code,imports):
    if len(code)==6 and code[:2]==b"\xff\x25":
        return imports.get(int.from_bytes(code[2:],"little"))
    return None
