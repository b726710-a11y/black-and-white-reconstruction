#pragma once
#include "chl.hpp"
#include <array>

namespace chl {
// Uninterpreted words may be object IDs or floating point bit patterns.
// The loader never resolves a host address, evaluates a script or runs a task.
struct SavedValue {
    Word type, bits;
    std::string name;
};
struct StackHistory {
    Word pushes, pops;
};
struct SavedTask {
    std::vector<SavedValue> locals;
    Word id, pc, previous, waiting, offset, handler_index, timer, script, kind;
    std::array<unsigned char,4> flags;
    StackHistory stack;
    std::vector<Word> handlers;
};
struct ScriptState {
    Word version;
    StackHistory stack;
    // CHL 8 global PUSH events left by unsuccessful host dispatch. Never
    // reinterpret these words as live task operands or execute the snapshot.
    std::vector<Word> pending_floats;
    std::vector<SavedValue> globals;
    std::vector<SavedTask> tasks;
    Word ticks, line, last_task, last_script, instructions;

    // Derived independently from the reference program, never from a saved path.
    std::string program_prefix;
    std::map<Word,Word> cursor_opcodes;
    std::string bytes() const;
};

// Task stacks must be empty. Throws before returning any state on
// mismatched inputs, unsupported layout, corruption or a failed byte comparison.
ScriptState load_script_state(std::istream& source, std::istream& snapshot, Word version,
                              File* matched_program=nullptr);
} // namespace chl
