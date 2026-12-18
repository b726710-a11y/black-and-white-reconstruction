#include "chl.hpp"
#include <algorithm>
#include <optional>
#include <bit>
#include <charconv>
#include <cmath>
#include <limits>
#include <set>
#include <sstream>

namespace chl {
namespace {
using detail::Diagnostic;
using detail::Range;

static_assert(sizeof(float) == 4 && std::numeric_limits<float>::is_iec559);
constexpr Word integer = 1, number = 2, boolean = 6, variable = 7;

std::string literal(float value, Diagnostic diag) {
    diag.check(std::isfinite(value), "number", value, "finite", "Număr în afara domeniului finit.");
    char buffer[96];
    const auto result = std::to_chars(buffer, buffer + sizeof(buffer), value, std::chars_format::fixed);
    diag.check(result.ec == std::errc{}, "number_conversion", value, "decimal", "Conversie numerică imposibilă.");
    return {buffer, result.ptr};
}

void identifier(const std::string& id, std::set<std::string>& names, Diagnostic diag, const char* field) {
    constexpr auto letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_";
    diag.check(!id.empty() && id.size() <= 64, field, id.size(), Range{1, 64}, "Lungime invalidă în octeți.");
    diag.check(id.find_first_of(letters) == 0 && id.find_first_not_of(std::string(letters) + "0123456789")
               == std::string::npos, field, "invalid", "identifier", "Nume invalid.");
    diag.check(names.insert(id).second, field, "duplicate", "unique", "Nume repetat.");
}

// The CHL 8 PUSHV operand encodes the slot index in a binary32 value.
Word slot(const Instruction& ins, std::size_t count, Diagnostic diag) {
    if (ins.type == variable) {
        float index = std::bit_cast<float>(ins.arg);
        diag.check(index >= 1 && index <= count && std::trunc(index) == index, "local_index",
                   index, Range{1, count}, "Referință CHL 8 invalidă. Este necesar un indice întreg.");
        return static_cast<Word>(index);
    }
    diag.check(ins.arg && ins.arg <= count, "local_index", ins.arg, Range{1, count}, "Referință locală invalidă.");
    return ins.arg;
}

const char* symbol(Word op) {
    switch (op) {
        case Add: return "+";
        case Sub: return "-";
        case Mul: return "*";
        case Div: return "/";
        case Eq: return "==";
        case Ne: return "!=";
        case Ge: return ">=";
        case Le: return "<=";
        case Gt: return ">";
        case Lt: return "<";
        default: return nullptr;
    }
}

const Script& lookup(const File& file, Word id, Diagnostic diag) {
    for (const auto& script : file.scripts)
        if (script.id == id) return script;
    diag.reject("script_id", id, "existing", "Script inexistent.");
}

std::string arguments(const std::vector<std::string>& names, Word count) {
    if (!count) return {};
    std::string args = "(";
    for (Word j = 0; j < count; ++j) args += (j ? ", " : "") + names.at(j);
    return args + ")";
}

// Recognise a restricted compiler grammar, including the jumps around empty
// handlers. A non-empty handler, an extra operand or an unmatched edge fails
// the whole translation, even when it would be in a dead branch at runtime.
class Translator {
    const File& file;
    const Diagnostic diag{file.version, "verify"};
    const std::vector<Instruction>& code;
    const Script& script;
    const bool ci;
    const Word plain, ref, stop;
    Word pc, defined = 0;
    std::string text;

    const Instruction& at(Word index) const {
        diag.check(index >= script.start && index < stop, "pc", index, Range{script.start, stop-1},
                   "Lipsește o instrucțiune.");
        return code[index];
    }
    bool is(Word op, Word mode, Word type, Word arg = 0) const {
        const auto& i = at(pc);
        return i.op == op && i.mode == mode && i.type == type && i.arg == arg;
    }
    void take(Word op, Word mode, Word type, Word arg = 0) {
        if (!is(op, mode, type, arg)) {
            const auto signature = [](const Instruction& i) {
                return std::to_string(i.op) + "/" + std::to_string(i.mode) + "/" +
                       std::to_string(i.type) + "/" + std::to_string(i.arg);
            };
            diag.reject("instruction", signature(at(pc)), signature({op, mode, type, arg, 0}),
                        "Operație/mod/tip/argument nesuportat la instrucțiunea " + std::to_string(pc) + ".");
        }
        ++pc;
    }
    void emit(unsigned depth, const std::string& line) {
        text.append(4 * depth, ' ');
        text += line + '\n';
        diag.maximum("source_bytes", text.size(), 256 * 1024, "Sursa recuperată este prea mare.");
    }
    bool load(const Instruction& i) const {
        return i.op == Push && i.mode == ref && i.type == (ci ? variable : number);
    }

