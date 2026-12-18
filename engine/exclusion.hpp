#pragma once
#include "towns.hpp"
#include <bit>

namespace chl::entry {
inline Word read_word(std::string_view bytes, std::size_t offset) {
    require(offset<=bytes.size() && bytes.size()-offset>=4, "Truncated world field.");
    Word result=0;
    for (unsigned i=0;i<4;i++)
        result|=static_cast<Word>(static_cast<unsigned char>(bytes[offset+i]))<<(i*8);
    return result;
}

// The scene owns the words it reads. No pointer, path or native structure
// from the script is passed to the filesystem or retained in portable state.
using Zone = std::vector<Word>;
constexpr Word zone_capacity=1024;
inline std::string zone_key(std::string_view leaf) {
    if (leaf.size()<5 || leaf.size()>67) return {};
    std::string key(leaf);
    for (auto& ch:key)
        if (ch>='A' && ch<='Z') ch=static_cast<char>(ch+'a'-'A');
    if (!key.ends_with(".exc")) return {};
    for (char ch:std::string_view(key).substr(0,key.size()-4))
        if (!(ch>='a' && ch<='z') && !(ch>='0' && ch<='9') && ch!='_') return {};
    return key;
}

inline Zone zone_state(std::string_view bytes, bool saved) {
    const detail::Diagnostic diag{7,saved?"world":"zone"};
    diag.check(bytes.size()>=28,"zone_header",bytes.size(),28,"Incomplete zone settings.");
    const Word count=read_word(bytes,24);
    diag.check(count>=3 && count<=zone_capacity,"zone_points",count,"3..1024","Invalid polygon count.");
    diag.expect("zone_size",bytes.size(),28+12*count,"Wrong number of coordinates.");
    Zone result;
    result.reserve(bytes.size()/4);
    for (std::size_t at=0;at<bytes.size();at+=4) {
        const auto value=read_word(bytes,at);
        if (at<16) {
            diag.maximum("zone_flag",value,1,"Invalid zone flag.");
            if (saved && at<8) diag.expect("zone_active",value,1,"Zone is inactive.");
        } else if (at!=24) {
            const float scalar=std::bit_cast<float>(value);
            const float max=at<24?500.f:5120.f;
            diag.check(std::isfinite(scalar) && scalar>=0.f && scalar<=max,
                       "zone_component",scalar,max,"Unverified limit or coordinate.");
        }
        // The script command enables both switches after reading the file.
        result.push_back(at<8?1u:value);
    }
    return result;
}

inline Zone read_zone(std::istream& source) {
    const detail::Diagnostic diag{7,"zone"};
    constexpr std::size_t budget=84+zone_capacity*12;
    std::string bytes(budget+1,'\0');
    source.read(bytes.data(),static_cast<std::streamsize>(bytes.size()));
    bytes.resize(static_cast<std::size_t>(source.gcount()));
    diag.maximum("zone_bytes",bytes.size(),budget,"Zone exceeds the point buffer.");
    const std::string_view raw(bytes);
    diag.check(source.eof() && raw.size()>=84 && raw.starts_with("LiOnHeAdcameraexc") &&
               raw.substr(17,23).find_first_not_of('\0')==raw.npos,
               "zone_header",raw.size(),84,"Not a camera exclusion file.");
    diag.expect("zone_block",read_word(raw,40),raw.size()-44,"Invalid exclusion block size.");
    diag.expect("zone_version",read_word(raw,44),1,"Unsupported exclusion version.");
    diag.expect("zone_objects",read_word(raw,raw.size()-8),0,"Objects are not supported.");
    const Word stride=read_word(raw,raw.size()-4);
    diag.check(stride==36 || stride==40,"zone_stride",stride,"36|40","Unknown object stride.");
    return zone_state(raw.substr(48,raw.size()-56),false);
}

inline Zone saved_zone(std::string_view raw) {
    // Measured v1 block ending in an empty object list with stride 40
    // followed by the next record tag. Check every possible point count.
    const detail::Diagnostic diag{7,"world"};
    constexpr std::string_view boundary("\0\0\0\0\x28\0\0\0\xbf\x01\0\0",12);
    Zone result;
    std::size_t candidates=0;
    for (auto end=raw.find(boundary);end!=raw.npos;end=raw.find(boundary,end+1)) {
        diag.maximum("zone_candidates",++candidates,64,"Too many possible exclusion tables.");
        for (Word n=3;n<=zone_capacity && 32+n*12<=end;++n) {
            const auto start=end-(32+n*12);
            if (read_word(raw,start)!=1 || read_word(raw,start+28)!=n ||
                read_word(raw,start+4)!=1 || read_word(raw,start+8)!=1) continue;
            diag.check(result.empty(),"zone_ambiguous",2,1,"Multiple active exclusion tables.");
            result=zone_state(raw.substr(start+4,end-start-4),true);
        }
    }
    return result;
}
} // namespace chl::entry
