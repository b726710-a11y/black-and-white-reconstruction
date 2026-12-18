"""One measured visit to the waiting recipient and the faster observer."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SOURCE=r"""
#include "engine/ci_recipient_retry.hpp"
#include <cassert>
using namespace chl;
using entry::CiRecipientRetry;
struct Pending {
    Word turn=14,task=12,object=9,duration=std::bit_cast<Word>(3.f),follower=13,later_exits=5;
    bool follower_done=false;
};
struct Sibling {
    Word started=13,outer_handler=180,iterations=1,primary_pc=10,primary_marker=5;
    Word follower_limit=30,retry_pc=31,follower_guard=34,relative_guard=64,reference=0;
    Word pc=110,handler=110,resume=30;
    bool relative_follower=true;
    std::vector<Word> stack;
};
int main(){
    Pending first;
    Sibling second;
    auto ready=[&]{return CiRecipientRetry::queued(first,second,19);};
    assert(ready());
    assert(!CiRecipientRetry::queued(first,second,18) && !CiRecipientRetry::queued(first,second,20));
    for(auto p:{&first.turn,&first.task,&first.duration,&first.follower,&first.later_exits,
                &second.started,&second.iterations,&second.follower_limit,&second.retry_pc,
                &second.follower_guard,&second.reference,&second.pc,&second.handler,&second.resume}) {
        ++*p;
        assert(!ready());
        --*p;
    }
    for(auto p:{&first.object,&second.outer_handler,&second.primary_pc,&second.primary_marker,
                &second.relative_guard}) {
        Word prior=*p;
        *p=0;
        assert(!ready());
        *p=prior;
    }
    first.follower_done=true;
    assert(!ready());
    first.follower_done=false;
    second.relative_follower=false;
    assert(!ready());
    second.relative_follower=true;
    second.stack.push_back(1);
    assert(!ready());
}
"""


class RecipientRetryTest(unittest.TestCase):
    def test_sibling_and_waiting_recipient(self):
        compiler=shutil.which("g++-14") or "g++"
        with tempfile.TemporaryDirectory() as work:
            binary=Path(work)/"wait"
            subprocess.run([compiler,"-std=c++20","-I",Path(__file__).resolve().parents[1],
                            "-x","c++","-","-o",binary],input=SOURCE,text=True,check=True,timeout=25)
            subprocess.run([binary],check=True,timeout=3)


if __name__=="__main__":
    unittest.main()