    std::string expression(bool condition = false, bool* call = nullptr) {
        std::vector<std::string> stack;
        bool comparison = false;
        while (true) {
            const auto& i = at(pc);
            if (i.op == Push && i.mode == plain && i.type == number) {
                stack.push_back(literal(std::bit_cast<float>(i.arg), diag));
            } else if (load(i)) {
                stack.push_back(script.locals.at(slot(i, defined, diag) - 1));
            } else if (is(Neg, plain, number)) {
                diag.check(!stack.empty(), "operands", stack.size(), ">=1", "Lipsește operandul.");
                stack.back() = "(-" + stack.back() + ")";
            } else if (const char* token = symbol(i.op)) {
                diag.check(stack.size() >= 2, "operands", stack.size(), ">=2", "Operația necesită doi operanzi.");
                diag.check(is(i.op, plain, number), "binary_operation", pc, "numeric",
                           "Operație numerică nesuportată la această instrucțiune.");
                comparison = i.op >= Eq && i.op <= Lt;
                const auto right = std::move(stack.back());
                stack.pop_back();
                auto& left = stack.back();
                left = left + " " + token + " " + right;
                if (!comparison) left = "(" + left + ")";
            } else break;
            ++pc;
            diag.maximum("stack", stack.size(), 128, "Stivă de expresii prea mare.");
            diag.maximum("expression_bytes", stack.back().size(), 4096, "Expresie prea mare.");
            if (comparison) break;
        }
        if (call && !comparison && at(pc).op == Call) {
            const auto& callee = lookup(file, at(pc).arg, diag);
            diag.expect("arguments", stack.size(), callee.parameters, "Număr incorect de argumente.");
            take(Call, plain, integer, callee.id);
            *call = true;
            return "run script " + callee.name + arguments(stack, callee.parameters);
        }
        diag.expect("expression_results", stack.size(), 1, "Expresia trebuie să producă o singură valoare.");
        diag.expect("comparison", comparison, condition, "Comparație lipsă sau neașteptată.");
        return stack.back();
    }

    void assignment(unsigned depth) {
        Word id;
        if (ci) {
            take(Push, plain, number);
            const auto& address = at(pc);
            diag.check(address.op == Push && address.mode == plain && address.type == variable,
                       "assignment", pc, "push_variable", "Lipsește referința CHL 8 la această instrucțiune.");
            id = slot(address, defined, diag);
            ++pc;
            take(OffsetPush, ref, variable);
        } else {
            diag.check(load(at(pc)), "assignment", pc, "load", "Lipsește citirea la această instrucțiune.");
            id = slot(at(pc), defined, diag);
            ++pc;
        }
        take(Pop, plain, integer);
        auto value = expression();
        if (ci) take(OffsetPop, ref, number);
        else take(Pop, ref, number, id);
        emit(depth, script.locals.at(id - 1) + " = " + value);
    }

    void handler(Word target) {
        take(EndExcept, plain, integer);
        take(Jmp, ref, integer, target + 1);
        diag.expect("handler_pc", pc, target, "Secvență de excepție nesuportată.");
        take(IterExcept, plain, integer);
    }

    void loop(unsigned depth, Word limit) {
        const auto target = at(pc).arg;
        take(Except, plain, integer, target);
        const auto start = pc;
        emit(depth, "while " + expression(true));
        const auto end = at(pc).arg;
        take(Jz, ref, integer, end);
        diag.check(end > pc && end < limit, "loop_end", end, Range{pc+1, limit-1},
                   "Limită de buclă nesuportată.");
        block(depth + 1, end - 1);
        take(Jmp, plain, integer, start);
        handler(target);
        emit(depth, "end while");
    }

