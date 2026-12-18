#include "sdk.h"
#include <algorithm>
#include <charconv>
#include <cstdio>
#include <cstring>
#include <map>
#include <set>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace {
using Text = std::string_view;
using std::string;
using std::to_string;

void require(bool ok, const char *why) {
    if (!ok) throw std::invalid_argument(why);
}

Text take(Text &data, char separator, const char *reason) {
    const auto at = data.find(separator);
    require(at != Text::npos, reason);
    auto value = data.substr(0, at);
    data.remove_prefix(at + 1);
    return value;
}

Text line(Text &data) {
    auto result = take(data, '\n', "incomplete line");
    require(!result.empty() && result.size() <= 256, "line limit");
    return result;
}

Text word(Text &data) { return take(data, ' ', "missing field"); }

unsigned number(Text token, unsigned maximum, unsigned minimum = 1) {
    unsigned result = 0;
    auto parsed = std::from_chars(token.data(), token.data() + token.size(), result);
    require(parsed.ec == std::errc{} && parsed.ptr == token.data() + token.size()
            && (token.size() == 1 || token.front() != '0') && result >= minimum
            && result <= maximum, "number outside contract");
    return result;
}

void digest(Text data) {
    require(data.size() == 64 && data.find_first_not_of("0123456789abcdef") == Text::npos,
            "invalid SHA-256");
}

// IEEE CRC-32 catches accidental damage even when two command histories
// happen to yield the same world. This is not an authenticity check.
string checksum(Text data) {
    uint32_t value = ~uint32_t{0};
    for (unsigned char c : data) {
        value ^= c;
        for (int bit = 0; bit < 8; ++bit)
            value = (value >> 1) ^ ((value & 1u) ? 0xedb88320u : 0u);
    }
    char hex[9];
    std::snprintf(hex, sizeof hex, "%08x", static_cast<unsigned>(~value));
    return hex;
}

struct Plan {
    Text raw;
    unsigned step, bonus;
    explicit Plan(Text &data) {
        const auto start = data;
        require(line(data) == "api 1", "unsupported API");
        Text profile = line(data);
        require(word(profile) == "profile", "expected profile");
        auto edition = word(profile);
        require(edition == "bw120" || edition == "ci", "unsupported profile");
        digest(profile);
        Text geometry = line(data);
        require(word(geometry) == "geometry", "expected geometry");
        digest(geometry);
        Text rules = line(data);
        require(word(rules) == "rules", "missing rules");
        step = number(word(rules), 1000);
        bonus = number(rules, 100, 0);
        std::set<Text> modules;
        while (data.starts_with("module ")) {
            Text row = line(data);
            word(row);
            auto id = word(row);
            require(id.size() <= 96 && id.find('.') != Text::npos && modules.size() < 32
                    && modules.insert(id).second, "invalid or repeated module");
            while (!id.empty()) {
                auto end = id.find('.');
                auto part = id.substr(0, end);
                require(!part.empty() && part.front() >= 'a' && part.front() <= 'z'
                        && part.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789-")
                           == Text::npos, "module ID");
                if (end == Text::npos) break;
                id.remove_prefix(end+1);
                require(!id.empty(), "module ID");
            }
            Text version = word(row);
            for (int i = 0; i < 2; ++i)
                number(take(version, '.', "version"), 999999999, 0);
            number(version, 999999999, 0);
            number(word(row), 2147483647);
            digest(row);
        }
        require(!modules.empty(), "missing modules");
        auto expected = checksum(start.substr(0, start.size() - data.size()));
        require(line(data) == "check " + expected, "plan checksum");
        raw = start.substr(0, start.size() - data.size());
    }
};

struct World {
    unsigned counter = 0, reward = 0;
    uint64_t ticks = 0;
    uint32_t random = 1;
    // The insertion order of equivalent keys is the delivery order.
    std::multimap<uint64_t, Text> pending;
    std::map<Text, Text> seen;
    string ledger;
    const Plan &plan;

