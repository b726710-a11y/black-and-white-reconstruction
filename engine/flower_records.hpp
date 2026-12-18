#pragma once
#include "chl.hpp"
#include "exclusion.hpp" // read_word
#include <bit>
#include <cmath>
#include <set>

namespace chl::entry {

// Coordinates use fixed horizontal cells. Float fields retain their original
// binary32 bits. The information index belongs to the save, not the CHL enum.
struct FlowerRecord {
    Word saved_id, info_id, x, z, life, scale, angle;
};

// Call only on the body of a checked CI world. Recognize the observed stationary
// form in file order. Other objects also contain the word 266, even immediately
// before long runs of zeroes. A bare tag or a position alone is inconclusive.
inline std::vector<FlowerRecord> read_flower_records(std::string_view raw) {
    const detail::Diagnostic diag{8,"world"};
    constexpr std::string_view tag("\x0a\x01\0\0",4);
    constexpr std::size_t extent=84; // measured from tag, excluding the preceding reference
    diag.maximum("world_bytes",raw.size(),16u<<20,"World read budget exceeded.");
    std::vector<FlowerRecord> result;
    std::set<Word> ids, references;
    std::size_t cursor=0, previous_end=0;
    while (true) {
        const auto at=raw.find(tag,cursor);
        if (at==raw.npos) break;
        cursor=at+1;
        const auto row=raw.substr(at);
        const bool prefix=row.size()>=17 && !read_word(row,4) && !read_word(row,12) && row[16]==0x40;
        // Both flag words occur for the same information index in one save.
        const auto flags_high=row.size()>=31 ? static_cast<unsigned char>(row[30]) : 0;
        const bool flags=row.size()>=31 && row[29]==3 && (flags_high==0x80 || flags_high==0x81);
        if (!prefix && !flags) continue;

        diag.check(at>=previous_end+4,"flower_reference",at-previous_end,4,
                   "Missing reference before flower record.");
        diag.check(row.size()>=extent,"flower_extent",row.size(),extent,"Truncated flower record.");
        // The script object table has a 4096-entry budget. Bound the identity
        // sets to the same size, even if the body contains only small records.
        diag.maximum("flower_records",result.size()+1,4096,"Flower import budget exceeded.");
        diag.check(prefix && flags && !read_word(row,63) && !read_word(row,67) && row[71]==8 &&
                   read_word(row,72)==std::bit_cast<Word>(1.f) &&
                   !read_word(row,76) && !read_word(row,80),
                   "flower_layout",at,"stationary","Unsupported flower layout or attachment.");
        diag.check(!read_word(row,25) && row.substr(17,12)==row.substr(35,12),
                   "flower_position",at,"paired_ground","Inconsistent flower position.");

        const auto reference=read_word(raw,at-4);
        const FlowerRecord item{read_word(row,47),read_word(row,31),read_word(row,17),read_word(row,21),
                                read_word(row,51),read_word(row,55),read_word(row,59)};
        diag.check(reference && references.insert(reference).second,
                   "flower_reference",reference,"unique_nonzero","Invalid stream reference.");
        diag.check(item.saved_id && ids.insert(item.saved_id).second,
                   "flower_identity",item.saved_id,"unique_nonzero","Invalid object creation ID.");
        diag.check(item.info_id!=0,"flower_info",item.info_id,"nonzero","Missing information index.");
        for (auto v:{item.x,item.z})
            diag.maximum("flower_cell",v,26843546,"Coordinate exceeds the measured domain.");
        for (auto v:{item.life,item.scale,item.angle})
            diag.check(std::isfinite(std::bit_cast<float>(v)),"flower_float",v,"finite",
                       "Nonfinite life, scale or angle.");
        result.push_back(item);
        cursor=at+extent;
        previous_end=cursor;
    }
    return result;
}

} // namespace chl::entry
