#ifndef OPEN_SESSION_SDK_H
#define OPEN_SESSION_SDK_H
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif
enum { SDK_OK = 0, SDK_ABI = 1, SDK_BUFFER = 2, SDK_REQUEST = 3, SDK_INTERNAL = 4,
       SDK_LIMIT = 1048576 };

/* All buffers are owned by the caller and must be disjoint. No trailing NUL.
 * SDK_BUFFER returns the required byte count without touching output.
 * SDK_REQUEST returns an ASCII diagnostic. No side effects on any status. */
#ifdef _WIN32
__declspec(dllexport)
#endif
int sdk_exchange_v1(uint32_t abi, const char *input, size_t length, char *output,
                    size_t capacity, size_t *written);
#ifdef __cplusplus
}
#endif
#endif