    void branch(unsigned depth, Word limit) {
        bool call = false;
        auto value = expression(true, &call);
        if (call) {
            emit(depth, value);
            return;
        }
        emit(depth, "if " + value);
        const auto other = at(pc).arg;
        take(Jz, ref, integer, other);
        diag.check(other > pc && other <= limit, "branch_end", other, Range{pc+1, limit},
                   "Limită de ramură nesuportată.");
        block(depth + 1, other - 1);
        const auto join = at(pc).arg;
        take(Jmp, ref, integer, join);
        if (join != other) {
            diag.check(other < join && join < limit, "branch_join", join, Range{other+1, limit-1},
                       "Reunire de ramuri nesuportată.");
            take(Push, plain, boolean, 1);
            take(Jz, ref, integer, join + 1);
            emit(depth, "else");
            block(depth + 1, join);
            take(Jmp, ref, integer, join + 1);
        }
        emit(depth, "end if");
    }

    void block(unsigned depth, Word end) {
        diag.maximum("block_depth", depth, 32, "Prea multe blocuri imbricate.");
        while (pc < end) {
            if (at(pc).op == Except) loop(depth, end);
            else if ((!ci && load(at(pc)) && at(pc+1).op == Pop) ||
                     (ci && is(Push, plain, number) && at(pc+1).op == Push &&
                      at(pc+1).type == variable && at(pc+1).mode == plain))
                assignment(depth);
            else branch(depth, end);
        }
        diag.expect("block_end", pc, end, "Limită de bloc nesuportată.");
    }

public:
    Translator(const File& f, std::size_t index)
        : file(f), code(f.code), script(f.scripts.at(index)), ci(f.version == 8),
          plain(ci ? 1 : 0), ref(plain + 1),
          stop(index+1 < f.scripts.size() ? f.scripts[index+1].start : code.size()),
          pc(script.start) {
        diag.expect("script_kind", script.kind, 1, "Tip de script nesuportat.");
        diag.maximum("parameters", script.parameters, 16, "Prea mulți parametri.");
        diag.maximum("locals", script.locals.size(), 256, "Prea multe variabile locale.");
        std::set<std::string> names;
        for (const auto& id : script.locals) identifier(id, names, diag, "local_name");
    }

    std::string translate() {
        if (at(pc).op == Except) {
            const auto target = at(pc).arg;
            take(Except, plain, integer, target);
            emit(0, "begin script " + script.name + arguments(script.locals, script.parameters));
            while (defined < script.parameters) take(Pop, ref, number, ++defined);
            while (defined < script.locals.size()) {
                auto value = expression();
                take(Pop, ref, number, ++defined);
                emit(1, script.locals.at(defined-1) + " = " + value);
            }
            take(EndExcept, ref, integer);
            emit(0, "start");
            diag.check(target >= pc + 2, "handler_target", target, Range{pc+2, stop-1},
                       "Destinație de excepție nesuportată.");
            block(1, target - 2);
            handler(target);
            emit(0, "end script " + script.name);
            emit(0, "");
        } else {
            diag.expect("asm_scripts", file.scripts.size(), 1, "ASM necesită un singur script.");
            diag.expect("asm_locals", script.locals.size(), 0, "Variabilele ASM nu sunt implementate.");
            emit(0, "// Pseudocod ASM. Expresii eliminate de pe stivă.");
            while (at(pc).op != End) {
                auto value = expression();
                take(Pop, plain, number);
                emit(0, "discard " + value);
            }
        }
        take(End, 0, 0);
        diag.expect("script_end", pc, stop, "Limită de script nesuportată.");
        return text;
    }
};

} // namespace

float detail::binary(Word op, float a, float b, Diagnostic diag) {
    switch (op) {
        case Add: return a + b;
        case Sub: return a - b;
        case Mul: return a * b;
        case Div:
            diag.check(b != 0, "divisor", b, "nonzero", "Împărțire la zero.");
            return a / b;
        case Eq: return a == b;
        case Ne: return a != b;
        case Ge: return a >= b;
        case Le: return a <= b;
        case Gt: return a > b;
        case Lt: return a < b;
        default: diag.reject("opcode", op, "supported_binary", "Operație neimplementată.");
    }
}

namespace {
// Each allocation has its own CHL 8 address register and operand stack.
struct Frame {
    const Script* script;
    Word pc, address = 0;
    std::vector<float> locals, stack;

    explicit Frame(const Script& s): script(&s), pc(s.start), locals(s.locals.size()+1) {}

