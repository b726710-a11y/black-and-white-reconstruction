#pragma once

#include <cstdint>
#include <stdexcept>
#include <string_view>
#include <sstream>

namespace chl::detail {
// Per-operation context. No ambient profile or process-wide mutable state.
struct Range {
    std::size_t first, last;
    friend std::ostream& operator<<(std::ostream& out, Range range) {
        if (range.first > range.last) return out << "empty";
        return out << range.first << ".." << range.last;
    }
};

struct Diagnostic {
    std::uint32_t version;
    const char* stage;

    [[noreturn]] void reject(const char* cause, const auto& observed, const auto& limit,
                             std::string_view reason) const {
        std::ostringstream out;
        out.precision(9);
        out << "CHL profile=" << (version == 7 ? "bw120" : version == 8 ? "ci" : "unknown")
            << " version=" << version << " stage=" << stage << " cause=" << cause
            << " observed=" << observed << " limit=" << limit << " " << reason;
        throw std::runtime_error(out.str());
    }
    void check(bool valid, const char* cause, const auto& observed, const auto& limit,
               std::string_view reason) const {
        if (!valid) reject(cause, observed, limit, reason);
    }
    void maximum(const char* cause, const auto& observed, std::size_t limit,
                 std::string_view reason) const {
        if (observed > limit) reject(cause, observed, limit, reason);
    }
    void expect(const char* cause, const auto& observed, std::size_t expected,
                std::string_view reason) const {
        if (observed != expected) reject(cause, observed, expected, reason);
    }
};

inline constexpr std::uint32_t max_steps = 100000;
} // namespace chl::detail
