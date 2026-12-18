#pragma once
#include "chl.hpp"
#include "exclusion.hpp" // read_word
#include <bit>
#include <cmath>
#include <set>

namespace chl::entry {

struct HighlightRecord {
    Word saved_id, info_id, x, z, script_id, category;
    bool scripted; // recorded flag, independent of script_id or ownership
    Word height_offset; // binary32 from the second coordinate triple
    bool script_reference=false;
};

// Each measured body contains one counted array of tag 63 objects. Its
// neighbors vary between saves. Search for the first row, then require every
// member of the declared array, including its consecutive stream references.
inline std::vector<HighlightRecord> read_highlight_records(std::string_view raw,Word version=8) {
    const detail::Diagnostic diag{version,"world"};
    diag.check(version==7 || version==8,"highlight_version",version,"7_or_8","Unknown profile.");
    constexpr std::string_view tag("\x3f\0\0\0",4);
    // Both strides include a 4-byte reference. Only CI has a trailing sentinel.
    const bool base=version==7;
    const std::size_t stride=base ? 99 : 103;
    const Word info=base ? 2087 : 2170;
    constexpr Word one=std::bit_cast<Word>(1.f);
    diag.maximum("world_bytes",raw.size(),16u<<20,"World read budget exceeded.");
    auto header=[](std::string_view s) {
        return s.size()>=17 && !read_word(s,4) && !read_word(s,12) && (!s[16] || s[16]==0x40);
    };
    auto flags=[base](std::string_view s) {
        if (s.size()<31 || s[29]!=1) return false;
        const auto high=static_cast<unsigned char>(s[30]);
        if (base) return s[16]==0x40 ? (high>=0x80 && high<=0x83) || high==0x87 : high==0x80;
        return high==0x80 || high==0x81;
    };
    std::vector<HighlightRecord> result;
    std::set<Word> ids;
    std::size_t cursor=0;
    while (true) {
        const auto at=raw.find(tag,cursor);
        if (at==raw.npos) break;
        cursor=at+1;
        const auto candidate=raw.substr(at);
        // The bare tag occurs thousands of times, including next to matching
        // all-zero positions. Two independent anchors identify a candidate
        // even if the remaining field is damaged. Require all three below.
        const bool known=candidate.size()>=35 && read_word(candidate,31)==info;
        if (header(candidate)+flags(candidate)+known<2) continue;
        diag.check(result.empty(),"highlight_group",2,1,"Ambiguous or undercounted highlight group.");
        diag.check(at>=8,"highlight_header",at,8,"Missing count or stream reference.");
        const auto count=read_word(raw,at-8);
        // Same budget as the native scene's object table. Check space before allocation.
        diag.check(count && count<=4096,"highlight_count",count,"1..4096","Invalid highlight count.");
        const auto start=at-4;
        diag.check((raw.size()-start)/stride>=count,"highlight_extent",(raw.size()-start)/stride,
                   count,"Truncated highlight group.");
        result.reserve(count);
        Word previous=0;
        for (Word i=0;i<count;++i) {
            const auto offset=start+i*stride;
            const auto reference=read_word(raw,offset);
            diag.check(reference && (!i || reference==previous+1),"highlight_reference",reference,
                       "consecutive_nonzero","Invalid stream reference.");
            previous=reference;
            const auto row=raw.substr(offset+4,stride-4);
            diag.check(row.starts_with(tag) && header(row) && flags(row) && read_word(row,31)==info &&
                       read_word(row,51)==one && read_word(row,55)==one && !read_word(row,59) &&
                       !read_word(row,63) && !read_word(row,67) && !read_word(row,71) &&
                       !read_word(row,75) && read_word(row,79)==1 && !read_word(row,83) &&
                       (base || read_word(row,95)==0xffffffffu),
                       "highlight_layout",i,"stationary","Unsupported highlight record.");
            diag.check(!read_word(row,25) && row.substr(17,8)==row.substr(35,8),
                       "highlight_position",i,"paired_ground","Inconsistent highlight position.");
            const HighlightRecord item{
                read_word(row,47),read_word(row,31),read_word(row,17),read_word(row,21),
                read_word(row,87),read_word(row,91),row[16]==0x40,read_word(row,43),
                base && (static_cast<unsigned char>(row[30])&4)!=0
            };
            diag.check(item.saved_id && ids.insert(item.saved_id).second,
                       "highlight_identity",item.saved_id,"unique_nonzero","Invalid object creation ID.");
            for (auto v:{item.x,item.z})
                diag.maximum("highlight_cell",v,26843546,"Coordinate exceeds the measured domain.");
            diag.check(std::isfinite(std::bit_cast<float>(item.height_offset)),
                       "highlight_height",item.height_offset,"finite","Invalid second height offset.");
            const bool labelled=item.scripted && item.script_id && item.info_id==2170;
            diag.maximum("highlight_category",item.category,(base || labelled)?3:2,"Unverified highlight category.");
            result.push_back(item);
        }
        cursor=start+stride*count;
    }
    return result;
}

} // namespace chl::entry
