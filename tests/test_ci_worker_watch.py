"""Small synthetic programs for the last two guarded CI observers."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SOURCE=r"""
#include "engine/ci_worker_watch.hpp"
#include <cassert>
using namespace chl;
using entry::CiWorkerWatch;

void check(bool home) {
    File file{};
    file.version=8;
    const Word g=20,signal=8;
    Script child{"trial",1,g,std::vector<std::string>(home?1:4,"local"),2,1,7};
    const Word pc=child.start+(home?3:11),handler=pc+(home?49:259),outer=handler+14;
    file.code.resize(outer+2);
    auto emit=[&](Word p,Word op,Word type,Word value=0,Word mode=1) {
        file.code[p]={op,mode,type,value,p};
    };
    auto number=[](float v){return std::bit_cast<Word>(v);};
    auto ref=[&](Word p,Word i){ emit(p,Push,7,number(i),2); };
    auto branch=[&](Word p,Word q){emit(p,Jz,1,q,2);};
    auto h=handler;
    emit(pc,Except,1,h);
    emit(h-1,Jmp,1,pc+1);
    ref(h,home?signal:signal-3);
    emit(h+1,Push,2,number(1));
    emit(h+2,Eq,2);
    branch(h+3,h+11);
    emit(h+4,Push,6);
    Word p=h+5;
    for (auto service:{29,123,115,28}) emit(p++,Sys,0,service);
    emit(h+9,BreakExcept,1);
    emit(h+10,Jmp,1,h+12,2);
    emit(h+11,IterExcept,1);
    emit(h+12,EndExcept,1);
    emit(h+13,Jmp,1,h+15,2);
    emit(outer,IterExcept,1);
    if (home) {
        for (auto start:{pc+1,pc+16,pc+31}) {
            p=start;
            emit(p++,Push,1,start==pc+1?20:19);
            ref(p++,g+1);
            emit(p++,Sys,0,18);
            emit(p++,Push,2,number(.5f));
            const bool last=start==pc+31;
            if (last) emit(p++,Neg,2);
            emit(p++,last?Lt:Gt,2);
            branch(p,last?h-1:start+15);
        }
    } else {
        ref(pc+1,signal+1);
        emit(pc+2,Sys,0,163);
        branch(pc+3,pc+35);
        emit(pc+35,Push,1,1);
        ref(pc+36,signal-1);
        emit(pc+37,Sys,0,18);
        emit(pc+38,Push,2,number(.5f));
        emit(pc+39,Gt,2);
        auto timer=[&](Word at,Word slot) {
            ref(at,slot);
            emit(at+1,Sys,0,140);
            emit(at+2,Push,2);
            emit(at+3,Le,2);
        };
        timer(pc+40,g+4);
        emit(pc+44,And,1);
        p=h-76;
        branch(pc+45,p);
        emit(p,Push,6,1);
        branch(p+1,h-1);
        ref(p+2,signal+1);
        emit(p+3,Sys,0,61);
        timer(p+4,g+3);
        emit(p+8,Or,1);
        branch(p+9,h-2);
        ref(p+10,signal+1);
        emit(p+11,Sys,0,20);
        ref(p+12,g+1);
        emit(p+13,Sys,0,20);
        emit(p+14,Sys,0,22);
        emit(p+15,Push,2,number(5));
        emit(p+16,Lt,2);
        emit(p+17,Not,1);
        branch(p+18,p+36);
        ref(p+36,g+2);
        emit(p+37,Push,2);
        emit(p+38,Eq,2);
        branch(p+39,p+55);
        ref(p+40,signal+1);
        emit(p+41,Push,1,163);
        ref(p+42,signal-1);
        emit(p+43,Push,4);
        emit(p+44,Sys,0,72);
        emit(p+45,Push,2);
        emit(p+46,Push,7,number(g+2));
        emit(p+47,OffsetPush,7,0,2);
        emit(p+48,Pop,1);
        emit(p+49,Push,2,number(1));
        emit(p+50,OffsetPop,2,0,2);
        ref(p+51,g+3);
        emit(p+52,Push,2,number(20));
        emit(p+53,Sys,0,138);
        emit(p+54,Jmp,1,h-4,2);
        for (auto k=h-4;k<h-1;++k) emit(k,Jmp,1,k+1,2);
    }
    CiWorkerWatch guard{home?CiWorkerWatch::Role::home:CiWorkerWatch::Role::timer};
    auto good=[&]{
        return guard.accepts(file,child,pc,outer,signal) &&
               (home || guard.accepts_submission(file,child,h-32,h));
    };
    assert(!guard.accepts_submission(file,child,h-33,h));
    assert(!guard.accepts_submission(file,child,h-32,h+1));
    assert(!guard.accepts_submission(file,child,h-32,file.code.size()));
    assert(good());
    assert(!guard.accepts(file,child,pc+1,outer,signal));
    assert(!guard.accepts(file,child,pc,outer-1,signal));
    assert(!guard.accepts(file,child,pc,outer,signal+1));
    for (auto& i:file.code) if (i.line) {
        for (auto field:{&i.op,&i.type,&i.mode,&i.arg}) {
            *field^=1;
            assert(!good());
            *field^=1;
        }
    }
    assert(good());
    file.version=7;
    assert(!good());
}

