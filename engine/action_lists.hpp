#pragma once
#include "chl.hpp"
#include <algorithm>
#include <array>
#include <ostream>

namespace chl::entry {
// Only distinct, enabled, unit-weight entries in the two measured lists.
// No inference about behavior, probabilities or the meaning of the indices.
struct ActionLists {
    std::array<std::vector<Word>,2> groups;
    static constexpr std::size_t capacity=7;
    static bool supported(Word group,Word id) {
        if (group==0) return id==0 || id==1 || id==3 || id==4 || id==5;
        return group==1 && (id==14 || id==21 || id==22);
    }
    bool append(Word group, Word id) {
        if (!supported(group,id)) return false;
        auto& list=groups[group];
        if (list.size()>=(group ? 3u : 4u) || std::find(list.begin(),list.end(),id)!=list.end()) return false;
        list.push_back(id);
        return true;
    }
    // Two measured orders on the named subtype 16. The assigned
    // creature's allowed keys and three-entry group are unchanged.
    static constexpr std::array<Word,5> named_order{1,2,4,5,22};
    bool append_named(Word group,Word id) {
        auto& list=groups[1];
        const auto n=list.size();
        if (group!=1 || !groups[0].empty() || n>=named_order.size()) return false;
        const auto matches=[&](auto first) {
            return first[n]==id && std::equal(list.begin(),list.end(),first);
        };
        if (!matches(named_order.begin()) && !matches(named_order.rbegin())) return false;
        list.push_back(id);
        return true;
    }
    bool named_indicator() const {
        return groups[0].empty() && std::equal(groups[1].begin(),groups[1].end(),
                                               named_order.begin(),named_order.end());
    }
    std::size_t size() const { return groups[0].size()+groups[1].size(); }
    void write(std::ostream& out) const {
        out << '[';
        for (std::size_t i=0;i<groups.size();++i) {
            if (i) out << ',';
            out << '[';
            for (std::size_t j=0;j<groups[i].size();++j)
                out << (j?",":"") << groups[i][j];
            out << ']';
        }
        out << ']';
    }
};
} // namespace chl::entry
