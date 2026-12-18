#pragma once

#include "chl_diagnostic.hpp"
#include <cstdint>
#include <istream>
#include <map>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace chl {
using Word = std::uint32_t;
enum Op : Word {
    End = 0, Jz, Push, Pop, Add, Sys, Sub, Neg, Mul, Div, Mod, Not, And, Or,
    Eq, Ne, Ge, Le, Gt, Lt, Jmp, Sleep, Except, Cast, Call, EndExcept,
    ReturnExcept, IterExcept, BreakExcept, Swap, Dup, Nop, OffsetPush, OffsetPop, RefPush
};

enum class CallKind { sync, async };

namespace detail {
float binary(Word op,float a,float b,Diagnostic diagnostic);
}

inline CallKind classify_call(Word version, Word mode) {
    const detail::Diagnostic diag{version, "verify"};
    diag.check(version == 7 || version == 8, "version", version, detail::Range{7, 8}, "Profil necunoscut.");
    const Word plain = version - 7;
    diag.check(mode == plain || mode == plain+1, "call_mode", mode, detail::Range{plain, plain+1},
               "Mod necunoscut pentru operația 24.");
    return mode == plain ? CallKind::sync : CallKind::async;
}

struct Instruction {
    Word op, mode, type, arg, line;
};

struct Script {
    std::string name;
    Word kind, globals;
    std::vector<std::string> locals;
    Word start, parameters, id;
};

struct File {
    Word version, globals;
    std::uint64_t tag;
    std::vector<Instruction> code;
    std::vector<Word> autorun;
    std::vector<Script> scripts;
    Word data_bytes, tasks = 0, initializers = 0;
    Word source_files = 0;
    bool initializer_names_match = false;
    std::vector<bool> global_continuation{};
    std::vector<Word> initializer_bits{};
    std::string reserved_name;
};

// Trusted declarations are supplied by the host. A match checks compatibility
// only. It never binds or invokes code from a script or a data package.
using NativeKey = std::pair<Word, Word>;  // CHL version, SYS ID
struct NativeSignature {
    std::string symbol;
    Word mode, encoded_type;
    std::vector<std::string> arguments;
    std::string result;
};
using NativeCatalog = std::map<NativeKey, NativeSignature>;
void verify_native(const File& file, Word pc, const NativeCatalog& declarations,
                   const NativeCatalog& implementations);

// FNV-1a is for accidental mismatches between local files, not authentication.
inline std::uint64_t tag(std::string_view bytes) {
    std::uint64_t hash = 14695981039346656037ull;
    for (unsigned char c : bytes) hash = (hash ^ c) * 1099511628211ull;
    return hash;
}

inline void require(bool test, const char* reason) {
    if (!test) throw std::runtime_error(reason);
}

File read(std::istream& source, Word version);
// Optional lossless fields for local translation. Ordinary audits and the VM
// do not need to retain paths, the data section or unused task slots.
struct Layout {
    std::vector<std::string> globals, sources, initializer_names;
    std::string data;
    std::vector<std::pair<Word,Word>> task_slots;
};
File read_full(std::istream& source, Word version, Layout& layout);
std::string inspect_save(std::istream& program, std::istream& snapshot, Word version);
using Variables = std::map<std::string, float>;
struct Execution {
    Word steps = 0;
    float last = 0;
    Variables locals;
    std::string called;
    Variables returned;
};
Execution execute(const File& file);
Execution invoke(const File& file, std::string_view script, const std::vector<float>& args);
std::string audit(const File& file);
std::string classify(const File& file, std::istream* entries = nullptr);
std::string dependencies(const File& file, std::istream* entries = nullptr);
std::string decompile(const File& file);
std::string run(const File& file, Word pause_at = 0, std::istream* saved = nullptr);
}
