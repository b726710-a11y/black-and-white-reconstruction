#pragma once
#include "ground.hpp"
#include <limits>

namespace chl::entry {
// A row is owned by the scene. The VM's temporary object reference is
// deliberately not its key. Two plants can occupy exactly the same cell.
struct Flower {
    Word id;
    std::optional<Word> subtype;
    Word x, z, info_id=0;
    Word life=std::bit_cast<Word>(1.f), scale=std::bit_cast<Word>(1.f), angle=0;
    VectorBits position(const Ground& terrain) const {
        auto horizontal=[](Word cell) {
            return std::bit_cast<Word>(static_cast<float>(cell)*(10.f/65536.f));
        };
        return {horizontal(x),std::bit_cast<Word>(terrain.height(x,z)),horizontal(z)};
    }
};

class Flowers {
    std::vector<Flower> rows;
    std::uint64_t next_id=1;
public:
    static constexpr Word script_type=48;
    static constexpr Word last_subtype=2;
    bool empty() const { return rows.empty(); }
    const std::vector<Flower>& all() const { return rows; }
    const Flower& at(Word index) const { return rows.at(index); }
    bool full() const { return rows.size()>=4096 || next_id>std::numeric_limits<Word>::max(); }
    void import(std::istream& source,const Level& level) {
        std::vector<FlowerRecord> saved;
        read_desires(source,8,level,nullptr,false,nullptr,SavedGroup::mobile,nullptr,nullptr,&saved);
        // Never reinterpret the info-table index as a script subtype. The
        // mappings observed on one installation are not a portable ABI.
        Flowers loaded;
        for (const auto& item:saved) {
            loaded.rows.push_back({item.saved_id,std::nullopt,item.x,item.z,item.info_id,
                                   item.life,item.scale,item.angle});
            loaded.next_id=std::max(loaded.next_id,std::uint64_t(item.saved_id)+1);
        }
        *this=std::move(loaded);
    }
    Word add(Word subtype, Word x, Word z) {
        // IDs are local to this component. Never infer a saved creation index
        // or a native script handle from the number of existing plants.
        const auto row=static_cast<Word>(rows.size());
        rows.push_back({static_cast<Word>(next_id++),subtype,x,z});
        return row;
    }
    void describe(std::ostream& out,const Ground& terrain) const {
        out << ",\"flowers\":[";
        bool comma=false;
        for (const auto& item:rows) {
            const auto v=item.position(terrain);
            out << (comma?",":"") << "{\"id\":" << item.id;
            if (item.subtype) out << ",\"subtype\":" << *item.subtype;
            else out << ",\"info_id\":" << item.info_id;
            out << ",\"life_bits\":" << item.life << ",\"scale_bits\":" << item.scale
                << ",\"angle_bits\":" << item.angle
                << ",\"cell\":[" << item.x << ',' << item.z << "],\"position\":["
                << v[0] << ',' << v[1] << ',' << v[2] << "]}";
            comma=true;
        }
        out << ']';
    }
};
}
