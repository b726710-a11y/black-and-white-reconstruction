#pragma once
#include "chl.hpp"
#include <bit>

namespace chl::entry {
// Closed controls 530-532 and 535-537. Independent of the relative creature's table.
struct PlacedAlignment {
    Word handle=0, value=0, reads=0;
    bool paired=false, pending=false, written=false, scale_pair=false;

    static bool measured_write(Word bits) {
        return bits==std::bit_cast<Word>(-.7f) || bits==std::bit_cast<Word>(.25f);
    }
};
}
