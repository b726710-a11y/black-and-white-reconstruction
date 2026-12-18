#pragma once
#include "world.hpp"

namespace chl::entry {
// CPU-only surface subset of sdk/terrain.py. Authoritative cells are the
// 16x16 interiors, not the extra stored samples across a block boundary.
class Ground {
    struct Cell { unsigned char height=0; bool split=false,masked=false; };
    using Block = std::array<Cell,256>;
    std::array<unsigned char,1024> directory{};
    std::vector<Block> blocks;
    Cell cell(unsigned x, unsigned z) const {
        if (x>=512 || z>=512) return {};
        const auto id=directory[32*(x/16)+z/16];
        return id ? blocks[id-1][16*(x%16)+z%16] : Cell{};
    }
public:
    Ground(std::istream& source, Word version) {
        const detail::Diagnostic diag{version,"terrain"};
        constexpr std::size_t limit=16*1024*1024, stride=2520;
        std::string raw(limit+1,'\0');
        source.read(raw.data(),static_cast<std::streamsize>(raw.size()));
        raw.resize(static_cast<std::size_t>(source.gcount()));
        diag.check(source.eof() && raw.size()>=1052 && raw.size()<=limit,
                   "terrain_bytes",raw.size(),limit,"Missing or invalid LND.");
        const Word count=read_word(raw,0), pages=read_word(raw,1048);
        diag.check(count>=2 && count<=256,"terrain_count",count,256,"Invalid block directory.");
        diag.expect("terrain_stride",read_word(raw,1036),stride,"Unsupported LND block.");
        diag.maximum("terrain_pages",pages,256,"Too many texture pages.");
        std::size_t at=1052;
        for (Word i=0;i<pages;++i) {
            diag.check(at+20<=raw.size(),"terrain_page",i,pages,"Missing texture page.");
            const Word size=read_word(raw,at+16);
            diag.check(size>=4 && size<=raw.size()-at-16,"terrain_page_size",size,
                       raw.size()-at-16,"Invalid texture page length.");
            at+=16+size;
        }
        diag.maximum("terrain_blocks",count-1,(raw.size()-at)/stride,"Truncated LND blocks.");
        blocks.resize(count-1);
        for (Word n=1;n<count;++n,at+=stride) {
            const Word x=read_word(raw,at+2324), z=read_word(raw,at+2328);
            diag.check(read_word(raw,at+2312)==n && x<32 && z<32 && !directory[32*x+z] &&
                       std::bit_cast<float>(read_word(raw,at+2316))==x*160 &&
                       std::bit_cast<float>(read_word(raw,at+2320))==z*160,
                       "terrain_origin",n,count-1,"Invalid block index or origin.");
            directory[32*x+z]=static_cast<unsigned char>(n);
            for (unsigned u=0;u<16;++u) for (unsigned v=0;v<16;++v) {
                const auto p=at+8*(u*17+v);
                blocks[n-1][u*16+v]={static_cast<unsigned char>(raw[p+4]),bool(raw[p+6]&128),
                                     bool(raw[p+6]&0x70)};
            }
        }
        for (unsigned i=0;i<1024;++i)
            diag.expect("terrain_directory",static_cast<Word>(static_cast<unsigned char>(raw[4+i])),
                        static_cast<Word>(directory[i]),"Invalid block lookup.");
    }

    // The caller has already checked finite, nonnegative horizontal coordinates.
    float height(Word x, Word z) const {
        return surface(x,z,0);
    }
    // Same eligibility test as sdk.terrain.Sample.dry, on the final layer.
    float beacon_height(Word x,Word z) const {
        require(x<=5110 && z<=5110 && x%10==0 && z%10==0,"Invalid beacon coordinates.");
        const auto c=cell(x/10,z/10);
        require(!c.masked && c.height>=5,"Beacon requires dry land.");
        return c.height*.67f;
    }
    float ci_filtered_height(Word x, Word z) const {
        return surface(x,z,4);
    }
    float resident_shore_height(Word x, Word z) const {
        return surface(x,z,4);
    }
    std::array<Word,3> ci_assigned_position(Word x,Word z) const {
        auto coordinate=[](Word v){return std::bit_cast<Word>(float(v)*(10.f/65536.f));};
        return {coordinate(x),std::bit_cast<Word>(ci_filtered_height(x,z)),coordinate(z)};
    }
private:
    float surface(Word x,Word z,unsigned floor) const {
        // Select the triangle before reducing the interpolation weights.
        // Near a split diagonal truncating both fractions first changes Y.
        const auto i=x>>16, j=z>>16, fx=x&65535u, fz=z&65535u;
        const double u=(fx>>8)/256., v=(fz>>8)/256.;
        const auto origin=cell(i,j);
        // CI markers, type 8/7 and the measured BW walk to the shore
        // apply the cutoff to vertices, before interpolation.
        auto altitude=[floor](Cell p)->double {return p.height<floor ? 0 : p.height;};
        const double a=altitude(origin), b=altitude(cell(i+1,j));
        const double c=altitude(cell(i,j+1)), d=altitude(cell(i+1,j+1));
        double h;
        if (origin.split)
            h=fx+fz<=65536 ? a+(b-a)*u+(c-a)*v : d+(c-d)*(1-u)+(b-d)*(1-v);
        else
            h=fx>=fz ? a+(b-a)*u+(d-b)*v : a+(c-a)*v+(d-c)*u;
        return static_cast<float>(h)*.67f;
    }
};
}
