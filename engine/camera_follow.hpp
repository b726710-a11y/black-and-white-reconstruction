#pragma once
#include "camera_flight.hpp"
#include "resident_motion.hpp"

namespace chl::entry {

// Measured second walk, before the next change of heading. The camera
// interpolates the last two completed poses, not the VM's next position.
struct CameraFollow {
    using Pose=std::array<VectorBits,2>;
    Word id,task,issued;
    Pose pose;
    std::array<float,3> offset{};
    bool active=false,reset=false,stationary=false;
    // At the cut both position and focus are set twice before a new
    // flight. The second pair seeds two curves with distinct durations.
    unsigned replacements=0;
    std::array<CameraFlight,2> departure{};
    // At the shoreline a cut starts a new position curve. Focus stays
    // fixed for ten updates and starts its own clock later. A redirection
    // must inherit the raw derivative, before the terrain correction.
    unsigned sea_moves=0;
    VectorBits fixed_focus{};
    Pose waiting{};
    void hold(VectorBits position,VectorBits focus) {
        waiting={position,focus};
        departure={};
        stationary=false;
        ++sea_moves;
    }

    bool sea_path(unsigned axis,Word step,VectorBits to,float seconds,
                  const std::array<std::optional<VectorBits>,2>& start) {
        std::array<float,3> velocity{};
        VectorBits from{};
        if (!sea_moves) {
            if (axis || !start[0] || !start[1] || !departure[0].active() ||
                !departure[1].active() || (seconds!=3.f && seconds!=6.f)) return false;
            from=*start[0];
            fixed_focus=*start[1];
            departure={};
        } else if (sea_moves==1) {
            if (axis!=1 || !departure[0].active() || departure[1].active() ||
                seconds!=5.f || step!=departure[0].issued+10) return false;
            from=fixed_focus;
        } else if (sea_moves==2) {
            if (axis || !departure[1].active() || seconds!=3.f ||
                step!=departure[1].issued+19) return false;
            const auto prior=departure[0].sample(step,0,&velocity);
            if (!prior) return false;
            from=*prior;
        } else if (sea_moves==3 || sea_moves==4) {
            // The cut replaces both starts before either motion. Unlike
            // the prior change of destination it carries no derivative.
            if (axis!=sea_moves-3 || seconds!=1.8f || !start[0] || !start[1] ||
                (axis ? step!=departure[0].issued : step!=departure[0].issued+25)) return false;
            from=*start[axis];
        } else if (sea_moves==5) {
            if (axis || seconds!=5.f || !start[0] || !start[1] || step!=departure[0].issued+18)
                return false;
            from=*start[0];
            fixed_focus=*start[1];
            departure={};
        } else if (sea_moves==7 || sea_moves==8) {
            if (axis!=sea_moves-7 || seconds!=8.f || (axis && step!=departure[0].issued)) return false;
            from=waiting[axis];
        } else if (sea_moves==9 || sea_moves==10) {
            // Redirect both curves together. The old samples and speeds
            // precede the camera's terrain clearance.
            if (axis!=sea_moves-9 || seconds!=(axis ? 12.f : 15.f) ||
                step!=departure[axis].issued+35) return false;
            const auto prior=departure[axis].sample(step,axis,&velocity);
            if (!prior) return false;
            from=*prior;
        } else return false;
        auto& curve=departure[axis];
        curve={};
        curve.paths[axis]=CameraFlight::Path{from,to,velocity};
        curve.live_step=curve.issued=step;
        curve.duration=seconds==1.8f ? 1800u : Word(seconds)*1000;
        stationary=false;
        ++sea_moves;
        return true;
    }

    bool set_path(unsigned axis,Word step,VectorBits from,VectorBits to,float seconds) {
        if (replacements!=2 || axis>=2 || departure[axis].active() ||
            (axis && !departure[0].active()) || seconds!=(axis ? 20.f : 40.f)) return false;
        auto& curve=departure[axis];
        curve.paths[axis]=CameraFlight::Path{from,to};
        curve.live_step=curve.issued=step;
        curve.duration=Word(seconds)*1000;
        return true;
    }
    void advance(Word step,Word delta,const Ground& ground) {
        if (sea_moves==7 || sea_moves==16) {
            pose=waiting;
            clearance(pose,ground,true);
            return;
        }
        for (unsigned axis=0;axis<2;++axis) {
            auto& curve=departure[axis];
            if (axis==1 && (sea_moves==1 || sea_moves==6 || sea_moves==12)) {
                pose[1]=fixed_focus;
                continue;
            }
            curve.sample_us(step,delta);
            pose[axis]=curve.sample(step,axis).value();
        }
        clearance(pose,ground,sea_moves>=7);
        stationary=departure[0].finished(step) && departure[1].finished(step);
    }

    static void clearance(Pose& p,const Ground& ground,bool coastal=false) {
        const float x=std::bit_cast<float>(p[0][0]),z=std::bit_cast<float>(p[0][2]);
        if (x<0 || z<0 || x>4096 || z>4096) return;
        const auto a=Word(x*(65536.f/10.f)),b=Word(z*(65536.f/10.f));
        const float surface=coastal ? ground.resident_shore_height(a,b) : ground.height(a,b);
        const float lift=surface+1.f-std::bit_cast<float>(p[0][1]);
        if (lift>0) for (auto& point:p)
            point[1]=std::bit_cast<Word>(std::bit_cast<float>(point[1])+lift);
    }
    void orbit(int heading,float radius,float degrees) {
        auto diff=[&](unsigned i) {
            return std::bit_cast<float>(pose[0][i])-std::bit_cast<float>(pose[1][i]);
        };
        constexpr float pi=std::numbers::pi_v<float>;
        const float pitch=std::max(pi/13.f,std::atan2(diff(1),std::hypot(diff(0),diff(2))));
        const float angle=pi/2.f-(float(heading)-degrees*(2048.f/360.f))*(pi/1024.f);
        const float horizontal=std::cos(pitch);
        offset={radius*(std::sin(angle)*horizontal),radius*std::sin(pitch),
                radius*(std::cos(angle)*horizontal)};
        active=true;
    }
    void sample(const ResidentMotion& walk,Word millis,const Ground& ground) {
        require(active && walk.next>=3 && walk.next<=walk.path.size() && walk.next<127 && millis<100,
                "Invalid follow sample.");
        auto location=[](ResidentMotion::Point p) {
            return VectorBits{ResidentMotion::horizontal(p.x),p.height,ResidentMotion::horizontal(p.z)};
        };
        const auto a=location(walk.path[walk.next-2]),b=location(walk.path[walk.next-3]);
        const float u=float(millis)*.01f;
        for (unsigned i=0;i<3;++i) {
            float center=u*std::bit_cast<float>(a[i])+(1.f-u)*std::bit_cast<float>(b[i]);
            // Vertical center measured independently on a stationary
            // resident of subtype 52, scale 0.7. Other models need bounds.
            if (i==1) center+=.5776081681251526f;
            pose[1][i]=std::bit_cast<Word>(center);
            pose[0][i]=std::bit_cast<Word>(center+offset[i]);
        }
        clearance(pose,ground);
    }
};

} // namespace chl::entry
