#pragma once
#include "chl.hpp"
#include <array>
#include <bit>
#include <cmath>
#include <optional>

namespace chl::entry {

// The offset marker has its own scalar local. Four independent destinations
// retain their objects. Neither array aliasing nor another branch target is
// allowed to redirect a write or change a switch recipient.
struct CiOffsetLoop {
    using Anchors=std::array<Word,2>;
    static std::optional<Anchors> anchors(const File& file,const Script& script,Word at,Word outer) {
        const Word g=script.globals;
        if (file.version!=8 || !g || g>65536 || script.kind!=1 || script.parameters ||
            script.locals.size()!=7 || at>=outer || outer>=file.code.size() ||
            at!=script.start+8) return {};
        for (Word i=0;i<7;++i) if ((script.locals[i]=="LHVMA")!=(i>=1 && i<4)) return {};
        const Word end=file.code[at].arg;
        if (end<=at+2 || end>=outer) return {};
        Word pc=script.start;
        auto eat=[&](Word op,Word type,Word arg=0,Word mode=1) {
            if (pc>=end) return false;
            const auto& row=file.code[pc++];
            return row.op==op && row.type==type && row.arg==arg && row.mode==mode;
        };
        auto number=[](float x){return std::bit_cast<Word>(x);};
        auto load=[&](Word index){return eat(Push,7,number(index),2);};
        auto address=[&](Word index) {
            return eat(Push,7,number(index)) && eat(OffsetPush,7,0,2);
        };
        const Word dst=g+1,offset=g+5,cursor=g+7;
        if (!eat(Except,1,outer)) return {};
        for (Word slot=offset;slot<=cursor;++slot) if (!eat(Push,2) || !eat(Pop,2,slot,2)) return {};
        if (!eat(EndExcept,1,0,2) || !eat(Except,1,end)) return {};
        const Word top=pc;
        if (!load(cursor) || !eat(Push,2,number(4)) || !eat(Lt,2) || !eat(Jz,1,end-2,2)) return {};
        auto length=[&](Word& word,bool previous) {
            if (pc>=end) return false;
            if (!previous) word=file.code[pc].arg;
            const auto value=std::bit_cast<float>(word);
            return value>0 && value<64 && eat(Push,2,word) && eat(Cast,3);
        };
        Word dx=0,dz=0;
        for (Word i=0;i<4;++i) {
            const bool negative=i%2;
            const Word next=pc+(negative?20:19);
            const Word join=next+(i==3?0:negative?18:19);
            if (!load(cursor) || !eat(Push,2,number(i)) || !eat(Eq,2) || !eat(Jz,1,next,2) ||
                !eat(Push,2) || !address(offset) || !eat(Pop,1) || !eat(Push,1,1) || !eat(Push,1) ||
                !length(dx,negative)) return {};
            if (!negative && pc<end) dz=file.code[pc].arg;
            const auto value=std::bit_cast<float>(dz);
            if (!(value>0 && value<64) || !eat(Push,2,dz) || (negative && !eat(Neg,2)) ||
                !eat(Cast,3) || !eat(Push,3) || !eat(Swap,1) || !eat(Sys,0,24) ||
                !eat(OffsetPop,2,0,2) || !eat(Jmp,1,join,2) || pc!=next) return {};
        }
        Anchors slots{};
        const Word second=pc+20,settings=second+18;
        if (!load(cursor) || !eat(Push,2,number(2)) || !eat(Lt,2) || !eat(Jz,1,second,2)) return {};
        for (Word i=0;i<2;++i) {
            if (i && (!eat(Push,6,1) || !eat(Jz,1,settings,2))) return {};
            if (!load(cursor) || !address(dst) || !eat(Pop,1) || !eat(Push,2) ||
                !eat(Push,2,number(1)) || !eat(Push,1,8) || !eat(Push,1,7) || pc>=end) return {};
            const float slot=std::bit_cast<float>(file.code[pc].arg);
            if (!(slot>=1 && slot<=g && slot==std::trunc(slot))) return {};
            slots[i]=static_cast<Word>(slot);
            if (!load(slots[i]) || !eat(Sys,0,20) || !load(offset) || !eat(Sys,0,20) ||
                !eat(Add,3) || !eat(Sys,0,245) || !eat(OffsetPop,2,0,2) ||
                !eat(Jmp,1,settings-1+i,2) || pc!=(i?settings:second)) return {};
        }
        if (slots[0]!=slots[1]+1) return {};
        for (Word service:{291,161,162})
            if (!eat(Push,6,service==291) || !load(cursor) || !eat(Push,2,number(dst)) ||
                !eat(Add,2) || !eat(RefPush,7,0,2) || !eat(Sys,0,service)) return {};
        if (!eat(Push,2) || !address(cursor) || !eat(Push,2,number(1)) || !eat(Add,2) ||
            !eat(OffsetPop,2,0,2) || !eat(Jmp,1,top) || !eat(EndExcept,1) ||
            !eat(Jmp,1,end+1,2) || pc!=end) return {};
        return slots;
    }
};
} // namespace chl::entry
