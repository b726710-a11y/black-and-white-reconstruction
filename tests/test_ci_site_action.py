"""Small synthetic test for the immediate CI building-site request."""
from pathlib import Path
import json
import shutil
import subprocess
import tempfile
import unittest


SOURCE=r"""
#include "engine/ci_site_action.hpp"
#include <cassert>
#include <iostream>
#include <sstream>
#include <vector>

struct Value { unsigned type,bits; bool operator==(const Value&) const=default; };

int main() {
    using chl::entry::CiSiteAction;
    using Stack=std::vector<Value>;
    const Stack args{{4,7},{1,248},{4,15},{4,0}};
    CiSiteAction request;
    std::ostringstream hidden;
    request.describe(hidden);
    assert(hidden.str().empty());
    for (unsigned i=0;i<args.size();++i) {
        for (auto tag:{true,false}) {
            auto bad=args;
            ++(tag?bad[i].type:bad[i].bits);
            const auto prior=bad;
            assert(!request.begin(bad,7,15,12,17) && bad==prior);
        }
    }
    auto v=args;
    assert(!request.begin(v,7,15,12,16) && !request.begin(v,7,7,12,17));
    assert(!request.begin(v,7,15,0,17) && !request.begin(v,8,15,12,17));
    assert(request.begin(v,7,15,12,17) && v.empty());
    v=args;
    assert(!request.begin(v,7,15,12,17) && v==args);
    v={{4,8}};
    assert(!request.poll(v,12,17));
    v={{4,7}};
    assert(!request.poll(v,13,17) && !request.poll(v,12,18));
    assert(request.poll(v,12,17) && v.size()==1 && v[0].type==6 && v[0].bits==0);
    Stack duplicate{{4,7}};
    assert(!request.poll(duplicate,12,17));
    v.push_back({2,std::bit_cast<unsigned>(19.f)});
    assert(!request.park(v,12,17));
    v[1].bits=std::bit_cast<unsigned>(20.f);
    assert(!request.park(v,11,17) && !request.park(v,12,18));
    assert(!request.waiting(12,7,15,17) && request.park(v,12,17));
    assert(request.waiting(12,7,15,17) && !request.park(v,12,17));
    assert(!request.waiting(13,7,15,17) && !request.waiting(12,7,15,18));
    assert(!request.waiting(12,8,15,17) && !request.waiting(12,7,16,17));
    CiSiteAction scratch{CiSiteAction::Kind::scratch};
    auto self=args;
    self[0].bits=8;
    self[1].bits=75;
    assert(!scratch.begin(self,8,15,13,17));
    self[2].bits=8;
    assert(scratch.begin(self,8,15,13,17));
    self={{4,8}};
    assert(!scratch.poll(self,12,17) && scratch.poll(self,13,17));
    assert(scratch.park(v,13,17));
    CiSiteAction named{CiSiteAction::Kind::named};
    const Stack named_args{{4,9},{1,163},{4,15},{4,0}};
    const Stack duration{{4,11},{2,std::bit_cast<unsigned>(20.f)}};
    v=duration;
    assert(!named.arm(v,11,14,17) && v==duration);
    for (unsigned i=0;i<named_args.size();++i) {
        for (auto tag:{true,false}) {
            auto bad=named_args;
            ++(tag?bad[i].type:bad[i].bits);
            const auto prior=bad;
            assert(!named.begin(bad,9,15,14,17) && bad==prior);
        }
    }
    v=named_args;
    assert(!named.begin(v,9,15,14,18));
    assert(named.begin(v,9,15,14,17) && v.empty());
    v={{4,9}};
    // The named script never polls after submission on this update.
    assert(!named.poll(v,14,17) && !named.queried);
    for (unsigned i=0;i<duration.size();++i) {
        for (auto tag:{true,false}) {
            auto bad=duration;
            ++(tag?bad[i].type:bad[i].bits);
            const auto prior=bad;
            assert(!named.arm(bad,11,14,17) && bad==prior);
        }
    }
    v=duration;
    assert(!named.arm(v,12,14,17) && !named.arm(v,11,13,17) && !named.arm(v,11,14,18));
    assert(!scratch.arm(v,11,13,17) && !request.arm(v,11,12,17));
    assert(!named.remaining(11,14,17) && named.arm(v,11,14,17) && v.empty());
    v=duration;
    assert(!named.arm(v,11,14,17) && v==duration);
    assert(named.remaining(11,14,17)==std::bit_cast<unsigned>(20.f));
    assert(named.remaining(11,14,18)==std::bit_cast<unsigned>(19.9f)+1);
    assert(named.remaining(11,14,57)==std::bit_cast<unsigned>(16.f));
    assert(!named.remaining(12,14,17) && !named.remaining(11,13,17));
    assert(!named.remaining(11,14,16) && !named.remaining(11,14,58));
    std::cout << "[";
    request.describe(std::cout);
    std::cout << ',';
    scratch.describe(std::cout);
    std::cout << ',';
    named.describe(std::cout);
    for (auto* item:{&request,&scratch,&named}) {
        Stack again={{4,item->actor}};
        assert(!item->poll(again,item->owner+1,18) && !item->poll(again,item->owner,19));
        ++again[0].bits;
        assert(!item->poll(again,item->owner,18));
        --again[0].bits;
        assert(item->poll(again,item->owner,18));
        assert(again.size()==1 && again[0].type==6 && !again[0].bits);
        Stack duplicate={{4,item->actor}};
        assert(!item->poll(duplicate,item->owner,18));
        if (item!=&named) assert(!item->poll(duplicate,item->owner,19));
        again.push_back({2,std::bit_cast<unsigned>(20.f)});
        assert(!item->park(again,item->owner,19) && !item->park(again,item->owner+1,18));
        assert(item->park(again,item->owner,18)==(item!=&named));
        assert(!item->park(again,item->owner,18));
        assert(item->waiting_again(18)==(item!=&named) && !item->waiting_again(19));
        assert(!item->poll(duplicate,item->owner+1,19) && item->poll(duplicate,item->owner,19));
        assert(duplicate.size()==1 && duplicate[0].type==6 && !duplicate[0].bits);
        assert(!item->park(again,item->owner,18));
        assert(item->park(again,item->owner,19)==(item!=&named));
        assert(!item->park(again,item->owner,19));
        assert(!item->waiting_again(18) && item->waiting_again(19)==(item!=&named));
        duplicate={{4,item->actor}};
        for (auto tick:{17u,18u,19u,20u})
            assert(!item->poll(duplicate,item->owner,tick) && duplicate[0].bits==item->actor);
    }
    assert(named.remaining(11,14,19)==std::bit_cast<unsigned>(19800*.001f));
    std::cout << ',';
    named.describe(std::cout);
    std::cout << ']';
}
"""


class SiteActionTest(unittest.TestCase):
    def test_only_the_requested_actor_can_enter_the_initial_wait(self):
        compiler=shutil.which("g++-14") or "g++"
        with tempfile.TemporaryDirectory() as work:
            binary=Path(work)/"site"
            subprocess.run([compiler,"-std=c++20","-I",Path(__file__).resolve().parents[1],
                            "-x","c++","-","-o",binary],input=SOURCE,text=True,check=True,timeout=25)
            state=json.loads(subprocess.check_output([binary],timeout=3))
            self.assertEqual(state,[
                dict(actor=7,action=248,target=15,started=17,completed=False),
                dict(actor=8,action=75,target=8,started=17,completed=False),
                dict(actor=9,action=163,target=15,started=17),
                dict(actor=9,action=163,target=15,started=17,completed=False)
            ])


if __name__=="__main__":
    unittest.main()