void retry() {
    struct Value { Word type=2,bits=0; };
    struct Child {
        Word started=16,iterations=1,reference=0,retry_pc=0,site_retry=0;
        Word outer_handler=391,resume=24,loop_start=24;
        Script script{"test",1,20,{},12,1,7};
        std::vector<Value> locals{{4,2},{2,std::bit_cast<Word>(1.f)},{4,7},{4,8}};
    } child;
    CiWorkerWatch guard{CiWorkerWatch::Role::timer,5};
    auto good=[&]{return guard.awaiting_retry(child,17,18);};
    assert(good());
    for (auto v:{&child.started,&child.iterations,&child.reference,&child.retry_pc,
                 &child.resume,&child.loop_start,&child.script.start,&child.locals[1].type,&child.locals[1].bits}) {
        *v^=1;
        assert(!good());
        *v^=1;
    }
    assert(!guard.awaiting_retry(child,16,18) && !guard.awaiting_retry(child,17,19));
    auto next=[&]{return guard.awaiting_retry(child,18,19);};
    assert(!next());
    ++child.iterations;
    assert(!next());
    child.site_retry=18;
    assert(!good() && next());
    assert(!guard.awaiting_retry(child,19,20));
    for (auto v:{&child.site_retry,&child.iterations,&child.reference,&child.retry_pc,&child.started,
                 &child.resume,&child.loop_start,&child.locals[1].bits}) {
        *v^=1;
        assert(!next());
        *v^=1;
    }
    child.site_retry=0;
    --child.iterations;
    child.outer_handler=0;
    assert(!good());
    child.outer_handler=391;
    guard.signal=0;
    assert(!good());
    guard.signal=5;
    guard.role=CiWorkerWatch::Role::home;
    assert(!good());
    guard.role=CiWorkerWatch::Role::timer;
    child.locals.pop_back();
    assert(!good());
}

int main() { check(true); check(false); retry(); }
"""


class WorkerWatchTest(unittest.TestCase):
    def test_handler_bounds_and_typed_conditions(self):
        compiler=shutil.which("g++-14") or "g++"
        with tempfile.TemporaryDirectory() as work:
            binary=Path(work)/"worker"
            subprocess.run([compiler,"-std=c++20","-I",Path(__file__).resolve().parents[1],
                            "-x","c++","-","-o",binary],input=SOURCE,text=True,check=True,timeout=25)
            subprocess.run([binary],check=True,timeout=3)


if __name__=="__main__":
    unittest.main()
