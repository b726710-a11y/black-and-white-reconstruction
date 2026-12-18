#pragma once

// Byte storage only. The caller validates the session format before committing.
// A slot owns two sibling names, .lock (persistent) and .previous (last revision).
#include <atomic>
#include <cstdint>
#include <filesystem>
#include <optional>
#include <stdexcept>
#include <string>
#include <utility>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <vector>
#else
#include <cerrno>
#include <cstdio>
#include <fcntl.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>
#endif

namespace live {
namespace slot_detail {
using Path = std::filesystem::path;
using Bytes = std::optional<std::string>;
constexpr std::size_t limit = 4 * 1024 * 1024;

[[noreturn]] inline void fail(const char *message) { throw std::runtime_error(message); }
inline void check_size(std::uint64_t size) {
    if (!size || size > limit) fail("slot size");
}

#ifdef _WIN32
using Native = HANDLE;
inline Native invalid() { return INVALID_HANDLE_VALUE; }
inline bool close_file(Native file) { return CloseHandle(file) != 0; }
#else
using Native = int;
inline Native invalid() { return -1; }
inline bool close_file(Native file) { return ::close(file) == 0; }
#endif

struct File {
    Native value;
    explicit File(Native file = invalid()) : value(file) {}
    File(File &&other) noexcept : value(std::exchange(other.value, invalid())) {}
    ~File() { if (value != invalid()) close_file(value); }
    explicit operator bool() const { return value != invalid(); }
    void close() {
        if (!close_file(std::exchange(value, invalid()))) fail("slot close");
    }
};

enum class Mode { read, lock, stage };

struct Identity {
    std::uint64_t volume, index;
    bool operator==(const Identity &) const = default;
};

#ifdef _WIN32
inline BY_HANDLE_FILE_INFORMATION inspect(Native file, bool directory = false) {
    BY_HANDLE_FILE_INFORMATION info{};
    if (GetFileType(file) != FILE_TYPE_DISK || !GetFileInformationByHandle(file, &info)
        || (info.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT)
        || bool(info.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) != directory
        || (!directory && info.nNumberOfLinks != 1)) fail("unsafe slot file");
    return info;
}

inline Identity identity(Native file) {
    auto info = inspect(file);
    return {info.dwVolumeSerialNumber, (std::uint64_t(info.nFileIndexHigh) << 32) | info.nFileIndexLow};
}

struct Directory {
    Path base;
    // Keep parent directories open without delete sharing for this transaction.
    std::vector<File> parents;
    explicit Directory(const Path &path, bool create) {
        std::error_code ec;
        auto parent = std::filesystem::absolute(path, ec).parent_path();
        if (ec) fail("slot path");
        base = parent.root_path();
        for (const auto &part : parent.relative_path()) {
            base /= part;
            if (create && GetFileAttributesW(base.c_str()) == INVALID_FILE_ATTRIBUTES
                && !CreateDirectoryW(base.c_str(), nullptr)
                && GetLastError() != ERROR_ALREADY_EXISTS) fail("slot directory");
            File dir(CreateFileW(base.c_str(), FILE_READ_ATTRIBUTES, FILE_SHARE_READ | FILE_SHARE_WRITE,
                                 nullptr, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS |
                                 FILE_FLAG_OPEN_REPARSE_POINT, nullptr));
            if (!dir) {
                auto err = GetLastError();
                if (!create && (err == ERROR_PATH_NOT_FOUND || err == ERROR_FILE_NOT_FOUND)) {
                    base.clear();
                    return;
                }
                fail("slot directory");
            }
            inspect(dir.value, true);
            parents.emplace_back(std::move(dir));
        }
    }

