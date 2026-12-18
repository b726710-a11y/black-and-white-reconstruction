#pragma once
#include "chl.hpp"
#include <bit>
#include <cmath>
#include <ostream>

namespace chl::entry {
// An issued command can survive the issuing script. The marker is
// represented by its fixed ground cell and binary32 vertical offset.
// The world and script may use different IDs for exactly this target.
struct RelativeAction {
    Word code=0,x=0,z=0,height_offset=0;
    void write(std::ostream& out) const {
        out << ",\"relative_action\":";
        if (!code) out << "null";
        else out << "{\"code\":" << code << ",\"target\":[" << x << ',' << z << ','
                 << height_offset << "],\"effect_verified\":false}";
    }
};

// Three independent binary32 fields in the second CI record. The two
// persisted layouts use different orders. Keep the keys explicit here.
struct RelativeValues {
    Word key18=0,key19=0,key20=0;
    bool operator==(const RelativeValues&) const = default;

    static bool supports(Word key) { return key>=18 && key<=20; }
    Word& field(Word key) {
        if (key==18) return key18;
        if (key==19) return key19;
        if (key==20) return key20;
        throw std::invalid_argument("Unknown relative property");
    }

    static bool measured(Word key,Word value) {
        const auto v=std::bit_cast<float>(value);
        return (key==18 && (v==1.f || v==.75f)) ||
               (key==19 && (v==.51f || v==.25f)) ||
               (key==20 && (v==.5f || v==.4f));
    }

    void validate(detail::Diagnostic diag) const {
        for (auto v:{key18,key19,key20})
            diag.check(std::isfinite(std::bit_cast<float>(v)),"relative_scalar",v,
                       "finite","Nonfinite field on the second companion.");
    }

    void write(std::ostream& out) const {
        out << ",\"relative_values\":{\"18\":" << key18 << ",\"19\":" << key19
            << ",\"20\":" << key20 << '}';
    }
};
}
