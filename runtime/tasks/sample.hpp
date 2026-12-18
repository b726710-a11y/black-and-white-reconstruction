#pragma once

#include "../../engine/chl.hpp"
#include <bit>
#include <sstream>

// Only this generated, integer-valued input reaches the scheduler. No loader for user scripts.
namespace tasks {
using chl::Word;
using chl::require;

inline Word bits(float value) { return std::bit_cast<Word>(value); }

inline chl::File sample(Word version) {
    require(version == 7 || version == 8, "expected CHL 7 or 8");
    const bool ci = version == 8;
    const Word plain = version - 7, ref = plain + 1;
    std::vector<chl::Instruction> code;
    std::vector<chl::Script> scripts;
    auto script = [&](const char* name, Word id) {
        scripts.push_back({name, 1, 1, {}, static_cast<Word>(code.size()), 0, id});
    };
    auto emit = [&](Word op, Word mode, Word type = 0, Word value = 0) {
        code.push_back({op, mode, type, value, static_cast<Word>(code.size() + 1)});
    };
    auto literal = [&](float value) { emit(chl::Push, plain, 2, bits(value)); };
    auto load = [&] { emit(chl::Push, ref, ci ? 7 : 2, ci ? bits(1) : 1); };
    auto credit = [&](Word delta) {
        if (ci) {
            literal(0);
            emit(chl::Push, plain, 7, bits(1));
            emit(chl::OffsetPush, ref, 7);
        } else {
            load();
        }
        emit(chl::Pop, plain, 1);
        load();
        literal(static_cast<float>(delta));
        emit(chl::Add, plain, 2);
        if (ci) emit(chl::OffsetPop, ref, 2);
        else emit(chl::Pop, ref, 2, 1);
    };
    auto sleep = [&](float delay) { literal(delay); emit(chl::Sleep, plain); };

    // The first script is deliberately not the intended entry point.
    script("worker", 7);
    sleep(3);
    credit(100);
    emit(chl::End, plain);
    script("root", 41);
    emit(chl::Call, ref, 1, 7);       // START worker
    emit(chl::Call, plain, 1, 53);    // synchronous helper
    credit(1);
    emit(chl::End, plain);
    script("helper", 53);
    credit(2);
    sleep(1);
    credit(3);
    sleep(2); // worker was already scheduled for tick 3
    credit(10);
    emit(chl::End, plain);

    std::string raw = "LHVM";
    auto words = [&](std::initializer_list<Word> values) {
        for (auto v : values)
            for (int shift = 0; shift < 32; shift += 8)
                raw.push_back(static_cast<char>((v >> shift) & 255));
    };
    auto name = [&](const std::string& value) { raw.append(value).push_back('\0'); };
    words({version, 1});
    name("credits");
    words({static_cast<Word>(code.size())});
    for (auto i : code) words({i.op, i.mode, i.type, i.arg, i.line});
    if (ci) words({0});
    else words({1, 41});
    words({static_cast<Word>(scripts.size())});
    for (const auto& s : scripts) {
        name(s.name);
        name("synthetic");
        words({s.kind, s.globals, 0, s.start, s.parameters, s.id});
    }
    words({0}); // data bytes
    if (ci) {
        words({0});
        raw.append(512 * 8, '\0');
        words({2, 2, bits(0)});
        name("");
        words({2, bits(9)});
        name("credits");
    }
    std::istringstream input(raw);
    return chl::read(input, version);
}
} // namespace tasks
