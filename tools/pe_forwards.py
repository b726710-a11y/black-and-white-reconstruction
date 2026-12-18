"""Verify short tail-dispatch shapes against two isolated synthetic receiver tables."""
import re
from typing import NamedTuple
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_PROT_READ, UC_PROT_EXEC
from unicorn import x86_const as x86
from tools.pe_imports import forward
from tools.pe_plan import require


class Transfer(NamedTuple):
    kind: str
    field: int | None
    offset: int


def describe(code,imports):
    if forward(code,imports):
        slot = int.from_bytes(code[2:],"little")
        if 0x100000<=slot<0x10000000 and not slot%4:
            return Transfer("import",None,slot)
    # This covers only register loads and one indirect jump. Never classify
    # a call, another instruction, a negative displacement or a partial block.
    m = re.fullmatch(rb"(?:\x8b\x49(.)|\x8b\x89(.{4}))?\x8b\x01\xff(?:\x20|\x60(.)|\xa0(.{4}))",
                     code,re.S)
    if not m:
        return None
    def displacement(val):
        return int.from_bytes(val,"little",signed=True)
    field = displacement(m[1] or m[2]) if m[1] or m[2] else None
    offset = displacement(m[3] or m[4] or b"\0")
    if all(v is None or 0<=v<=4092 and not v%4 for v in (field,offset)):
        return Transfer("receiver",field,offset)
    return None


def exercise(code,transfer):
    require(transfer and transfer==describe(code,{transfer.offset:"fixture"}),"unsupported transfer")
    pc = 0x50000
    for i in range(2):
        vm = Uc(UC_ARCH_X86,UC_MODE_32)
        vm.mem_map(pc,4096,UC_PROT_READ|UC_PROT_EXEC)
        vm.mem_write(pc,code)
        target = 0x61000000+i*0x10000
        origin = 0x31000000+i*0x10000
        obj = origin
        def put(p,v):
            vm.mem_map(p&~4095,4096,UC_PROT_READ)
            vm.mem_write(p,v.to_bytes(4,"little"))
        if transfer.kind=="receiver":
            if transfer.field is not None:
                obj += 0x2000
                put(origin+transfer.field,obj)
            table = 0x42000000+i*0x10000
            put(obj,table)
            put(table+transfer.offset,target)
        else:
            put(transfer.offset,target)
        vm.reg_write(x86.UC_X86_REG_ECX,origin)
        vm.reg_write(x86.UC_X86_REG_ESP,0x51000000)
        vm.reg_write(x86.UC_X86_REG_EAX,0x1234)
        vm.emu_start(pc,target,timeout=200000,count=3)
        require(vm.reg_read(x86.UC_X86_REG_EIP)==target and
                vm.reg_read(x86.UC_X86_REG_ECX)==obj and
                vm.reg_read(x86.UC_X86_REG_ESP)==0x51000000 and
                vm.reg_read(x86.UC_X86_REG_EAX)==(table if transfer.kind=="receiver" else 0x1234),
                "forwarding mismatch")
    return 2


def classify(db,graph,imports):
    counts = {}
    verified = {}
    db.execute("""CREATE TABLE transfer(start INTEGER PRIMARY KEY, kind TEXT,
                field_offset INTEGER, slot INTEGER, runs INTEGER)""")
    for a,z,n in db.execute("""SELECT start,stop,decoded FROM item WHERE layer='original'
                            AND issues LIKE '%dispatch%' AND decoded<=14"""):
        if a+n>z:
            continue
        code = graph.code[a-graph.lo:a-graph.lo+n]
        t = describe(code,imports)
        if not t:
            continue
        if code not in verified:
            verified[code] = exercise(code,t)
        db.execute("INSERT INTO transfer VALUES(?,?,?,?,?)",(a,*t,verified[code]))
        counts[t.kind] = counts.get(t.kind,0)+1
    return dict(rows=counts,distinct_encodings=len(verified),emulations=sum(verified.values()))

def index_sites(db,graph,imports):
    """Deduplicate by instruction, keeping each original attribution."""
    from iced_x86 import FlowControl, OpKind, Register
    from tools.pe_imports import forward
    db.execute("""CREATE TABLE site(pc INTEGER PRIMARY KEY, category TEXT, target TEXT)""")
    db.execute("""CREATE TABLE site_owner(pc INTEGER, start INTEGER, PRIMARY KEY(pc,start))""")
    found = {}
    counts = {}
    for a,text in db.execute("""SELECT start,text FROM item
                                   WHERE layer='original' AND issues LIKE '%dispatch%'"""):
        addresses = re.findall(rb"Could not recover jumptable at (0x[0-9a-fA-F]+)",text)
        require(addresses,"unparsed dispatch warning")
        for value in set(addresses):
            p = int(value,16)
            require(graph.lo<=p<graph.lo+len(graph.code),"warning outside text")
            op = graph.at(p)
            require(op.flow_control==FlowControl.INDIRECT_BRANCH,"wrong warning address")
            target = forward(graph.code[p-graph.lo:op.next_ip-graph.lo],imports)
            if target:
                category = "import-slot"
            elif op.op0_kind==OpKind.REGISTER:
                category = "register"
            elif op.memory_index!=Register.NONE:
                category = "indexed"
            elif op.memory_base!=Register.NONE:
                category = "object-or-memory"
            else:
                category = "absolute"
            if p not in found:
                found[p] = category
                db.execute("INSERT INTO site VALUES(?,?,?)",(p,category,target))
            db.execute("INSERT INTO site_owner VALUES(?,?)",(p,a))
    for label,n in db.execute("""SELECT category,COUNT(*) FROM site WHERE pc IN
            (SELECT pc FROM site_owner LEFT JOIN transfer USING(start) WHERE kind IS NULL)
            GROUP BY category"""):
        counts[label] = n
    return dict(unique=len(found),outside_short_transfers=counts)
