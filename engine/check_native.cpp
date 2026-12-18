// Synthetic host declarations only. No executable callbacks or game data.
#include "chl.hpp"
#include <iostream>

namespace {
using namespace chl;
void check(bool valid) {
    if (!valid) throw std::runtime_error("native interface check failed");
}

void rejected(const File& file, const NativeCatalog& required, const NativeCatalog& offered,
              std::string_view cause) {
    try {
        verify_native(file, 0, required, offered);
    } catch (const std::runtime_error& failure) {
        const std::string_view message(failure.what());
        check(message.find(file.version == 7 ? "profile=bw120" : "profile=ci") != message.npos);
        check(message.find("script=42 pc=0 sys=9") != message.npos);
        check(message.find("cause=" + std::string(cause) + " ") != message.npos);
        return;
    }
    throw std::runtime_error("accepted a missing or incompatible SYS contract");
}

void explicit_entry(Word version) {
    const Word m = version-7;
    File f{};
    f.version = version;
    f.initializers = version == 8 ? 1 : 0;
    f.scripts = {{"First", 1, 0, {}, 0, 0, 11}, {"Second", 1, 0, {"amount"}, 6, 1, 17}};
    f.code = {{Except,m,1,4,0}, {EndExcept,m+1,1,0,0}, {EndExcept,m,1,0,0},
              {Jmp,m+1,1,5,0}, {IterExcept,m,1,0,0}, {End,0,0,0,0},
              {Except,m,1,11,0}, {Pop,m+1,2,1,0}, {EndExcept,m+1,1,0,0},
              {EndExcept,m,1,0,0}, {Jmp,m+1,1,12,0}, {IterExcept,m,1,0,0}, {End,0,0,0,0}};
    check(invoke(f, "Second", {9.5f}).locals.at("amount") == 9.5f);
    check(f.autorun.empty());
    auto reject = [](auto action, std::string_view cause) {
        try {
            action();
        } catch (const std::runtime_error& failure) {
            check(std::string_view(failure.what()).find(cause) != std::string_view::npos);
            return;
        }
        throw std::runtime_error("implicit or invalid startup");
    };
    reject([&] { execute(f); }, "cause=autorun ");
    reject([&] { invoke(f, "Missing", {}); }, "cause=function ");
    reject([&] { invoke(f, "Second", {}); }, "cause=arguments ");
    f.code[1] = {Sys, m, 0, 9, 0};
    reject([&] { invoke(f, "Second", {9.5f}); }, "cause=native_id ");
}
} // namespace

int main() {
    // The same number has different meanings in two host-supplied catalogs.
    const NativeCatalog required{
        {{7, 9}, {"SAMPLE_COLOR", 0, 0, {"pixel", "channel"}, "scalar"}},
        {{8, 9}, {"CALL", 1, 2, {"event", "delay"}, "ticket"}},
    };
    for (Word profile : {7u, 8u}) {
        explicit_entry(profile);
        const NativeKey key{profile, 9};
        const auto& expected = required.at(key);
        File f{};
        f.version = profile;
        f.scripts.push_back({"Probe", 1, 0, {}, 0, 0, 42});
        f.code.push_back({Sys, expected.mode, expected.encoded_type, 9, 0});
        NativeCatalog offered{{key, expected}};
        verify_native(f, 0, required, offered);
        rejected(f, {}, offered, "native_id");
        rejected(f, required, {}, "native_id");
        rejected(f, required, {{{15u-profile, 9}, expected}}, "native_id");
        auto mismatch = [&](const char* reason, auto edit) {
            auto bad = offered;
            edit(bad.at(key));
            rejected(f, required, bad, reason);
        };
        mismatch("native_symbol", [](auto& value) { value.symbol = "OTHER"; });
        mismatch("native_mode", [](auto& value) { ++value.mode; });
        mismatch("native_type", [](auto& value) { ++value.encoded_type; });
        mismatch("native_arity", [](auto& value) { value.arguments.pop_back(); });
        mismatch("native_argument", [](auto& value) { std::swap(value.arguments[0], value.arguments[1]); });
        mismatch("native_result", [](auto& value) { value.result = "void"; });
        auto unknown = required;
        unknown.at(key).arguments[0].clear();
        rejected(f, unknown, unknown, "native_signature");
        ++f.code.front().type;
        rejected(f, required, offered, "native_type");
        --f.code.front().type;
        f.code.front().op = Call;
        rejected(f, required, offered, "native_opcode");
    }
    std::cout << "synthetic signatures and explicit entries passed\n";
}
