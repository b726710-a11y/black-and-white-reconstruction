#pragma once
#include "world.hpp"
#include <cmath>

namespace chl::entry {

// The two BW 1.20 reversed paths used by script 185. Keep the two
// guides distinct: the camera position supplies the clock, the focus
// supplies the horizontal coordinates returned by SYS23.
class WhalePaths {
public:
    static constexpr Word limit=314;
private:
    using Point=std::array<float,3>;
    struct Path {
        VectorBits marker{};
        Word last=0;
        std::array<VectorBits,limit+1> samples{};
    };
    struct Guide {
        std::array<Point,10> knots{};
        std::array<std::array<Point,2>,10> controls{};
        std::array<float,10> time{};
        bool decode(std::string_view block,unsigned n) {
            if (block.size()!=36+44*n || read_word(block,0)!=(99u<<16)+block.size() ||
                read_word(block,4)!=n) return false;
            auto scalar=[&](unsigned at){ return std::bit_cast<float>(read_word(block,at)); };
            // Serialized addresses have no meaning here. Arrays follow
            // the 36-byte guide header in a fixed order.
            for (unsigned i=0;i<n;++i) {
                for (unsigned axis=0;axis<3;++axis) {
                    const unsigned base=36+axis*4;
                    knots[i][axis]=scalar(base+12*i);
                    for (unsigned c=0;c<2;++c) {
                        controls[i][c][axis]=scalar(base+12*(n+2*i+c));
                        if (!camera_component(std::bit_cast<Word>(controls[i][c][axis]))) return false;
                    }
                    if (!camera_component(std::bit_cast<Word>(knots[i][axis]))) return false;
                }
                time[i]=scalar(36+36*n+4*i);
                if (scalar(36+40*n+4*i)!=10.f ||
                    !(i ? (time[i]>time[i-1]+1.f && time[i]<20000.f) : time[i]==0.f)) return false;
            }
            // A valid 96-sample guide need only cover sample 96 at 9500 ms.
            // Longer scenes retain the last complete point after motion ends.
            return read_word(block,16)==Word(time[n-1]) && time[n-1]>9500.f;
        }
        Point point(unsigned i,float t,bool focus) const {
            const float s=1.f-t, a=s*s, b=t*t;
            const float w0=a*s,w1=a*t*3.f,w2=b*s*3.f,w3=b*t;
            Point result{};
            for (unsigned axis=0;axis<3;++axis) {
                const float start=knots[i][axis]*w0, end=knots[i+1][axis]*w3;
                const float p=controls[i][0][axis]*w1, q=controls[i][1][axis]*w2;
                // Addition order is visible in the fixed-point X coordinate.
                result[axis]=focus && !axis ? ((q+p)+end)+start : ((end+q)+p)+start;
            }
            return result;
        }
    };
    static float distance(const Point& a,const Point& b) {
        const float dx=a[0]-b[0],dy=a[1]-b[1],dz=a[2]-b[2];
        return std::sqrt((dz*dz+dy*dy)+dx*dx);
    }
    static bool sample(Path& path,const Guide& clock,const Guide& focus,unsigned n) {
        for (unsigned axis=0;axis<3;++axis)
            path.marker[axis]=std::bit_cast<Word>(focus.knots[0][axis]);
        unsigned segment=0,previous=n;
        std::array<float,128> lengths{};
        for (Word tick=0;tick<=limit;++tick) {
            const float ms=float(tick ? tick-1 : 0)*100.f;
            while (segment+1<n && clock.time[segment+1]<ms) ++segment;
            // The object remains valid at the last complete 100 ms
            // sample. No additional read of the final spline knot occurs.
            if (segment+1>=n) {
                path.samples[tick]=path.samples[tick-1];
                continue;
            }
            path.last=tick;
            if (previous!=segment) {
                auto from=clock.knots[segment];
                for (unsigned j=1;j<=127;++j) {
                    const auto to=clock.point(segment,float(j)*(1.f/127.f),false);
                    lengths[j]=lengths[j-1]+distance(from,to);
                    from=to;
                }
                if (!(lengths[127]>0.f)) return false;
                for (unsigned j=1;j<127;++j) lengths[j]=lengths[j]*127.f/lengths[127];
                lengths[127]=1.f;
                previous=segment;
            }
            const auto length=distance(clock.knots[segment+1],clock.knots[segment]);
            if (!(length>0.f)) return false;
            const float span=(clock.time[segment+1]-clock.time[segment])*.001f;
            const float elapsed=(ms-clock.time[segment])*.001f;
            const float accel=2.f*(length-10.f*span)/(span*span);
            const float fraction=(10.f+.5f*(accel*elapsed))*elapsed/length;
            if (!(fraction>=0.f && fraction<1.f)) return false;
            // Keep the measured binary32 weighting, including the different
            // scales of the fraction and the two sampled length entries.
            // Algebraic simplification loses the rounding at this step.
            const auto j=unsigned(fraction*127.f);
            if (j>=127 || lengths[j]==lengths[j+1]) return false;
            const float weight=(lengths[j+1]-fraction)/(lengths[j+1]-lengths[j]);
            const float t=(1.f-weight)*lengths[j+1]+weight*lengths[j];
            if (!(t>=0.f && t<=1.f)) return false;
            const auto xyz=focus.point(segment,t,true);
            for (unsigned axis:{0u,2u}) {
                if (!(xyz[axis]>=0.f && xyz[axis]<=4096.f)) return false;
                const Word fixed=Word(xyz[axis]*(65536.f/10.f));
                path.samples[tick][axis]=std::bit_cast<Word>(float(fixed)*(10.f/65536.f));
            }
        }
        return true;
    }
    static constexpr std::size_t extent=150536;
    std::array<Path,2> pair{};
    bool ready=false;
public:
    static WhalePaths read(std::string_view raw) {
        WhalePaths result;
        if (raw.size()!=extent || !raw.starts_with("LiOnHeAdEDITOR") || raw[14]) return {};
        std::size_t at=8;
        unsigned loaded=0;
        while (at<raw.size()) {
            if (raw.size()-at<36) return {};
            const auto name=raw.substr(at,7);
            const auto size=read_word(raw,at+32);
            at+=36;
            if (size>raw.size()-at) return {};
            if ((name=="Track20" || name=="Track21") && !raw[at-29]) {
                const unsigned k=name.back()-'0', n=10-k, width=36+44*n;
                if ((loaded&(1u<<k)) || size!=4+2*width || read_word(raw,at)) return {};
                Guide clock,focus;
                if (!clock.decode(raw.substr(at+4,width),n) ||
                    !focus.decode(raw.substr(at+4+width,width),n) ||
                    !sample(result.pair[k],clock,focus,n)) return {};
                loaded|=1u<<k;
            }
            at+=size;
        }
        result.ready=loaded==3;
        return result;
    }
    static WhalePaths read(std::istream& source) {
        std::string raw(extent+1,'\0');
        source.read(raw.data(),raw.size());
        if (!source.eof() || std::size_t(source.gcount())!=extent) return {};
        raw.resize(extent);
        return read(raw);
    }
    bool available() const { return ready; }
    bool accepts(Word track,const VectorBits& marker) const {
        return ready && (track==20 || track==21) && pair[track-20].marker==marker;
    }
    Word last_motion(Word track) const { return pair.at(track-20).last; }
    VectorBits position(Word track,Word elapsed) const {
        require(ready && (track==20 || track==21) && elapsed<=limit,"Unverified BW whale path.");
        return pair[track-20].samples[elapsed];
    }
};

} // namespace chl::entry
