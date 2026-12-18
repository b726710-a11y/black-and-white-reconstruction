#pragma once
#include "world.hpp"
#include <bit>
#include <ostream>
#include <numbers>
#include <algorithm>

namespace chl::entry {

// The post-film trail and the override camera share one clock. Changing
// the driver never removes the trail or advances the script by itself.
struct IntroEffect {
    using Point=std::array<float,3>;
    using Pose=std::array<VectorBits,2>;
    // Measured direction after normalization in the BW renderer.
    static constexpr Point direction{-.6971041560173035f,-.16730499267578125f,-.6971041560173035f};
    Point focus{};
    Word tick=0,micros=0;
    bool sounds=false;
    Word sound_tick=0,second_tick=0;
    bool hand_bound=false,hand_visible=false;
    Word hand_cut=0,clip_start=0,clip_resume=0;
    bool bound=false,driver=false,sampled=false;
    enum Phase { idle, created, tracking, released };
    Phase phase=idle;

    void sample(Word delta) {
        if (!tick) return;
        sampled=driver;
        micros+=delta;
    }
    bool needs_hand() const {
        return tick && micros/1000>=8867;
    }
    // In the first clip the animation starts only after the remaining
    // trail has disappeared. The first 500 ms keep the head sprite and
    // the following 1000 ms dim it. The model stays on frame zero.
    Word hand_elapsed() const {
        // SYS326(5) sets the second cue point when called again.
        if (clip_resume) return 2379+(micros-clip_resume)/1000;
        if (hand_cut) return clip_start ? (micros-clip_start)/1000 : 0;
        const Word elapsed=micros/1000;
        return elapsed<=10367 ? 0 : std::min<Word>(elapsed-10367,765);
    }
    Point position() const {
        Point center;
        const float distance=needs_hand() ? 3990.f : float(micros/1000)*.45f;
        for (unsigned i=0;i<3;++i)
            center[i]=(focus[i]-4000.f*direction[i])+distance*direction[i];
        return center;
    }
    Pose pose() const {
        Pose result;
        const auto center=position();
        for (unsigned i=0;i<3;++i) {
            const float eye=center[i]-150.f*direction[i]+(i==1 ? 30.f : 0.f);
            result[0][i]=std::bit_cast<Word>(eye);
            result[1][i]=std::bit_cast<Word>(focus[i]);
        }
        return result;
    }
    void describe(std::ostream& out) const {
        if (!tick) return;
        const auto point=[&](Point p) { out << '[' << p[0] << ',' << p[1] << ',' << p[2] << ']'; };
        if (hand_visible && (!hand_cut || hand_elapsed()<3066)) {
            out << ",\"intro_hand\":{\"id\":" << (hand_cut ? 1 : 2)
                << ",\"elapsed_ms\":" << hand_elapsed() << ",\"position\":";
            point(hand_cut ? Point{1494.379f,-2.5f,2091.473876953125f} : Point{focus[0],-1.5f,focus[2]});
            const float pi=std::numbers::pi_v<float>;
            out << ",\"yaw\":" << (hand_cut ? -pi/3.f : pi) << ",\"scale\":" << .008f << '}';
        }
        if (hand_visible && micros/1000>=10367) return;
        out << ",\"intro_effect\":{\"tick\":" << tick << ",\"elapsed_ms\":" << micros/1000
            << ",\"driver\":" << unsigned(driver) << ",\"position\":";
        point(position());
        out << ",\"direction\":";
        point(direction);
        out << ",\"focus\":";
        point(focus);
        out << '}';
    }
};
} // namespace chl::entry
