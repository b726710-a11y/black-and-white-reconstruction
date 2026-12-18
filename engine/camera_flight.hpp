#pragma once
#include "world.hpp"
#include <bit>
#include <charconv>
#include <istream>
#include <optional>

namespace chl::entry {

// Camera time is a presentation input. Script update numbers alone are
// insufficient to reconstruct it even with an unchanged run configuration.
struct CameraFlight {
    struct Path {
        VectorBits start,end;
        std::array<float,3> velocity{};
    };
    struct First {
        Word issued;
        std::array<Path,2> paths;
        std::size_t sample_count;
    };
    std::array<std::optional<Path>,2> paths;
    Word issued=0,duration=0;
    std::map<Word,Word> samples,following;
    std::optional<First> first;
    std::optional<VectorBits> next_position;
    std::optional<Word> live_step;
    bool binary_seconds=false;
    float seconds(Word time) const {
        return binary_seconds ? std::bit_cast<float>(time) : float(time)/1000.f;
    }

    void read(std::istream& source) {
        require(!live_step && samples.empty(),"Camera clock already bound.");
        constexpr std::size_t budget=8192;
        std::string text(budget+1,'\0');
        source.read(text.data(),text.size());
        require(source.eof() && source.gcount()>0 && source.gcount()<=std::streamsize(budget),
                "Missing or oversized camera clock.");
        const char* p=text.data();
        const auto end=p+source.gcount();
        constexpr std::string_view header="seconds-bits\n";
        binary_seconds=std::string_view(p,source.gcount()).starts_with(header);
        if (binary_seconds) p+=header.size();
        require(p<end,"Missing camera time samples.");
        auto number=[&](char separator) {
            Word result=0;
            const auto part=std::from_chars(p,end,result);
            require(part.ec==std::errc{} && part.ptr!=end && *part.ptr==separator,
                    "Expected relative camera update and milliseconds in TSV.");
            p=part.ptr+1;
            return result;
        };
        constexpr std::string_view split="retarget\n";
        bool second=false;
        while (p<end) {
            if (binary_seconds && std::string_view(p,end-p).starts_with(split)) {
                require(!second && !samples.empty(),"Unexpected camera retarget.");
                second=true;
                p+=split.size();
                require(p<end,"Missing second camera clock.");
            }
            const Word step=number('\t'),elapsed=number('\n');
            auto& target=second ? following : samples;
            require(step && step<=4096 && !(elapsed>>31) && seconds(elapsed)<=(second?10.f:24.f) &&
                    samples.size()+following.size()<512 &&
                    (target.empty() || (target.rbegin()->first<step && target.rbegin()->second<=elapsed)),
                    "Invalid camera clock order or range.");
            target.emplace(step,elapsed);
        }
    }

    bool active() const { return paths[0] || paths[1]; }
    // Sample exactly the update about to run, before the VM issues commands.
    // A command starts at time zero. Ignore time before the camera is owned.
    void sample_us(Word step,Word delta) {
        require(live_step ? step==*live_step+1 : (!active() && samples.empty()),
                "Missing, duplicate or mixed camera input.");
        live_step=step;
        binary_seconds=true;
        if (!active() || step<=issued || finished(step)) return;
        const float prior=samples.empty() ? 0.f : seconds(samples.rbegin()->second);
        const float elapsed=std::min(float(duration)/1000.f,prior+float(delta)/1000000.f);
        require(samples.size()<4096 && samples.emplace(step-issued,std::bit_cast<Word>(elapsed)).second,
                "Invalid live camera sample.");
    }
    bool finished(Word step) const {
        if (!active() || step<=issued) return false;
        const auto it=samples.upper_bound(step-issued);
        return it!=samples.begin() && seconds(std::prev(it)->second)>=float(duration)/1000.f;
    }
    std::optional<VectorBits> sample(Word step,unsigned axis,std::array<float,3>* speed=nullptr) const {
        if (step<=issued || !paths[axis]) return std::nullopt;
        const auto& path=*paths[axis];
        if (finished(step)) return path.end;
        const auto it=samples.find(step-issued);
        if (it==samples.end()) return std::nullopt;
        if (!it->second) return path.start;
        if (!duration) return std::nullopt;
        // Existing millisecond traces keep their original rounding path.
        if (!binary_seconds) {
            const float u=float(it->second)/float(duration);
            const float u2=u*u,u3=u2*u,u4=u3*u;
            const float weight=(6.f*u2-8.f*u3)+3.f*u4;
            VectorBits result{};
            for (unsigned i=0;i<3;++i) {
                const auto a=std::bit_cast<float>(path.start[i]),b=std::bit_cast<float>(path.end[i]);
                const float distance=(b-a)*weight;
                result[i]=std::bit_cast<Word>(a+distance);
            }
            return result;
        }
        // Zero terminal velocity and acceleration. On a second move preserve
        // the first segment's position and derivative at the same clock sample.
        auto basis=[](float t) {
            const float q=t*t*.5f;
            return std::array{q,(q*t)*(1.f/3.f),(q*q)*(1.f/6.f)};
        };
        const float d=float(duration)/1000.f;
        const auto [q,g,p]=basis(d);
        const float w=d*g-q*q, y=q*d-g, z=q-d*d;
        const float inv=1.f/((q*w+g*y)+p*z);
        const float t=seconds(it->second);
        const auto [t2,t3,t4]=basis(t);
        VectorBits result{};
        for (unsigned i=0;i<3;++i) {
            const auto a=std::bit_cast<float>(path.start[i]),b=std::bit_cast<float>(path.end[i]);
            const float v=path.velocity[i],delta=(b-a)-v*d;
            const float c2=(w*inv)*delta-((g*q-p*d)*inv)*v;
            const float c3=(y*inv)*delta-((p-q*q)*inv)*v;
            const float c4=(z*inv)*delta-(y*inv)*v;
            if (speed) (*speed)[i]=((c2*t+c3*t2)+c4*t3)+v;
            const float motion=(t4*c4+t3*c3)+t2*c2;
            result[i]=std::bit_cast<Word>((v ? motion+v*t : motion)+a);
        }
        return result;
    }
    bool can_retarget(Word step) const {
        return (live_step || !following.empty()) && !first && duration==24000 &&
               paths[0] && paths[1] && step>issued;
    }
    const char* retarget(Word step,unsigned axis,VectorBits point) {
        if (axis!=unsigned(next_position.has_value())) return "camera_move_order";
        if (samples.empty() || samples.rbegin()->first!=step-issued ||
            !(seconds(samples.rbegin()->second)>0.f) || finished(step)) return "camera_clock_required";
        if (!axis) {
            next_position=point;
            return nullptr;
        }
        // Commit both axes together. Until SYS4 succeeds the old segment is intact.
        std::array<Path,2> next{};
        for (unsigned i=0;i<2;++i) {
            auto origin=sample(step,i,&next[i].velocity);
            if (!origin) return "camera_clock_required";
            next[i].start=*origin;
            next[i].end=i ? point : *next_position;
        }
        first=First{issued,{*paths[0],*paths[1]},samples.size()};
        paths={next[0],next[1]};
        samples.clear();
        samples.swap(following);
        issued=step;
        duration=10000;
        next_position.reset();
        return nullptr;
    }
};
} // namespace chl::entry
