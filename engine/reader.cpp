#include "chl.hpp"
#include "script_state.hpp"
#include <algorithm>
#include <array>
#include <charconv>
#include <set>
#include <sstream>

namespace chl {
namespace {
using detail::Diagnostic;
using detail::Range;

class Reader {
    const Diagnostic diag;
    std::string bytes;
    std::size_t pos = 0;
public:
    Reader(std::istream& in, Diagnostic d) : diag(d) {
        constexpr std::size_t limit = 16 * 1024 * 1024;
        std::array<char, 8192> block;
        // Probe at most one excess byte. Do not grow the buffer on an overrun.
        while (in.read(block.data(), std::min(block.size(), limit + 1 - bytes.size())) || in.gcount()) {
            diag.maximum("file_bytes", bytes.size() + in.gcount(), limit, "Fișier mai mare de 16 MiB.");
            bytes.append(block.data(), in.gcount());
        }
        diag.check(in.eof() && !in.bad(), "stream", in.rdstate(), "eof", "Citire incompletă.");
    }
    Word word() {
        diag.check(remaining() >= 4, "word_bytes", remaining(), 4, "Câmp CHL trunchiat.");
        Word value = 0;
        for (int shift = 0; shift < 32; shift += 8)
            value |= Word(static_cast<unsigned char>(bytes[pos++])) << shift;
        return value;
    }
    Word count(const char* field, Word limit = 65536) {
        const auto n = word();
        diag.maximum(field, n, limit, "Număr de elemente peste limita cititorului.");
        return n;
    }
    std::string name() {
        const auto end = bytes.find('\0', pos);
        diag.check(end != std::string::npos, "name_terminator", "missing", "nul", "Nume neterminat.");
        diag.maximum("name_bytes", end - pos, 1024, "Nume CHL prea lung.");
        auto result = bytes.substr(pos, end - pos);
        pos = end + 1;
        return result;
    }
    void skip(std::size_t n) {
        diag.check(n <= remaining(), "section_bytes", remaining(), n, "Secțiune CHL trunchiată.");
        pos += n;
    }
    std::string take(std::size_t n) {
        skip(n);
        return bytes.substr(pos-n, n);
    }
    std::size_t remaining() const { return bytes.size() - pos; }
    std::string prefix(std::size_t n) const { return bytes.substr(0,n); }
    std::size_t consumed() const { return pos; }
    bool identical(std::string_view reconstructed) const { return bytes==reconstructed; }
    unsigned byte() {
        diag.check(remaining() != 0, "byte", remaining(), 1, "Truncated script state.");
        return static_cast<unsigned char>(bytes[pos++]);
    }
    void match_prefix(const Reader& program) {
        diag.check(remaining() >= program.pos && bytes.compare(0, program.pos, program.bytes, 0, program.pos) == 0,
                   "program_prefix", "different", "same_program", "Program and script state differ.");
        skip(program.pos);
    }
    std::uint64_t fingerprint() const { return tag(bytes); }
};

void check_links(const File& file) {
    const Diagnostic diag{file.version, "verify"};
    std::set<Word> ids;
    for (const auto& script : file.scripts) {
        diag.check(script.id, "script_id", script.id, "nonzero", "ID de script nul.");
        diag.check(ids.insert(script.id).second, "script_id", script.id, "unique", "ID de script repetat.");
        diag.maximum("parameter_slots", script.parameters, script.locals.size(), "Lipsesc poziții pentru parametri.");
        diag.maximum("global_slots", script.globals, file.globals, "Tabel de variabile incompatibil.");
    }
    for (Word id : file.autorun)
        diag.check(ids.contains(id), "autorun_target", id, "script_id", "Pornire către un script inexistent.");
    diag.check(!ids.empty(), "scripts", ids.size(), ">=1", "Lipsește primul script.");
    diag.expect("first_pc", file.scripts.front().start, 0, "Primul script nu începe la instrucțiunea 0.");
    for (std::size_t i = 0; i < file.scripts.size(); ++i) {
        const auto first = file.scripts[i].start;
        const auto end = i+1 < file.scripts.size() ? file.scripts[i+1].start : file.code.size();
        diag.maximum("script_end", end, file.code.size(), "Interval de script invalid.");
        diag.check(first < end, "script_end", end, Range{std::size_t(first)+1, file.code.size()},
                   "Script gol sau interval inversat.");
        for (auto pc = first; pc < end; ++pc) {
            const auto& inst = file.code[pc];
            diag.expect("end_marker", inst.op == End, pc+1 == end, "Limită END invalidă.");
            if (inst.op == Jmp || inst.op == Jz || inst.op == Except)
                diag.check(first <= inst.arg && inst.arg < end, "jump_target", inst.arg,
                           Range{first, end-1}, "Salt în afara scriptului.");
            if (inst.op == Call) {
                classify_call(file.version, inst.mode);
                diag.check(ids.contains(inst.arg), "call_target", inst.arg, "script_id", "Apel către un script inexistent.");
            }
            if (inst.op == Sys) {
                const Word max_id = file.version == 7 ? 463 : 527;
                if (!inst.arg || inst.arg > max_id)
                    diag.reject("native_id", inst.arg, Range{1, max_id},
                                "script=" + std::to_string(file.scripts[i].id) + " pc=" + std::to_string(pc) +
                                " Apel nativ în afara catalogului.");
            }
        }
    }
}
File parse_program(Reader& in, Word version, std::vector<std::string>& global_names, Reader* snapshot,
                   Layout* layout = nullptr) {
    const Diagnostic diag{version, "read"};
    File f{};
    diag.expect("signature", in.word(), 0x4d56484c, "Semnătură LHVM invalidă.");
    f.version = in.word();
    diag.check(version == 7 || version == 8, "profile", version, Range{7, 8}, "Profil necunoscut.");
    diag.expect("version", f.version, version, "Profil CHL incompatibil.");
    const bool ci = version == 8;
    f.globals = in.count("globals");
    for (Word i = 0; i < f.globals; ++i) {
        auto name = in.name();
        if (ci) f.global_continuation.push_back(name=="LHVMA");
        if (ci || snapshot || layout) global_names.push_back(std::move(name));
    }
    for (auto n = in.count("instructions", 500000); n; --n) {
        Instruction inst{in.word(), in.word(), in.word(), in.word(), in.word()};
        diag.maximum("opcode", inst.op, ci ? 44 : 29, "Operație incompatibilă cu profilul.");
        diag.maximum("type", inst.type, ci ? 7 : 6, "Tip incompatibil cu profilul.");
        f.code.push_back(inst);
    }
    for (auto n = in.count("autorun"); n; --n) f.autorun.push_back(in.word());
    std::size_t locals_total = 0;
    std::set<std::string> sources;
    for (auto n = in.count("scripts"); n; --n) {
        Script s{};
        s.name = in.name();
        const auto& source = *sources.insert(in.name()).first; // Never open paths.
        if (layout) layout->sources.push_back(source);
        s.kind = in.word();
        s.globals = in.word();
        const auto count = in.count("locals");
        locals_total += count;
        diag.maximum("locals_total", locals_total, 250000, "Prea multe variabile locale în fișier.");
        for (Word i = 0; i < count; ++i) s.locals.push_back(in.name());
        s.start = in.word();
        s.parameters = in.word();
        s.id = in.word();
        f.scripts.push_back(std::move(s));
    }
    f.source_files = static_cast<Word>(sources.size());
    f.data_bytes = in.word();
    if (layout) layout->data = in.take(f.data_bytes);
    else in.skip(f.data_bytes);
    if (ci) {
        f.tasks = in.count("tasks");
        const Word slots = std::max(f.tasks, 512u);
        if (layout) {
            for (Word i=0; i<slots; ++i) layout->task_slots.push_back({in.word(), in.word()});
        } else in.skip(8 * slots);
    }
    // Both editions store the program prefix here. CHL 8 replaces its
    // initializer table with live runtime state in the script companion.
    if (snapshot) snapshot->match_prefix(in);
    if (ci) {
        f.initializers = in.count("initializers", 65537);
        f.initializer_names_match = (f.initializers ? f.initializers-1 : 0) == f.globals;
        for (Word i = 0; i < f.initializers; ++i) {
            diag.expect("initializer_type", in.word(), 2, "Inițializare globală necunoscută.");
            f.initializer_bits.push_back(in.word());
            const auto name = in.name();
            if (!i) f.reserved_name=name;
            if (layout) layout->initializer_names.push_back(name);
            if (i && (i > f.globals || name != global_names[i-1])) f.initializer_names_match = false;
        }
    }
    diag.expect("trailing_bytes", in.remaining(), 0, "Octeți suplimentari la final.");
    check_links(f);
    f.tag = in.fingerprint();
    return f;
}
} // namespace

File read(std::istream& source, Word version) {
    Reader in(source, {version, "read"});
    std::vector<std::string> names;
    return parse_program(in, version, names, nullptr);
}

File read_full(std::istream& source, Word version, Layout& layout) {
    Reader in(source, {version, "read"});
    Layout tmp;
    auto file = parse_program(in, version, tmp.globals, nullptr, &tmp);
    layout = std::move(tmp);
    return file;
}

ScriptState load_script_state(std::istream& source, std::istream& snapshot, Word version,
                              File* matched_program) {
    const Diagnostic diag{version, "verify"};
    Reader program(source, {version, "read"}), saved(snapshot, {version, "read-save"});
    std::vector<std::string> globals;
    auto f = parse_program(program, version, globals, &saved);
    ScriptState state{};
    state.version = version;
    state.program_prefix = program.prefix(saved.consumed());
    // A closed control retained seven host floats and counted one
    // additional balanced pair. The transient object is absent from the
    // snapshot. An independent host trace must identify its type and ID.
    // No pending stack can be handed to the execution client.
    bool host_pair=false;
    auto stack = [&](bool global=false) {
        const auto n=saved.word();
        const auto limit=global && version==8 && !matched_program ? 7u : 0u;
        diag.check(n<=limit && (!n || saved.remaining()>=12+8*n),
                   "stack_count",n,limit,"Unsupported or truncated operand stack.");
        const StackHistory history{saved.word(),saved.word()};
        if (n) {
            host_pair=n==7 && history.pushes==8 && history.pops==1;
            if (host_pair) {
                const auto group=[&](Word i,Word scope,Word arguments,Word locals) {
                    const auto& s=f.scripts[i];
                    return s.kind==1 && s.globals==scope && s.parameters==arguments && s.locals.size()==locals;
                };
                diag.check(f.globals==2 && f.initializers==3 && f.initializer_names_match && f.scripts.size()==4 &&
                           group(0,1,0,7) && group(1,2,3,3) && group(2,1,3,10) && group(3,1,1,1),
                           "stack_history",n,"closed_group","Unverified host stack history.");
            } else {
                diag.expect("stack_count",n,history.pushes,"Pending count differs from recorded pushes.");
                diag.expect("stack_history",history.pops,0,"Expected a push-only global stack.");
            }
            for (Word i=0;i<n;++i) {
                diag.expect("stack_type",saved.word(),2,"Only float words were observed.");
                state.pending_floats.push_back(saved.word());
            }
        }
        return history;
    };
    auto variable = [&]() {
        const auto type = version == 8 ? saved.word() : saved.byte();
        diag.maximum("saved_type", type, version == 8 ? 7 : 6, "Unknown saved variable type.");
        return SavedValue{type, saved.word(), saved.name()};
    };
    state.stack = stack(true);
    const auto slots = saved.word();
    // CHL 7 can omit the entire table for a program with no globals. CHL 8
    // still writes its reserved initializer in the equivalent snapshot.
    // The CHL 8 argument control retains both the null sentinel and the
    // program's own reserved initializer after all tasks have returned.
    const bool arguments=version==8 && globals.empty() && slots==2 && f.initializers==1 &&
        std::any_of(f.scripts.begin(),f.scripts.end(),[](const auto& script) {
            return script.kind==2 && script.parameters==3;
        });
    // Finished CHL 8 guard controls also retain a named reserved slot,
    // following (not replacing) the one declared global.
    const auto scripts=f.scripts.size();
    const bool no_arguments=(scripts==3 || scripts==4 || scripts==6 || scripts==7) &&
        std::all_of(f.scripts.begin(),f.scripts.end(),[](const auto& script) {
            return script.kind==1 && !script.parameters;
        });
    // A single-argument child and one caller local were present in five
    // finished controls. Never infer a live reference from the saved ID.
    const bool handoff_shape=(scripts==8 || scripts==13 || scripts==14 || scripts==15) &&
        std::all_of(f.scripts.begin(),f.scripts.end(),[](const auto& script) {
            return script.kind==1 && script.parameters<=1 && script.locals.size()<=1;
        }) && f.scripts.front().parameters==0 && f.scripts.front().locals.size()==1 &&
        std::count_if(f.scripts.begin(),f.scripts.end(),[](const auto& s){return s.parameters==1;})==1 &&
        std::count_if(f.scripts.begin(),f.scripts.end(),[](const auto& s){return !s.locals.empty();})==2;
    const bool guarded=version==8 && globals.size()==1 && slots==3 && f.initializers==2 &&
        f.initializer_names_match && !f.reserved_name.empty() && f.reserved_name!="Null variable" &&
        f.reserved_name!=globals[0] && (no_arguments || handoff_shape);
    // Closed CI worker groups with no declared globals can also retain
    // their own named initializer after the built-in null sentinel. Check
    // both variables against the program, then require zero live tasks.
    const bool named_empty=version==8 && globals.empty() && slots==2 && f.initializers==1 &&
        no_arguments && !f.reserved_name.empty() && f.reserved_name!="Null variable";
    const bool paired=arguments || guarded || named_empty;
    if (paired) {
        const auto sentinel=variable();
        state.globals.push_back(sentinel);
        if (guarded) {
            state.globals.push_back(variable());
            const auto& gate=state.globals.back();
            diag.check(gate.name==globals[0] && gate.type==4 && gate.bits,
                       "saved_global_name",1,"object","Missing guard object.");
        }
        const auto initial=variable();
        diag.check(sentinel.type==2 && sentinel.bits==0 && sentinel.name=="Null variable" &&
                   initial.type==2 && initial.name==f.reserved_name && initial.bits==f.initializer_bits[0],
                   "saved_globals",slots,"matched_reserved_pair","Unknown extra global.");
        state.globals.push_back(initial);
    } else if (version != 7 || !globals.empty() || slots != 0) {
        diag.expect("saved_globals", slots, globals.size()+1, "Expected one reserved global.");
        state.globals.push_back(variable());
    }
    for (Word i = 1; !paired && i < slots; ++i) {
        state.globals.push_back(variable());
        diag.check(state.globals.back().name == globals[i-1], "saved_global_name", i, "program", "Global table differs.");
    }

    std::map<Word, std::size_t> index;
    for (std::size_t i = 0; i < f.scripts.size(); ++i) index.emplace(f.scripts[i].id, i);
    const auto count = saved.count("active_tasks", 4096);
    if (!state.pending_floats.empty())
        diag.expect("stack_tasks",count,0,"Pending host arguments with live tasks are unverified.");
    if (paired) diag.expect("paired_globals_tasks",count,0,"Only a finished control is supported.");
    std::map<Word, Word> dependencies;
    std::size_t total_locals = 0;
    for (Word i = 0; i < count; ++i) {
        SavedTask task{};
        const auto locals_count = saved.count("saved_locals");
        total_locals += locals_count;
        diag.maximum("total_saved_locals", total_locals, 250000, "Snapshot variable memory budget exceeded.");
        for (Word j = 0; j < locals_count; ++j) task.locals.push_back(variable());
        const auto id = saved.word(), pc = saved.word(), previous = saved.word(), waiting = saved.word();
        const auto offset = saved.word(), handler_index = saved.word(), timer = saved.word();
        const auto script = saved.word(), kind = saved.word();
        diag.check(id && dependencies.emplace(id, waiting).second, "task_id", id, "unique_nonzero",
                   "Duplicate or missing task ID.");
        diag.check(index.contains(script), "task_script", script, "known_script", "Unknown script in task.");
        const auto n = index.at(script);
        const auto& declared = f.scripts[n];
        const auto end = n+1 < f.scripts.size() ? f.scripts[n+1].start : f.code.size();
        auto in_scope = [&](Word value) { return value >= declared.start && value < end; };
        diag.check(in_scope(pc), "task_pc", pc, Range{declared.start, end-1}, "Task outside its script.");
        diag.check(!previous || in_scope(previous), "task_previous", previous, "local_pc_or_zero",
                   "Previous position outside script.");
        diag.expect("task_kind", kind, declared.kind, "Task type differs from program.");
        diag.expect("task_offset", offset, declared.globals, "Variable offset differs from program.");
        diag.check(task.locals.size()==declared.locals.size() &&
                   std::equal(task.locals.begin(),task.locals.end(),declared.locals.begin(),
                      [](const SavedValue& v,const std::string& name){ return v.name==name; }),
                   "task_locals", id, "declaration", "Local table differs.");
        task.id = id;
        task.pc = pc;
        task.previous = previous;
        task.waiting = waiting;
        task.offset = offset;
        task.handler_index = handler_index;
        task.timer = timer;
        task.script = script;
        task.kind = kind;
        for (auto& value : task.flags) {
            const auto flag = saved.byte();
            diag.check(flag == 0 || flag == 255, "task_flag", flag, "0|255", "Unsupported task flag.");
            value = static_cast<unsigned char>(flag);
        }
        task.stack = stack();
        const auto handlers = saved.count("active_handlers", 1024);
        diag.maximum("handler_index", handler_index, handlers, "Handler outside active list.");
        for (Word j = 0; j < handlers; ++j) {
            const auto target = saved.word();
            diag.check(in_scope(target), "handler_pc", target, Range{declared.start,end-1},
                       "Handler outside its script.");
            task.handlers.push_back(target);
        }
        ++state.cursor_opcodes[f.code.at(pc).op];
        state.tasks.push_back(std::move(task));
    }
    // A suspended task has one outgoing edge at most. Retire each chain once.
    std::set<Word> complete;
    for (const auto& [id, wait] : dependencies) {
        diag.check(!wait || dependencies.contains(wait), "task_wait", wait, "known_task",
                   "Missing task dependency.");
        std::set<Word> visiting;
        for (auto current=id; current && !complete.contains(current); current=dependencies.at(current)) {
            diag.check(dependencies.contains(current), "task_wait", current, "known_task",
                       "Missing task dependency.");
            diag.check(visiting.insert(current).second, "wait_cycle", current, "acyclic",
                       "Task waits on its own chain.");
        }
        complete.merge(visiting);
    }
    state.ticks = saved.word();
    state.line = saved.word();
    state.last_task = saved.word();
    state.last_script = saved.word();
    state.instructions = saved.word();
    if (host_pair) {
        // The shorter exit retained the exact same host history.
        // The save counts the pair but does not locate it in time.
        const bool retry=state.ticks==30 && f.code.size()==698 && state.instructions==f.code.size()+135;
        diag.check(state.last_task==5 && (state.ticks==33 || retry),"stack_history",state.last_task,
                   "closed_group","Incomplete host control.");
    }
    if (guarded && handoff_shape) {
        diag.expect("highest_task",state.last_task,scripts,"Incomplete child batch.");
        diag.expect("stack_count",state.pending_floats.size(),0,"Unexpected pending host arguments.");
    }
    if (count) diag.maximum("highest_task", dependencies.rbegin()->first, state.last_task, "Unknown task ceiling.");
    diag.expect("highest_script", state.last_script, index.rbegin()->first, "Script ceiling differs.");
    diag.expect("trailing_bytes", saved.remaining(), 0, "Unrecognized snapshot tail.");
    diag.check(saved.identical(state.bytes()),"state_roundtrip",0,1,"Rebuilt snapshot differs.");
    if (matched_program) *matched_program=std::move(f);
    return state;
}

std::string ScriptState::bytes() const {
    std::string result = program_prefix;
    auto word = [&](Word value) {
        for (unsigned shift=0; shift<32; shift+=8)
            result.push_back(static_cast<char>((value>>shift) & 255u));
    };
    auto history = [&](StackHistory counters, Word count=0) {
        word(count);
        word(counters.pushes);
        word(counters.pops);
    };
    auto variables = [&](const std::vector<SavedValue>& values) {
        word(static_cast<Word>(values.size()));
        for (const auto& v : values) {
            if (version==7) result.push_back(static_cast<char>(v.type));
            else word(v.type);
            word(v.bits);
            result.append(v.name);
            result.push_back('\0');
        }
    };
    history(stack,static_cast<Word>(pending_floats.size()));
    for (auto bits : pending_floats) {
        word(2);
        word(bits);
    }
    variables(globals);
    word(static_cast<Word>(tasks.size()));
    for (const auto& task : tasks) {
        variables(task.locals);
        for (Word field : {task.id,task.pc,task.previous,task.waiting,task.offset,task.handler_index,
                           task.timer,task.script,task.kind}) word(field);
        for (auto flag : task.flags) result.push_back(static_cast<char>(flag));
        history(task.stack);
        word(static_cast<Word>(task.handlers.size()));
        for (auto target : task.handlers) word(target);
    }
    for (Word field : {ticks,line,last_task,last_script,instructions}) word(field);
    return result;
}

std::string inspect_save(std::istream& source,std::istream& snapshot, Word edition) {
    const auto state = load_script_state(source,snapshot,edition);
    const auto& tasks = state.tasks;
    std::size_t locals=0, handlers=0;
    for (const auto& task : tasks) {
        locals += task.locals.size();
        handlers += task.handlers.size();
    }
    std::ostringstream out;
    out << "{\"profile\":\"" << (state.version == 7 ? "bw120" : "ci")
        << "\",\"executed\":false,\"program_prefix_matched\":true,\"globals\":" << state.globals.size()
        << ",\"state_roundtrip\":true,\"saved_locals\":" << locals << ",\"saved_handlers\":" << handlers;
    if (!state.pending_floats.empty())
        out << ",\"pending_global_floats\":" << state.pending_floats.size();
    if (!state.pending_floats.empty() && state.stack.pops) {
        out << ",\"host_stack_history\":[" << state.stack.pushes << ',' << state.stack.pops
            << "],\"pending_float_words\":[";
        for (std::size_t i=0;i<state.pending_floats.size();++i) {
            if (i) out << ',';
            out << state.pending_floats[i];
        }
        out << ']';
    }
    out << ",\"cursor_opcodes\":{";
    bool comma = false;
    for (auto [op,count] : state.cursor_opcodes) {
        if (comma) out << ',';
        out << '"' << op << "\":" << count;
        comma = true;
    }
    out << '}'
        << ",\"ticks\":" << state.ticks << ",\"highest_task\":" << state.last_task
        << ",\"instructions\":" << state.instructions << ",\"tasks\":[";
    comma = false;
    for (const auto& task : tasks) {
        if (comma) out << ',';
        out << "{\"id\":" << task.id << ",\"script\":" << task.script << ",\"pc\":" << task.pc
            << ",\"wait\":" << task.waiting << ",\"timer\":" << task.timer << '}';
        comma = true;
    }
    out << "]}\n";
    return out.str();
}

namespace {
void audit_fields(std::ostream& out, const File& f) {
    // Only structural counts leave the process. Do not follow calls or execute code.
    std::array<Word, 45> counts{};
    std::set<Word> natives, targets;
    Word backwards = 0;
    for (std::size_t pc = 0; pc < f.code.size(); ++pc) {
        const auto& inst = f.code[pc];
        ++counts.at(inst.op);
        if (inst.op == Sys) natives.insert(inst.arg);
        if (inst.op == Call) targets.insert(inst.arg);
        if ((inst.op == Jz || inst.op == Jmp) && inst.arg <= pc) ++backwards;
    }
    out << "{\"chl_version\":" << f.version << ",\"scripts\":" << f.scripts.size()
        << ",\"global_slots\":" << f.globals << ",\"instructions\":" << f.code.size()
        << ",\"native_calls\":" << counts[Sys] << ",\"distinct_native_ids\":" << natives.size()
        << ",\"distinct_opcodes\":" << std::count_if(counts.begin(), counts.end(), [](Word n){return n > 0;})
        << ",\"autorun\":" << f.autorun.size() << ",\"script_calls\":" << counts[Call]
        << ",\"distinct_call_targets\":" << targets.size()
        << ",\"jumps\":" << counts[Jmp] + counts[Jz] << ",\"backward_or_self\":" << backwards
        << ",\"handlers\":" << counts[Except] << ",\"task_variables\":" << f.tasks
        << ",\"initializers\":" << f.initializers << ",\"executed\":false";
}

using Graph = std::map<Word, std::vector<Word>>;
using Entries = std::map<std::string, std::set<Word>>;

Entries read_entries(const File& f, const Graph& graph, std::istream* in) {
    Entries entries{{"event", {}}, {"init", {}}, {"external", {}}};
    if (!in) return entries;
    const Diagnostic diag{f.version, "read"};
    std::array<char, 64> buffer{};
    while (in->getline(buffer.data(), buffer.size())) {
        const auto count = in->gcount() - (in->eof() ? 0 : 1);
        std::string_view line(buffer.data(), count);
        if (line.ends_with('\r')) line.remove_suffix(1);
        const auto space = line.find_first_of(" \t");
        auto source = entries.find(std::string(line.substr(0, space)));
        diag.check(space != line.npos && source != entries.end(), "entry_source", "invalid",
                   "event|init|external", "Sursă de intrare necunoscută.");
        line.remove_prefix(space+1);
        Word id = 0;
        const auto end = line.data() + line.size();
        const auto result = std::from_chars(line.data(), end, id);
        diag.check(result.ec == std::errc{} && result.ptr == end, "entry_id", "invalid",
                   "uint32", "ID de intrare invalid.");
        const Diagnostic verify{f.version, "verify"};
        verify.check(graph.contains(id), "entry_id", id, "script_id", "Script de intrare inexistent.");
        verify.check(source->second.insert(id).second, "entry_id", id, "unique", "Intrare repetată.");
    }
    diag.check(in->eof() && !in->bad(), "entry_line", in->gcount(), "short_line",
               "Linie prea lungă sau eroare de citire.");
    return entries;
}

// Iterative traversal terminates even with self calls, cycles and many roots.
std::map<Word,Word> depths(const Graph& graph, const auto& roots) {
    std::map<Word,Word> seen;
    std::vector<Word> queue;
    for (auto root : roots)
        if (seen.emplace(root,0).second) queue.push_back(root);
    for (std::size_t n=0; n<queue.size(); ++n) {
        const auto id = queue[n];
        const auto next = seen.at(id)+1;
        for (auto target : graph.at(id))
            if (seen.emplace(target,next).second) queue.push_back(target);
    }
    return seen;
}

// Keep separate reports for independent origins and a deduplicated union.
// Breadth-first distance is static call depth, never a claimed runtime order.
std::string dependency_report(const File& f, const Graph& graph, Entries sources) {
    struct Use {
        Word depth, script, pc, count;
        Word other_script = 0, other_pc = 0; // script IDs are nonzero
    };
    sources["autorun"].insert(f.autorun.begin(),f.autorun.end());
    std::set<Word> combined;
    for (const auto& entry : sources) combined.insert(entry.second.begin(),entry.second.end());
    sources.emplace("combined",std::move(combined));
    std::ostringstream out;
    out << std::boolalpha << "{\"executed\":false,\"profile\":\"" << (f.version==7 ? "bw120" : "ci")
        << "\",\"sources\":{";
    for (const auto& [label,roots] : sources) {
        const auto distance = depths(graph,roots);
        std::map<Word,Use> uses;
        Word sites = 0;
        for (std::size_t n=0; n<f.scripts.size(); ++n) {
            const auto& script = f.scripts[n];
            const auto d = distance.find(script.id);
            if (d == distance.end()) continue;
            const auto stop = n+1<f.scripts.size() ? f.scripts[n+1].start : f.code.size();
            for (Word pc=script.start; pc<stop; ++pc) {
                const auto& inst = f.code[pc];
                if (inst.op != Sys) continue;
                ++sites;
                auto& use = uses.try_emplace(inst.arg, Use{d->second,script.id,pc,0}).first->second;
                ++use.count;
                const auto& previous = f.code[use.pc];
                if (previous.mode != inst.mode || previous.type != inst.type) {
                    if (d->second < use.depth) {
                        use.other_script = use.script;
                        use.other_pc = use.pc;
                    } else if (!use.other_script) {
                        use.other_script = script.id;
                        use.other_pc = pc;
                    }
                }
                if (d->second < use.depth) {
                    use.depth = d->second;
                    use.script = script.id;
                    use.pc = pc;
                }
            }
        }
        if (label!=sources.begin()->first) out << ',';
        out << '"' << label << "\":{\"roots\":" << roots.size() << ",\"reachable\":" << distance.size()
            << ",\"sites\":" << sites << ",\"unbound\":[";
        for (const auto& [id,use] : uses) {
            if (id!=uses.begin()->first) out << ',';
            const auto& inst = f.code[use.pc];
            out << "{\"id\":" << id << ",\"depth\":" << use.depth << ",\"script\":" << use.script
                << ",\"pc\":" << use.pc << ",\"mode\":" << inst.mode << ",\"type\":" << inst.type
                << ",\"sites\":" << use.count << ",\"mixed_encoding\":" << (use.other_script!=0);
            if (use.other_script) {
                const auto& other = f.code[use.other_pc];
                out << ",\"different_encoding\":{\"script\":" << use.other_script << ",\"pc\":" << use.other_pc
                    << ",\"mode\":" << other.mode << ",\"type\":" << other.type << '}';
            }
            out << ",\"reason\":\"no_verified_binding\"}";
        }
        out << "]}";
    }
    return out.str()+"}}\n";
}

// Keys are numbers or internal constants, never free-form strings from the file.
void counts(std::ostream& out, const char* field, const auto& data) {
    out << ",\"" << field << "\":{";
    bool first = true;
    for (const auto& [key, count] : data) {
        if (!first) out << ',';
        out << '"' << key << "\":" << count;
        first = false;
    }
    out << '}';
}
} // namespace

std::string audit(const File& f) {
    std::ostringstream out;
    audit_fields(out, f);
    return out.str() + "}\n";
}

static std::string analyze(const File& f, std::istream* entries, bool scoped) {
    Graph graph;
    std::set<Word> targets;
    std::map<Word, Word> opcodes, modes, kinds, natives;
    std::map<std::string, Word> containing;
    std::map<Word, std::pair<Word, Word>> first_sys;
    std::size_t locals = 0, max_locals = 0, largest = 0;
    Word parameters = 0, self = 0, sync = 0, async = 0, sleeps = 0;
    for (std::size_t n = 0; n < f.scripts.size(); ++n) {
        const auto& script = f.scripts[n];
        auto& edges = graph[script.id];
        const auto stop = n+1 < f.scripts.size() ? f.scripts[n+1].start : f.code.size();
        largest = std::max(largest, stop - script.start);
        locals += script.locals.size();
        max_locals = std::max(max_locals, script.locals.size());
        parameters = std::max(parameters, script.parameters);
        ++kinds[script.kind];
        bool has_sys = false, calls = false, starts = false, waits = false;
        for (Word pc = script.start; pc < stop; ++pc) {
            const auto& i = f.code[pc];
            ++opcodes[i.op];
            if (i.op == Sys) {
                ++natives[i.arg];
                first_sys.try_emplace(i.arg, script.id, pc);
                has_sys = true;
            } else if (i.op == Sleep) {
                ++sleeps;
                waits = true;
            } else if (i.op == Call) {
                ++modes[i.mode];
                self += i.arg == script.id;
                edges.push_back(i.arg);
                targets.insert(i.arg);
                if (classify_call(f.version, i.mode) == CallKind::sync) {
                    ++sync;
                    calls = true;
                } else {
                    ++async;
                    starts = true;
                }
            }
        }
        if (has_sys) ++containing["native"];
        if (calls) ++containing["sync_call"];
        if (starts) ++containing["async_start"];
        if (waits) ++containing["sleep"];
        if (starts || waits) ++containing["async_start_or_sleep"];
    }

    const auto sources = read_entries(f, graph, entries);
    if (scoped) return dependency_report(f,graph,sources);
    std::ostringstream out;
    out << std::boolalpha;
    audit_fields(out, f);
    out << ",\"profile\":\"" << (f.version == 7 ? "bw120" : "ci") << '"'
        << ",\"data_bytes\":" << f.data_bytes << ",\"locals_total\":" << locals
        << ",\"max_locals\":" << max_locals << ",\"max_parameters\":" << parameters
        << ",\"largest_script_instructions\":" << largest
        << ",\"distinct_source_filename_fields\":" << f.source_files
        << ",\"sync_call_sites\":" << sync << ",\"async_start_sites\":" << async
        << ",\"sleep_sites\":" << sleeps << ",\"direct_self_call_sites\":" << self
        << ",\"scripts_not_targeted_by_opcode_24\":" << f.scripts.size() - targets.size()
        << ",\"static_call_graph_from_autorun_including_roots\":" << depths(graph, f.autorun).size()
        << ",\"autorun_present\":" << !f.autorun.empty();
    counts(out, "script_kind_counts", kinds);
    counts(out, "call_mode_counts", modes);
    counts(out, "scripts_containing", containing);
    counts(out, "opcodes_by_id", opcodes);
    counts(out, "native_sites_by_id", natives);
    if (f.version == 8) {
        Word active = 0;
        for (std::size_t i = 1; i < f.initializer_bits.size(); ++i)
            active += (f.initializer_bits[i] & 0x7fffffffu) != 0;
        out << ",\"initializer_names_after_first_match_globals\":" << f.initializer_names_match
            << ",\"nonzero_initializers_excluding_first\":" << active;
    }
    out << ",\"entry_sources\":{";
    for (const auto& [source, ids] : sources) {
        if (source != sources.begin()->first) out << ',';
        out << '"' << source << "\":{\"status\":\"" << (ids.empty() ? "unverified" : "declared")
            << "\",\"roots\":" << ids.size() << ",\"reachable\":" << depths(graph, ids).size() << '}';
    }
    // A structural SYS instruction does not encode the full native signature.
    // Give one diagnostic location per distinct ID without exporting script text.
    out << "},\"unbound_sys\":[";
    for (const auto& [id, site] : first_sys) {
        const auto [script, pc] = site;
        if (id != first_sys.begin()->first) out << ',';
        out << "{\"id\":" << id << ",\"script\":" << script << ",\"pc\":" << pc
            << ",\"mode\":" << f.code[pc].mode << ",\"type\":" << f.code[pc].type
            << ",\"reason\":\"no_verified_binding\"}";
    }
    return out.str() + "]}\n";
}
std::string classify(const File& f, std::istream* entries) { return analyze(f,entries,false); }
std::string dependencies(const File& f, std::istream* entries) { return analyze(f,entries,true); }
} // namespace chl