    File open(const Path &name, Mode mode) const {
        if (base.empty()) return File();
        const bool reading = mode == Mode::read, stage = mode == Mode::stage;
        auto full = base / name;
        File file(CreateFileW(full.c_str(), reading ? GENERIC_READ : GENERIC_READ | GENERIC_WRITE,
                              reading ? FILE_SHARE_READ | FILE_SHARE_DELETE :
                              stage ? 0 : FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr,
                              reading ? OPEN_EXISTING : stage ? CREATE_NEW : OPEN_ALWAYS,
                              FILE_FLAG_OPEN_REPARSE_POINT, nullptr));
        if (!file) {
            auto err = GetLastError();
            if ((reading && err == ERROR_FILE_NOT_FOUND) ||
                (stage && err == ERROR_FILE_EXISTS)) return file;
            fail("slot open");
        }
        inspect(file.value);
        if (mode == Mode::lock) {
            OVERLAPPED position{};
            if (!LockFileEx(file.value, LOCKFILE_EXCLUSIVE_LOCK | LOCKFILE_FAIL_IMMEDIATELY,
                            0, 1, 0, &position)) fail("slot busy");
        }
        return file;
    }
    bool owns(const Path &name, Identity expected) const {
        File file(CreateFileW((base/name).c_str(), FILE_READ_ATTRIBUTES,
                              FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr,
                              OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT, nullptr));
        return file && identity(file.value) == expected;
    }
    void remove(const Path &name) const { DeleteFileW((base/name).c_str()); }
    void publish(const Path &from, const Path &to, bool replace) const {
        if (!MoveFileExW((base/from).c_str(), (base/to).c_str(),
                         MOVEFILE_WRITE_THROUGH | (replace ? MOVEFILE_REPLACE_EXISTING : 0)))
            fail("slot publish");
    }
};

inline std::uint64_t length(Native file) {
    auto info = inspect(file);
    return (std::uint64_t(info.nFileSizeHigh) << 32) | info.nFileSizeLow;
}
inline std::size_t read_bytes(Native file, char *out, std::size_t size) {
    DWORD count = 0;
    if (!ReadFile(file, out, static_cast<DWORD>(size), &count, nullptr)) fail("slot read");
    return count;
}
inline void store(Native file, const std::string &bytes) {
    DWORD count = 0;
    if (!WriteFile(file, bytes.data(), static_cast<DWORD>(bytes.size()), &count, nullptr)
        || count != bytes.size() || !FlushFileBuffers(file)) fail("slot write");
}
inline auto process_id() { return GetCurrentProcessId(); }

#else
inline struct stat inspect(Native file) {
    struct stat info{};
    if (fstat(file, &info) || !S_ISREG(info.st_mode) || info.st_nlink != 1)
        fail("unsafe slot file");
    return info;
}

inline Identity identity(Native file) {
    auto info = inspect(file);
    return {info.st_dev, info.st_ino};
}

struct Directory {
    // All operations are relative to the same pinned directory, even if renamed.
    File dir;
    explicit Directory(const Path &path, bool create) {
        constexpr int flags = O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW;
        dir.value = ::open(path.is_absolute() ? "/" : ".", flags);
        if (!dir) fail("slot directory");
        for (const auto &part : path.parent_path().relative_path()) {
            int next = openat(dir.value, part.c_str(), flags);
            if (next < 0 && errno == ENOENT) {
                if (!create) {
                    dir.close();
                    return;
                }
                if (mkdirat(dir.value, part.c_str(), 0700) && errno != EEXIST) fail("slot directory");
                if (fsync(dir.value)) fail("slot directory sync");
                next = openat(dir.value, part.c_str(), flags);
            }
            if (next < 0) fail("slot directory");
            ::close(std::exchange(dir.value, next));
        }
    }

