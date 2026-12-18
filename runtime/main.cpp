#include "sdk.h"
#include <iostream>
#include <vector>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

int main() {
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    std::vector<char> input(SDK_LIMIT + 1), output(SDK_LIMIT);
    std::cin.read(input.data(), input.size());
    if (std::cin.bad()) return 1;
    size_t written = 0;
    int status = sdk_exchange_v1(1, input.data(), std::cin.gcount(), output.data(),
                                 output.size(), &written);
    if (status == SDK_OK)
        return std::cout.write(output.data(), written) ? 0 : 1;
    if (status == SDK_REQUEST) std::cerr.write(output.data(), written);
    else std::cerr << "kernel status " << status << "\n";
    return status;
}
