#include "live.hpp"
#include <iostream>

int main() {
    live::Host host;
    std::string command;
    while (std::getline(std::cin,command)) {
        if (!command.empty() && command.back()=='\r') command.pop_back();
        std::cout << host.exchange(command) << std::endl;
    }
    return std::cin.bad() || !std::cout ? 1 : 0;
}
