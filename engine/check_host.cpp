// Trusted synthetic callbacks over two encodings of one original query.
#include "host.hpp"
#include <iostream>
#include <limits>

namespace {
using namespace chl;
using namespace chl::host;
int calls = 0;
void check(bool valid) {
    if (!valid) throw std::runtime_error("host assertion");
}

std::optional<Value> count(std::span<const Value> args) {
    ++calls;
    check(std::get<Entity>(args[1]).id == 80);
    return std::get<std::int32_t>(args[0]) + 3;
}
std::optional<Value> scale(std::span<const Value> args) {
    ++calls;
    check(std::get<Entity>(args[1]).id == 80);
    return 0.25f * static_cast<float>(std::get<std::int32_t>(args[0]));
}
std::optional<Value> wrong(std::span<const Value>) { return Entity{4}; }
std::optional<Value> none(std::span<const Value>) { return std::nullopt; }
std::optional<Value> invalid(std::span<const Value>) { return std::numeric_limits<float>::infinity(); }
std::optional<Value> stop(std::span<const Value>) { throw std::runtime_error("host stopped"); }

void run(Word version) {
    const Word mode = version-7;
    File f{};
    f.version = version;
    f.scripts = {{"Probe",1,0,{},0,0,7}};
    f.code = {{Sys,mode,0,9,1},{Sys,mode,2,9,2},{Sys,mode,1,9,3},{End,0,0,0,4}};
    const NativeKey key{version,9};
    const NativeSignature a{"OWN_QUERY",mode,0,{"int32","entity"},"int32"};
    const NativeSignature b{"OWN_QUERY",mode,2,{"int32","entity"},"float32"};
    Host lib;
    lib.declare(key,a);
    lib.declare(key,b);
    lib.bind(key,a,count);
    lib.bind({15-version,9},b,scale);
    const Stack args{Entity{5},std::int32_t{6},Entity{80}};
    auto rejected = [&](const Host& host, Word pc, Stack stack, std::string_view message) {
        const auto initial = stack;
        try {
            host.dispatch(f,pc,stack);
        } catch (const std::runtime_error& error) {
            check(std::string_view(error.what()).find(message) != std::string_view::npos);
            check(stack==initial);
            return;
        }
        throw std::runtime_error("expected rejection");
    };
    calls = 0;
    rejected(lib,1,args,"native_id");
    rejected(lib,0,{Entity{80}},"stack_underflow");
    rejected(lib,0,{Entity{80},std::int32_t{6}},"argument_type");
    rejected(lib,2,args,"native_id");
    rejected(lib,3,args,"native_opcode");
    rejected(lib,4,args,"native_pc");
    rejected(lib,0,Stack(129,Entity{1}),"stack_capacity");
    check(calls==0);
    lib.bind(key,b,scale);
    auto integral=args, fractional=args;
    lib.dispatch(f,0,integral);
    lib.dispatch(f,1,fractional);
    check(calls==2 && integral==Stack{Entity{5},std::int32_t{9}} && fractional==Stack{Entity{5},1.5f});
    for (auto fn : {wrong,stop,none}) {
        Host broken;
        broken.declare(key,a);
        broken.bind(key,a,fn);
        rejected(broken,0,args,fn==stop ? "host stopped" : "return_type");
    }
    Host bad_float;
    bad_float.declare(key,b);
    bad_float.bind(key,b,invalid);
    rejected(bad_float,1,args,"return_type");
    Host void_host;
    auto action = a;
    action.result = "void";
    void_host.declare(key,action);
    void_host.bind(key,action,none);
    auto residual = args;
    void_host.dispatch(f,0,residual);
    check(residual==Stack{Entity{5}});
    try {
        lib.bind(key,a,scale);
        throw std::logic_error("duplicate binding accepted");
    } catch (const std::runtime_error& error) {
        check(std::string_view(error.what()).find("duplicate") != std::string_view::npos);
    }
}
} // namespace

int main() {
    run(7);
    run(8);
    std::cout << "trusted host, two encodings and transactional stack passed\n";
}
