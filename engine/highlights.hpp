#pragma once
#include "ground.hpp"
#include <limits>

namespace chl::entry {

// The tag says how to read a saved row. Import and search are CI-specific.
// New BW markers expose the current vertical offset separately from the saved one.
class Highlights {
public:
    struct Row {
        Word x,z,script_id,category,offset;
        Word saved_id=0,handle=0,owner=0;
        std::optional<Word> first_y;
        bool temporary=false,removed=false,scripted=false;
        Word live_offset=0;

        VectorBits position(const Ground& terrain) const {
            auto horizontal=[](Word cell) { return std::bit_cast<Word>(float(cell)*(10.f/65536.f)); };
            return {horizontal(x),first_y.value_or(std::bit_cast<Word>(terrain.height(x,z))),horizontal(z)};
        }
    };
    static constexpr Word type=37;
    std::vector<Word> answers,queries;
    std::vector<Row> rows;
    bool ready=false;
    void import(const std::vector<HighlightRecord>& saved,bool initial) {
        const detail::Diagnostic diag{8,"world"};
        diag.check(!saved.empty() && saved.size()<=4096,"highlight_count",saved.size(),
                   "1..4096","Expected an observed highlight inventory.");
        for (auto r:saved) {
            diag.expect("highlight_info",r.info_id,2170,"Unverified CI highlight class.");
            diag.check(!initial || !r.scripted,"highlight_initial",r.saved_id,
                       "no_scripted_rows","Supply an unmodified initial inventory.");
            rows.push_back({r.x,r.z,r.script_id,r.category,r.height_offset,r.saved_id,0,0,
                            std::nullopt,false,false,r.scripted});
        }
        ready=true;
    }
    void update() {
        for (auto& row:rows) row.first_y.reset();
    }
    void finish(Word task) {
        for (auto& row:rows) if (row.owner==task) {
            if (row.temporary) row.removed=true;
            row.owner=0;
        }
    }
    // A one-unit square selects map cells, not a radial distance cutoff.
    // Reject ties until the host's within-cell traversal order is established.
    const char* find(Word x,Word z,bool exclude,Word subtype,std::optional<Word>& found) const {
        constexpr Word radius=65536/10;
        auto covers=[](Word center,Word point) {
            return (center>radius ? (center-radius)>>16 : 0) <= (point>>16) &&
                   (point>>16) <= ((center+radius)>>16);
        };
        std::int64_t best=std::numeric_limits<std::int64_t>::max();
        bool tied=false;
        if (subtype!=0 && subtype!=5000) return nullptr;
        for (Word i=0;i<rows.size();++i) {
            const auto& r=rows[i];
            if (r.removed || (exclude && r.owner) || !covers(x,r.x) || !covers(z,r.z)) continue;
            const auto dx=std::int64_t(r.x)-x,dz=std::int64_t(r.z)-z;
            const auto distance=dx*dx+dz*dz;
            if (distance<best) {
                best=distance;
                found=i;
                tied=false;
            } else if (distance==best) tied=true;
        }
        return tied ? "highlight_distance_tie" : nullptr;
    }
    void describe(std::ostream& out,const Ground& terrain) const {
        if (!ready && rows.empty()) return;
        out << ",\"highlights\":[";
        bool comma=false;
        for (const auto& r:rows) {
            if (r.removed) continue;
            if (comma) out << ',';
            const auto p=r.position(terrain);
            out << "{\"saved_id\":" << r.saved_id << ",\"cell\":[" << r.x << ',' << r.z
                << "],\"position\":[" << p[0] << ',' << p[1] << ',' << p[2]
                << "],\"height_offset_bits\":" << r.offset << ",\"script_id\":" << r.script_id
                << ",\"category\":" << r.category << ",\"scripted\":" << (r.scripted?"true":"false")
                << ",\"controlled\":" << (r.owner?"true":"false") << '}';
            comma=true;
        }
        out << ']';
    }
};
}