    Variables values() const {
        Variables out;
        for (std::size_t j = 0; j < script->locals.size(); ++j)
            out.emplace(script->locals[j], locals[j+1]);
        return out;
    }

    float pop(Diagnostic diag) {
        diag.check(!stack.empty(), "operands", stack.size(), ">=1", "Stivă goală.");
        float x = stack.back();
        stack.pop_back();
        return x;
    }
};

std::string translate_program(const File& file, const Script* explicit_entry);

struct Machine {
    const File& file;
    const Diagnostic diag{file.version, "execute"};
    std::vector<Frame> frames;
    Word steps = 0;
    float last = 0;
    std::optional<Frame> returned;

    explicit Machine(const File& f, const Script* explicit_entry = nullptr): file(f) {
        translate_program(file, explicit_entry); // Validate unreachable scripts too.
        frames.emplace_back(explicit_entry ? *explicit_entry : lookup(file, file.autorun.front(), diag));
    }

    bool needs_frames() const {
        return file.scripts.size() > 1 || std::any_of(file.code.begin(), file.code.end(),
            [](const Instruction& i) { return i.op == Call; });
    }

    std::string save() const {
        const bool multi = needs_frames();
        std::ostringstream out;
        out << (multi ? "CHS2 " : "CHS1 ") << file.version << ' ' << file.tag << ' ' << steps;
        auto values = [&](const Frame& f) {
            for (float v : f.locals) out << ' ' << std::bit_cast<Word>(v);
            for (float v : f.stack) out << ' ' << std::bit_cast<Word>(v);
        };
        if (multi) out << ' ' << std::bit_cast<Word>(last) << ' ' << frames.size();
        for (const auto& f : frames) {
            if (multi) out << ' ' << f.script->id;
            out << ' ' << f.pc << ' ' << f.address;
            if (!multi) out << ' ' << std::bit_cast<Word>(last);
            out << ' ' << f.stack.size();
            values(f);
        }
        if (multi) {
            out << ' ' << (returned ? returned->script->id : 0);
            if (returned) values(*returned);
        }
        const auto payload = out.str();
        return payload + " " + std::to_string(tag(payload)) + "\n";
    }

    void restore(std::istream& source) {
        std::string raw(160 * 1024, '\0');
        source.read(raw.data(), raw.size());
        const Diagnostic read{file.version, "read"}, verify{file.version, "verify"};
        read.maximum("state_bytes", static_cast<std::size_t>(source.gcount()), raw.size()-1,
                     "Fișier de stare prea lung.");
        read.check(source.eof() && !source.bad(), "state_stream", source.rdstate(), "eof",
                   "Citire incompletă a stării.");
        raw.resize(source.gcount());
        std::istringstream in(raw);
        std::string schema;
        std::uint64_t fingerprint;
        const bool multi = needs_frames();
        Word version;
        read.check(bool(in >> schema >> version >> fingerprint >> steps), "state_header", "invalid",
                   "complete", "Antet de stare invalid.");
        const char* format = multi ? "CHS2" : "CHS1";
        verify.check(schema == format, "state_schema", schema == "CHS1" || schema == "CHS2" ? schema : "unknown",
                     format, "Versiune a stării incompatibilă.");
        verify.expect("state_version", version, file.version, "Profil de stare incompatibil.");
        verify.check(fingerprint == file.tag, "state_tag", fingerprint, file.tag, "Stare pentru alt script.");
        verify.check(steps > 0 && steps < detail::max_steps, "state_steps", steps,
                     Range{1, detail::max_steps-1}, "Număr invalid de pași salvați.");
        auto word = [&]() {
            Word n;
            read.check(bool(in >> n), "state_field", "invalid", "uint32", "Câmp de stare trunchiat sau invalid.");
            return n;
        };
        auto number = [&]() {
            const float v = std::bit_cast<float>(word());
            verify.check(std::isfinite(v), "state_number", v, "finite", "Valoare salvată invalidă.");
            return v;
        };
        auto values = [&](Frame& f) {
            for (auto& v : f.locals) v = number();
            for (auto& v : f.stack) v = number();
            verify.check(f.locals.front() == 0, "state_reserved", f.locals.front(), 0, "Indice rezervat.");
        };
        if (multi) last = number();
        const auto depth = multi ? word() : 1;
        verify.check(depth && depth <= 32, "state_frames", depth, Range{1, 32}, "Adâncime invalidă.");
        frames.clear();
        Word expected = file.autorun.front();
        for (Word k = 0; k < depth; ++k) {
            if (multi) verify.expect("state_target", word(), expected, "Lanț de apeluri invalid.");
            auto& f = frames.emplace_back(lookup(file, expected, verify));
            f.pc = word();
            f.address = word();
            if (!multi) last = number();
            const auto count = word();
            auto stop = file.code.size();
            for (const auto& other : file.scripts)
                if (other.start > f.script->start) {
                    stop = other.start;
                    break;
                }
            verify.check(f.pc >= f.script->start && f.pc < stop, "state_pc", f.pc,
                         Range{f.script->start, stop-1}, "Contor invalid.");
            verify.maximum("state_stack", count, 128, "Stivă salvată prea mare.");
            verify.maximum("state_address", f.address, version == 8 ? f.locals.size()-1 : 0,
                           "Adresă salvată invalidă.");
            if (k+1 < depth) {
                verify.expect("return_stack", count, 0, "Stivă de retur nevidă.");
                verify.expect("return_address", f.address, 0, "Adresă activă la retur.");
                verify.check(f.pc > f.script->start && file.code[f.pc-1].op == Call, "return_pc",
                             f.pc, "after_call", "Retur invalid.");
                expected = file.code[f.pc-1].arg;
            }
            f.stack.resize(count);
            values(f);
        }
        if (multi) {
            if (auto id = word()) values(returned.emplace(lookup(file, id, verify)));
        }
        verify.check(save() == raw, "state_integrity", "mismatch", "canonical", "Stare deteriorată.");
    }

