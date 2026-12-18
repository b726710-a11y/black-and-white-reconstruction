#pragma once
#include "ci_buildings.hpp"

namespace chl::entry {
// A group of ten different, already existing abodes. A script tag of
// 5000 is a wildcard. The concrete script subtype comes from the
// declaration paired with the object in the initial world.
struct CiTownLinks {
    struct Row {
        Word handle=0,declaration=0,subtype=0,original=0;
        std::array<Word,3> marker{},position{};
        bool attached=false;
    };
    std::array<Row,10> rows{};
    Word owner=0,tick=0,town=0,town_id=0,count=0;
    bool write=false,control=false;
    bool complete() const { return count==rows.size() && (!write || rows.back().attached); }
    template<class Terrain>
    bool prepare(const Level& level,const CiBuildings& initial,const Terrain& ground,
                 const std::array<std::array<Word,3>,10>& points,Word destination,Word id,
                 Word task,Word turn,bool attach) {
        if (owner || !task || !destination || level.abodes.empty()) return false;
        struct Type { std::string_view name; Word header,tag,subtype; };
        static constexpr Type types[]={
            {"EGYPTIAN_ABODE_C",7,0x971,82},{"EGYPTIAN_ABODE_B",7,0x972,81},
            {"EGYPTIAN_ABODE_E",7,0x96f,84},{"JAPANESE_ABODE_WONDER",128,0x989,58},
            {"EGYPTIAN_ABODE_CRECHE",80,0x96b,88},{"EGYPTIAN_ABODE_F",7,0x96e,85}
        };
        std::set<Word> ids;
        std::array<Row,10> group{};
        for (unsigned i=0;i<points.size();++i) {
            const bool exact=i==3 || i==8;
            const auto x=std::bit_cast<float>(points[i][0]),y=std::bit_cast<float>(points[i][1]);
            const auto z=std::bit_cast<float>(points[i][2]);
            if (!(x>0 && x<4096 && z>0 && z<4096 && y>=0 && y<=96)) return false;
            const auto distance=[&](const auto& a){return std::hypot(double(a.x)-x,double(a.z)-z);};
            // No inference about ties, radius edges, centre records or
            // different subtypes in the same footprint.
            for (const auto& c:level.centers) if (distance(c)<=10.01) return false;
            auto& out=group[i];
            for (std::size_t k=0;k<level.abodes.size();++k) {
                const auto& a=level.abodes[k];
                const auto d=distance(a);
                if (d>10.01) continue;
                if (out.declaration || d>(exact?.001:2.05) || a.x>=4096 || a.z>=4096) return false;
                const Word u=Word(a.x/10.f*65536.f),v=Word(a.z/10.f*65536.f);
                auto found=initial.records.find({u,v});
                if (found==initial.records.end()) return false;
                const auto& rec=found->second;
                const auto kind=std::find_if(std::begin(types),std::end(types),[&](const auto& t){
                    return t.name==a.label && t.tag==rec.tag && t.header==rec.header;
                });
                const auto offset=std::bit_cast<float>(rec.offset);
                if (kind==std::end(types) || (kind->subtype==58)!=exact || !rec.saved ||
                    !ids.insert(rec.saved).second || rec.scale!=std::bit_cast<Word>(a.scale) ||
                    rec.rotation!=std::bit_cast<Word>(a.rotation) || !(offset>=-1 && offset<=0) ||
                    !(a.scale>0 && a.scale<=2)) return false;
                out.declaration=Word(k+1);
                out.subtype=kind->subtype;
                out.original=a.town;
                out.marker=points[i];
                out.position={std::bit_cast<Word>(u*(10.f/65536.f)),
                              std::bit_cast<Word>(ground.height(u,v)+offset),
                              std::bit_cast<Word>(v*(10.f/65536.f))};
            }
            if (!out.declaration || (!exact && out.original!=group[0].original) ||
                (exact && (out.original==group[0].original || (i==8 && out.original!=group[3].original))))
                return false;
        }
        rows=group;
        owner=task;
        tick=turn;
        town=destination;
        town_id=id;
        write=attach;
        return true;
    }
    void describe(std::ostream& out) const {
        if (!complete() || !write) return;
        const auto precision=out.precision(std::numeric_limits<float>::max_digits10);
        out << ",\"linked_abodes\":[";
        for (const auto& r:rows) {
            out << (&r==&rows.front()?"{":",{") << "\"id\":" << r.handle
                << ",\"type\":2,\"subtype\":" << r.subtype << ",\"original_town_id\":" << r.original
                << ",\"town_id\":" << town_id << ",\"town_handle\":" << town
                << ",\"health\":1,\"position\":[";
            for (unsigned i=0;i<3;++i) out << (i?",":"") << std::bit_cast<float>(r.position[i]);
            out << "]}";
        }
        out << ']';
        out.precision(precision);
    }
};
}