    explicit World(const Plan &p) : plan(p) {}

    void changed() {
        counter += plan.step;
        if (plan.bonus) reward += plan.bonus;
        random = 1664525u * random + 1013904223u;
    }

    void execute(Text row) {
        Text args = row;
        Text id = word(args);
        require(!id.empty() && id.size() <= 64 &&
                id.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
                                     "0123456789-._") == Text::npos, "command ID");
        const auto [pos, fresh] = seen.emplace(id, args);
        if (!fresh) {
            require(pos->second == args, "command ID conflict");
            return;
        }
        require(seen.size() <= 4096, "history limit");
        if (args == "add") {
            changed();
        } else {
            require(args.find(' ') != Text::npos, "unsupported operation");
            auto op = word(args);
            require(op == "tick" || op == "queue", "unsupported operation");
            auto delta = number(args, 1000000);
            if (op == "queue") {
                pending.emplace(ticks + delta, id);
            } else {
                ticks += delta;
                while (!pending.empty() && pending.begin()->first <= ticks) {
                    changed();
                    pending.erase(pending.begin());
                }
            }
        }
        ledger.append(row).push_back('\n');
    }

    string save() const {
        string result = "save 1\n";
        result.append(plan.raw);
        result += "world sample.counter " + to_string(counter) + " " + to_string(reward)
                + " " + to_string(ticks) + " " + to_string(random) + "\n";
        result += "state sample.reward " + to_string(reward) + "\n";
        for (auto [due, id] : pending)
            result += "pending " + to_string(due) + " " + string(id) + "\n";
        result += "ledger\n" + ledger;
        return result + "crc " + checksum(result) + "\nend\n";
    }
};

string exchange(Text input) {
    require(input.size() <= SDK_LIMIT, "input limit");
    Plan plan(input);
    World world(plan);
    if (input.starts_with("save ")) {
        const auto initial = input;
        require(input.find("\nend\ncommands\n") != Text::npos, "incomplete save");
        require(line(input) == "save 1", "unsupported save schema");
        require(input.starts_with(plan.raw), "configuration differs, inspect or restore original");
        input.remove_prefix(plan.raw.size());
        const auto commands = input.find("\nledger\n");
        require(commands != Text::npos, "missing save ledger");
        input.remove_prefix(commands + 8);
        // The trailer has a fixed length. IDs such as "crc" remain legal.
        const auto end = input.find("\nend\ncommands\n");
        require(end != Text::npos && end >= 12, "invalid save trailer");
        auto rows = input.substr(0, end - 12);
        input.remove_prefix(rows.size());
        auto sum = checksum(initial.substr(0, initial.size() - input.size()));
        require(line(input) == "crc " + sum, "save checksum");
        while (!rows.empty()) world.execute(line(rows));
        require(input.starts_with("end\n"), "missing save end");
        input.remove_prefix(4);
        require(initial.substr(0, initial.size() - input.size()) == world.save(),
                "save replay mismatch");
    }
    require(line(input) == "commands", "expected commands");
    unsigned count = 0;
    while (!input.empty()) {
        require(++count <= 256, "batch limit");
        world.execute(line(input));
    }
    return world.save();
}
} // namespace

extern "C" int sdk_exchange_v1(uint32_t abi, const char *input, size_t length,
                              char *output, size_t capacity, size_t *written) {
    if (!written || !input || (!output && capacity) || abi != 1) return SDK_ABI;
    *written = 0;
    try {
        string result;
        int status = SDK_OK;
        try {
            result = exchange(Text(input, length));
        } catch (const std::invalid_argument &error) {
            result = string("error ") + error.what() + "\n";
            status = SDK_REQUEST;
        }
        *written = result.size();
        if (capacity < result.size()) return SDK_BUFFER;
        std::memcpy(output, result.data(), result.size());
        return status;
    } catch (...) {
        return SDK_INTERNAL;
    }
}
