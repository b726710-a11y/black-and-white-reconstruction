# Typed native calls for independent hosts

## Built-in read-only query

The [marker host](../engine/markers.hpp) binds only the X selector for a private immutable snapshot. The handler owns its data through a shared pointer. The host owns the callable. Avoid capturing references to temporary objects. The optional CLI path accepts one parameterless automatic entry containing groups of PUSHI, PUSHO, SYS and discard, followed by END. A failed batch has no output. See the [creator interface](../sdk/README.md#read-stored-marker-coordinates) for the TSV input.

The two encodings use distinct declared signatures and return one float32 word for this selector. The observer reads the word before discard. Verification of the selector and both popped argument words is documented in [the laboratory procedure](OBSERVATIONS.md#marker-property-experiment). No selector is registered with the general execution command.

The optional source interface in [host.hpp](../engine/host.hpp) is a C++20 development feature. Rebuild the caller and the library together. It is not a binary plugin loader or a sandbox. The separate SDK runtime C ABI has its own [API and lifetime rules](../runtime/API.md). No data package, installation or commercial program registers callbacks here.

## Build and run the complete original example

~~~sh
timeout 15s cmake -S engine -B build/native -DCMAKE_BUILD_TYPE=Release
timeout 38s cmake --build build/native --target check-host -j2
timeout 6s build/native/check-host
~~~

[check_host.cpp](../engine/check_host.cpp) is a standalone host with two explicit variants of one synthetic query in each profile. The test deliberately reuses a numeric ID. Neither numeric ID nor encoded type implies a particular game function.

1. Load a validated program with `chl::read` or construct the synthetic fixture. Keep the program and script table immutable during a call.
2. Create a private `chl::host::Host`. From trusted, independently verified declarations, call `declare({version, id}, signature)`. The profile and ID select the function. Mode and encoded type select the exact allowed variant within that function. Register the trusted provider with `bind(key, signature, function)`. Duplicate declarations and providers fail. No lookup crosses profiles.
3. Put typed values on a `chl::host::Stack`. Call `dispatch(file, pc, stack)` at a SYS instruction. Exact symbol, mode, encoding, arity, argument order and result must match. Argument order is bottom to top within the suffix consumed by the declaration. Values in this API are signed int32, finite float32 or an entity ID. These types describe the synthetic interface only.
4. The callback receives a borrowed read-only span for the duration of the call. It must not retain it, re-enter the host, or mutate the stack through another reference. It returns an owned optional value. Only a declared void result permits an empty optional. Keep the callback code loaded and trusted for the host's lifetime.
5. The host checks a 128-value budget before invocation. It commits the replacement stack only on success. A rejected signature, callback exception or invalid result leaves the stack unchanged. Arbitrary external side effects cannot be rolled back, so use pure queries. Callbacks run in process with the host's permissions. Do not pass untrusted native code.

## Evidence boundary

The current open VM still refuses unbound SYS. This example does not tell us how a commercial host resolves each property's semantics. The versioned [base catalog](https://github.com/Daniels118/blackandwhite/blob/11081d435b95de7d7710df5d0f489e5aa3d268b3/chlasm/src/it/ld/bw/chl/model/NativeFunction.java) and [expansion catalog](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/src/it/ld/bw/chl/model/NativeFunction.java) describe a property query with a choice of numeric results. These are external declarations. Other selectors, object lifetime and failure behaviour outside the measured null case remain unverified. No implementation or license has been imported from those catalogs.
