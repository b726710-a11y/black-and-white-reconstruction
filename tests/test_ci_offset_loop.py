"""Small synthetic local arrays and two independent marker anchors."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SOURCE=r"""
#include "engine/ci_offset_loop.hpp"
#include <cassert>
using namespace chl;
using entry::CiOffsetLoop;

int main() {
    File file{};
    file.version=8;
    const Word g=12,base=g+1,offset=g+5,cursor=g+7;
    Script script{"test",1,g,{"made","LHVMA","LHVMA","LHVMA","offset","old","counter"},5,0,1};
    auto& code=file.code;
    code.resize(script.start);
    auto here=[&](){return Word(code.size());};
    auto emit=[&](Word op,Word type,Word value=0,Word mode=1) {
        const auto i=here();
        code.push_back({op,mode,type,value,0});
        return i;
    };
    auto target=[&](Word from){code[from].arg=here();};
    auto jump=[&](Word kind){return emit(kind,1,0,2);};
    auto bits=[](float v){return std::bit_cast<Word>(v);};
    auto value=[&](float v){emit(Push,2,bits(v));};
    auto get=[&](Word slot){emit(Push,7,bits(slot),2);};
    auto put=[&](Word slot){
        emit(Push,7,bits(slot));
        emit(OffsetPush,7,0,2);
    };
    const auto main=emit(Except,1);
    for (Word i=offset;i<=cursor;++i) {
        value(0);
        emit(Pop,2,i,2);
    }
    emit(EndExcept,1,0,2);
    const auto loop=emit(Except,1);
    const auto top=here();
    auto compare=[&](float v,Word op) {
        get(cursor);
        value(v);
        emit(op,2);
        return jump(Jz);
    };
    const auto done=compare(4,Lt);
    Word join=0;
    for (Word i=0;i<4;++i) {
        const Word next=compare(i,Eq);
        value(0);
        put(offset);
        emit(Pop,1);
        emit(Push,1,1);
        emit(Push,1);
        value(i<2?5:3);
        emit(Cast,3);
        value(i<2?4:2);
        if (i%2) emit(Neg,2);
        emit(Cast,3);
        emit(Push,3);
        emit(Swap,1);
        emit(Sys,0,24);
        emit(OffsetPop,2,0,2);
        if (join) target(join);
        join=jump(Jmp);
        target(next);
    }
    target(join);
    auto create=[&](Word anchor) {
        get(cursor);
        put(base);
        emit(Pop,1);
        value(0);
        value(1);
        emit(Push,1,8);
        emit(Push,1,7);
        get(anchor);
        emit(Sys,0,20);
        get(offset);
        emit(Sys,0,20);
        emit(Add,3);
        emit(Sys,0,245);
        emit(OffsetPop,2,0,2);
    };
    const Word choose=compare(2,Lt);
    create(9);
    const Word skip=jump(Jmp);
    target(choose);
    emit(Push,6,1);
    const Word bypass=jump(Jz);
    create(8);
    target(skip);
    const Word settings=jump(Jmp);
    target(settings);
    target(bypass);
    for (Word service:{291,161,162}) {
        emit(Push,6,service==291);
        get(cursor);
        value(base);
        emit(Add,2);
        emit(RefPush,7,0,2);
        emit(Sys,0,service);
    }
    value(0);
    put(cursor);
    value(1);
    emit(Add,2);
    emit(OffsetPop,2,0,2);
    emit(Jmp,1,top);
    target(done);
    emit(EndExcept,1);
    const Word after=jump(Jmp);
    target(loop);
    const Word end=emit(IterExcept,1);
    target(after);
    target(main);
    const Word outer=emit(IterExcept,1);
    const CiOffsetLoop::Anchors expected{9,8};
    auto accepts=[&](){return CiOffsetLoop::anchors(file,script,loop,outer)==expected;};
    assert(accepts());
    for (auto i=script.start;i<end;++i) {
        auto& row=code[i];
        for (auto* field:{&row.op,&row.mode,&row.type,&row.arg}) {
            ++*field;
            assert(!CiOffsetLoop::anchors(file,script,loop,outer));
            --*field;
        }
    }
    for (auto& name:script.locals) {
        const auto before=name;
        name=name=="LHVMA"?"scalar":"LHVMA";
        assert(!accepts());
        name=before;
    }
    assert(!CiOffsetLoop::anchors(file,script,loop,outer+1));
    file.version=7;
    assert(!accepts());
}
"""


class OffsetLoopTest(unittest.TestCase):
    def test_all_branch_targets_slots_and_operations(self):
        compiler=shutil.which("g++-14") or "g++"
        with tempfile.TemporaryDirectory() as work:
            binary=Path(work)/"loop"
            subprocess.run([compiler,"-std=c++20","-I",Path(__file__).resolve().parents[1],
                            "-x","c++","-","-o",binary],input=SOURCE,text=True,check=True,timeout=25)
            subprocess.run([binary],check=True,timeout=3)


if __name__=="__main__":
    unittest.main()
