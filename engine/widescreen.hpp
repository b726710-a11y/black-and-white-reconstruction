#pragma once
#include "chl.hpp"
#include <algorithm>
#include <charconv>
#include <istream>
#include <map>
#include <optional>
#include <string>

namespace chl::entry {

// Display time is supplied by the presenter. A script update is not a frame.
class WidescreenClock {
    Word duration=0;
    std::map<Word,Word> samples;
    Word issued=0,task=0,start=0,distance=0;
    bool enabled=false,initial=false;

    std::optional<Word> progress(Word tick) const {
        const auto it=samples.find(tick);
        if (!duration || it==samples.end()) return std::nullopt;
        const Word elapsed=it->second-start;
        return enabled ? distance+std::min(duration-distance,elapsed) :
                         distance-std::min(distance,elapsed);
    }

public:
    // The viewer reports the phase of the last rendered frame before each
    // script update. A paused viewer supplies no new samples. Keep this
    // source separate from an immutable table of laboratory observations.
    void begin_display(Word milliseconds) {
        require(!duration && samples.empty() && milliseconds, "Invalid display duration.");
        duration=milliseconds;
    }

    void sample(Word tick,Word phase) {
        require(duration && tick && tick<=4096 && tick==samples.size()+1 && phase<100,
                "Invalid display sample.");
        samples.emplace(tick,(tick-1)*100+phase);
    }

    void describe(std::ostream& out) const {
        const auto tick=samples.empty() ? 0u : samples.rbegin()->first;
        const auto time=tick ? samples.rbegin()->second : 0u;
        const auto elapsed=issued && tick ? progress(tick).value() : 0u;
        out << ",\"display\":{\"ms\":" << time << ",\"duration\":" << duration
            << ",\"progress\":" << elapsed << ",\"target\":" << (enabled ? 1 : 0) << '}';
    }

    void read(std::istream& source) {
        // At most 4096 measured updates and a duration row, each with
        // two unsigned decimal words, tab and newline.
        constexpr std::size_t budget=4097*22;
        std::string bytes(budget+1,'\0');
        source.read(bytes.data(),bytes.size());
        require(source.eof() && source.gcount()>0 && source.gcount()<=std::streamsize(budget),
                "Missing or oversized widescreen clock.");
        const char* p=bytes.data();
        const auto end=p+source.gcount();
        auto number=[&](char separator) {
            Word value=0;
            const auto part=std::from_chars(p,end,value);
            require(part.ec==std::errc{} && part.ptr!=end && *part.ptr==separator,
                    "Expected an unsigned widescreen time pair.");
            p=part.ptr+1;
            return value;
        };
        require(number('\t')==0,"First widescreen row must give the duration.");
        duration=number('\n');
        require(duration && p<end,"Missing widescreen duration or samples.");
        while (p<end) {
            const Word tick=number('\t'),time=number('\n');
            require(tick && samples.size()<4096 && (samples.empty() ||
                    (tick>samples.rbegin()->first && time>=samples.rbegin()->second)),
                    "Invalid widescreen clock order or sample count.");
            samples.emplace(tick,time);
        }
    }

    bool change(Word tick,Word owner,bool on) {
        if (duration) {
            const auto it=samples.find(tick);
            if (it==samples.end()) return false;
            distance=issued ? *progress(tick) : 0;
            start=it->second;
        }
        initial=!issued;
        enabled=on;
        issued=tick;
        task=owner;
        return true;
    }
    bool owns(Word owner) const { return issued && task==owner; }
    std::optional<Word> finished(Word tick) const {
        // The first switch from the normal view has zero elapsed time.
        if (initial && enabled && tick==issued) return 0;
        const auto value=progress(tick);
        if (!value) return std::nullopt;
        return *value==(enabled ? duration : 0);
    }
};

} // namespace chl::entry
