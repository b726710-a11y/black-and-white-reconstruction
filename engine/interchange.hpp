#pragma once
#include "chl.hpp"
#include <algorithm>
#include <array>
#include <charconv>
#include <sstream>

namespace chl::ir {
// A reversible, relocatable text representation. Names are byte strings, never paths.
// References are absolute instruction labels, script IDs or profile-local SYS IDs.
constexpr std::array<std::string_view,45> op_names = {
    "end","if.zero","push","pop","add","sys","sub","neg","mul","div","mod","not","and","or",
    "eq","ne","ge","le","gt","lt","jump","sleep","except","cast","call","end.except",
    "return.except","iter.except","break.except","swap","dup","nop","ref.offset.push",
    "ref.offset.pop","ref.push","ref.add.push","tan","sin","cos","atan","asin","acos","sqrt",
    "abs","op44"
};

inline char reference(Word op) {
    if (op == Jz || op == Jmp || op == Except) return 'L';
    if (op == Call) return 'S';
    if (op == Sys) return 'N';
    return 0;
}

inline void literal(std::ostream& out, std::string_view raw) {
    constexpr char digits[] = "0123456789ABCDEF";
    out.put('@');
    for (unsigned char c : raw) {
        if (c >= 33 && c < 127 && c != '%') out.put(static_cast<char>(c));
        else out << '%' << digits[c>>4] << digits[c&15];
    }
}

inline void lift(std::istream& input, std::ostream& out, Word version) {
    Layout layout;
    const auto f = read_full(input, version, layout);
    out << "chlir 1 " << version << "\nglobals " << f.globals << '\n';
    for (auto& name : layout.globals) {
        out << "global "; literal(out,name); out << '\n';
    }
    out << "scripts " << f.scripts.size() << '\n';
    std::size_t i = 0;
    for (auto& s : f.scripts) {
        out << "script S" << s.id << " L" << s.start << ' ' << s.kind << ' ' << s.globals
            << ' ' << s.parameters << ' ' << s.locals.size() << ' ';
        literal(out,s.name);
        out << ' ';
        literal(out,layout.sources.at(i++));
        out << '\n';
        for (auto& local : s.locals) { out << "local "; literal(out,local); out << '\n'; }
    }
    out << "code " << f.code.size() << '\n';
    Word pc = 0;
    for (const auto& op : f.code) {
        auto name = op_names.at(op.op);
        if (op.op == Call && classify_call(version,op.mode) == CallKind::async) name = "start";
        out << 'L' << pc++ << ' ' << name << ' ';
        if (char prefix = reference(op.op)) out << prefix;
        out << op.arg << ' ' << op.mode << ' ' << op.type << ' ' << op.line << '\n';
    }
    out << "autorun " << f.autorun.size() << '\n';
    for (auto id : f.autorun) out << "entry S" << id << '\n';
    out << "data " << f.data_bytes << '\n';
    for (std::size_t offset=0; offset<layout.data.size(); offset+=64) {
        out << "part "; literal(out,std::string_view(layout.data).substr(offset,64)); out << '\n';
    }
    if (version == 8) {
        out << "tasks " << f.tasks << '\n';
        for (auto [a,b] : layout.task_slots) out << "slot " << a << ' ' << b << '\n';
        out << "initializers " << f.initializers << '\n';
        for (Word j=0; j<f.initializers; ++j) {
            out << "init " << f.initializer_bits[j] << ' ';
            literal(out,layout.initializer_names.at(j)); out << '\n';
        }
    }
    out << "done\n";
}

class Assembler {
    static constexpr std::size_t limit = 16u << 20;
    std::istream& input;
    const detail::Diagnostic diag;
    std::array<char,7168> buffer;
    std::string_view row;
    std::size_t line=0, total=0;
    std::string program, table;

