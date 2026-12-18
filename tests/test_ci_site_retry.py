"""Both observed CI retries require both parked state and the complete guard."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SOURCE=r"""
#include "engine/ci_site_retry.hpp"
#include <cassert>
using namespace chl;
using Retry=entry::CiSiteRetry;
using Role=Retry::Role;
struct Frame {
    Word started=16,outer_handler=0,pc=0,handler=0,reference=0,deadline=0,site_retry=0;
    Word loop_start=50,iterations=0,retry_pc=0,resume=0,abode_start=0,link_stride=0;
    Word opening_worker=0,watch_signal=0;
    struct {Word signal=0;} worker_watch;
    std::vector<Word> stack;
};
void frame(Role role,Word target,Word parked,Word ahead,Word worker=0) {
    Frame f{};
    f.pc=f.handler=f.loop_start+target;
    f.outer_handler=f.handler+14;
    f.resume=f.loop_start+parked;
    if (ahead) f.retry_pc=f.resume+ahead;
    else {
        f.iterations=1;
        f.worker_watch.signal=8;
    }
    f.opening_worker=worker;
    f.watch_signal=worker?8:0;
    if (role==Role::site) f.abode_start=f.loop_start+22;
    if (role==Role::links) f.link_stride=17;
    assert(Retry::parked(f,role));
    assert(!Retry::parked(f,role,19));
    auto next=f;
    next.site_retry=18;
    if (!ahead) {
        assert(!Retry::parked(next,role,19));
        ++next.iterations;
    }
    assert(Retry::parked(next,role,19));
    for (auto turn:{17u,18u,20u}) assert(!Retry::parked(next,role,turn));
    next.site_retry=19;
    assert(!Retry::parked(next,role,19));
    for (auto other:{Role::site,Role::links,Role::gate,Role::wood,Role::scratch,Role::home,Role::timer})
        if (role!=other) assert(!Retry::parked(f,other));
    for (auto field:{&Frame::started,&Frame::pc,&Frame::handler,&Frame::reference,&Frame::deadline,
                     &Frame::site_retry,&Frame::loop_start,&Frame::iterations,&Frame::resume,&Frame::retry_pc}) {
        auto wrong=f;
        ++(wrong.*field);
        assert(!Retry::parked(wrong,role));
    }
    auto wrong=f;
    wrong.stack.push_back(1);
    assert(!Retry::parked(wrong,role));
    wrong=f;
    wrong.outer_handler=0;
    assert(!Retry::parked(wrong,role));
    f.watch_signal=f.worker_watch.signal=f.abode_start=f.link_stride=0;
    assert(!Retry::parked(f,role));
}
int main() {
    frame(Role::site,50,46,1);
    frame(Role::links,765,0,1);
    frame(Role::gate,164,0,1,1);
    frame(Role::wood,776,194,3,2);
    frame(Role::scratch,776,293,3,3);
    frame(Role::home,48,0,0);
    frame(Role::timer,258,0,0);
    File file{};
    file.version=8;
    const Word h=17,slot=9;
    file.code.resize(h);
    auto emit=[&](Word op,Word type,Word value=0,Word mode=1) {
        file.code.push_back({op,mode,type,value,0});
    };
    emit(Push,7,std::bit_cast<Word>(float(slot)),2);
    emit(Push,2,std::bit_cast<Word>(1.f));
    emit(Eq,2);
    emit(Jz,1,h+11,2);
    emit(Push,6);
    for (Word service:{29,123,115,28}) emit(Sys,0,service);
    emit(BreakExcept,1);
    emit(Jmp,1,h+12,2);
    emit(IterExcept,1);
    emit(EndExcept,1);
    emit(Jmp,1,h+15,2);
    emit(IterExcept,1);
    auto accept=[&]{return Retry::handler(file,h,h+14,slot);};
    assert(accept());
    assert(!Retry::handler(file,h,h+15,slot) && !Retry::handler(file,h,h+14,slot+1));
    for (Word i=h;i<h+15;++i) {
        auto& op=file.code[i];
        for (auto* field:{&op.op,&op.mode,&op.type,&op.arg}) {
            ++*field;
            assert(!accept());
            --*field;
        }
    }
    file.version=7;
    assert(!accept());
    file.version=8;
    file.code.pop_back();
    assert(!accept());
}
"""


class SiteRetryTest(unittest.TestCase):
    def test_handlers_and_parked_state(self):
        compiler=shutil.which("g++-14") or "g++"
        with tempfile.TemporaryDirectory() as work:
            binary=Path(work)/"site"
            subprocess.run([compiler,"-std=c++20","-I",Path(__file__).resolve().parents[1],
                            "-x","c++","-","-o",binary],input=SOURCE,text=True,check=True,timeout=25)
            subprocess.run([binary],check=True,timeout=3)


if __name__=="__main__":
    unittest.main()
