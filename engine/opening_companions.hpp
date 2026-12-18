#pragma once
#include "action_lists.hpp"
#include "companion_strength.hpp"

namespace chl::entry {

// The first three placements share a subtype, not a handle or a profile.
// Calibration 371, checked against 372, 382 and the age-nine controls 557/558.
struct OpeningCompanions {
    struct Member {
        Word handle=0, writes=0, actions=0;
        Word scale=std::bit_cast<Word>(.2f), alignment=0, strength=0;
    };
    std::array<Member,3> members{};
    // 563/564 distinguish the third member's property 20 from its
    // unchanged script scale. Only the two measured action weights apply.
    Word peer20=std::bit_cast<Word>(.2f),peer_weight=0;
    static constexpr std::array<Word,3> names{5033,5035,5036};
    Word settings=0,paired=0,pending=0;

    // A changed age, order or receiver disables this optional profile.
    void setting(Word row,Word age,bool tattoo,Word enabled) {
        if (row>=3) return;
        if (settings!=2*row+Word(tattoo) || age!=2+2*row || enabled!=Word(tattoo)) settings=7;
        else ++settings;
    }
    static Word initial_strength(GameRandom cursor,Word row) {
        // Three independent sample positions from the no-action opening.
        // CompanionStrength::sample consumes the final two advances.
        constexpr std::array<Word,3> distances{550,1120,1691};
        const Word distance=distances.at(row);
        for (Word i=2;i<distance;++i) cursor.advance();
        return CompanionStrength::sample(cursor,std::bit_cast<Word>(.23f));
    }
    std::optional<Word> expected(Word row,Word key) const {
        if (row>=members.size() || (row && members[row-1].actions!=3)) return std::nullopt;
        const auto count=members[row].writes;
        if (row==2) {
            if (!count && key==20) return std::bit_cast<Word>(.3f);
            if (count==1 && key==19) return 0u;
            return std::nullopt;
        }
        if (!count && key==8) return std::bit_cast<Word>(row ? 1.f : .9f);
        if (count==1 && key==19) return std::bit_cast<Word>(row ? -.3f : .3f);
        if (count==2 && row && key==18) return std::bit_cast<Word>(1.f);
        return std::nullopt;
    }
    template<class Stack>
    const char* property(Word row,Word id,Word key,const Instruction& op,Stack& stack,GameRandom origin) {
        const auto size=stack.size();
        auto& m=members.at(row);
        if (row==2 && key!=20 && key!=19 && m.actions!=3) return "opening_peer_read";
        if ((m.handle && m.handle!=id) || (key!=8 && key!=18 && key!=19 && !(row==2 && key==20)))
            return "opening_companion_property";
        const auto value=expected(row,key);
        if (op.arg==19) {
            if (!value || pending!=id || size!=3 || op.type!=2 || stack[2].type!=2 || stack[2].bits!=*value)
                return "opening_companion_write";
            if (!m.handle) {
                m.handle=id;
                m.strength=initial_strength(origin,row);
            }
            if (key==20) peer20=*value;
            if (key==8) m.scale=*value;
            if (key==19) m.alignment=*value;
            if (key==18) m.strength=*value;
            ++m.writes;
            pending=0;
            stack.clear();
            return nullptr;
        }
        if (pending) return "opening_companion_pair";
        if (op.type==2 && size==4 && value && paired==id &&
            stack[2].type==1 && stack[2].bits==key && stack[3].type==4 && stack[3].bits==id) {
            paired=0;
            pending=id;
        } else if (op.type || size!=2 || paired || (m.handle && m.actions!=3))
            return "opening_companion_pair";
        const Word result=key==20 ? peer20 : key==8 ? m.scale : key==19 ? m.alignment :
                          m.handle ? m.strength : initial_strength(origin,row);
        stack.pop_back();
        stack.back()={2,result};
        return nullptr;
    }
    template<class Stack,class Lists>
    const char* action(Word row,Word id,Stack& stack,Lists& lists) {
        auto& m=members.at(row);
        if (m.handle!=id || m.writes!=(row==1 ? 3u : 2u) || m.actions>=3 || pending || paired)
            return "opening_action_context";
        const Word group=m.actions==2 ? 0u : 1u;
        const Word key=group ? 21+m.actions : 0u;
        if (stack.size()!=5 || stack[1].type!=1 || stack[2].type!=1 || stack[3].type!=1 ||
            stack[4].type!=2 || stack[1].bits!=group || stack[2].bits!=key ||
            stack[3].bits!=1) return "opening_action_value";
        const Word weight=stack[4].bits;
        if ((weight!=std::bit_cast<Word>(1.f) && (row!=2 || weight!=std::bit_cast<Word>(10.f))) ||
            (row==2 && peer_weight && weight!=peer_weight)) return "opening_action_value";
        if (!lists[id].append(group,key)) return "opening_action_repeat";
        if (row==2) peer_weight=weight;
        ++m.actions;
        stack.clear();
        return nullptr;
    }
};

} // namespace chl::entry
