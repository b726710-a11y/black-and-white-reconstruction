#pragma once
#include "ground.hpp"

namespace chl::entry {
// Unit scale and zero yaw only, for the newly created CI type 2/42.
// The horizontal box is generated from every layer of the supplied mesh.
class CiFoundation {
    struct Box { float x,z,dx,dz; };
    std::optional<Box> box;
public:
    void bind(std::istream& source) {
        char bytes[33];
        source.read(bytes,sizeof bytes);
        require(!box && source.eof() && !source.bad() && source.gcount()==32,
                "Expected one CI building box.");
        const std::string_view raw(bytes,32);
        require(raw.substr(0,8)=="CIFOUND1" && read_word(raw,8)==2 && read_word(raw,12)==42,
                "Unsupported CI building role.");
        auto number=[&](unsigned at){return std::bit_cast<float>(read_word(raw,at));};
        const Box bounds{number(16),number(20),number(24),number(28)};
        require(std::abs(bounds.x)<bounds.dx && bounds.dx<=64 &&
                std::abs(bounds.z)<bounds.dz && bounds.dz<=64,"Invalid CI building box.");
        box=bounds;
    }
    template<class Terrain>
    std::optional<Word> height(const Terrain& ground,Word x,Word z) const {
        if (!box) return std::nullopt;
        const auto& b=*box;
        const auto base=ground.height(x,z);
        float lowest=base;
        for (auto u:{b.x-b.dx,b.x+b.dx}) for (auto v:{b.z-b.dz,b.z+b.dz}) {
            const float a=x*(10.f/65536.f)+u,c=z*(10.f/65536.f)+v;
            if (!(a>=0 && a<4096 && c>=0 && c<4096)) return std::nullopt;
            lowest=std::min(lowest,ground.height(Word(a*(65536.f/10.f)),Word(c*(65536.f/10.f))));
        }
        const float allowance=std::max(.8f,std::max(b.dx,b.dz)/5.f);
        return std::bit_cast<Word>(base+std::max(lowest-base,-allowance));
    }
};
}