    bool step() {
        diag.maximum("steps", ++steps, detail::max_steps, "Bugetul de execuție a fost depășit.");
        auto& f = frames.back();
        auto& stack = f.stack;
        auto& locals = f.locals;
        const auto count = f.script->locals.size();
        const Word plain = file.version == 7 ? 0 : 1;
        const auto& i = file.code.at(f.pc++);
        switch (i.op) {
            case End:
                diag.expect("final_stack", stack.size(), 0, "Stivă finală nevidă.");
                diag.expect("final_address", f.address, 0, "Adresă activă la final.");
                if (frames.size() == 1) return false;
                returned = std::move(f);
                frames.pop_back();
                return true;
            case Call: {
                const auto& callee = lookup(file, i.arg, diag);
                diag.maximum("frames", frames.size()+1, 32, "Prea multe cadre de apel.");
                diag.expect("call_address", f.address, 0, "Adresă activă la apel.");
                diag.expect("arguments", stack.size(), callee.parameters, "Număr incorect de argumente.");
                Frame child(callee);
                // Arguments arrive in source order. The prologue pops the first one first.
                child.stack.assign(stack.rbegin(), stack.rend());
                stack.clear();
                frames.push_back(std::move(child));
                return true;
            }
            case Push:
                if (i.mode != plain) stack.push_back(locals.at(slot(i, count, diag)));
                else if (i.type == boolean) stack.push_back(static_cast<float>(i.arg));
                else stack.push_back(std::bit_cast<float>(i.arg));
                break;
            case Pop:
                last = f.pop(diag);
                if (i.mode != plain) locals.at(slot(i, count, diag)) = last;
                break;
            case OffsetPush: {
                const auto id = f.pop(diag);
                const auto offset = f.pop(diag);
                diag.check(offset == 0, "offset", offset, 0, "Deplasare nesuportată.");
                diag.expect("active_address", f.address, 0, "Adresă deja activă.");
                diag.check(id >= 1 && id <= count && id == std::trunc(id), "address", id,
                           Range{1, count}, "Adresă indexată nesuportată.");
                f.address = static_cast<Word>(id);
                stack.push_back(locals.at(f.address));
                break;
            }
            case OffsetPop:
                diag.check(f.address != 0, "address", f.address, "nonzero", "Adresă lipsă.");
                locals.at(f.address) = last = f.pop(diag);
                f.address = 0;
                break;
            case Jz:
                if (f.pop(diag) == 0) f.pc = i.arg;
                break;
            case Jmp: f.pc = i.arg; break;
            case Except: case EndExcept: break;
            case Neg:
                diag.check(!stack.empty(), "operands", stack.size(), ">=1", "Lipsește operandul.");
                stack.back() *= -1;
                break;
            default: {
                const auto right = f.pop(diag);
                const auto left = f.pop(diag);
                stack.push_back(detail::binary(i.op, left, right, diag));
            }
        }
        diag.maximum("stack", stack.size(), 128, "Stivă prea mare.");
        if (!stack.empty()) diag.check(std::isfinite(stack.back()), "result", stack.back(), "finite",
                                      "Rezultat numeric invalid.");
        return true;
    }

