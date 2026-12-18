#pragma once

#include "../../engine/chl.hpp"
#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <set>
#include <span>
#include <sstream>

namespace tasks {
struct WaitCursor {
    chl::Word script, next, wait, timer;
};

// Timing only. Signals are inert integer pairs in place of external calls.
// Validate the whole shape before exposing the timeline or advancing a clock.
inline std::string wait_plan(const chl::File& program, std::span<const WaitCursor> cursors = {}) {
    using namespace chl;
    const auto& code = program.code;
    const Word plain = program.version - 7;
    const bool calls = program.scripts.size() == 3 && program.autorun.size() == 1;
    require((calls || (program.scripts.size() == 2 && program.autorun.size() == 2)) &&
            !program.tasks && !program.globals &&
            !program.data_bytes && (program.version == 7 ||
            (program.initializer_bits.size()==1 && !program.initializer_bits[0])),
            "expected two automatic tracks or a parent and two children without state");
    const bool resume = !cursors.empty();
    require(!resume || cursors.size() == program.scripts.size(), "incomplete wait cursors");
    // At equal deadlines task creation order takes precedence over script IDs.
    using Event = std::array<Word,4>;
    std::vector<Event> events;
    std::set<Word> scheduled;
    // The synchronous branch determines the parent's return time. Plan the
    // independent branch last, preserving its original creation rank.
    Word sibling = 0, sibling_start = 0, parent_return = 0;
    auto plan = [&](auto&& self, Word id, Word start_tick, Word rank) -> Word {
        require(scheduled.insert(id).second, "recursive or repeated wait target");
        std::size_t i = 0;
        while (i < program.scripts.size() && program.scripts[i].id != id) ++i;
        require(i < program.scripts.size(), "unknown wait target");
        const auto& script = program.scripts[i];
        require(id == script.id && script.kind == 1 && !script.parameters && script.locals.empty(),
                "unexpected wait entry");
        const auto end = i+1 == program.scripts.size() ? static_cast<Word>(code.size()) : program.scripts[i+1].start;
        auto pc = script.start;
        auto take = [&](Word op, Word mode, Word type, Word arg) {
            require(pc < end, "missing wait signal");
            const auto& instruction = code.at(pc++);
            require(instruction.op == op && instruction.mode == mode &&
                    instruction.type == type && instruction.arg == arg, "unsupported wait signal sequence");
        };
        take(Except, plain, 1, end-2);
        take(EndExcept, plain+1, 1, 0);
        const auto cursor = resume ? cursors[rank-1] : WaitCursor{};
        const bool caller = calls && rank == 1;
        if (resume) {
            require(cursor.script == id && cursor.next >= 2 && cursor.wait == (caller ? 3u : 0u),
                    "invalid wait cursor or dependency");
            // At most 32 two-second waits and the activation/return updates.
            require(cursor.timer >= 2 && cursor.timer <= 32*20+4, "invalid wait timer");
        }
        Word due = resume ? 0 : start_tick, index = 0, elapsed = 1, children = 0;
        bool active = !resume;
        for (;;) {
            take(Push, plain, 1, index);
            take(Pop, plain, 1, 0);
            if (active) events.push_back({due, rank, id, index});
            if (pc+4 == end) break;
            require(pc < end && ++index <= 32, "wait signal count outside budget");
            if (code[pc].op == Call) {
                const auto& call = code[pc++];
                const bool async = classify_call(program.version,call.mode) == CallKind::async;
                require(calls && rank == 1 && call.type == 1 && children < 2 &&
                        async == (children == 0), "expected START then synchronous CALL in parent");
                ++children;
                if (async) {
                    require(!scheduled.contains(call.arg), "recursive wait target");
                    sibling = call.arg;
                    sibling_start = due+1;
                } else {
                    if (resume) {
                        require(index == cursor.next, "caller cursor outside synchronous call");
                        active = true;
                        elapsed = cursor.timer-2;
                    }
                    const Word finished = self(self, call.arg, due+1, 3);
                    // This is a measurement hypothesis for the bounded wait pattern.
                    // The timer has advanced beyond the externally visible blocked interval.
                    elapsed += finished+1-due+2;
                    parent_return = due = finished+1;
                }
                continue;
            }
            const Word start = pc;
            const auto raw = code.at(pc).arg;
            take(Push, plain, 2, raw);
            take(Sleep, plain, 2, 0);
            take(Jz, plain, 1, start);
            const auto duration = std::bit_cast<float>(raw);
            require(std::isfinite(duration) && duration >= 0 && duration <= 2, "unsupported wait duration");
            // For the observed entries the first test is already one update
            // into its timer. Later waits start fresh, even after a zero wait.
            const Word updates = static_cast<Word>(duration * 10.0f);
            if (!active) {
                // Validate earlier instructions without scheduling any prefix.
                if (index < cursor.next) continue;
                require(!caller, "caller cursor outside synchronous call");
                elapsed = cursor.timer-2;
                require(elapsed < updates, "expired wait timer");
                active = true;
            }
            if (updates > elapsed) {
                const Word deadline = due + updates-elapsed;
                // In the measured overlap a sleeping sibling advances one
                // extra timer unit. A signal already due on return stays put.
                const bool overlap = id == sibling && due < parent_return && parent_return < deadline;
                due = deadline - (overlap ? 1u : 0u);
            }
            elapsed = 0;
        }
        require(active, "unreached wait cursor");
        take(EndExcept, plain, 1, 0);
        take(Jmp, plain+1, 1, end-1);
        take(IterExcept, plain, 1, 0);
        take(End, 0, 0, 0);
        return due;
    };
    Word rank = 0;
    for (auto id : program.autorun) plan(plan, id, 0, ++rank);
    if (sibling) plan(plan, sibling, sibling_start, 2);
    require(scheduled.size() == program.scripts.size(), "unreached wait entry");
    std::sort(events.begin(), events.end());
    std::ostringstream out;
    out << "{\"profile\":\"" << (program.version == 7 ? "bw120" : "ci")
        << "\",\"unit\":\"host-update\",\"events\":[";
    bool comma = false;
    for (const auto& [due, rank, id, index] : events) {
        if (comma) out << ',';
        out << '[' << due << ',' << id << ',' << index << ']';
        comma = true;
    }
    out << "]}\n";
    return out.str();
}
} // namespace tasks
