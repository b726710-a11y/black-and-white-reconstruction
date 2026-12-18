#pragma once
#include "day.hpp"
#include "ci_buildings.hpp"
#include "flower_records.hpp"
#include "highlight_records.hpp"
#include "relative_values.hpp"
#include "placed_alignment.hpp"
#include <array>
#include <bit>
#include <algorithm>
#include <sstream>
#include <charconv>
#include <numbers>

namespace chl::entry {
struct Desire {
    std::optional<Word> base;
    Word boost=0;
};
using Desires = std::map<std::pair<Word,Word>,Desire>;
using VectorBits = std::array<Word,3>;

inline bool camera_component(Word bits) {
    const float value=std::bit_cast<float>(bits);
    return std::isfinite(value) && std::abs(value)<=4096.f;
}

// Only the first block of camera.edt supplies the focus table. Ignore editor
// labels and unrelated bytes, including any serialized machine addresses.
inline std::vector<VectorBits> read_focus(std::istream& source, Word version) {
    const detail::Diagnostic diag{version,"camera"};
    const bool base=version==7;
    const std::size_t length=base?150536:161200, total=base?556:597;
    std::string raw(length+1,'\0');
    source.read(raw.data(),static_cast<std::streamsize>(raw.size()));
    diag.expect("camera_bytes",source.gcount(),length,"Unexpected editor image size.");
    diag.check(source.eof() && raw.starts_with("LiOnHeAdEDITOR") && raw[14]==0 &&
               read_word(raw,44)==2,"camera_header",0,1,"Invalid editor header.");
    const auto groups=read_word(raw,48);
    diag.expect("camera_groups",groups,base?35u:37u,"Different editor profile.");
    const auto boundary=read_word(raw,40);
    diag.expect("camera_block",boundary,8+groups*452+total*76,"Unexpected table extent.");
    const std::size_t end=44+boundary;
    std::vector<VectorBits> focus;
    std::size_t at=52;
    for (Word i=0;i<groups;++i) {
        diag.check(at+452<=end,"camera_group",i,groups,"Truncated group.");
        const auto count=read_word(raw,at+36);
        at+=452;
        diag.maximum("camera_rows",count,(end-at)/76,"Camera table overrun.");
        for (Word j=0;j<count;++j,at+=76) {
            VectorBits row{};
            for (unsigned k=0;k<3;++k) {
                row[k]=read_word(raw,at+48+4*k);
                diag.check(camera_component(row[k]),"camera_focus",focus.size(),
                           "finite_coordinate","Invalid camera focus point.");
            }
            focus.push_back(row);
        }
    }
    diag.expect("camera_end",at,end,"Camera table is incomplete.");
    return focus;
}

// Only the observed stationary layout is recognized. A pair of horizontal
// positions alone is insufficient to identify an object in a world image.
inline Word read_mobile_flags(std::string_view raw, const Level& level) {
    const detail::Diagnostic diag{7,"world"};
    diag.check(level.mobile52.size()==1 && level.mobile52[0].supported,
               "mobile_candidate",level.mobile52.size(),1,"Need one supported initial mobile.");
    const auto& item=level.mobile52[0];
    const Word x=static_cast<Word>(item.x/10.f*65536.f);
    const Word z=static_cast<Word>(item.z/10.f*65536.f);
    std::size_t count=0, first=0, second=0;
    for (std::size_t i=0;i+8<=raw.size();++i) {
        if (static_cast<unsigned char>(raw[i])!=(x&255) || read_word(raw,i)!=x ||
            read_word(raw,i+4)!=z) continue;
        if (!count) first=i;
        else second=i;
        ++count;
    }
    diag.expect("mobile_coordinates",count,2,"Missing or ambiguous mobile position.");
    diag.check(second==first+18 && first+34<=raw.size() && read_word(raw,first+8)==0 &&
               raw[first+12]==3 && read_word(raw,first+14)==0x75d &&
               read_word(raw,first+26)==0 && read_word(raw,first+30)==0x2d0,
               "mobile_record",second-first,18,"Unknown mobile layout.");
    const Word flags=static_cast<unsigned char>(raw[first+13]);
    diag.check((flags&0xcf)==0x80,"mobile_flags",flags,"measured_mask","Unknown interaction state.");
    return flags;
}

// Measured revision 183 trailer, with eleven empty bookmark records. An
// unfamiliar layout still permits independent mobile and town inspection.
inline std::optional<Word> read_bookmarks(std::string_view raw) {
    constexpr std::size_t slots=11*41, remaining=189;
    if (raw.size()<slots+remaining) return {};
    const auto tail=raw.substr(raw.size()-remaining);
    auto blank=[](std::string_view s){return s.find_first_not_of('\0')==s.npos;};
    if (!blank(raw.substr(raw.size()-remaining-slots,slots)) ||
        read_word(tail,0)!=0xffffffff || read_word(tail,4)!=0 ||
        !blank(tail.substr(44,24)) || !blank(tail.substr(80,32)) ||
        !blank(tail.substr(132))) return {};
    for (unsigned i=12;i<44;i+=4)
        if (read_word(tail,i)!=std::bit_cast<Word>(1.f)) return {};
    for (unsigned i=68;i<80;i+=4)
        if (!camera_component(read_word(tail,i))) return {};
    for (unsigned i=112;i<132;i+=4)
        if (read_word(tail,i)!=256) return {};
    const Word visible=read_word(tail,8);
    detail::Diagnostic{7,"world"}.maximum("bookmark_visible",visible,1,"Invalid bookmark state.");
    return visible;
}

// Fixed horizontal position, height bits, inner/outer settings and calm.
// Only recognize empty records with matching repeated positions.
using EmptyFlock=std::array<Word,6>;
inline std::vector<EmptyFlock> read_flocks(std::string_view raw) {
    const detail::Diagnostic diag{7,"world"};
    std::vector<EmptyFlock> result;
    std::set<VectorBits> positions;
    const std::string_view tag("\0\0\xff\xff\xff\xff\xef\x03\0\0\0\0\0\0\xff\xff\xff\xff\xff\xff\xff\xff",22);
    auto blank=[](std::string_view s){return s.find_first_not_of('\0')==s.npos;};
    for (auto at=raw.find(tag,12);at!=raw.npos;at=raw.find(tag,at+1)) {
        auto item=raw.substr(at-12);
        if (item.size()<58 || !blank(item.substr(34,24))) continue;
        diag.maximum("flock_records",result.size()+1,4096,"Too many empty group records.");
        diag.check(item.size()>=114 && blank(item.substr(62,12)) &&
                   read_word(item,98)==43 && blank(item.substr(102,12)),
                   "flock_record",item.size(),114,"Unknown or truncated empty group.");
        const auto x=read_word(item,0),z=read_word(item,4),y=read_word(item,8);
        diag.check(item.substr(0,12)==item.substr(74,12) && item.substr(0,12)==item.substr(86,12)
                   && x<512*65536 && z<512*65536 && camera_component(y),
                   "flock_position",at,"matching","Mismatched or unverified group position.");
        diag.check(positions.insert({x,z,y}).second,"flock_duplicate",at,"unique",
                   "Ambiguous group position.");
        const Word setting=read_word(item,58),inner=setting>>16,outer=setting&65535;
        diag.check((inner==1 && outer==3) || (inner==2 && outer==4) || (inner==30 && outer==80),
                   "flock_setting",setting,"observed_pair","Unknown inner or outer setting.");
        result.push_back({x,z,y,inner,outer,0});
    }
    return result;
}

struct SceneFields {
    std::optional<Word> mobile,bookmarks,help;
    Zone zone;
    Day day;
    std::vector<EmptyFlock> flocks;
};

// Two opposite switch sequences and both cold restarts use this field in
// the measured CHL 8 layout. Never recognize a suffix by distance alone.
inline std::optional<Word> saved_help(std::string_view raw) {
    constexpr std::size_t remaining=97336;
    if (raw.size()<remaining+56) return {};
    const auto at=raw.size()-remaining;
    constexpr std::array<Word,6> prefix{0xff7fffffu,3,1,1,2,1};
    for (std::size_t i=0;i<prefix.size();++i)
        if (read_word(raw,at-24+4*i)!=prefix[i]) return {};
    const auto tag=raw.substr(at-24,24);
    const detail::Diagnostic diag{8,"world"};
    diag.check(raw.find(tag)==at-24 && raw.find(tag,at-23)==raw.npos,
               "help_record",2,1,"Ambiguous help record.");
    auto blank=[](std::string_view s){return s.find_first_not_of('\0')==s.npos;};
    if (!blank(raw.substr(at-56,32)) || !blank(raw.substr(at+4,12)) ||
        read_word(raw,at+16)!=1024 || !blank(raw.substr(at+20,32))) return {};
    const auto value=read_word(raw,at);
    diag.maximum("help_value",value,1,"Invalid help state.");
    return value;
}

struct StaticState { Word type,row,flags,secondary=0; };

// Only report the three bits identified by the expansion controls. All
// identities are declaration indices within one subtype, never VM handles.
inline std::vector<StaticState> read_static_flags(std::string_view raw,const Level& level) {
    const detail::Diagnostic diag{8,"world"};
    std::vector<StaticState> result;
    std::set<Word> ids;
    for (const auto& [type,items]:level.expansion_static) {
        Word row=0;
        for (const auto& item:items) {
            ++row;
            if (item.x<20 || item.z<20 || item.x>4076 || item.z>4076) continue;
            if (std::any_of(items.begin(),items.end(),[&](const auto& other) {
                    return &other!=&item && std::hypot(other.x-item.x,other.z-item.z)<=20;
                })) continue;
            diag.maximum("static_budget",result.size()+1,12,"Too many isolated declarations.");
            diag.check(item.supported,"static_transform",row,1,"Unsupported declaration transform.");
            std::string key;
            for (float axis:{item.x,item.z}) {
                const Word fixed=static_cast<Word>(axis/10.f*65536.f);
                for (Word shift=0;shift<32;shift+=8) key.push_back(static_cast<char>(fixed>>shift));
            }
            const auto at=raw.find(key);
            diag.check(at!=raw.npos && at+34<=raw.size() && raw.find(key,at+1)==at+18 &&
                       raw.find(key,at+19)==raw.npos,
                       "static_coordinates",row,2,"Missing, truncated or ambiguous position.");
            const Word height=read_word(raw,at+8),id=read_word(raw,at+30);
            const auto flags=static_cast<unsigned char>(raw[at+13]);
            diag.check(raw[at+12]==3 && read_word(raw,at+14)==(type==34?0x79cu:0x7a0u) &&
                       height==read_word(raw,at+26) && std::isfinite(std::bit_cast<float>(height)) &&
                       id && ids.insert(id).second && (flags&0x8c)==0x80,
                       "static_record",row,"matched_record","Unrecognized static record.");
            result.push_back({type,row,flags&0x70u});
        }
    }
    diag.check(!result.empty(),"static_candidates",0,1,"No isolated static declarations.");
    return result;
}

// The same position can occur in two different record classes. A
// coordinate match alone is never sufficient to select an object.
enum class SavedGroup { mobile,animated,abode,feature,identify };
inline constexpr std::array<std::pair<Word,Word>,4> feature_tags{{
    {43,0x831},{44,0x830},{89,0x803},{90,0x802}
}};

// Propose label bindings from paired horizontal keys in a closed test copy.
// The ordinary table and saved-record validators must still agree on every row.
inline Level identify_features(std::string_view raw,const Level& level) {
    const detail::Diagnostic diag{8,"world"};
    using Key=std::pair<Word,Word>;
    std::map<Key,std::string_view> names;
    for (const auto& item:level.features) {
        if (item.animated) continue;
        const Key key{static_cast<Word>(item.x/10.f*65536.f),static_cast<Word>(item.z/10.f*65536.f)};
        if (!names.emplace(key,item.name).second) names.at(key)={};
    }
    std::map<Word,std::string_view> labels;
    std::size_t count=0;
    for (auto pos=raw.find('\3',12);pos!=raw.npos && pos+22<=raw.size();pos=raw.find('\3',pos+1)) {
        const auto tag=read_word(raw,pos+2);
        for (auto [type,wanted]:feature_tags) {
            if (tag!=wanted || raw.substr(pos-12,8)!=raw.substr(pos+6,8)) continue;
            const auto it=names.find({read_word(raw,pos-12),read_word(raw,pos-8)});
            if (it==names.end()) continue;
            diag.maximum("type_candidates",++count,43,"Extra candidate for the measured group.");
            const auto [bound,inserted]=labels.emplace(type,it->second);
            diag.check(!it->second.empty() && (inserted || bound->second==it->second),
                       "type_ambiguous",type,1,"More than one declaration or label fits this type.");
        }
    }
    diag.expect("type_inventory",count,43,"Need the full measured set or an explicit type table.");
    std::stringstream table;
    for (auto [code,name]:labels) table << code << '\t' << name << '\n';
    Level result=level;
    bind_feature_types(result,table);
    return result;
}

inline std::vector<StaticState> read_local_flags(std::string_view raw,const Level& level,
                                                 SavedGroup group) {
    const detail::Diagnostic diag{8,"world"};
    std::vector<StaticState> result;
    std::set<Word> ids;
    const bool animated=group==SavedGroup::animated;
    auto supported_tag=[](Word tag,bool feature) {
        if (feature) return tag==0x7f7 || tag==0x7f8 || tag==0x7f9;
        // Only tags isolated by the two opposite building controls.
        constexpr Word observed[]={0x95e,0x968,0x969,0x96b,0x96e,0x96f,0x971,0x972,
            0x982,0x988,0x989,0x98b,0x98c,0x991,0x9b8,0x9ba,0x9bc,0x9c2,0x9c3};
        return std::find(std::begin(observed),std::end(observed),tag)!=std::end(observed);
    };
    auto read=[&](float x,float z,Word row,Word subtype=0) {
        diag.maximum("local_rows",result.size()+1,subtype?43:animated?5:25,"Too many declarations for this group.");
        std::string key;
        for (const float v:{x,z}) {
            const Word fixed=static_cast<Word>(v/10.f*65536.f);
            for (Word s=0;s<32;s+=8) key.push_back(static_cast<char>(fixed>>s));
        }
        Word found=0;
        for (auto at=raw.find(key);at!=raw.npos;at=raw.find(key,at+1)) {
            if (at+26>raw.size() || raw.substr(at+18,8)!=key || raw[at+12]!=3) continue;
            const auto tag=read_word(raw,at+14);
            if (animated && tag==0x7bd) continue;
            const auto flags=static_cast<unsigned char>(raw[at+13]);
            const bool type_matches=subtype ? std::find(feature_tags.begin(),feature_tags.end(),
                std::pair{subtype,tag})!=feature_tags.end() : supported_tag(tag,animated);
            const bool indexed=subtype==43 || subtype==44;
            diag.check(at+34<=raw.size() && type_matches && (flags&0xbe)==0x80 &&
                       std::isfinite(std::bit_cast<float>(read_word(raw,at+8))) &&
                       std::isfinite(std::bit_cast<float>(read_word(raw,at+26))) &&
                       ((!animated && !subtype) || indexed || read_word(raw,at+8)==read_word(raw,at+26)),
                       "local_record",row,1,"Unknown or truncated paired world record.");
            const Word id=read_word(raw,at+30);
            diag.check(!found && id && ids.insert(id).second,"local_identity",row,1,
                       "Repeated position, duplicate ID or missing identity.");
            found=id;
            Word secondary=0;
            if (subtype==89) {
                // Both copies of the switch moved together across independent
                // settings. Refuse to choose between conflicting bits.
                diag.check(at>=4 && at+80<=raw.size(),"radius_span",row,1,"Incomplete paired switches.");
                const Word first=read_word(raw,at-4),second=read_word(raw,at+76);
                diag.check((first&~0x08000000u)==0 && second==(first|0xa0000000u),
                           "radius_pair",row,1,"Inconsistent switch copies.");
                secondary=first>>24;
            } else if (indexed) {
                // Only the first Y component followed the measured writes.
                // The second stayed at positive zero, even after restart.
                secondary=read_word(raw,at+8);
                diag.check(read_word(raw,at+26)==0 && (!secondary || secondary==std::bit_cast<Word>(-2.f) ||
                           secondary==std::bit_cast<Word>(-8.f)),"array_offset",row,1,
                           "Unverified pair of vertical offsets.");
            }
            result.push_back({subtype?subtype:animated?3u:2u,row,flags&64u,secondary});
        }
        diag.check(found!=0,"local_coordinates",row,1,"No matching object record.");
    };
    if (group==SavedGroup::feature) {
        for (std::size_t i=0;i<level.features.size();++i) {
            const auto& item=level.features[i];
            if (item.subtype) read(item.x,item.z,static_cast<Word>(i+1),item.subtype);
        }
    } else if (animated) {
        for (std::size_t i=0;i<level.features.size();++i) {
            const auto& item=level.features[i];
            if (!item.animated) continue;
            diag.check(item.unit_scale,"animated_scale",i+1,1000,"Unverified feature scale.");
            read(item.x,item.z,static_cast<Word>(i+1));
        }
    } else {
        for (std::size_t i=0;i<level.abodes.size();++i) {
            const auto& item=level.abodes[i];
            if (item.x<20 || item.z<20 || item.x>4076 || item.z>4076) continue;
            if (std::any_of(level.abodes.begin(),level.abodes.end(),[&](const auto& other) {
                    return &item!=&other && std::hypot(other.x-item.x,other.z-item.z)<=20;
                })) continue;
            read(item.x,item.z,static_cast<Word>(i+1));
        }
    }
    diag.check(!result.empty(),"local_group",0,1,"No supported declarations.");
    return result;
}

using CellKeys=std::vector<std::array<Word,2>>;
struct Placement105 {
    std::vector<Word> ids,indices;
    bool read_switches=false,read_settings=false,read_property8=false,read_shared=false;
    std::vector<Word> switches,subtypes,leash_enabled,property8,variants,alignment;
};

// Tag 254 for measured CI 8/59 placements at zero angle and unit scale.
// The caller supplies cell keys, never transient script handles.
inline std::vector<std::array<Word,4>> scaled_placements(std::string_view raw,const CellKeys& keys) {
    const detail::Diagnostic diag{8,"world"};
    std::set<Word> ids;
    std::vector<std::array<Word,4>> rows;
    for (const auto& pair:keys) {
        std::string key;
        for (auto v:pair) for (Word shift=0;shift<32;shift+=8) key.push_back(static_cast<char>(v>>shift));
        Word id=0,flags=0;
        for (auto at=raw.find(key);at!=raw.npos;at=raw.find(key,at+1)) {
            if (at<17 || read_word(raw,at-17)!=254) continue;
            diag.check(at+63<=raw.size() && raw[at+12]==1 && read_word(raw,at+14)==0x783 &&
                       !read_word(raw,at+8) && !read_word(raw,at+26) && raw.substr(at+18,8)==key,
                       "scaled_layout",at,"paired_cell","Truncated or inconsistent placement.");
            flags=static_cast<unsigned char>(raw[at+13]);
            diag.check((flags==128 || flags==240) && read_word(raw,at+34)==std::bit_cast<Word>(1.f) &&
                       read_word(raw,at+38)==std::bit_cast<Word>(1.f) && !read_word(raw,at+42) &&
                       !read_word(raw,at+46) && read_word(raw,at+50)==1 && read_word(raw,at+59),
                       "scaled_variant",at,"measured_record","Unknown scale, setting or layout.");
            diag.check(!id && read_word(raw,at+30),"scaled_identity",at,"unique","Ambiguous placement.");
            id=read_word(raw,at+30);
        }
        diag.check(id && ids.insert(id).second,"scaled_record",rows.size()+1,
                   "unique","Missing or repeated placement.");
        rows.push_back({id,pair[0],pair[1],flags});
    }
    return rows;
}

// A caller supplies the fixed X/Z pairs from the scene probe, never host IDs.
inline CellKeys read_cell_keys(std::istream& source, Word limit=11) {
    const detail::Diagnostic diag{8,"read"};
    CellKeys keys;
    std::string line;
    auto parse=[&] {
        diag.maximum("placement_count",keys.size()+1,limit,"Unmeasured number of object placements.");
        if (line.ends_with('\r')) line.pop_back();
        std::array<Word,2> key{};
        const auto end=line.data()+line.size();
        const auto x=std::from_chars(line.data(),end,key[0]);
        diag.check(x.ec==std::errc{} && x.ptr!=end && *x.ptr=='\t',
                   "placement_x",keys.size()+1,"unsigned_tab_unsigned","Malformed placement key.");
        const auto z=std::from_chars(x.ptr+1,end,key[1]);
        diag.check(z.ec==std::errc{} && z.ptr==end,"placement_z",keys.size()+1,
                   "unsigned_tab_unsigned","Malformed placement key.");
        for (auto v:key) diag.maximum("placement_cell",v,26843546,"Coordinate exceeds the measured domain.");
        diag.check(std::find(keys.begin(),keys.end(),key)==keys.end(),
                   "placement_duplicate",keys.size()+1,"unique","Duplicate placement key.");
        keys.push_back(key);
        line.clear();
    };
    for (char ch;source.get(ch);) {
        if (ch=='\n') parse();
        else {
            diag.maximum("placement_line",line.size()+1,32,"Placement line too long.");
            line+=ch;
        }
    }
    if (!line.empty()) parse();
    diag.check(!keys.empty() && source.eof() && !source.bad(),"placement_stream",0,1,"Missing or incomplete keys.");
    return keys;
}

// Opt-in observation for the single subtype 8 record in the transfer
// controls. The third pair can still match the creation cell after the
// first two have moved. Keep the stationary three-copy reader strict.
inline std::array<Word,3> transfer_cells(std::string_view raw,const std::array<Word,2>& initial) {
    const detail::Diagnostic diag{8,"world"};
    std::string key;
    for (auto v:initial)
        for (Word shift=0;shift<32;shift+=8) key.push_back(static_cast<char>(v>>shift));
    std::array<Word,3> result{};
    for (auto pos=raw.find(key,700);pos!=raw.npos;pos=raw.find(key,pos+1)) {
        const auto at=pos-683;
        if (read_word(raw,at-17)!=105 || read_word(raw,at+14)!=0xa3cu) continue;
        diag.check(pos+12<=raw.size() && read_word(raw,at-4)==0x40000000u &&
                   raw[at+12]==1 && !raw[at+13] && !read_word(raw,at+154) &&
                   read_word(raw,at+158)==50 && !read_word(raw,at+162) &&
                   read_word(raw,at+166)==0xff00u && !read_word(raw,pos+8),
                   "transfer_record",pos,"single_subtype8","Unexpected tag 105 transfer layout.");
        const auto id=read_word(raw,at+30);
        diag.check(id && !result[0],"transfer_identity",id,"unique_nonzero","Missing or repeated transfer.");
        diag.check(raw.substr(at,8)==raw.substr(at+18,8) && !read_word(raw,at+8) && !read_word(raw,at+26),
                   "transfer_copies",id,"paired_cells","Inconsistent coordinate copies.");
        result={id,read_word(raw,at),read_word(raw,at+4)};
        for (auto v:{result[1],result[2]})
            diag.maximum("transfer_cell",v,26843546,"Transfer outside measured bounds.");
    }
    diag.check(result[0]!=0,"transfer_missing",0,1,"No matching initial cell.");
    return result;
}

inline void verify_placements(std::string_view raw,const CellKeys& keys,
                              Placement105* placement105_ids=nullptr) {
    const detail::Diagnostic diag{8,"world"};
    std::set<Word> ids;
    Word row=0;
    for (const auto& pair:keys) {
        ++row;
        std::string key;
        for (auto v:pair) for (Word shift=0;shift<32;shift+=8) key.push_back(static_cast<char>(v>>shift));
        Word found=0;
        for (auto at=raw.find(key);at!=raw.npos;at=raw.find(key,at+1)) {
            if (at+26>raw.size() || raw.substr(at+18,8)!=key) continue;
            const Word layout=read_word(raw,at+14);
            // Only these three codes were paired with a subtype in both
            // command order and the matching indexed companion file.
            const Word subtype=layout==0xa3cu ? 8u : layout==0xa38u ? 12u : layout==0xa34u ? 16u : 0u;
            const auto variant=static_cast<unsigned char>(raw[at+13]);
            const bool shared=placement105_ids && placement105_ids->read_shared;
            diag.check(at+34<=raw.size() && raw[at+12]==1 &&
                       (variant==(placement105_ids?0:128) || (shared && variant==6)) &&
                       (placement105_ids ? subtype!=0 : layout==0x7b7u) &&
                       !read_word(raw,at+8) && !read_word(raw,at+26),
                       "placement_record",row,1,"Unsupported placement record.");
            // The measured tag 105 record includes one further copy. Never
            // search forward for a replacement in another object's payload.
            if (placement105_ids) {
                diag.check(at>=17 && at+158<=raw.size() && read_word(raw,at-17)==105,
                           "placement_third_copy",row,1,"Missing tag or truncated record.");
                const Word count=read_word(raw,at+154);
                diag.maximum("placement_extra_pairs",count,1,"Unmeasured record extension.");
                const auto base=at+8*count;
                diag.check(base+695<=raw.size() && (!count || read_word(raw,at+158)==6) &&
                           read_word(raw,base+158)==50 && !read_word(raw,base+162) &&
                           raw.substr(base+683,8)==key && !read_word(raw,base+691),
                           "placement_third_copy",row,1,"Incomplete or inconsistent tag 105 position.");
                const Word slot=read_word(raw,base+166);
                auto& indices=placement105_ids->indices;
                diag.check(slot>=0xff00 && slot<=0xff04 &&
                           std::find(indices.begin(),indices.end(),slot-0xff00)==indices.end(),
                           "placement_index",row,"unique_0_to_4","Unknown or repeated record index.");
                indices.push_back(slot-0xff00);
                if (shared) {
                    // Matched two-record worlds differ by a 56-byte extension
                    // on the second companion. Its trailing word is opaque.
                    const bool retained=variant==6;
                    diag.check(keys.size()==2 && !count &&
                               (retained ? slot==0xff01 && (subtype==8 || subtype==16) :
                                           slot==0xff00 && subtype==12),
                               "placement_shared_pair",row,"12_then_8_or_16","Different companion pair.");
                    if (retained) {
                        diag.check(at+803<=raw.size() && read_word(raw,at+747)==1 &&
                                   read_word(raw,at+771)==1 && read_word(raw,at+791)==0xffffffffu,
                                   "placement_shared_tail",row,"variant_6","Incomplete companion extension.");
                    }
                    placement105_ids->variants.push_back(variant);
                }
                if (placement105_ids->read_property8) {
                    diag.check(!count && base+723<=raw.size(),"placement_scalar_extent",row,
                               "unextended_105","Missing or unsupported property copy.");
                    const auto bits=read_word(raw,at+38);
                    diag.check(std::isfinite(std::bit_cast<float>(bits)) &&
                               bits==read_word(raw,base+719),"placement_scalar_copy",row,
                               "equal_finite","Inconsistent property copies.");
                    placement105_ids->property8.push_back(bits);
                }
                if (placement105_ids->read_switches) {
                    const Word flags=read_word(raw,at-4);
                    const bool with_alignment=shared && flags==0xc0000000u;
                    if (with_alignment) {
                        diag.check(base+731<=raw.size() && (subtype==12 || subtype==16) &&
                                   read_word(raw,base+695)==std::bit_cast<Word>(1.f) &&
                                   !read_word(raw,base+699) && !read_word(raw,base+703) &&
                                   !read_word(raw,base+707) && read_word(raw,base+711)==1 &&
                                   read_word(raw,base+727)==std::bit_cast<Word>(1.f) &&
                                   read_word(raw,at+38)==read_word(raw,base+719) &&
                                   read_word(raw,base+719)==std::bit_cast<Word>(subtype==16 ? .25f : .2f),
                                   "placement_alignment_layout",row,"shared_12_16","Invalid shared settings.");
                        const Word bits=read_word(raw,base+723);
                        diag.check(!bits || (subtype==16 && PlacedAlignment::measured_write(bits)),
                                   "placement_alignment",row,"measured","Unknown alignment value.");
                        placement105_ids->alignment.push_back(bits);
                        placement105_ids->property8.push_back(read_word(raw,base+719));
                    }
                    diag.check(flags==0x40000000u || flags==0x48000000u || with_alignment ||
                               (placement105_ids->read_settings && flags==0xc0000000u),
                               "placement_switch",row,"known_flags","Unknown tag 105 switch layout.");
                    placement105_ids->switches.push_back((flags & 0x08000000u)==0);
                    if (placement105_ids->read_settings)
                        placement105_ids->leash_enabled.push_back((flags & 0x80000000u)==0);
                    placement105_ids->subtypes.push_back(subtype);
                }
            }
            const Word id=read_word(raw,at+30);
            diag.check(!found && id && ids.insert(id).second,"placement_identity",row,"unique",
                       "Ambiguous coordinate or repeated saved identity.");
            found=id;
        }
        diag.check(found!=0,"placement_missing",row,1,"No matching paired coordinate.");
        if (placement105_ids) placement105_ids->ids.push_back(found);
    }
    if (placement105_ids && !placement105_ids->alignment.empty())
        diag.expect("placement_alignment_pair",placement105_ids->alignment.size(),2,
                    "Both placements need matching settings.");
}

// Read only the measured fields. Cross-check level, version, complete
// record count and stable IDs. Do not follow a path or a pointer in a save.
struct SavedDrawState {
    Word state, ticks, session_ticks;
};

inline SavedDrawState read_draw_state(std::string_view raw) {
    // Both the offset and the neighbouring identity numbers change between
    // slots. Match the reserved fields and two following record identities.
    const detail::Diagnostic diag{8,"world"};
    std::optional<SavedDrawState> result;
    for (std::size_t i=68;i+131<=raw.size();++i) {
        if (raw[i+28]!=45 || read_word(raw,i+28)!=45 || read_word(raw,i+24)!=0 ||
            read_word(raw,i-60)!=0xffffffffu) continue;
        const Word prior=read_word(raw,i-68);
        if (!prior || prior>0xfffffffc || read_word(raw,i+47)!=prior+2 ||
            read_word(raw,i+127)!=prior+3 ||
            raw.substr(i-56,56).find_first_not_of('\0')!=std::string_view::npos) continue;
        diag.check(!result,"draw_record",2,"unique","Ambiguous simulation clock.");
        const Word total=read_word(raw,i+8), session=read_word(raw,i+12);
        diag.check(session && session<=total && total<0xffffffffu,"draw_ticks",session,
                   "positive_within_total","Inconsistent simulation clocks.");
        result=SavedDrawState{read_word(raw,i),total,session};
    }
    diag.check(result.has_value(),"draw_record",0,"unique","Missing simulation clock.");
    return *result;
}

struct CheckedWorld {
    std::string bytes;
    std::size_t offset;
    Desires desires;
    std::string_view body() const & { return std::string_view(bytes).substr(offset); }
    std::string_view body() const && = delete;
};

inline CheckedWorld checked_world(std::istream& source, Word version, const Level& level) {
    const detail::Diagnostic diag{version,"world"};
    constexpr std::size_t budget=16u<<20;
    diag.check(source.good(),"world_file",0,1,"Cannot read the world input.");
    std::string raw(budget+1,'\0');
    source.read(raw.data(),static_cast<std::streamsize>(raw.size()));
    raw.resize(static_cast<std::size_t>(source.gcount()));
    diag.maximum("world_bytes",raw.size(),budget,"World read budget exceeded.");
    diag.check(source.eof() && raw.size()>=4 && read_word(raw,0)==0,
               "world_stream",0,1,"Missing or unrecognized header.");
    std::size_t pos=4;
    auto match=[&](std::string_view expected) {
        const auto size=read_word(raw,pos);
        pos+=4;
        diag.check(size==expected.size()+1 && size<=raw.size()-pos && !raw[pos+size-1],
                   "world_field",size,expected.size()+1,"Wrong edition or invalid world string.");
        for (char ch:expected) {
            char actual=raw[pos++];
            if (actual>='a' && actual<='z') actual=static_cast<char>(actual-'a'+'A');
            diag.check(actual==ch,"world_header",0,1,"Wrong world revision or map.");
        }
        ++pos;
    };
    match(version==7 ? "$REVISION: 183 $" : "$REVISION: 199 $");
    match(version==7 ? R"(.\DATA\LANDSCAPE\LAND1.LND)" : R"(.\DATA\LANDSCAPE\CREATUREISLES\ISLE01.LND)");

    // Both editions store horizontal coordinates as fixed units. Observed
    // level-to-save rounding differs by up to two units. Reject ambiguity.
    std::set<Word> locations,ids;
    for (auto town:level.towns) ids.insert(town.id);
    std::size_t candidates=0;
    for (auto i=pos+14;i+4<=raw.size();++i) {
        if (static_cast<unsigned char>(raw[i])!=(version==7?0x21:0x6d)
            || read_word(raw,i)!=(version==7?0x821u:0x86du)) continue;
        diag.maximum("location_candidates",++candidates,4096,"Coordinate search budget exceeded.");
        auto close=[](Word saved,float value) {
            auto units=static_cast<Word>(value*(65536.0f/10.0f));
            return std::max(saved,units)-std::min(saved,units)<=2;
        };
        bool found=false;
        for (auto town:level.towns) {
            if (!close(read_word(raw,i-14),town.x) || !close(read_word(raw,i-10),town.z)) continue;
            diag.check(!found && locations.insert(town.id).second,"town_location",town.id,
                       "unique","Ambiguous saved town location.");
            found=true;
        }
    }
    diag.expect("town_locations",locations.size(),ids.size(),"Missing saved town locations.");
    Desires result;
    constexpr std::array<unsigned,16> fields{
        0,72,144,216,288,372,444,516,588,660,868,1076,1148,1220,1292,1364
    };
    for (auto i=pos;i+1476<=raw.size();++i) {
        if (raw[i]!=17 || !std::all_of(fields.begin(),fields.end(),
              [&](unsigned offset){ return read_word(raw,i+offset)==17; })) continue;
        const auto id=read_word(raw,i+1460);
        diag.check(ids.contains(id) && !result.contains({id,6}) && read_word(raw,i+1472)==0,
                   "town_record",id,"unique_level_id","Ambiguous or unsupported town table.");
        for (Word slot:{5u,6u,8u}) {
            const Word boost=read_word(raw,i+216+4+slot*4), base=read_word(raw,i+372+4+slot*4);
            const auto value=std::bit_cast<float>(base);
            diag.check(std::isfinite(value) && value>=0.f && value<=1.25f &&
                       std::abs(std::bit_cast<float>(boost))<=1.f, "town_value",id,"observed_range",
                       "Unverified desire or boost.");
            result.emplace(std::pair{id,slot},Desire{base,boost});
        }
    }
    diag.expect("town_tables",result.size()/3,ids.size(),"Incomplete town table set.");
    return {std::move(raw),pos,std::move(result)};
}

// Type 116 also occurs in the static scenery. Only the flagged form below
// was observed for scripted declarations. The ID is a save ID, not a CHL
// handle. The two close-time coordinates must agree before exposing either.
struct FeatureCell {
    Word x,z,angle,setting,reference_bits;
};
inline std::map<Word,FeatureCell> read_feature_cells(const CheckedWorld& world,bool spawned=false) {
    const detail::Diagnostic diag{8,"world"};
    std::map<Word,FeatureCell> cells;
    std::set<Word> refs;
    const auto raw=world.body();
    constexpr std::string_view flag("\0\0\0\x40",4);
    for (auto off=raw.find(flag);off!=raw.npos;off=raw.find(flag,off+1)) {
        const auto at=off+4;
        if (at<21 || read_word(raw,at-17)!=(spawned?117u:116u)) continue;
        diag.check(raw.size()-at>=67,"feature_extent",at,"complete","Truncated CI feature.");
        auto word=[&](unsigned i){return read_word(raw,at+i);};
        const Word ref=read_word(raw,at-21),id=word(30),x=word(0),z=word(4);
        diag.maximum("feature_count",cells.size()+1,4096,"CI feature budget exceeded.");
        diag.check(raw[at+12]==3 && !word(8) && word(34)==0x3f800000 && word(38)==0x3f800000 &&
                   !word(46) && !word(50) && raw[at+54]==8 &&
                   word(55)==0x3f800000 && !word(59) && !word(63),
                   "feature_layout",at,"known_layout","Unknown CI feature layout.");
        diag.check(raw.substr(at,12)==raw.substr(at+18,12),"feature_pair",at,"matching_coordinates",
                   "Inconsistent CI feature coordinates.");
        const auto sx=std::bit_cast<std::int32_t>(x);
        diag.check(sx>=-26843546 && sx<=26843546 && z<=26843546,"feature_bounds",at,"known_range",
                   "CI feature outside the tested domain.");
        const auto angle=std::bit_cast<float>(word(42));
        constexpr float radians=std::numbers::pi_v<float>/180.f;
        diag.check(!word(42) || ((word(13)==0x81680 || word(13)==0x81681) && sx>=0 &&
                   angle>=38.5f*radians && angle<=125.f*radians),
                   "feature_angle",at,"radians","Unknown rotation or scripted feature layout.");
        const auto mask=static_cast<unsigned char>(raw[at+13]);
        if (spawned)
            diag.check(raw.size()-at>=95 && word(14)==2025 &&
                       (mask==0x80 || mask==0xc0 || mask==0x86 || mask==0xc6) &&
                       sx>=0 && !word(42) && word(67)==3 && !word(71) && !word(75) && !word(79) &&
                       !word(83) && !word(87) && !word(91),"spawn_layout",at,"scripted_117",
                       "Unknown scripted tag 117 record.");
        const FeatureCell cell{x,z,word(42),(mask>>6)&1u,mask&6u};
        diag.check(ref && refs.insert(ref).second && id && cells.emplace(id,cell).second,
                   "feature_id",at,"unique","Missing or repeated CI feature identity.");
    }
    diag.check(!cells.empty(),"feature_count",0,1,"Missing scripted CI feature.");
    return cells;
}

// The assigned player record has a different owner byte and index from
// the scripted placements. Its trailing coordinates are not a third copy.
struct AssignedLocation { Word saved_id,x,z; bool leash_enabled; Word state_byte,spell_immunity; };

inline AssignedLocation read_assigned_location(std::istream& source, Word version,const Level& level,
                                               AssignedLocation* relative=nullptr,
                                               RelativeValues* values=nullptr,
                                               RelativeAction* action=nullptr) {
    const detail::Diagnostic diag{version,"world"};
    diag.expect("assigned_version",version,8,"Expansion profile required.");
    const auto world=checked_world(source,version,level);
    const auto raw=world.body();
    std::optional<AssignedLocation> result,second;
    constexpr std::string_view tag("\x69\0\0\0",4);
    for (auto off=raw.find(tag);off!=raw.npos;off=raw.find(tag,off+1)) {
        const auto at=off+17;
        if (at+14>raw.size()) continue;
        // After a complete reopen the player's byte can be zero. Only
        // accept the measured role and class in the paired layout.
        if (raw[at+12]!=1 && !(relative && raw[at+12]==0 && raw[at+13]==2 &&
                              at+18<=raw.size() && read_word(raw,at+14)==0xa44)) continue;
        const bool child=relative && raw[at+13]==6;
        if (!child && raw[at+13]!=2) continue;
        auto& current=child?second:result;
        diag.check(!current,"assigned_record",2,"unique","Multiple records of the requested role.");
        // The first entry may have one extra pair, or none even when a
        // second entry exists. Read its own count before locating the table.
        // The second entry still requires slot 1 and the third coordinate pair.
        const auto extra=relative && !child && at+158<=raw.size() &&
                         read_word(raw,at+154)==1 ? 8u : 0u;
        const auto table=at+extra;
        const Word code=child?0xa43u:0xa44u;
        const Word flags=read_word(raw,at-4);
        diag.check(table+170<=raw.size() && (flags==0x40000000u || (child && flags==0xc0000000u)) &&
                   read_word(raw,at+14)==code && read_word(raw,at+154)==extra/8 &&
                   (!extra || (read_word(raw,at+158)==6 && read_word(raw,at+162))) &&
                   read_word(raw,table+158)==50 && !read_word(raw,table+162) &&
                   read_word(raw,table+166)==(child?0x101u:0u),
                   "assigned_layout",off,"known_layout","Unknown or truncated assigned record.");
        if (child)
            diag.check(at+695<=raw.size() && raw.substr(at,12)==raw.substr(at+683,12),
                       "relative_position",off,"matching","Missing or inconsistent third coordinate pair.");
        if (child && values) {
            diag.check(at+731<=raw.size() && read_word(raw,at+695)==std::bit_cast<Word>(1.f) &&
                       !read_word(raw,at+699) && !read_word(raw,at+703) && !read_word(raw,at+707) &&
                       read_word(raw,at+711)==1 && read_word(raw,at+727)==std::bit_cast<Word>(1.f),
                       "relative_layout",off,"known_layout","Unknown or truncated relative values.");
            *values={read_word(raw,at+715),read_word(raw,at+723),read_word(raw,at+719)};
            values->validate(diag);
        }
        if (child && action) {
            diag.check(at+771<=raw.size() && read_word(raw,at+747)==1,
                       "relative_action_layout",off,"known_layout","Truncated or missing action anchor.");
            const auto tag=read_word(raw,at+751);
            if (!tag) {
                for (auto k:{755,759,763,767})
                    diag.expect("relative_action_empty",read_word(raw,at+k),0,"Nonempty action data.");
                *action={};
            } else {
                diag.expect("relative_action_tag",tag,24,"Unmeasured action layout.");
                diag.expect("relative_action_code",read_word(raw,at+755),189,"Unmeasured action.");
                diag.check(at+798<=raw.size() && !read_word(raw,at+759) && read_word(raw,at+763) &&
                           read_word(raw,at+767)==124 && !read_word(raw,at+771) && !read_word(raw,at+779) &&
                           raw[at+783]==0x40 && !raw[at+796] && raw[at+797]==6,
                           "relative_action_marker",off,"known_layout","Missing or truncated marker.");
                const RelativeAction row{189,read_word(raw,at+784),read_word(raw,at+788),read_word(raw,at+792)};
                for (const auto v:{row.x,row.z})
                    diag.maximum("relative_action_cell",v,26843546,"Marker cell outside measured bounds.");
                diag.check(std::isfinite(std::bit_cast<float>(row.height_offset)),
                           "relative_action_height",row.height_offset,"finite","Nonfinite marker height.");
                *action=row;
            }
        }
        const Word x=read_word(raw,at),z=read_word(raw,at+4),id=read_word(raw,at+30);
        diag.check(id && !read_word(raw,at+8) && raw.substr(at,12)==raw.substr(at+18,12),
                   "assigned_pair",off,"matching_coordinates","Invalid assigned ID or inconsistent coordinates.");
        diag.maximum("assigned_x",x,26843546,"Assigned X outside the observed domain.");
        diag.maximum("assigned_z",z,26843546,"Assigned Z outside the observed domain.");
        const auto immune=child ? read_word(raw,at+127) : 0u;
        if (child && values)
            diag.check(immune==0 || immune==8,"relative_immunity",immune,"0,8","Unknown immunity field.");
        current=AssignedLocation{id,x,z,flags==0x40000000u,static_cast<Word>(raw[at+12]),(immune>>3)&1};
    }
    diag.check(result.has_value(),"assigned_record",0,1,"Missing assigned record.");
    if (relative) {
        diag.check(second && second->saved_id!=result->saved_id,
                   "relative_record",second?second->saved_id:0,"distinct","Missing or reused relative ID.");
        *relative=*second;
    }
    return *result;
}

// Optional inventory for the six typed radius queries. Verify the
// seventh declaration as a negative control. It has a different scale.
// Do not change the existing 43-row inspector or trust a label alone.
inline std::set<Word> unit_pier_rows(std::string_view raw,const Level& level) {
    using Key=std::pair<Word,Word>;
    std::map<Key,Word> keys;
    for (std::size_t i=0;i<level.features.size();++i) {
        const auto& item=level.features[i];
        const Key key{static_cast<Word>(item.x/10.f*65536.f),static_cast<Word>(item.z/10.f*65536.f)};
        if (!keys.emplace(key,static_cast<Word>(i+1)).second) keys[key]=0;
    }
    std::set<Word> rows,unit,ids;
    std::string_view name;
    for (auto pos=raw.find('\3',12);pos!=raw.npos && pos+22<=raw.size();pos=raw.find('\3',pos+1)) {
        const auto at=pos-12;
        if (read_word(raw,pos+2)!=0x813 || raw.substr(at,8)!=raw.substr(at+18,8)) continue;
        const auto it=keys.find({read_word(raw,at),read_word(raw,at+4)});
        if (it==keys.end() || !it->second || !rows.insert(it->second).second || rows.size()>7) return {};
        const auto& item=level.features[it->second-1];
        const auto flags=static_cast<unsigned char>(raw[at+13]);
        if (item.animated || !item.zero_offset || (!name.empty() && item.name!=name) ||
            at<21 || at+46>raw.size() || !read_word(raw,at-21) || read_word(raw,at-17)!=116 ||
            read_word(raw,at-4) || (flags&0xfe)!=0x80 || read_word(raw,at+8) || read_word(raw,at+26) ||
            !read_word(raw,at+30) || !ids.insert(read_word(raw,at+30)).second ||
            read_word(raw,at+34)!=std::bit_cast<Word>(1.f) ||
            read_word(raw,at+42)!=std::bit_cast<Word>(item.rotation) ||
            read_word(raw,at+38)!=std::bit_cast<Word>(item.scale)) return {};
        name=item.name;
        if (item.scale==1.f) unit.insert(it->second);
        else if (item.scale!=699.f*.001f) return {};
    }
    if (rows.size()!=7 || unit.size()!=6 || std::count_if(level.features.begin(),level.features.end(),
        [&](const auto& item){return !item.animated && item.name==name;})!=7) return {};
    return unit;
}

inline Desires read_desires(std::istream& source, Word version, const Level& level,
                            SceneFields* scene=nullptr, bool require_mobile=true,
                            std::vector<StaticState>* statics=nullptr,
                            SavedGroup group=SavedGroup::mobile,const CellKeys* placements=nullptr,
                            Placement105* placement105_ids=nullptr,
                            std::vector<FlowerRecord>* flowers=nullptr,
                            std::vector<HighlightRecord>* highlights=nullptr,
                            std::set<Word>* piers=nullptr,CiBuildings* buildings=nullptr) {
    const detail::Diagnostic diag{version,"world"};
    auto [raw,pos,result]=checked_world(source,version,level);
    if (highlights) {
        diag.expect("highlight_version",version,8,"Expansion profile required.");
        *highlights=read_highlight_records(std::string_view(raw).substr(pos));
    }
    if (flowers) {
        diag.expect("flower_version",version,8,"Expansion profile required.");
        *flowers=read_flower_records(std::string_view(raw).substr(pos));
    }
    if (placements) {
        diag.expect("placement_version",version,8,"Expansion profile required.");
        verify_placements(std::string_view(raw).substr(pos),*placements,placement105_ids);
    }
    if (statics) {
        diag.expect("static_version",version,8,"Expansion profile required.");
        const auto body=std::string_view(raw).substr(pos);
        if (group==SavedGroup::identify) {
            *statics=read_local_flags(body,identify_features(body,level),SavedGroup::feature);
            diag.expect("type_rows",statics->size(),43,"Incomplete declaration inventory.");
            if (piers) *piers=unit_pier_rows(body,level);
            if (buildings) buildings->identify(body);
        } else {
            *statics=group==SavedGroup::mobile ? read_static_flags(body,level) :
                                                read_local_flags(body,level,group);
        }
    }
    if (scene && version==8 && !require_mobile) {
        scene->help=saved_help(std::string_view(raw).substr(pos));
    } else if (scene) {
        diag.expect("mobile_version",version,7,"Interaction restore is only measured for CHL 7.");
        const auto body=std::string_view(raw).substr(pos);
        if (require_mobile) scene->mobile=read_mobile_flags(body,level);
        scene->bookmarks=read_bookmarks(body);
        scene->zone=saved_zone(body);
        scene->day=read_day(body);
        if (!require_mobile) scene->flocks=read_flocks(body);
    }
    return result;
}
} // namespace chl::entry
