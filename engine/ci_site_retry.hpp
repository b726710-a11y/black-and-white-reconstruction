#pragma once
#include "chl.hpp"
#include <bit>

namespace chl::entry {

// The seven already bound siblings visit the same kind of nested guard.
// Check the selected signal and the two return paths before the first
// instruction. A raised signal or a different worker remains unsupported.
struct CiSiteRetry {
    enum class Role { site, links, gate, wood, scratch, home, timer };

    template<class Frame>
    static bool parked(const Frame& f,Role role,Word update=18) {
        if (f.started!=16 || !f.outer_handler || f.pc!=f.handler || !f.stack.empty() ||
            f.reference || f.deadline || !f.loop_start || (update!=18 && update!=19) ||
            f.site_retry!=(update==18?0u:18u)) return false;
        const Word start=f.loop_start;
        auto wait=[&](Word pc,Word offset) {
            return !f.iterations && f.retry_pc==pc && f.resume+offset==pc;
        };
        switch (role) {
        case Role::site:
            return f.abode_start==start+22 && f.handler==f.abode_start+28 && wait(f.abode_start+25,1);
        case Role::links:
            return f.link_stride==17 && f.handler==start+765 && wait(start+1,1);
        case Role::gate:
            return f.opening_worker==1 && f.watch_signal && f.handler==start+164 && wait(start+1,1);
        case Role::wood:
        case Role::scratch:
            return f.opening_worker==(role==Role::wood?2u:3u) && f.watch_signal &&
                   f.handler==start+776 && wait(start+(role==Role::wood?197u:296u),3);
        case Role::home:
        case Role::timer:
            return f.worker_watch.signal && f.iterations==update-17 && !f.retry_pc && f.resume==start &&
                   f.handler==start+(role==Role::home?48u:258u);
        }
        return false;
    }
    static bool handler(const File& file,Word h,Word outer,Word slot) {
        if (file.version!=8 || !slot || outer>=file.code.size() || h>=outer || outer-h!=14) return false;
        auto is=[&](Word p,Word op,Word type,Word value=0,Word mode=1) {
            const auto& i=file.code[h+p];
            return i.op==op && i.mode==mode && i.type==type && i.arg==value;
        };
        return is(0,Push,7,std::bit_cast<Word>(float(slot)),2) && is(1,Push,2,std::bit_cast<Word>(1.f)) &&
               is(2,Eq,2) && is(3,Jz,1,h+11,2) && is(4,Push,6) && is(5,Sys,0,29) &&
               is(6,Sys,0,123) && is(7,Sys,0,115) && is(8,Sys,0,28) && is(9,BreakExcept,1) &&
               is(10,Jmp,1,h+12,2) && is(11,IterExcept,1) && is(12,EndExcept,1) &&
               is(13,Jmp,1,h+15,2) && is(14,IterExcept,1);
    }
};
} // namespace chl::entry
