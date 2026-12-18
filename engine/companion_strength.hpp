#pragma once
#include "game_random.hpp"
#include <string_view>

namespace chl::entry {

// Conditional CI control 544. The snapshot is before the constructor,
// separate from the last script draw. It is not a general simulation clock.
class CompanionStrength {
    struct Calibration { Word prior, before, parameter; };
    std::optional<Calibration> calibration;
    Word handle=0, value=0;
    bool paired=false, pending=false, used=false;

public:
    void bind(std::istream& source) {
        char bytes[37];
        source.read(bytes,sizeof bytes);
        require(!calibration && source.eof() && !source.bad() && source.gcount()>0 &&
                source.gcount()<std::streamsize(sizeof bytes),"Invalid CI companion strength row.");
        std::string_view text(bytes,static_cast<std::size_t>(source.gcount()));
        auto number=[&](char end) {
            const auto n=text.find(end);
            Word result=0;
            require(n>0 && n<=10 && (n==1 || text.front()!='0'),"Invalid CI strength field.");
            auto read=std::from_chars(text.data(),text.data()+n,result);
            require(read.ec==std::errc{} && read.ptr==text.data()+n,"Invalid CI strength number.");
            text.remove_prefix(n+1);
            return result;
        };
        require(number('\t')==14,"Unmeasured CI strength turn.");
        const Calibration row{number('\t'),number('\t'),number('\n')};
        require(text.empty() && row.parameter==std::bit_cast<Word>(.58f),
                "Unmeasured subtype 16 strength parameter.");
        // Only this gap was checked against six independent wide draws.
        GameRandom check{row.prior};
        for (unsigned i=0;i<1508;++i) check.advance();
        require(check.state==row.before,"Inconsistent CI companion strength clock.");
        calibration=row;
    }
    bool ready() const { return calibration.has_value(); }

    // One additional draw in the comparison control 546 shifts the
    // constructor accordingly. Never advance the script's draw clock.
    static Word sample(GameRandom cursor,Word parameter) {
        cursor.advance();
        cursor.advance();
        const float product=static_cast<float>(cursor.state%65535u)*.2f;
        const float delta=product*(1.f/65535.f);
        const float sum=std::bit_cast<float>(parameter)+delta;
        return std::bit_cast<Word>(sum-.1f);
    }
    void capture(Word id,Word last_draw) {
        if (!calibration || handle || !id || calibration->prior!=last_draw) return;
        handle=id;
        value=sample(GameRandom{calibration->before},calibration->parameter);
    }
    std::optional<Word> current(Word id) const {
        if (!id || id!=handle) return std::nullopt;
        return value;
    }
    void begin_pair(Word id) {
        if (id && id==handle && !used) paired=true;
    }

    template<class Stack>
    const char* property(Word id,const Instruction& op,Stack& stack) {
        if (!current(id)) return "companion_strength_draw_unverified";
        if (stack.size()<2 || stack[0].type!=1 || stack[0].bits!=18 ||
            stack[1].type!=4 || stack[1].bits!=id) return "companion_strength_pair";
        if (op.arg==19) {
            if (!pending || op.type!=2 || stack.size()!=3 || stack[2].type!=2 ||
                stack[2].bits!=std::bit_cast<Word>(1.f)) return "companion_strength_write";
            value=stack[2].bits;
            pending=false;
            stack.clear();
            return nullptr;
        }
        if (op.arg!=18 || used) return "companion_strength_read";
        if (paired && op.type==2 && stack.size()==4 && stack[2].type==1 && stack[2].bits==18 &&
            stack[3].type==4 && stack[3].bits==id) {
            paired=false;
            pending=true;
        } else if (paired || op.type || stack.size()!=2) return "companion_strength_pair";
        stack.pop_back();
        stack.back()={2,value};
        used=true;
        return nullptr;
    }
};

}
