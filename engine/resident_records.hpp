#pragma once
#include "world.hpp"
#include <cstdint>
#include <numbers>

namespace chl::entry {

// Only the initial turn, before a step. An input vector is still
// required from a matched no-command control, never from the target save.
inline Word initial_direction(std::int64_t dx,std::int64_t dz) {
    require((dx || dz) && dx>=-53687092 && dx<=53687092 && dz>=-53687092 && dz<=53687092,
            "Invalid CI direction vector.");
    const auto x=std::abs(dx),z=std::abs(dz);
    const auto ratio=256*std::min(x,z)/std::max(x,z);
    const auto step=std::numbers::pi_v<double>/1024.;
    Word sector=static_cast<Word>(std::atan2(double(ratio),256.)/step);
    if (z>x) sector=512-sector;
    if (dx<0) sector=1024-sector;
    if (dz<0) sector=2048-sector;
    return std::bit_cast<Word>(float(sector%2048)*(std::numbers::pi_v<float>/1024.f));
}

inline std::optional<Word> focus_direction(float dx,float dz) {
    if (!(dx || dz)) return {};
    float angle=static_cast<float>(std::atan2(double(dz),double(dx)));
    if (angle<0) angle+=2.f*std::numbers::pi_v<float>;
    return std::bit_cast<Word>(angle);
}

// CI stores the origin, the previous cell and the current cell separately.
// The signed vector may already point into a turn. In that case the
// previous and current cells alone describe the last completed step.
enum class IslandView { movement, steering, relocation, animations };

inline bool measured_clip(Word subtype,Word clip) {
    return (subtype==78 && clip==403) || (subtype==83 && clip==371);
}

struct IslandResident {
    Word id,subtype,origin_x,origin_z,previous_x,previous_z,x,z,elapsed,heading,target_x,target_z;
    std::int32_t dx,dz;
    Word lift=0;
    Word clip=0;
    std::int32_t loop=0;
    bool matches_step() const {
        return std::int64_t(previous_x)+dx==x && std::int64_t(previous_z)+dz==z;
    }
    Word projected_heading(Word x_bits,Word z_bits) const {
        require(!elapsed && subtype==36,"Initial CI resident state required.");
        const auto tx=std::bit_cast<float>(x_bits),tz=std::bit_cast<float>(z_bits);
        require(tx>=0 && tx<=4096 && tz>=0 && tz<=4096,"Invalid focus coordinates.");
        const auto yaw=focus_direction(tx-origin_x*(10.f/65536.f),tz-origin_z*(10.f/65536.f));
        require(yaw.has_value(),"Coincident CI focus.");
        const double a=std::bit_cast<float>(*yaw);
        const double u=double(target_x)-origin_x,v=double(target_z)-origin_z;
        require(std::hypot(u,v)>=80000.,"Short CI destination vector.");
        return initial_direction(std::llround(u*std::cos(a)-v*std::sin(a)),
                                 std::llround(v*std::cos(a)+u*std::sin(a)));
    }
    static Word subtype_for(Word code) {
        switch (code) {
            case 2316: return 36;
            case 2274: return 78;
            case 2269: return 83;
            case 2267: return 85;
            default: return 0;
        }
    }
};

inline std::vector<IslandResident> read_island_residents(const CheckedWorld& world,IslandView view) {
    const bool steering=view==IslandView::steering;
    const bool relocated=view==IslandView::relocation;
    const bool animations=view==IslandView::animations;
    const auto raw=world.body();
    const detail::Diagnostic diag{8,"world"};
    std::vector<IslandResident> result;
    std::set<Word> ids,refs;
    constexpr std::string_view flag("\0\0\0\x40",4);
    for (auto off=raw.find(flag);off!=raw.npos;off=raw.find(flag,off+1)) {
        const auto at=off+4;
        if (at<21 || raw.size()-at<18 || raw[at+12]!=1 || raw[at+13]!=0) continue;
        const Word tag=read_word(raw,at-17);
        const Word subtype=IslandResident::subtype_for(read_word(raw,at+14));
        if ((tag!=6 && tag!=118) || !subtype) continue;
        diag.maximum("island_residents",result.size()+1,4096,"CI resident record budget exceeded.");
        diag.check(raw.size()-at>=72,"island_extent",at,"header","Truncated CI resident header.");
        auto word=[&](unsigned i){return read_word(raw,at+i);};
        const auto ref=read_word(raw,at-21);
        const bool nested=word(64)!=0;
        const unsigned extra=nested?84:0;
        diag.check(raw.size()-at>=291+extra,"island_extent",at,"complete","Truncated CI resident.");
        auto tail=[&](unsigned i){return word(extra+i);};
        diag.check(ref && ref<0xfffffffeu && refs.insert(ref).second &&
                   (!nested || (word(64)==ref+1 && word(68)==116 && refs.insert(ref+1).second)) &&
                   tail(147)==ref+1+nested && tail(151)==261 && refs.insert(tail(147)).second,
                   "island_link",ref,"paired","Unknown or repeated CI resident stream reference.");
        const bool playing=animations && tail(124)==0xc88201;
        diag.check(word(30) && ids.insert(word(30)).second && tail(208)==457 &&
                   (playing ? tail(212)==200 : (tail(124)==0x48201 && tail(212)==4)),
                   "island_form",at,"known_layout","Unknown CI resident state or duplicate saved ID.");
        const auto lift=std::bit_cast<float>(word(8));
        if (relocated) {
            diag.check((subtype==78 || subtype==83) && word(8)==word(26) && word(8)==tail(180) &&
                       (!word(8) || (lift>=8.f && lift<=13.f)),
                       "island_offset",at,"matching","Unverified or inconsistent CI vertical offsets.");
        } else {
            diag.check(!word(8) && !word(26) && !tail(180),
                       "island_form",at,"ground","Unexpected CI vertical offset.");
        }
        IslandResident row{word(30),subtype,tail(172),tail(176),word(18),word(22),word(0),word(4),tail(128),word(42),
                           tail(88),tail(92),std::bit_cast<std::int32_t>(tail(104)),std::bit_cast<std::int32_t>(tail(112))};
        row.lift=word(8);
        if (animations) {
            row.clip=tail(200);
            row.loop=std::bit_cast<std::int32_t>(tail(204));
            const bool known=measured_clip(subtype,row.clip);
            const bool counter=(row.loop==-1 && !row.elapsed) || (row.loop==-2 && row.elapsed<=39);
            diag.check((subtype==78 || subtype==83) &&
                       (playing ? known && counter && !row.origin_x && !row.origin_z : !row.clip && !row.loop),
                       "island_animation",row.id,"paired","Unverified animation or inconsistent CI script state.");
        }
        for (auto cell:{row.x,row.z,row.previous_x,row.previous_z,row.origin_x,row.origin_z})
            diag.maximum("island_cell",cell,26843546,"CI resident outside supported cell range.");
        const auto angle=std::bit_cast<float>(row.heading);
        diag.check(angle>=0 && angle<=6.283186f,"island_heading",row.heading,"radians","Invalid CI heading.");
        if (steering || relocated) {
            diag.maximum("island_target_x",row.target_x,26843546,"Invalid CI destination X.");
            diag.maximum("island_target_z",row.target_z,26843546,"Invalid CI destination Z.");
            // Both velocity components are stored as integers. Permit less
            // than one cell per component plus binary32 angular rounding.
            const double s=std::sin(double(angle)),c=std::cos(double(angle));
            const double cross=std::abs(row.dx*s-row.dz*c);
            diag.check((relocated || row.subtype==36) && row.dx*c+row.dz*s>0 &&
                       cross<=std::abs(s)+std::abs(c)+.001,
                       "island_velocity",row.id,"aligned","Velocity disagrees with saved orientation.");
        }
        if (!row.elapsed) {
            // Before the first step a direction is present, but none of
            // its displacement has been applied to the two position fields.
            diag.check((playing || (row.origin_x==row.x && row.origin_z==row.z)) &&
                       row.previous_x==row.x && row.previous_z==row.z && (animations || row.subtype==36),
                       "island_initial",row.id,"origin","Inconsistent CI resident before first step.");
        } else if (!steering) {
            diag.check(row.matches_step(),"island_step",row.id,"consistent",
                       "CI resident displacement does not match both cells.");
        }
        result.push_back(row);
        off=at+290+extra;
    }
    diag.check(!result.empty(),"island_residents",0,"present","No measured moving CI resident record.");
    return result;
}

// Thin record from the BW 1.20 test world. A stream reference can
// change on Continue. It is checked locally and never used as the object ID.
struct ResidentRecord {
    Word id, subtype, x, z, scale, elapsed, birth;
    Word action;
    bool stationary() const { return action==0xfffffffeu; }
    Word age_at(Word ticks) const {
        return static_cast<Word>((std::int64_t(ticks)-std::bit_cast<std::int32_t>(birth))/1500);
    }
};
inline std::vector<ResidentRecord> read_residents(const CheckedWorld& world) {
    constexpr std::string_view tag("\6\0\0\0",4);
    constexpr std::size_t extent=286; // after the 21 byte prefix, from the first x
    const auto raw=world.body();
    const detail::Diagnostic diag{7,"world"};
    std::set<Word> ids,refs;
    std::vector<ResidentRecord> result;
    std::size_t start=0,previous=0;
    for (;;) {
        const auto at=raw.find(tag,start);
        if (at==raw.npos) break;
        start=at+1;
        if (at+17>raw.size() || raw[at+16]!=64 || read_word(raw,at+4) || read_word(raw,at+12))
            continue;
        diag.check(at>=previous+4 && raw.size()-at-17>=extent,"resident_extent",at,
                   "complete","Truncated or overlapping resident.");
        diag.maximum("resident_count",result.size()+1,4096,"Resident binding budget exceeded.");
        const auto row=raw.substr(at+17,extent);
        const auto ref=read_word(raw,at-4);
        diag.check(ref && ref<0xffffffffu && refs.insert(ref).second && refs.insert(ref+1).second &&
                   read_word(row,122)==ref+1 && read_word(row,126)==261,
                   "resident_link",ref,"paired","Unrecognized resident reference pair.");
        // The sloped control has a nonzero 16-bit field after class 4.
        // Do not extend stationary resume to this form.
        const auto form=read_word(row,99);
        diag.check(row[12]==1 && row[13]==7 &&
                   (form==4 || (form==0x550004 && read_word(row,183)==385)) &&
                   (read_word(row,183)==0xfffffffeu || read_word(row,183)==385) &&
                   read_word(row,238)==1 &&
                   row.substr(242).find_first_not_of('\0')==row.npos,
                   "resident_layout",at,"idle_or_arrived","Unsupported resident layout.");
        diag.check(!read_word(row,8) && row.substr(0,12)==row.substr(18,12),
                   "resident_position",at,"paired_ground","Resident positions differ.");
        const Word info=read_word(row,14);
        const Word type=info==2198 ? 49 : info==2194 ? 53 : info==2195 ? 52 : 0;
        diag.check(type!=0,"resident_info",info,"measured","Unknown resident type.");
        const ResidentRecord item{read_word(row,30),type,read_word(row,0),read_word(row,4),
                                  read_word(row,38),read_word(row,103),read_word(row,113),read_word(row,183)};
        diag.check(item.id && ids.insert(item.id).second,"resident_id",item.id,"unique","Invalid creation ID.");
        for (auto v:{item.x,item.z})
            diag.maximum("resident_cell",v,26843546,"Coordinate exceeds the measured domain.");
        const auto scale=std::bit_cast<float>(item.scale);
        diag.check(scale>=.7f && scale<=1.f && read_word(row,34)==std::bit_cast<Word>(1.f),
                   "resident_scale",item.scale,"measured","Unexpected life or scale.");
        result.push_back(item);
        previous=at+17+extent;
        start=previous;
    }
    return result;
}
} // namespace chl::entry