    Execution finish() {
        while (step()) {}
        Execution result{steps, last, frames.front().values(), {}, {}};
        if (returned) {
            result.called = returned->script->name;
            result.returned = returned->values();
        }
        return result;
    }
};

std::string json(const Variables& values, Diagnostic diag) {
    std::string result = "{";
    for (const auto& [key, value] : values) {
        if (result.size() > 1) result += ',';
        result += "\"" + key + "\":" + literal(value, diag);
    }
    return result + "}";
}
} // namespace

void verify_native(const File& file, Word pc, const NativeCatalog& declarations,
                   const NativeCatalog& implementations) {
    const Diagnostic diag{file.version, "verify"};
    diag.check(pc < file.code.size(), "native_pc", pc, "instruction", "Poziție SYS invalidă.");
    const auto& op = file.code[pc];
    const auto next = std::upper_bound(file.scripts.begin(), file.scripts.end(), pc,
        [](Word index, const Script& script) { return index < script.start; });
    diag.check(next != file.scripts.begin(), "native_pc", pc, "script", "Lipsește scriptul apelant.");
    const auto where = "script=" + std::to_string((next-1)->id) + " pc=" + std::to_string(pc) +
                       " sys=" + std::to_string(op.arg) + " ";
    diag.expect("native_opcode", op.op, Sys, where + "Instrucțiunea nu este SYS.");
    diag.check(file.version == 7 || file.version == 8, "version", file.version, Range{7, 8},
               where + "Profil necunoscut.");
    const Word max_id = file.version == 7 ? 463 : 527;
    diag.check(op.arg && op.arg <= max_id, "native_id", op.arg, Range{1, max_id},
               where + "Apel nativ în afara catalogului.");
    diag.maximum("native_type", op.type, file.version-1, where + "Tip SYS în afara profilului.");
    const NativeKey key{file.version, op.arg};
    const auto declared = declarations.find(key);
    if (declared == declarations.end())
        diag.reject("native_id", op.arg, "unsupported", where + "Apel nativ SYS nesuportat. Lipsește semnătura.");
    const auto& expected = declared->second;
    const auto known = [](const std::string& value) {
        return !value.empty() && value != "unknown" && value != "?";
    };
    diag.check(known(expected.symbol) && known(expected.result) &&
               std::all_of(expected.arguments.begin(), expected.arguments.end(), known),
               "native_signature", "incomplete", "complete", where + "Semnătură SYS incompletă.");
    diag.expect("native_mode", op.mode, expected.mode, where + "Mod SYS incompatibil.");
    diag.expect("native_type", op.type, expected.encoded_type, where + "Tip SYS incompatibil.");
    const auto found = implementations.find(key);
    if (found == implementations.end())
        diag.reject("native_id", op.arg, "unsupported", where + "Apel nativ SYS nesuportat. Lipsește implementarea.");
    const auto& provided = found->second;
    diag.check(provided.symbol == expected.symbol, "native_symbol", "different", "same",
               where + "Simbol SYS incompatibil.");
    diag.expect("native_mode", provided.mode, expected.mode, where + "Mod incompatibil cu implementarea.");
    diag.expect("native_type", provided.encoded_type, expected.encoded_type, where + "Tip incompatibil cu implementarea.");
    diag.expect("native_arity", provided.arguments.size(), expected.arguments.size(),
                where + "Număr incorect de argumente SYS.");
    for (std::size_t n = 0; n < provided.arguments.size(); ++n)
        if (provided.arguments[n] != expected.arguments[n])
            diag.reject("native_argument", n, "declared_type", where + "Tip de argument SYS incompatibil.");
    diag.check(provided.result == expected.result, "native_result", "different", "declared_type",
               where + "Tip de rezultat SYS incompatibil.");
}

namespace {
std::string translate_program(const File& file, const Script* explicit_entry) {
    const Diagnostic diag{file.version, "verify"};
    diag.maximum("scripts", file.scripts.size(), 64, "Prea multe scripturi pentru interpretor.");
    diag.maximum("instructions", file.code.size(), 8192, "Prea multe instrucțiuni pentru interpretor.");
    if (!explicit_entry)
        diag.expect("autorun", file.autorun.size(), 1, "Este necesară o singură intrare automată.");
    diag.expect("globals", file.globals, 0, "Variabilele globale nu sunt implementate.");
    diag.expect("data_bytes", file.data_bytes, 0, "Secțiunea de date nu este implementată.");
    diag.expect("tasks", file.tasks, 0, "Variabilele de sarcină nu sunt implementate.");
    diag.expect("initializers", file.initializers, file.version == 8 ? 1 : 0,
                "Număr nesuportat de inițializări globale.");
    for (Word pc = 0; pc < file.code.size(); ++pc) {
        const auto& i = file.code[pc];
        switch (i.op) {
            case Sys:
                verify_native(file, pc, {}, {}); // No verified native implementations in this VM.
                break;
            case Call:
                if (classify_call(file.version, i.mode) == CallKind::async)
                    diag.reject("call_kind", "async", "sync", "Pornire asincronă nesuportată în acest interpretor.");
                break;
            case End: case Jz: case Push: case Pop: case Neg: case Jmp: case Except:
            case EndExcept: case IterExcept: case OffsetPush: case OffsetPop: break;
            default:
                if (!symbol(i.op)) diag.reject("opcode", i.op, "supported_subset", "Operație CHL nesuportată.");
        }
    }
    const auto& entry = explicit_entry ? *explicit_entry : lookup(file, file.autorun.front(), diag);
    if (!explicit_entry)
        diag.expect("autorun_parameters", entry.parameters, 0, "Pornirea automată nu acceptă parametri.");
    std::set<std::string> names;
    std::string text;
    for (std::size_t j = 0; j < file.scripts.size(); ++j) {
        const auto& name = file.scripts[j].name;
        identifier(name, names, diag, "script_name");
        text += Translator(file, j).translate();
        diag.maximum("source_bytes", text.size(), 256 * 1024, "Sursa recuperată este prea mare.");
    }
    if (!explicit_entry && file.code.front().op == Except) text += "run script " + entry.name + "\n";
    return text;
}
} // namespace

std::string decompile(const File& file) {
    return translate_program(file, nullptr);
}

Execution execute(const File& file) {
    return Machine(file).finish();
}

Execution invoke(const File& file, std::string_view script, const std::vector<float>& args) {
    const Diagnostic diag{file.version, "execute"};
    for (const auto& target : file.scripts) {
        if (target.name != script) continue;
        // A named host call may target a program with no automatic entry.
        // Never install a fallback autorun ID or alter the program's saved identity.
        Machine machine(file, file.autorun.empty() ? &target : nullptr);
        diag.expect("arguments", args.size(), target.parameters, "Număr incorect de argumente.");
        for (auto v : args) diag.check(std::isfinite(v), "argument", v, "finite", "Argument numeric invalid.");
        auto& root = machine.frames.front();
        root = Frame(target);
        root.stack.assign(args.rbegin(), args.rend());
        return machine.finish();
    }
    diag.reject("function", "missing", "existing", "Funcția CHL cerută nu există.");
}

std::string run(const File& file, Word pause_at, std::istream* saved) {
    Machine machine(file);
    const auto& diag = machine.diag;
    if (saved) machine.restore(*saved);
    if (pause_at) {
        while (machine.steps < pause_at)
            if (!machine.step()) diag.reject("pause", machine.steps, pause_at,
                                             "Scriptul s-a încheiat înainte de pauza cerută.");
        return machine.save();
    }
    auto result = machine.finish();
    std::ostringstream out;
    out << "{\"chl_version\":" << file.version << ",\"steps\":" << result.steps
        << ",\"last\":" << literal(result.last, diag) << ",\"locals\":" << json(result.locals, diag);
    if (!result.called.empty())
        out << ",\"callee\":{\"name\":\"" << result.called << "\",\"locals\":"
            << json(result.returned, diag) << "}";
    return out.str() + "}\n";
}
} // namespace chl
