#pragma once
#include "ground.hpp"
#include <cmath>
#include <numbers>

namespace chl::entry {

// Measured BW 1.20 free movement. Keep the integer position until SYS23
// asks for coordinates. Repeatedly converting the returned float loses bits.
struct ResidentMotion {
    struct Point { Word x,z,height; };
    static Word horizontal(Word cell) {
        return std::bit_cast<Word>(float(cell)*(10.f/65536.f));
    }
    static int quadrant_angle(int dx,int dz) {
        const int ax=std::abs(dx),az=std::abs(dz);
        const int ratio=(256*std::min(ax,az))/std::max(ax,az);
        constexpr auto turn=std::numbers::pi/1024.;
        const int octant=int(std::atan(double(ratio)/256.)/turn);
        return ax<az ? 512-octant : octant;
    }
    static std::array<int,2> direction(int dx,int dz,int speed) {
        const int angle=quadrant_angle(dx,dz);
        constexpr auto turn=std::numbers::pi/1024.;
        auto component=[&](int direction,int delta) {
            const int amplitude=int(std::sin(direction*turn)*65536.);
            const int signed_speed=delta<0 ? -speed : speed;
            // Shift the signed product. A negative step rounds down.
            return (amplitude*signed_speed)>>12;
        };
        return {component(512-angle,dx),component(angle,dz)};
    }
    std::vector<Point> path;
    std::size_t next=0;
    int heading=0;
    Word stride=0;
    // A rate written at rest is readable immediately. Keep the completed
    // path's stride for the pose until the next destination is accepted.
    Word pending_stride=0;
    Word restarted_at=0;
    bool alternate_walk=false;
    bool copied_target=false;
    bool fast_redirect() const {
        return copied_target && !alternate_walk && stride==3932 && !arrived();
    }
    Word walk_action(bool old_redirect=false) const {
        if (arrived()) return 385;
        if (alternate_walk) return 379;
        // Control 585 captured the fast redirected walk before arrival.
        // The slow variant retained 427. Releases 036 and 037 recorded
        // that value at either speed in their journal digests.
        if (fast_redirect() && !old_redirect) return 383;
        // Only the two measured listener commands accept these strides.
        if (restarted_at && stride==2621) return 384;
        if (restarted_at && stride==3276) return 383;
        return 427;
    }
    Word current_stride() const { return pending_stride ? pending_stride : stride; }
    bool rate_set=false;
    static Word initial_stride(Word subtype) { return subtype==49 ? 1311 : 1475; }
    bool arrived() const { return next==path.size(); }
    // Compute a bounded path before admitting a command. An unsupported
    // route must leave the operands and the last position untouched.
    bool plan(Word rate,Word x,Word z,Point target,const Ground& ground,bool second=false) {
        stride=rate;
        const auto square=[](std::int64_t n) { return n*n; };
        const auto dist=[&] {
            return square(int(target.x)-int(x))+square(int(target.z)-int(z));
        };
        if (dist()<square(13107) || dist()>square(second ? 1022361 : 203162)) return false;
        heading=quadrant_angle(int(target.x)-int(x),int(target.z)-int(z));
        if (target.x<x) heading=1024-heading;
        if (target.z<z) heading=(2048-heading)%2048;
        int ux=0,uz=0;
        for (unsigned i=0;i<(second ? 550u : 160u);++i) {
            if (i%127==0) {
                const auto step=direction(int(target.x)-int(x),int(target.z)-int(z),stride>>4);
                ux=step[0];
                uz=step[1];
            }
            if (int(x)+ux<0 || int(z)+uz<0) return false;
            x=Word(int(x)+ux);
            z=Word(int(z)+uz);
            if (dist()<=square(stride)) {
                path.push_back(target);
                return true;
            }
            if (x>26843546 || z>26843546) return false;
            const auto h=second ? ground.resident_shore_height(x,z) : ground.height(x,z);
            path.push_back({x,z,std::bit_cast<Word>(h)});
        }
        return false;
    }
};

} // namespace chl::entry
