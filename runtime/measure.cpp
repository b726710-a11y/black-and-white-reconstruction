// Read one bounded, validated request and time identical native replay queries.
#include "sdk.h"
#include <chrono>
#include <iostream>
#include <string>
#include <vector>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

int main() {
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
#endif
    std::vector<char> input(SDK_LIMIT+1), output(SDK_LIMIT);
    std::cin.read(input.data(), input.size());
    const auto length = std::cin.gcount();
    using Clock = std::chrono::steady_clock;
    for (int i = -24; i < 128; ++i) {
        size_t used = 0;
        const auto start = Clock::now();
        auto rc = sdk_exchange_v1(1, input.data(), length, output.data(), output.size(), &used);
        auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count();
        if (rc) return rc;
        const std::string expected(output.data(), used);
        const std::string request(input.data(), length);
        if (!request.ends_with(expected + "commands\n")) return 5;
        if (i >= 0) std::cout << ns << '\n';
    }
}
