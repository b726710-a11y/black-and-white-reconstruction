#include "scheduler.hpp"
#include "waits.hpp"
#include <charconv>
#include <iostream>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

int main(int argc, char** argv) {
    using namespace tasks;
    if (argc < 2) {
        std::cerr << "tasks bw120|ci [--entry SCRIPT | --resume] [--cancel TASK TICK] [--save-at TICK]\n"
                  << "tasks bw120|ci --wait-plan < signals.chl\n"
                  << "tasks bw120|ci --wait-continue (SCRIPT NEXT WAIT TIMER)... < signals.chl\n";
        return 2;
    }
    const std::string_view profile = argv[1];
    try {
#ifdef _WIN32
        require(_setmode(_fileno(stdin), _O_BINARY) != -1 &&
                _setmode(_fileno(stdout), _O_BINARY) != -1, "cannot set binary streams");
#endif
        require(profile == "bw120" || profile == "ci", "unsupported profile");
        const Word version = profile == "bw120" ? 7 : 8;
        if (argc == 3 && std::string_view(argv[2]) == "--wait-plan") {
            std::cout << wait_plan(chl::read(std::cin, version));
            return std::cout.flush() ? 0 : 2;
        }
        auto parse_number = [](std::string_view text) {
            Word value;
            auto end = text.data() + text.size();
            auto result = std::from_chars(text.data(), end, value);
            require(result.ec == std::errc{} && result.ptr == end, "invalid unsigned integer");
            return value;
        };
        if (argc >= 3 && std::string_view(argv[2]) == "--wait-continue") {
            require(argc == 11 || argc == 15, "expected two or three wait cursors");
            std::vector<WaitCursor> cursors;
            for (int i = 3; i < argc; i += 4)
                cursors.push_back({parse_number(argv[i]), parse_number(argv[i+1]),
                                   parse_number(argv[i+2]), parse_number(argv[i+3])});
            std::cout << wait_plan(chl::read(std::cin, version), cursors);
            return std::cout.flush() ? 0 : 2;
        }
        Word entry = 0;
        bool resume = false;
        Cancellation cancel;
        std::optional<Word> pause;
        for (int i = 2; i < argc; ++i) {
            std::string_view option = argv[i];
            auto number = [&]() {
                require(++i < argc, "missing numeric argument");
                return parse_number(argv[i]);
            };
            if (option == "--entry" && !entry && !resume) {
                entry = number();
                require(entry, "entry ID must be positive");
            } else if (option == "--resume" && !resume && !entry) {
                resume = true;
            } else if (option == "--cancel" && !cancel.task) {
                cancel = {number(), number()};
                require(cancel.task, "task ID must be positive");
            } else if (option == "--save-at" && !pause) {
                pause = number();
            } else {
                throw std::runtime_error("unsupported or conflicting option");
            }
        }
        auto scheduler = resume ? Scheduler::restore(version, std::cin) : Scheduler(version, entry);
        if (cancel.task) scheduler.cancel(cancel);
        scheduler.run(pause);
        std::cout << (pause ? scheduler.snapshot() : scheduler.report());
        return std::cout.flush() ? 0 : 2;
    } catch (const std::exception& error) {
        std::cerr << "tasks profile=" << profile << " " << error.what() << '\n';
        return 2;
    }
}
