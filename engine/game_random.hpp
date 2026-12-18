#pragma once
#include "chl.hpp"
#include <array>
#include <bit>
#include <charconv>
#include <cmath>
#include <istream>
#include <limits>
#include <optional>

namespace chl::entry {

// Simulation state is just this unsigned word. The caller owns the relative
// order of script requests and advances by other world systems.
struct GameRandom {
    Word state;
    void advance() {
        static_assert(std::numeric_limits<Word>::digits==32);
        state=std::rotr(Word(state*9377u+9439u),13);
    }
    Word inclusive(Word low,Word high) {
        require(low<=high && high<65535,"Unmeasured simulation interval.");
        advance();
        return current(low,high);
    }
    Word current(Word low,Word high) const {
        // Even a singleton interval consumes one draw. Preserve the two
        // binary32 roundings before the addition and the final truncation.
        static_assert(std::numeric_limits<float>::is_iec559 && sizeof(float)==4);
        require(low<=high && high<65535,"Unmeasured simulation interval.");
        const float product=static_cast<float>((state%65535u)*(high-low+1u));
        const float scaled=product*(1.f/65535.f);
        return static_cast<Word>(static_cast<float>(low)+scaled);
    }
};

// Offline comparison only. The first row supplies a state before the first
// script draw. Later rows count non-script advances between active turns.
// Never infer a missing turn or substitute a fresh seed.
class DrawClock {
    std::vector<std::pair<Word,Word>> rows;
    std::optional<std::array<Word,4>> opening;
    bool restored=false;
    static constexpr std::size_t row_limit=4096;
    static Word number(std::istream& source,char separator) {
        char digits[10];
        unsigned n=0;
        char c;
        while (source.get(c) && c!=separator) {
            require(n<sizeof digits && c>='0' && c<='9',"Invalid draw clock number.");
            digits[n++]=c;
        }
        require(source && n && (n==1 || digits[0]!='0'),"Incomplete or padded draw clock field.");
        Word value=0;
        require(std::from_chars(digits,digits+n,value).ec==std::errc{},"Draw clock number overflow.");
        return value;
    }
public:
    GameRandom generator{0};
    std::size_t used=0;
    std::optional<Word> workload;
    // Independent measurements before the first script draw on update 8.
    // Row zero is the no-action state. The remaining rows are advance
    // counts relative to it. Combined activity is measured separately.
    void read_opening(std::istream& source) {
        require(!configured() && source.good(),"Expected a readable CI opening clock.");
        std::array<Word,4> data{};
        for (Word i=0;i<data.size();++i) {
            require(source.peek()!=std::char_traits<char>::eof() && number(source,'\t')==i,
                    "Missing or unordered CI workload.");
            data[i]=number(source,'\n');
            require(!i || (data[i] && data[i]<=4096),"Invalid CI workload advance count.");
        }
        require(source.peek()==std::char_traits<char>::eof() && source.eof() && !source.bad(),
                "Unexpected CI workload data.");
        opening=data;
        rows.emplace_back(8,0);
    }
    bool measures_opening() const { return opening.has_value(); }
    // Only the original four calibrated inputs identify this activity.
    // Other clocks still work for draws, but do not identify prior creatures.
    std::optional<GameRandom> companion_origin() const {
        constexpr std::array<Word,4> measured{3314050119u,570,1709,2282};
        if (!opening || *opening!=measured || workload!=3 || used!=1) return std::nullopt;
        return GameRandom{opening->front()};
    }
    Word advances() const { return workload && *workload ? opening->at(*workload) : 0; }
    void read(std::istream& source,std::optional<Word> saved=std::nullopt) {
        require(rows.empty() && source.good(),"Expected a readable draw clock.");
        while (source.peek()!=std::char_traits<char>::eof()) {
            require(rows.size()<row_limit,"Draw clock row limit.");
            const Word turn=number(source,'\t'), value=number(source,'\n');
            require(turn && (rows.empty() ? !saved || value<=4096 :
                              (turn>rows.back().first && value<=4096)),
                    "Unordered draw clock or excessive non-script steps.");
            rows.emplace_back(turn,value);
        }
        require(source.eof() && !source.bad() && !rows.empty(),"Empty or unreadable draw clock.");
        restored=saved.has_value();
        generator.state=saved.value_or(rows.front().second);
    }
    bool configured() const { return !rows.empty(); }
    const char* enter(Word turn,std::optional<Word> group=std::nullopt) {
        if (!configured()) return "random_state_required";
        if (opening && (!group || *group>=opening->size() || (used && group!=workload)))
            return "random_workload_unverified";
        if (used && rows[used-1].first==turn) return nullptr;
        if (used==rows.size() || rows[used].first!=turn) return "random_turn_unverified";
        if (opening) {
            workload=group;
            generator.state=opening->front();
            for (Word n=advances();n;--n) generator.advance();
        }
        if (used || restored) for (Word n=rows[used].second;n;--n) generator.advance();
        ++used;
        return nullptr;
    }
};
}
