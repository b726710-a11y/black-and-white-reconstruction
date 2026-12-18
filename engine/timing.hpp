#pragma once
#include <algorithm>
#include <cstdint>

namespace chl {
// Carry fractional steps as integers. Frame boundaries may vary without
// moving a deadline across the 60 Hz simulation boundary.
class Clock {
    static constexpr std::uint64_t second = 1'000'000'000;
    std::uint64_t fraction = 0;
public:
    static constexpr int hz = 60;
    unsigned frames(std::uint64_t nanoseconds) {
        // A suspended desktop must not simulate hours on wake.
        fraction += std::min(nanoseconds, second/5) * hz;
        const auto count = fraction / second;
        fraction %= second;
        return static_cast<unsigned>(count);
    }
};
}
