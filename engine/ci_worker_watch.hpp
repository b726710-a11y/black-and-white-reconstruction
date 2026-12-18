#pragma once
#include "chl.hpp"
#include <bit>

namespace chl::entry {

// The pending task must enter through the first EXCEPT after its
// argument-binding yield. Check only the measured route of each body.
// The guarded write arms are never accepted as a continuation.
struct CiWorkerWatch {
    enum class Role { none, home, timer };
    Role role=Role::none;
    Word signal=0;

    template<class Frame>
    bool awaiting_retry(const Frame& child,Word previous,Word tick) const {
        const bool resumed=tick==19 && child.site_retry==previous && child.iterations==2;
        const bool first=tick==18 && !child.site_retry && child.iterations==1;
        return role==Role::timer && signal && (first || resumed) && previous==tick-1 &&
               child.started==16 && !child.reference && !child.retry_pc &&
               child.outer_handler && child.resume==child.loop_start && child.loop_start==child.script.start+12 &&
               child.locals.size()==4 && child.locals[1].type==2 && child.locals[1].bits==std::bit_cast<Word>(1.f);
    }

    bool accepts_submission(const File& file,const Script& child,Word pc,Word h) const {
        if (role!=Role::timer || file.version!=8 || child.locals.size()!=4 ||
            h>=file.code.size() || h<32 || pc!=h-32) return false;
        auto at=[&](Word p,Word op,Word type,Word value=0,Word mode=1) {
            const auto& i=file.code[p];
            return i.op==op && i.type==type && i.arg==value && i.mode==mode;
        };
        auto number=[](float v){return std::bit_cast<Word>(v);};
        // Set the flag in local two, then arm the first of the two timers.
        return at(pc,Sys,0,72) && at(pc+1,Push,2) && at(pc+2,Push,7,number(child.globals+2)) &&
               at(pc+3,OffsetPush,7,0,2) && at(pc+4,Pop,1) && at(pc+5,Push,2,number(1)) &&
               at(pc+6,OffsetPop,2,0,2) && at(pc+7,Push,7,number(child.globals+3),2) &&
               at(pc+8,Push,2,number(20)) && at(pc+9,Sys,0,138) && at(pc+10,Jmp,1,h-4,2) &&
               at(h-4,Jmp,1,h-3,2) && at(h-3,Jmp,1,h-2,2) && at(h-2,Jmp,1,h-1,2);
    }

    bool accepts(const File& file,const Script& child,Word pc,Word outer,Word slot) const {
        const bool home=role==Role::home;
        if (role==Role::none || file.version!=8 || !child.start || child.kind!=1 ||
            child.parameters!=1 || child.locals.size()!=(home?1u:4u) ||
            slot<=3 || slot>=child.globals || pc!=child.start+(home?3:11) ||
            pc>=outer || outer>=file.code.size()) return false;
        const Word h=file.code[pc].arg;
        if (h<=pc || h>=outer || outer-h!=14) return false;
        auto at=[&](Word p,Word op,Word type,Word value=0,Word mode=1) {
            const auto& i=file.code[p];
            return i.op==op && i.type==type && i.arg==value && i.mode==mode;
        };
        auto index=[](Word n){return std::bit_cast<Word>(float(n));};
        auto load=[&](Word p,Word n){return at(p,Push,7,index(n),2);};
        auto branch=[&](Word p,Word dest){return at(p,Jz,1,dest,2);};
        if (!at(pc,Except,1,h) || !at(h-1,Jmp,1,pc+1) || !load(h,home?slot:slot-3) ||
            !at(h+1,Push,2,index(1)) || !at(h+2,Eq,2) || !branch(h+3,h+11) ||
            !at(h+4,Push,6) || !at(h+5,Sys,0,29) || !at(h+6,Sys,0,123) ||
            !at(h+7,Sys,0,115) || !at(h+8,Sys,0,28) || !at(h+9,BreakExcept,1) ||
            !at(h+10,Jmp,1,h+12,2) || !at(h+11,IterExcept,1) ||
            !at(h+12,EndExcept,1) || !at(h+13,Jmp,1,h+15,2) || !at(outer,IterExcept,1))
            return false;
        const Word local=child.globals+1;
        if (home) {
            if (h-pc!=49) return false;
            auto compare=[&](Word p,Word key,bool negative,Word dest) {
                return at(p,Push,1,key) && load(p+1,local) && at(p+2,Sys,0,18) &&
                       at(p+3,Push,2,std::bit_cast<Word>(.5f)) && (!negative || at(p+4,Neg,2)) &&
                       at(p+4+negative,negative?Lt:Gt,2) && branch(p+5+negative,dest);
            };
            return compare(pc+1,20,false,pc+16) && compare(pc+16,19,false,pc+31) &&
                   compare(pc+31,19,true,h-1);
        }
        // The small site takes the low-health arm. Both timers are
        // new and the designated companion is idle at its own marker.
        if (h-pc!=259) return false;
        const auto actor=slot+1,site=slot-1;
        auto timer=[&](Word p,Word source) {
            return load(p,source) && at(p+1,Sys,0,140) && at(p+2,Push,2) && at(p+3,Le,2);
        };
        if (!load(pc+1,actor) || !at(pc+2,Sys,0,163) || !branch(pc+3,pc+35) ||
            !at(pc+35,Push,1,1) || !load(pc+36,site) || !at(pc+37,Sys,0,18) ||
            !at(pc+38,Push,2,std::bit_cast<Word>(.5f)) || !at(pc+39,Gt,2) ||
            !timer(pc+40,local+3) || !at(pc+44,And,1) || !branch(pc+45,h-76)) return false;
        const Word p=h-76;
        return at(p,Push,6,1) && branch(p+1,h-1) && load(p+2,actor) && at(p+3,Sys,0,61) &&
               timer(p+4,local+2) && at(p+8,Or,1) && branch(p+9,h-2) && load(p+10,actor) &&
               at(p+11,Sys,0,20) && load(p+12,local) && at(p+13,Sys,0,20) && at(p+14,Sys,0,22) &&
               at(p+15,Push,2,index(5)) && at(p+16,Lt,2) && at(p+17,Not,1) && branch(p+18,p+36) &&
               load(p+36,local+1) && at(p+37,Push,2) && at(p+38,Eq,2) && branch(p+39,p+55) &&
               load(p+40,actor) && at(p+41,Push,1,163) && load(p+42,site) &&
               at(p+43,Push,4) && at(p+44,Sys,0,72);
    }
};

} // namespace chl::entry
