"""Conservative 32-bit branch checks for the local copy routine study only."""
from iced_x86 import (FlowControl as Flow, Register as R, RegisterExt, OpAccess,
                      OpKind, Mnemonic as M, InstructionInfoFactory)
import z3
from tools.pe_plan import require


def prove(ops,start,targets,indices,unseen):
    """Cover every incoming path. Unknown writes and memory reads become fresh symbols."""
    info = InstructionInfoFactory()
    def unknown():
        return z3.FreshConst(z3.BitVecSort(32))
    def possible(condition):
        solver = z3.SolverFor("QF_BV")
        solver.set(timeout=750)
        solver.add(condition)
        status = solver.check()
        require(status!=z3.unknown,"solver inconclusive")
        return status==z3.sat

    initial = {r:unknown() for r in range(R.EAX,R.EDI+1)}
    todo = [(start,initial,{},z3.BoolVal(True),frozenset())]
    covered,blocked = set(),set()
    steps = 0
    while todo:
        pc,registers,flags,condition,prior = todo.pop()
        steps += 1
        require(steps<5000 and pc in ops and pc not in prior,"unsupported graph")
        op = ops[pc]
        m = op.mnemonic
        def value(i):
            kind = op.op_kind(i)
            if kind==OpKind.REGISTER and op.op_register(i) in registers:
                return registers[op.op_register(i)]
            if kind in (OpKind.IMMEDIATE8,OpKind.IMMEDIATE8TO32,OpKind.IMMEDIATE32):
                return z3.BitVecVal(op.immediate(i),32)
            return unknown()
        def enqueue(addr,extra,regs=None,cc=None):
            todo.append((addr,registers if regs is None else regs,flags if cc is None else cc,
                         z3.simplify(z3.And(condition,extra)),prior|{pc}))
        if op.flow_control==Flow.RETURN:
            continue
        if op.flow_control==Flow.CONDITIONAL_BRANCH:
            require(m in flags,"condition lacks a modeled producer")
            enqueue(op.near_branch_target,flags[m])
            enqueue(op.next_ip,z3.Not(flags[m]))
            continue
        if op.flow_control==Flow.INDIRECT_BRANCH:
            index = registers[op.memory_index]
            entries = tuple(indices[pc])
            require(len(targets[pc])==len(entries)>0,"index count")
            cases = [index==n for n in entries]
            require(not possible(z3.And(condition,z3.Not(z3.Or(cases)))),"possible outside index")
            covered.add(pc)
            for i,(dest,clause) in enumerate(zip(targets[pc],cases)):
                if (pc,i) in unseen:
                    require(not possible(z3.And(condition,clause)),"unseen edge is feasible")
                    blocked.add((pc,i))
                enqueue(dest,clause)
            continue
        require(op.flow_control==Flow.NEXT,"unmodeled control flow")
        next_regs = registers.copy()
        for reg in info.info(op).used_registers():
            full = RegisterExt.full_register32(reg.register)
            if full in registers and reg.access not in (OpAccess.READ,OpAccess.COND_READ):
                next_regs[full] = unknown()
        cc = {} if op.rflags_modified else flags
        if op.op0_register in registers:
            x = op.op0_register
            left = registers[x]
            right = value(1) if op.op_count>=2 else None
            if m==M.MOV:
                next_regs[x] = right
            elif m==M.LEA:
                require((op.memory_base in registers or op.memory_base==R.NONE)
                        and op.memory_index in registers,"unsupported lea")
                next_regs[x] = (registers.get(op.memory_base,0)+op.memory_displacement+
                                registers[op.memory_index]*op.memory_index_scale)
            elif m==M.AND:
                next_regs[x] = left&right
            elif m==M.SHR:
                next_regs[x] = z3.LShR(left,right&31)
            elif m==M.ADD:
                next_regs[x] = left+right
            elif m==M.SUB:
                next_regs[x] = left-right
            elif m==M.NEG:
                next_regs[x] = -left
            if m in (M.CMP,M.SUB):
                cc = {M.JB:z3.ULT(left,right),M.JBE:z3.ULE(left,right),M.JNE:left!=right}
            elif m==M.TEST:
                cc = {M.JNE:(left&right)!=0}
        enqueue(op.next_ip,True,next_regs,cc)
    require(covered==set(targets) and blocked==unseen,"incomplete path evidence")
    return blocked
