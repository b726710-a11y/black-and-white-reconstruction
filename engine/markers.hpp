#pragma once

// A read-only batch host for authors' markers, independent of world creation.
#include "host.hpp"
#include <bit>
#include <charconv>
#include <memory>

namespace chl::markers {
using Points = std::map<Word, float>;
inline constexpr Word max_points = 4096;

inline Points read_points(std::istream& source, Word version) {
    const detail::Diagnostic diag{version, "read"};
    Points points;
    std::string row;
    auto parse = [&] {
        diag.maximum("marker_count", points.size()+1, max_points, "Too many marker records.");
        const std::string_view line(row);
        const auto sep = line.find('\t');
        diag.check(sep != line.npos, "marker_row", points.size()+1, "id-tab-x", "Malformed marker.");
        auto number = [&](std::string_view raw, auto& value, const char* cause) {
            const auto stop = raw.data()+raw.size();
            const auto parsed = std::from_chars(raw.data(), stop, value);
            diag.check(parsed.ec == std::errc{} && parsed.ptr == stop, cause, points.size()+1,
                       "number", "Invalid number in marker row.");
        };
        Word id{};
        float x{};
        number(line.substr(0,sep), id, "marker_id");
        number(line.substr(sep+1), x, "marker_x");
        diag.check(std::isfinite(x), "marker_x", points.size()+1, "finite", "Nonfinite position.");
        diag.check(id && points.emplace(id,x).second, "marker_id", id, "unique_nonzero",
                   "Duplicate or reserved marker ID.");
    };
    for (char ch; source.get(ch);) {
        if (ch == '\n') {
            if (!row.empty() && row.back() == '\r') row.pop_back();
            parse();
            row.clear();
        } else {
            diag.maximum("marker_row_bytes", row.size()+1, 64, "Marker record too long.");
            row += ch;
        }
    }
    diag.check(source.eof() && !source.bad(), "marker_file", "incomplete", "eof", "Marker read failed.");
    if (!row.empty()) parse();
    return points;
}

inline host::Host create_host(Word version, Points points) {
    require(version == 7 || version == 8, "Unsupported marker profile.");
    const NativeKey key{version, version == 7 ? 21u : 18u};
    const std::int32_t property = version == 7 ? 23 : 25;
    const auto snapshot = std::make_shared<const Points>(std::move(points));
    host::Host api;
    for (Word type : {0u,2u}) {
        const NativeSignature signature{"MARKER_X", version-7, type, {"int32","entity"}, "float32"};
        api.declare(key,signature);
        api.bind(key,signature,[property,snapshot](std::span<const host::Value> args) -> host::Value {
            require(std::get<std::int32_t>(args[0]) == property, "Unsupported marker property.");
            const Word id = std::get<host::Entity>(args[1]).id;
            if (!id) return 0.0f;
            const auto point = snapshot->find(id);
            require(point != snapshot->end(), "Unknown nonzero marker.");
            return point->second;
        });
    }
    return api;
}

inline std::string query(const File& file, std::istream& source) {
    const detail::Diagnostic diag{file.version, "verify"};
    const Word plain = file.version-7;
    diag.expect("marker_scripts",file.scripts.size(),1,"One marker program required.");
    const auto& script = file.scripts.front();
    diag.check(file.autorun == std::vector<Word>{script.id} && script.kind == 1 &&
               !script.start && !script.parameters && !script.globals && script.locals.empty() &&
               !file.globals && !file.tasks && !file.data_bytes &&
               (file.version == 7 || (file.initializers == 1 && file.initializer_bits.at(0) == 0)),
               "marker_entry",script.id,"single_autorun","Unsupported marker entry or state.");
    const auto& code = file.code;
    diag.maximum("marker_instructions", code.size(), 4*max_points+1, "Marker batch too large.");
    diag.check(code.size() >= 5 && code.size()%4 == 1 && code.back().op == End &&
               !code.back().type && !code.back().arg && !code.back().mode,
               "marker_program", code.size(), "4n+END", "Invalid marker batch.");
    const auto api = create_host(file.version, read_points(source, file.version));
    std::ostringstream out;
    out << "{\"profile\":\"" << (file.version == 7 ? "bw120" : "ci")
        << "\",\"type\":\"float32\",\"bits\":[";
    for (Word pc = 0; pc+4 < code.size(); pc+=4) {
        const auto& prop = code[pc];
        const auto& entity = code[pc+1];
        const auto& call = code[pc+2];
        const auto& discard = code[pc+3];
        diag.check(prop.op == Push && prop.mode == plain && prop.type == 1 &&
                   entity.op == Push && entity.mode == plain && entity.type == 4 &&
                   call.op == Sys && call.mode == plain && (call.type == 0 || call.type == 2) &&
                   discard.op == Pop && discard.mode == plain && !discard.arg &&
                   discard.type == (call.type == 0 ? 2u : 1u),
                   "marker_sequence",pc,"PUSHI/PUSHO/SYS/POP","Unexpected marker operations.");
        host::Stack stack{std::bit_cast<std::int32_t>(prop.arg),host::Entity{entity.arg}};
        api.dispatch(file,pc+2,stack);
        diag.expect("marker_results",stack.size(),1,"Expected one result.");
        // Observe the returned value before the discard. Never infer a cast from POP.
        if (pc) out << ',';
        out << std::bit_cast<Word>(std::get<float>(stack.front()));
    }
    out << "]}\n";
    return out.str();
}
} // namespace chl::markers
