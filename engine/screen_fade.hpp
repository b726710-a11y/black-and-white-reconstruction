#pragma once
#include "chl.hpp"
#include <array>
#include <bit>
#include <limits>

namespace chl::entry {

// Measured BW presentation transitions. The clock comes from the interpreter,
// independently of how often the renderer displays a frame.
struct ScreenFade {
    float alpha=0.f;
    float decrement=0.f;
    bool darkening=false;
    std::vector<std::array<Word,3>> commands,queries;
    Word finished() const { return decrement==0.f; }
    void advance(Word count) {
        static_assert(std::numeric_limits<float>::is_iec559 && sizeof(float)==4);
        for (Word i=0;i<count && decrement!=0.f;++i) {
            alpha-=decrement;
            // SYS243 still reads false on the exact black boundary, just
            // as it does at the transparent endpoint of the reverse fade.
            if (alpha>255.f) {
                alpha=255.f;
                decrement=0.f;
            }
            // Exactly zero is still in progress until the next decrement.
            if (alpha<0.f) alpha=decrement=0.f;
        }
    }
    template<class Stack>
    const char* request(Word tick,Word service,Stack& stack,std::size_t limit,bool departure=false) {
        if (commands.size()+queries.size()>=limit) return "presentation_budget";
        if (service==241) {
            if (stack.size()!=4) return "fade_operands";
            for (unsigned i=0;i<4;++i)
                if (stack[i].type!=2 || stack[i].bits!=(i==3 && departure ?
                    std::bit_cast<Word>(4.f) : 0u)) return "fade_black_required";
            if (!commands.empty() && (!departure || commands.size()!=2 || !finished() || alpha))
                return "fade_sequence";
            darkening=departure;
            alpha=departure ? 0.f : 255.f;
            decrement=departure ? -255.f/40.f : 0.f;
            commands.push_back({tick,service,departure ? 4u : 0u});
            stack.clear();
        } else if (service==242) {
            if (stack.size()!=1 || stack.back().type!=2) return "fade_operands";
            const float seconds=std::bit_cast<float>(stack.back().bits);
            if (seconds!=7.f && seconds!=10.f && seconds!=12.f) return "fade_duration";
            if (commands.size()!=1 || commands.front()[0]!=tick) return "fade_sequence";
            decrement=255.f/(seconds*10.f);
            commands.push_back({tick,service,static_cast<Word>(seconds)});
            stack.clear();
        } else {
            if (commands.empty() || !stack.empty()) return "fade_context";
            queries.push_back({tick,finished(),std::bit_cast<Word>(alpha)});
            stack.push_back({6,finished()});
        }
        return nullptr;
    }
};
} // namespace chl::entry
