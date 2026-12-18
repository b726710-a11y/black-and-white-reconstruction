#pragma once
#include "chl.hpp"
#include <sstream>

namespace island {
// Six plain integers. No file names, scripts or executable payloads.
struct Challenge {
    int capacity = 10, goal = 4;
    int growthSeconds = 5, refillSeconds = 6;
    int cost = 1, refill = 1;

    std::string text() const {
        std::ostringstream line;
        line << "LIVADA1 " << capacity << ' ' << goal << ' ' << growthSeconds
             << ' ' << refillSeconds << ' ' << cost << ' ' << refill << '\n';
        return line.str();
    }
    void validate() const {
        chl::require(capacity>=2 && capacity<=30 && goal>=1 && goal<=6 &&
                     growthSeconds>=1 && growthSeconds<=60 &&
                     refillSeconds>=1 && refillSeconds<=60 &&
                     cost>=1 && cost<=capacity && refill>=1 && refill<=capacity,
                     "Parametrii livezii depășesc limitele.");
    }
    static Challenge read(const std::string& data) {
        chl::require(data.size()<=64, "Fișier de provocare prea mare.");
        std::istringstream input(data);
        std::string format;
        Challenge r;
        chl::require((input>>format>>r.capacity>>r.goal>>r.growthSeconds>>r.refillSeconds
                           >>r.cost>>r.refill) && format=="LIVADA1" && data==r.text(),
                     "Format de livadă invalid.");
        r.validate();
        return r;
    }
};
}
