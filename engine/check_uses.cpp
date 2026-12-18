// Static use-site inspection, independent of the host and the game.
#include "chl.hpp"
#include <charconv>
#include <iostream>
#include <set>
#include <tuple>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

int main(int argc, char** argv) {
    using namespace chl;
    try {
        require(argc==3,"check-uses bw120|ci ID < program.chl");
        const std::string_view profile(argv[1]), number(argv[2]);
        require(profile=="bw120" || profile=="ci","Unknown profile");
        const Word version = profile=="bw120" ? 7 : 8;
        const detail::Diagnostic diag{version,"verify"};
        Word id = 0;
        const auto end = number.data()+number.size();
        const auto parsed = std::from_chars(number.data(),end,id);
        const Word max = version==7 ? 463 : 527;
        diag.check(parsed.ec==std::errc{} && parsed.ptr==end && id && id<=max,
                   "native_id",number,detail::Range{1,max},"Unknown native ID.");
#ifdef _WIN32
        require(_setmode(_fileno(stdin),_O_BINARY)!=-1,"Invalid input mode");
#endif
        const auto program = read(std::cin,version);
        std::set<Word> targets;
        for (const auto& inst : program.code)
            if (inst.op==Jz || inst.op==Jmp || inst.op==Except) targets.insert(inst.arg);

        // A new script always starts after END. A SYS cannot end a script.
        // Avoid unbounded output for crafted mode words. Keep only the two
        // profile modes and a separate marker for an unrecognized mode.
        using Site = std::tuple<int,Word,std::string_view,Word,Word>;
        std::map<Site,Word> stats;
        Word total = 0;
        for (std::size_t pc=0; pc+1<program.code.size(); ++pc) {
            const auto& call=program.code[pc];
            if (call.op!=Sys || call.arg!=id) continue;
            const auto& following=program.code[pc+1];
            const std::string_view label=targets.contains(static_cast<Word>(pc+1)) ? "join"
                : following.op==Pop ? "pop" : following.op==Cast ? "cast" : "undetermined";
            const int mode = call.mode==version-7 || call.mode==version-6 ? int(call.mode) : -1;
            ++stats[{mode,call.type,label,following.op,following.type}];
            ++total;
        }
        diag.check(total!=0,"native_sites",total,">=1","ID does not occur in this program.");
        std::cout << "{\"profile\":\"" << profile << "\",\"id\":" << id << ",\"sites\":" << total
                  << ",\"executed\":false,\"return_type_verified\":false,\"contexts\":[";
        for (const auto& [key,count] : stats) {
            if (key!=stats.begin()->first) std::cout << ',';
            const auto& [mode,kind,context,op,type] = key;
            std::cout << "{\"mode\":" << mode << ",\"encoded_type\":" << kind
                      << ",\"context\":\"" << context << "\",\"next_opcode\":" << op
                      << ",\"next_type\":" << type << ",\"count\":" << count << '}';
        }
        std::cout << "]}\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 2;
    }
}
