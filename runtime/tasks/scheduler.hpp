#pragma once

#include "sample.hpp"
#include <algorithm>
#include <cmath>
#include <optional>
#include <utility>

namespace tasks {
struct Cancellation { Word task = 0, tick = 0; };

class Scheduler {
    struct Frame { Word script, pc; };
    enum class Phase { ready, sleeping, done, cancelled };
    struct Task {
        Word due;
        Phase phase;
        std::vector<Frame> frames;
    };
    struct Event {
        Word tick, task;
        const char* operation;
        Word value;
    };

    chl::File program;
    Word requested, entry, now = 0, steps = 0, initial = 0, credits = 0;
    Cancellation cancellation;
    bool cancelled = false;
    std::map<Word, Task> tasks;
    std::vector<Event> journal;

    void log(Word task, const char* operation, Word value) {
        journal.push_back({now, task, operation, value});
    }

    Frame frame(Word script) const {
        for (const auto& s : program.scripts)
            if (s.id == script) return {s.id, s.start};
        throw std::runtime_error("unknown script ID " + std::to_string(script));
    }

    void spawn(Word script, const char* reason) {
        require(tasks.size() < 2, "synthetic task limit");
        auto id = static_cast<Word>(tasks.size() + 1);
        tasks.emplace(id, Task{now, Phase::ready, {frame(script)}});
        log(id, reason, script);
    }

    static Word integer(Word raw) {
        auto value = std::bit_cast<float>(raw);
        require(value >= 0 && value <= 1000 && std::trunc(value) == value, "unsupported literal");
        return static_cast<Word>(value);
    }

    // Only the generated one-slot program is supported. A task may yield only at an
    // empty operand stack, including inside the synchronous helper.
    void dispatch(Word id) {
        auto& task = tasks.at(id);
        if (task.phase == Phase::sleeping) log(id, "wake", task.frames.back().script);
        task.phase = Phase::ready;
        task.due = 0;
        const bool ci = program.version == 8;
        const Word plain = ci ? 1 : 0, ref = plain + 1;
        std::vector<Word> stack;
        bool address = false;
        auto pop = [&] {
            require(!stack.empty(), "empty operand stack");
            Word value = stack.back();
            stack.pop_back();
            return value;
        };
        auto store = [&] {
            credits = pop();
            log(id, "global", credits);
        };
        while (!task.frames.empty()) {
            require(++steps <= 128 && stack.size() <= 2, "synthetic instruction or operand limit");
            auto& current = task.frames.back();
            const auto& ins = program.code.at(current.pc++);
            if (ins.op == chl::Push) {
                if (ins.mode == plain && (ins.type == 2 || (ci && ins.type == 7))) {
                    stack.push_back(integer(ins.arg));
                } else {
                    require(ins.mode == ref && ins.type == (ci ? 7u : 2u)
                            && ins.arg == (ci ? bits(1) : 1), "unknown global slot");
                    stack.push_back(credits);
                }
            } else if (ins.op == chl::OffsetPush && ci && ins.mode == ref && ins.type == 7) {
                require(!address && pop() == 1 && pop() == 0, "invalid global address");
                address = true;
                stack.push_back(credits);
            } else if (ins.op == chl::OffsetPop && ci && ins.mode == ref && ins.type == 2) {
                require(address, "missing global address");
                store();
                address = false;
            } else if (ins.op == chl::Pop && ins.mode == plain && ins.type == 1) {
                pop();
            } else if (ins.op == chl::Pop && !ci && ins.mode == ref && ins.type == 2 && ins.arg == 1) {
                store();
            } else if (ins.op == chl::Add && ins.mode == plain && ins.type == 2) {
                auto right = pop();
                auto left = pop();
                require(left <= 1000 && right <= 1000, "synthetic arithmetic limit");
                stack.push_back(left + right);
            } else if (ins.op == chl::Sleep && ins.mode == plain) {
                auto delay = pop();
                require(delay && stack.empty() && !address, "invalid sleep boundary");
                task.due = now + delay;
                task.phase = Phase::sleeping;
                log(id, "sleep", task.due);
                return;
            } else if (ins.op == chl::Call && ins.type == 1) {
                require(stack.empty() && !address, "only calls without arguments are supported");
                if (chl::classify_call(program.version, ins.mode) == chl::CallKind::async) {
                    spawn(ins.arg, "start");
                } else {
                    require(task.frames.size() < 2, "synthetic frame limit");
                    task.frames.push_back(frame(ins.arg));
                    log(id, "call", ins.arg);
                }
            } else if (ins.op == chl::End && ins.mode == plain) {
                require(stack.empty() && !address, "unbalanced return");
                log(id, task.frames.size() == 1 ? "done" : "return", current.script);
                task.frames.pop_back();
            } else {
                throw std::runtime_error("unsupported operation in script " + std::to_string(current.script)
                                         + " at pc " + std::to_string(current.pc - 1));
            }
        }
        task.phase = Phase::done;
    }

public:
    explicit Scheduler(Word version, Word explicit_entry = 0)
        : program(sample(version)), requested(explicit_entry), entry(explicit_entry) {
        require(program.globals == 1 && program.autorun.size() <= 1, "unexpected synthetic layout");
        if (version == 8) {
            require(program.initializer_names_match && program.initializer_bits.size() == 2,
                    "invalid initializer layout");
            initial = credits = integer(program.initializer_bits.at(1));
        }
        if (!entry && !program.autorun.empty()) entry = program.autorun.front();
        if (entry) spawn(entry, requested ? "entry" : "autorun");
    }

