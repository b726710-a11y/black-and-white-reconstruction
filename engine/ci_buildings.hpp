#pragma once
#include "exclusion.hpp"
#include <array>
#include <bit>
#include <limits>
#include <ostream>

namespace chl::entry {
// Two special buildings and three already-held abodes. A script number,
// an ordinal in the level, and the identity in a save are distinct.
struct CiBuildings {
    struct Row {
        Word type=0,subtype=0,saved=0,id=0;
        std::array<Word,3> position{};
        bool indestructible=false,fireproof=false,no_burn_damage=false;
    };
    struct Initial {
        Word header,tag,saved,offset,scale,rotation;
    };
    using Key=std::pair<Word,Word>;
    std::map<Key,Initial> records;
    std::array<Row,5> rows{};
    Word owner=0,tick=0,settings=0;
    bool protect=false;

    // Tag 0 and tag 1 in class 274 are the reverse of the script
    // subtypes. Class 127 at the town centre shares its XZ but is a
    // different record, with its own offset and persistent identity.
    void identify(std::string_view raw) {
        records.clear();
        for (auto p=raw.find('\3',33);p!=raw.npos && p+34<=raw.size();p=raw.find('\3',p+1)) {
            const auto at=p-12;
            const auto tag=read_word(raw,at+14);
            if ((tag>1 && tag!=0x969 && tag!=0x96c && tag!=0x967 && tag!=0x971 && tag!=0x972 &&
                 tag!=0x96f && tag!=0x989 && tag!=0x96b && tag!=0x96e) ||
                raw.substr(at,8)!=raw.substr(at+18,8)) continue;
            const auto header=read_word(raw,at-17);
            if (tag<=1 && header!=274) continue;
            const Key key{read_word(raw,at),read_word(raw,at+4)};
            if (records.size()>=256) { records.clear(); return; }
            const auto [it,inserted]=records.emplace(key,Initial{header,tag,read_word(raw,at+30),
                read_word(raw,at+8),read_word(raw,at+38),read_word(raw,at+42)});
            if (!inserted || !read_word(raw,at-21) || read_word(raw,at-4) ||
                static_cast<unsigned char>(raw[at+13])!=0x80 || read_word(raw,at+26) ||
                read_word(raw,at+34)!=std::bit_cast<Word>(1.f)) it->second.saved=0;
        }
    }

    template<class Terrain>
    bool prepare(const Level& level,const Terrain& ground,const std::array<Word,3>& abodes,
                 const std::array<Word,3>& handles,const std::array<Word,3>& first,
                 const std::array<Word,3>& marker,Word task,Word turn,bool write) {
        if (owner || !task || level.isle_buildings.size()!=2) return false;
        std::array<Row,5> selected{};
        std::set<Word> ids;
        auto bind=[&](const auto& item,unsigned i) {
            const Word x=static_cast<Word>(item.x/10.f*65536.f);
            const Word z=static_cast<Word>(item.z/10.f*65536.f);
            if (item.x>=4096 || item.z>=4096) return false;
            const auto it=records.find({x,z});
            if (it==records.end()) return false;
            const auto& r=it->second;
            constexpr Word headers[]={274,128,8,96,274};
            constexpr Word tags[]={0,0x969,0x96c,0x967,1};
            constexpr Word subtypes[]={1,90,87,92,0};
            const auto offset=std::bit_cast<float>(r.offset);
            if (!r.saved || r.header!=headers[i] || r.tag!=tags[i] || !ids.insert(r.saved).second ||
                r.rotation!=std::bit_cast<Word>(item.rotation) || r.scale!=std::bit_cast<Word>(item.scale) ||
                item.scale!=(i==0 ? 759.f*.001f : 1.f) ||
                (i==1 ? !(offset<0 && offset>=-5) : r.offset!=0)) return false;
            auto& row=selected[i];
            row.type=i==0 || i==4 ? 44u : 2u;
            row.subtype=subtypes[i];
            row.saved=r.saved;
            row.position={std::bit_cast<Word>(x*(10.f/65536.f)),
                          std::bit_cast<Word>(ground.height(x,z)+offset),
                          std::bit_cast<Word>(z*(10.f/65536.f))};
            return true;
        };
        for (const auto& item:level.isle_buildings) {
            const auto key=Key{static_cast<Word>(item.x/10.f*65536.f),static_cast<Word>(item.z/10.f*65536.f)};
            const auto it=records.find(key);
            if (it==records.end() || it->second.tag>1 || !bind(item,it->second.tag ? 4 : 0)) return false;
        }
        for (unsigned i=0;i<3;++i) {
            const auto index=abodes[i];
            if (!index || !handles[i] || (i==2)!=(index>level.abodes.size())) return false;
            const auto& list=i==2 ? level.centers : level.abodes;
            const auto n=index-1-(i==2 ? level.abodes.size() : 0);
            if (n>=list.size() || !bind(list[n],i+1)) return false;
            selected[i+1].id=handles[i];
        }
        const auto& stadium=selected[0].position;
        const auto& dojo=selected[4].position;
        auto value=[](Word bits){return std::bit_cast<float>(bits);};
        const auto d=std::hypot(value(first[0])-value(stadium[0]),value(first[2])-value(stadium[2]));
        const auto dy=value(dojo[1])-value(marker[1]);
        // Only the two witnessed interior hits. The second query uses a
        // lower marker, whose height must not replace the building's.
        if (!(d>=5.71f && d<=5.73f && first[1]==stadium[1] && dy>=3.46f && dy<=3.47f &&
              marker[0]==dojo[0] && marker[2]==dojo[2])) return false;
        rows=selected;
        owner=task;
        tick=turn;
        protect=write;
        return true;
    }

    Row* find(Word id) {
        if (id && rows[0].id) for (auto& row:rows) if (row.id==id) return &row;
        return nullptr;
    }
    bool set(Word service,Word id,Word flag,Word task,Word turn) {
        if (!protect || task!=owner || turn!=tick || settings>=10 || !id) return false;
        auto& row=rows[settings/2];
        const bool first=settings%2==0;
        if (row.id!=id || flag!=Word(first) || service!=(first ? 291u : settings==5 ? 314u : 418u))
            return false;
        if (first) row.indestructible=true;
        else if (service==314) row.no_burn_damage=true;
        else row.fireproof=true;
        ++settings;
        return true;
    }
    bool finished() const { return rows[4].id && (!protect || settings==10); }
    void describe(std::ostream& out) const {
        if (!finished()) return;
        const auto precision=out.precision(std::numeric_limits<float>::max_digits10);
        out << ",\"ci_buildings\":[";
        bool comma=false;
        for (const auto& r:rows) {
            out << (comma?",{":"{") << "\"id\":" << r.id << ",\"type\":" << r.type
                << ",\"subtype\":" << r.subtype << ",\"position\":[";
            for (unsigned i=0;i<3;++i) out << (i?",":"") << std::bit_cast<float>(r.position[i]);
            out << "],\"indestructible\":" << (r.indestructible?"true":"false")
                << ",\"fireproof\":" << (r.fireproof?"true":"false")
                << ",\"no_burn_damage\":" << (r.no_burn_damage?"true":"false") << '}';
            comma=true;
        }
        out << ']';
        out.precision(precision);
    }
};
}
