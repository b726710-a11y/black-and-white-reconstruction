#pragma once

// Explicit in-process interface for trusted hosts. No file or module loading.
#include "chl.hpp"
#include <algorithm>
#include <cmath>
#include <functional>
#include <optional>
#include <span>
#include <variant>

namespace chl::host {
struct Entity {
    Word id;
    bool operator==(const Entity&) const = default;
};
using Value = std::variant<std::int32_t,float,Entity>;
using Stack = std::vector<Value>;
// Own the callable so each host can keep a private, immutable query snapshot.
using Function = std::function<std::optional<Value>(std::span<const Value>)>;

// Types and stack order belong to the host API. Neither an encoded type nor
// a numeric SYS ID selects an implicit return type or converts a value.
class Host {
    struct Table {
        NativeCatalog declared;
        NativeCatalog provided;
        std::map<NativeKey,Function> calls;
    };
    using Encoding = std::pair<Word,Word>;
    std::map<Encoding,Table> tables;
    static constexpr std::size_t capacity = 128;

    static bool matches(const Value& value, std::string_view type) {
        if (type=="int32") return std::holds_alternative<std::int32_t>(value);
        if (type=="float32") {
            const auto v = std::get_if<float>(&value);
            return v && std::isfinite(*v);
        }
        return type=="entity" && std::holds_alternative<Entity>(value);
    }
public:
    void declare(NativeKey key, const NativeSignature& signature) {
        auto& table = tables[{signature.mode,signature.encoded_type}];
        require(table.declared.emplace(key,signature).second, "duplicate native declaration");
    }

    void bind(NativeKey key, const NativeSignature& signature, Function function) {
        require(function!=nullptr,"empty native callback");
        auto& table = tables[{signature.mode,signature.encoded_type}];
        require(table.provided.emplace(key,signature).second,"duplicate native binding");
        table.calls.emplace(key,std::move(function));
    }

    void dispatch(const File& file, Word pc, Stack& stack) const {
        const detail::Diagnostic check{file.version,"verify"};
        check.check(pc<file.code.size(),"native_pc",pc,"instruction","Invalid native instruction position.");
        const auto& op = file.code[pc];
        const auto found = tables.find({op.mode,op.type});
        const Table empty;
        const auto& table = found==tables.end() ? empty : found->second;
        verify_native(file,pc,table.declared,table.provided);
        const NativeKey key{file.version,op.arg};
        const auto& sig = table.declared.at(key);
        const auto count = sig.arguments.size();
        const detail::Diagnostic diag{file.version,"execute"};
        const auto owner = std::upper_bound(file.scripts.begin(),file.scripts.end(),pc,
            [](Word pos,const Script& script) { return pos<script.start; });
        const auto where = "script="+std::to_string((owner-1)->id)+" pc="+std::to_string(pc)+
                           " sys="+std::to_string(op.arg)+" ";
        diag.maximum("stack_capacity",stack.size(),capacity,where+"Stack too large.");
        diag.check(stack.size()>=count,"stack_underflow",stack.size(),count,where+"Missing arguments.");
        const auto keep = stack.size()-count;
        const auto args = std::span<const Value>(stack).last(count);
        for (std::size_t i=0;i<count;++i)
            diag.check(matches(args[i],sig.arguments[i]),"argument_type",i,sig.arguments[i],
                       where+"Wrong argument type or nonfinite value.");
        const bool output = sig.result!="void";
        diag.check(!output || sig.result=="int32" || sig.result=="float32" || sig.result=="entity",
                   "return_type",sig.result,"supported",where+"Unsupported return type.");
        diag.maximum("stack_capacity",keep+output,capacity,where+"No room for result.");
        // Commit only after the callback returns a checked, owned value.
        Stack next(stack.begin(),stack.begin()+keep);
        std::optional<Value> value;
        try {
            value = table.calls.at(key)(args);
        } catch (const std::exception& error) {
            diag.reject("callback","exception","return",where+error.what());
        } catch (...) {
            diag.reject("callback","unknown_exception","return",where+"Native call failed.");
        }
        diag.check(output==value.has_value() && (!value || matches(*value,sig.result)),
                   "return_type","mismatch",sig.result,where+"Invalid callback result.");
        if (value) next.push_back(*value);
        stack.swap(next);
    }
};
} // namespace chl::host
