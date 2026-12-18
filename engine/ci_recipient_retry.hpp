#pragma once
#include "chl.hpp"
#include <bit>

namespace chl::entry {

// The measured second pass re-enters the empty-argument guard. Its
// partner is still asleep at this visit. A later wake needs its own
// evidence, including all intervening returns.
struct CiRecipientRetry {
    template<class Pending,class Frame>
    static bool accepts(const Pending& slow,const Frame& fast,Word tick) {
        return slow.turn==14 && tick==slow.turn+5 && slow.task && slow.follower==slow.task+1 &&
            !slow.follower_done && slow.later_exits==5 && slow.object &&
            slow.duration==std::bit_cast<Word>(3.f) && fast.started+1==slow.turn &&
            fast.relative_follower && fast.outer_handler && fast.iterations==1 &&
            fast.follower_guard && fast.relative_guard>fast.follower_guard && fast.primary_pc &&
            fast.primary_marker && !fast.reference;
    }
    template<class Pending,class Frame>
    static bool queued(const Pending& slow,const Frame& fast,Word tick) {
        return accepts(slow,fast,tick) && fast.pc==fast.handler && fast.stack.empty() &&
            fast.resume==fast.follower_limit && fast.retry_pc==fast.resume+1 &&
            fast.follower_guard==fast.resume+4;
    }
};
} // namespace chl::entry