    void cancel(Cancellation command) {
        require(!cancellation.task && command.task > 0 && command.task <= 2 && command.tick > now,
                "invalid cancellation request");
        // Reject an impossible pending request before it can enter a checkpoint.
        auto trial = *this;
        trial.cancellation = command;
        trial.run();
        cancellation = command;
    }

    void run(std::optional<Word> pause = {}) {
        require(!pause || *pause >= now, "cannot move time backwards");
        // Resolve cancellations before an equal-time wake. Break wake ties by creation ID.
        for (;;) {
            std::optional<std::pair<Word, Word>> next;
            for (const auto& [id, task] : tasks) {
                if (task.phase != Phase::sleeping && task.phase != Phase::ready) continue;
                auto candidate = std::pair{task.due, id};
                if (!next || candidate < *next) next = candidate;
            }
            if (!next) {
                require(cancelled || !cancellation.task, "cancellation after completion");
                require(!pause, "checkpoint requires a sleeping task");
                return;
            }
            bool interrupt = cancellation.task && !cancelled && cancellation.tick <= next->first;
            auto due = interrupt ? cancellation.tick : next->first;
            if (pause && *pause < due) {
                now = *pause;
                return;
            }
            now = due;
            if (interrupt) {
                const auto found = tasks.find(cancellation.task);
                require(found != tasks.end() && found->second.phase == Phase::sleeping,
                        "cancellation requires a sleeping task");
                auto& target = found->second;
                log(cancellation.task, "cancel", target.frames.back().script);
                target = {0, Phase::cancelled, {}};
                cancelled = true;
            } else {
                dispatch(next->second);
            }
        }
    }

    std::string report() const {
        std::ostringstream out;
        out << "{\"origin\":\"synthetic\",\"clock\":\"synthetic-ticks\",\"profile\":\""
            << (program.version == 7 ? "bw120" : "ci") << "\",\"version\":" << program.version
            << ",\"startup\":\"" << (requested ? "explicit" : entry ? "autorun" : "none")
            << "\",\"entry\":" << entry << ",\"executed\":" << (steps ? "true" : "false")
            << ",\"tick\":" << now << ",\"steps\":" << steps
            << ",\"initial_global\":" << initial << ",\"global\":" << credits
            << ",\"tasks\":[";
        for (const auto& [id, task] : tasks) {
            if (id > 1) out << ',';
            const char* phase = task.phase == Phase::sleeping ? "sleeping" :
                                task.phase == Phase::cancelled ? "cancelled" :
                                task.phase == Phase::done ? "done" : "ready";
            out << "{\"id\":" << id << ",\"status\":\"" << phase
                << "\",\"due\":" << task.due << ",\"frames\":[";
            for (std::size_t n = 0; n < task.frames.size(); ++n) {
                if (n) out << ',';
                out << '[' << task.frames[n].script << ',' << task.frames[n].pc << ']';
            }
            out << "]}";
        }
        out << "],\"journal\":[";
        for (std::size_t n = 0; n < journal.size(); ++n) {
            const auto& event = journal[n];
            if (n) out << ',';
            out << '[' << event.tick << ',' << event.task << ",\"" << event.operation
                << "\"," << event.value << ']';
        }
        out << "]}\n";
        return out.str();
    }

    std::string snapshot() const {
        std::ostringstream out;
        out << "TASK1 " << program.version << ' ' << program.tag << ' ' << requested << ' '
            << cancellation.task << ' ' << cancellation.tick << ' ' << now << '\n' << report();
        auto payload = out.str();
        return payload + "TAG " + std::to_string(chl::tag(payload)) + "\n";
    }

    // Rebuild solely from the bounded fixture and its input events. No external
    // effects occur during replay. Compare every frame, wake, value and event.
    static Scheduler restore(Word version, std::istream& source) {
        std::string raw(16385, '\0');
        source.read(raw.data(), static_cast<std::streamsize>(raw.size()));
        require(source.eof() && !source.bad(), "checkpoint read failed or exceeds 16 KiB");
        raw.resize(static_cast<std::size_t>(source.gcount()));
        auto footer = raw.rfind("\nTAG ");
        require(footer != std::string::npos, "incomplete checkpoint");
        auto fingerprint = chl::tag(std::string_view(raw).substr(0, footer + 1));
        require(raw.substr(footer + 1) == "TAG " + std::to_string(fingerprint) + "\n", "checkpoint checksum");
        std::istringstream input(raw);
        std::string schema;
        Word saved_version, requested, tick;
        std::uint64_t tag;
        Cancellation action;
        require(bool(input >> schema >> saved_version >> tag >> requested >> action.task
                     >> action.tick >> tick) && schema == "TASK1", "invalid checkpoint header");
        require(saved_version == version, "checkpoint profile mismatch");
        Scheduler restored(version, requested);
        require(restored.program.tag == tag, "checkpoint program mismatch");
        if (action.task) restored.cancel(action);
        restored.run(tick);
        require(restored.snapshot() == raw, "checkpoint replay mismatch");
        return restored;
    }
};
} // namespace tasks
