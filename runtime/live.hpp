#pragma once
#include <memory>
#include <mutex>
#include <string>

namespace live {
class Session;
// One interpreter per host. Requests and results own all their bytes.
// The caller never retains a pointer into the VM or an engine node.
class Host {
    std::mutex lock;
    std::unique_ptr<Session> session;
public:
    Host();
    ~Host();
    std::string exchange(const std::string& request);
};
} // namespace live