    void check(bool valid, const char* cause) const {
        diag.check(valid, cause, line, "valid_line", "Invalid CHL IR record at this line.");
    }
    void next() {
        check(row.empty(), "extra_fields");
        ++line;
        check(static_cast<bool>(input.getline(buffer.data(),buffer.size())) && !input.eof(), "record");
        total += input.gcount();
        check(total <= 8*limit, "text_budget");
        row = std::string_view(buffer.data(),input.gcount()-1);
        if (row.ends_with('\r')) row.remove_suffix(1);
        check(!row.empty() && row.back() != ' ', "record");
    }
    std::string_view token() {
        auto split = row.find(' ');
        auto result = row.substr(0,split);
        row.remove_prefix(split == row.npos ? row.size() : split+1);
        check(!result.empty(),"missing_field");
        return result;
    }
    Word number(char prefix = 0) {
        auto item = token();
        if (prefix) {
            check(item.front() == prefix && item.size()>1,"reference");
            item.remove_prefix(1);
        }
        Word value = 0;
        const auto end = item.data()+item.size();
        auto parsed = std::from_chars(item.data(),end,value);
        check(parsed.ec == std::errc{} && parsed.ptr == end,"uint32");
        return value;
    }
    void record(std::string_view kind) {
        next();
        check(token()==kind,"record_kind");
    }
    void space(std::size_t count) {
        check(program.size()+table.size()+count <= limit, "binary_budget");
    }
    void word(Word value, bool metadata=false) {
        space(4);
        auto& dest = metadata ? table : program;
        for (unsigned shift=0; shift<32; shift+=8)
            dest.push_back(static_cast<char>((value>>shift)&255));
    }
    Word section(std::string_view name, Word max=65536, bool metadata=false) {
        record(name);
        auto n = number();
        check(n<=max,"section_count");
        word(n,metadata);
        return n;
    }
    std::string bytes(bool name) {
        auto value = token();
        check(value.front()=='@', "literal");
        std::string raw;
        for (std::size_t j=1; j<value.size(); ++j) {
            unsigned char c = value[j];
            check(c>=33 && c<127, "printable_byte");
            if (c == '%') {
                check(j+2<value.size(),"escape_length");
                auto begin = value.data()+j+1;
                auto decoded = std::from_chars(begin,begin+2,c,16);
                check(decoded.ec == std::errc{} && decoded.ptr == begin+2,"hex_escape");
                j += 2;
            }
            check(!name || c,"nul_in_name");
            raw.push_back(static_cast<char>(c));
        }
        if (name) {
            check(raw.size()<=1024,"name_bytes");
            raw.push_back(0);
        }
        space(raw.size());
        return raw;
    }
public:
    Assembler(std::istream& in, Word version) : input(in), diag{version,"assemble"} {}
    std::string run() {
        record("chlir");
        check(number()==1 && number()==diag.version,"profile");
        program="LHVM";
        word(diag.version);
        for (Word n=section("globals"); n; --n) {
            record("global"); program += bytes(true);
        }
        Word locals=0;
        for (Word n=section("scripts",65536,true); n; --n) {
            record("script");
            const auto id=number('S'), pc=number('L'), kind=number(), globals=number();
            const auto parameters=number(), count=number();
            check(count<=65536 && (locals+=count)<=250000,"locals_count");
            table += bytes(true);
            table += bytes(true);
            word(kind,true); word(globals,true); word(count,true);
            for (Word j=0; j<count; ++j) {
                record("local"); table += bytes(true);
            }
            word(pc,true); word(parameters,true); word(id,true);
        }
        const auto count=section("code",500000);
        for (Word pc=0; pc<count; ++pc) {
            next();
            check(number('L')==pc,"label");
            const auto name=token();
            const auto found=std::find(op_names.begin(),op_names.end(),name);
            check(found!=op_names.end() || name=="start","mnemonic");
            Word op = name=="start" ? Word(Call) : static_cast<Word>(found-op_names.begin());
            const auto arg=number(reference(op)), mode=number(), type=number(), source=number();
            if (op==Call) check((classify_call(diag.version,mode)==CallKind::async)==(name=="start"),
                                "call_mode");
            word(op); word(mode); word(type); word(arg); word(source);
        }
        for (Word n=section("autorun"); n; --n) { record("entry"); word(number('S')); }
        program += table;
        table.clear();
        for (Word n=section("data",limit); n;) {
            record("part");
            auto part=bytes(false);
            check(part.size()==std::min(n,64u),"part_size");
            program += part;
            n -= static_cast<Word>(part.size());
        }
        if (diag.version==8) {
            auto tasks=section("tasks");
            for (Word i=0; i<std::max(tasks,512u); ++i) {
                record("slot"); word(number()); word(number());
            }
            for (Word n=section("initializers",65537); n; --n) {
                record("init"); word(2); word(number()); program += bytes(true);
            }
        }
        record("done");
        check(row.empty() && input.peek()==std::char_traits<char>::eof() && !input.bad(),"trailing_text");
        // Validate every control-flow edge and profile before emitting any bytes.
        std::istringstream check_input(program);
        read(check_input,diag.version);
        return std::move(program);
    }
};
} // namespace chl::ir