    File open(const Path &name, Mode mode) const {
        if (!dir) return File();
        int flags = mode == Mode::read ? O_RDONLY :
                    mode == Mode::stage ? O_WRONLY | O_CREAT | O_EXCL : O_RDWR | O_CREAT;
        File file(openat(dir.value, name.c_str(), flags | O_CLOEXEC | O_NONBLOCK | O_NOFOLLOW, 0600));
        if (!file) {
            if ((mode == Mode::read && errno == ENOENT)
                || (mode == Mode::stage && errno == EEXIST)) return file;
            fail("slot open");
        }
        inspect(file.value);
        if (mode == Mode::lock && flock(file.value, LOCK_EX | LOCK_NB)) fail("slot busy");
        return file;
    }
    bool owns(const Path &name, Identity expected) const {
        struct stat info{};
        return !fstatat(dir.value, name.c_str(), &info, AT_SYMLINK_NOFOLLOW)
               && S_ISREG(info.st_mode) && info.st_nlink == 1
               && Identity{info.st_dev, info.st_ino} == expected;
    }
    void remove(const Path &name) const { unlinkat(dir.value, name.c_str(), 0); }
    void publish(const Path &from, const Path &to, bool replace) const {
        if (renameat2(dir.value, from.c_str(), dir.value, to.c_str(), replace ? 0 : RENAME_NOREPLACE))
            fail("slot publish");
        if (fsync(dir.value)) fail("slot directory sync");
    }
};

inline std::uint64_t length(Native file) { return inspect(file).st_size; }
inline std::size_t read_bytes(Native file, char *out, std::size_t size) {
    for (;;) {
        auto count = ::read(file, out, size);
        if (count >= 0) return static_cast<std::size_t>(count);
        if (errno != EINTR) fail("slot read");
    }
}
inline void store(Native file, const std::string &bytes) {
    std::size_t offset = 0;
    while (offset < bytes.size()) {
        auto count = ::write(file, bytes.data() + offset, bytes.size() - offset);
        if (count < 0 && errno == EINTR) continue;
        if (count <= 0) fail("slot write");
        offset += static_cast<std::size_t>(count);
    }
    if (fsync(file)) fail("slot write");
}
inline auto process_id() { return getpid(); }
#endif

inline Path checked_name(const Path &path) {
    auto name = path.filename();
    if (name.empty() || name == "." || name == ".." ||
        path.native().find(Path::value_type{}) != Path::string_type::npos) fail("slot path");
#ifdef _WIN32
    if (path.relative_path().native().find(L':') != std::wstring::npos ||
        name.native().back() == L'.' || name.native().back() == L' ') fail("slot path");
#endif
    return name;
}

inline Bytes read(const Directory &dir, const Path &name, bool allow_empty = false) {
    auto file = dir.open(name, Mode::read);
    if (!file) return std::nullopt;
    auto size = length(file.value);
    if (size || !allow_empty) check_size(size);
    std::string bytes(static_cast<std::size_t>(size), '\0');
    std::size_t offset = 0;
    while (offset < bytes.size()) {
        auto count = read_bytes(file.value, bytes.data() + offset, bytes.size() - offset);
        if (!count) fail("slot changed");
        offset += count;
    }
    char extra;
    if (read_bytes(file.value, &extra, 1)) fail("slot changed");
    return bytes;
}

struct Stage {
    const Directory &dir;
    Path name;
    Identity id{};
    const std::string &bytes;
    Stage(const Directory &directory, const std::string &data) : dir(directory), bytes(data) {
        static std::atomic<unsigned> sequence{0};
        for (int retry = 0; retry < 128; ++retry) {
            name = ".slot-" + std::to_string(process_id()) + "-" + std::to_string(sequence++) + ".tmp";
            auto file = dir.open(name, Mode::stage);
            if (!file) continue;
            id = identity(file.value);
            try {
                store(file.value, bytes);
                file.close();
            } catch (...) {
                if (file) close_file(std::exchange(file.value, invalid()));
                cleanup();
                throw;
            }
            return;
        }
        fail("slot temporary");
    }
    Stage(const Stage &) = delete;
    ~Stage() { cleanup(); }
    void cleanup() noexcept {
        // Never unlink a different file substituted at the temporary name.
        try {
            if (!name.empty() && dir.owns(name, id)) dir.remove(name);
        } catch (...) {
            // Leave an inaccessible temporary file alone.
        }
    }
    void verify() const {
        if (!dir.owns(name, id) || read(dir, name) != bytes) fail("slot changed");
    }
    void publish(const Path &target, bool replace) {
        if (!dir.owns(name, id)) fail("slot changed");
        dir.publish(name, target, replace);
        name.clear();
    }
};
} // namespace slot_detail

// An empty file is invalid. Explicit recovery may still need its exact bytes
// as a precondition for replacing a truncated main file.
inline std::optional<std::string> read_slot(const std::filesystem::path &path, bool allow_empty = false) {
    auto name = slot_detail::checked_name(path);
    return slot_detail::read(slot_detail::Directory(path, false), name, allow_empty);
}

// On recovery, keep the already validated generation in place. Rotating a
// corrupt primary over it could lose both copies if publication is interrupted.
inline void commit_slot(const std::filesystem::path &path, const std::optional<std::string> &expected,
                        const std::string &bytes,
                        const std::optional<std::string> &recovery = std::nullopt) {
    using namespace slot_detail;
    check_size(bytes.size());
    auto name = checked_name(path);
    Directory dir(path, true);
    auto lock_name = name;
    lock_name += ".lock";
    auto lock = dir.open(lock_name, Mode::lock);
    auto previous = name;
    previous += ".previous";
    auto unchanged = [&] {
        if (!dir.owns(lock_name, identity(lock.value)) ||
            read(dir, name, recovery.has_value()) != expected ||
            (recovery && read(dir, previous) != recovery))
            fail("slot changed");
    };
    unchanged();
    if (expected == bytes) return;
    auto old = read(dir, previous, true);
    Stage next(dir, bytes);
    next.verify();
    if (!recovery && expected && old != expected) {
        Stage backup(dir, *expected);
        backup.verify();
        unchanged();
        if (read(dir, previous, true) != old) fail("slot changed");
        backup.publish(previous, old.has_value());
        next.verify();
    }
    unchanged();
    next.publish(name, expected.has_value());
}

} // namespace live
