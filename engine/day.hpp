#pragma once
#include "exclusion.hpp"
#include <array>
#include <optional>

namespace chl::entry {
// Piecewise linear hour scales for the two measured day profiles.
// Keep each intermediate binary32. A double interpolation changes the
// second reading after starting the clock at noon.
struct Day {
    std::optional<float> internal;
    std::optional<Word> running;
    Word version=7;
    // The scripted noon transition has its own increment, independent
    // of the ordinary clock's pause switch. Preserve binary32 rounding.
    Word sunrise=0;
    float sunrise_step=0.f;

    bool begin_sunrise(Word tick) {
        if (version!=7 || sunrise || !tick || !running || *running || !internal ||
            *internal!=convert(7.3f,script,sky)) return false;
        sunrise=tick;
        sunrise_step=((12.f-*internal)/460.f)*.1f;
        return true;
    }
    using Scale=std::array<float,6>;
    static constexpr Scale script={0.f,3.5f,7.5f,8.f,8.5f,12.f};
    static constexpr float dawn=.083f*12.f, next=dawn+.07f*12.f;
    static constexpr float width=(next-dawn)*.25f;
    static constexpr Scale sky={0.f,dawn-width,dawn+width,next-width,next+width,12.f};
    static constexpr float ci_dawn=.211f*12.f, ci_next=ci_dawn+.105f*12.f;
    static constexpr float ci_width=(ci_next-ci_dawn)*.25f;
    static constexpr Scale ci_sky={0.f,ci_dawn-ci_width,ci_dawn+ci_width,
                                   ci_next-ci_width,ci_next+ci_width,12.f};

    const Scale& scale() const { return version==8 ? ci_sky : sky; }

    static float convert(float hour,const Scale& in,const Scale& out) {
        const float mirrored=hour>12.f?24.f-hour:hour;
        std::size_t i=1;
        while (i+1<in.size() && mirrored>=in[i]) ++i;
        const float fraction=(mirrored-in[i-1])/(in[i]-in[i-1]);
        const float scaled=out[i-1]+fraction*(out[i]-out[i-1]);
        return hour>12.f?24.f-scaled:scaled;
    }
    void advance(Word count) {
        if (!internal || !count) return;
        if (sunrise) {
            while (count-- && *internal<12.f) {
                *internal+=sunrise_step;
                if (*internal>12.f) *internal=12.f;
            }
            return;
        }
        if (!running) { internal.reset(); return; }
        if (!*running) return;
        // The profile truncates the number of clock units before division.
        constexpr auto units=static_cast<Word>(1700.f*(10.f/24.f));
        constexpr float step=(10.f/units)*.1f;
        while (count--) {
            *internal+=step;
            if (*internal>=24.f) *internal-=24.f;
        }
    }
    void set(float hour) {
        internal=convert(hour,script,scale());
        if (*internal>=24.f) *internal=0;
    }
    Word reading() const { return std::bit_cast<Word>(convert(*internal,scale(),script)); }
};

inline Day read_day(std::string_view raw,Word version=7) {
    const detail::Diagnostic diag{version,"world"};
    Day result;
    result.version=version;
    for (std::size_t p=12;p+28<=raw.size();++p) {
        if (raw[p]!=0 || raw[p+1]!='\x80' || read_word(raw,p)!=std::bit_cast<Word>(1700.f) ||
            read_word(raw,p+4)!=std::bit_cast<Word>(version==8 ? .105f : .07f) ||
            read_word(raw,p+8)!=std::bit_cast<Word>(version==8 ? .211f : .083f) ||
            read_word(raw,p-12)!=std::bit_cast<Word>(1.f) || read_word(raw,p-8)!=std::bit_cast<Word>(1.f) ||
            read_word(raw,p+16)!=18 || read_word(raw,p+20)!=0 || read_word(raw,p+24)!=1) continue;
        diag.check(!result.internal,"day_duplicate",2,1,"Ambiguous day settings.");
        const auto hour=std::bit_cast<float>(read_word(raw,p-4));
        const auto speed=read_word(raw,p+12);
        diag.check(hour>=0.f && hour<24.f,"day_hour",hour,"[0,24)","Invalid time of day.");
        diag.check(!speed || speed==std::bit_cast<Word>(1.f),"day_rate",speed,"0|1","Unmeasured rate.");
        result.internal=hour;
        result.running=speed!=0;
    }
    return result;
}
} // namespace chl::entry
