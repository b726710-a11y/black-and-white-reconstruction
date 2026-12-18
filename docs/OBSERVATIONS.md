# Testing an existing installation on Fedora

## What the instruction counter includes

The object probe accepts three original control programs. Run each in a fresh profile and supply its own log and snapshot. Use a reader built from this revision.

~~~sh
timeout -k 8s 230s python3 -IB tools/observe_wine.py "$PROFILE" --objects --control "$CASE" --seconds 195
timeout 20s python3 -IB tools/object_probe.py "$PROFILE" "$ENGINE" "$RUN/first.log" "$RUN/first.sav" --control "$CASE"
~~~

| CASE | updates with stack activity | bw120 path + handler = saved | ci path + handler = saved |
|---|---|---|---|
| direct | 1 | 36 + 0 = 36 | 39 + 0 = 39 |
| single | 2 | 37 + 1 = 38 | 40 + 1 = 41 |
| triple | 2, 3, 4 | 39 + 15 = 54 | 42 + 15 = 57 |

All six matched on Fedora with the Windows hosts under Wine. Each program branches around the handler at the end. Removing the initial yield brought the first observation forward one update. In the triple control a five-instruction handler queries the null marker before returning through ITEREXCEPT. Its three results precede the two creations and the final ordered reads respectively. The validator checks the update boundaries, stack order, saved identities and counters. The native entry probe visits one registered handler on explicit yields and resumes the saved PC in the same process. It stops on unsupported control flow. It does not schedule concurrent tasks or measure real elapsed time.

## Object handles retained in globals

Use a fresh isolated profile, one edition per run. Start a new laboratory profile, wait for the level and exit normally once. Supply the actual directory printed by the recorder.

~~~sh
timeout -k 10s 240s python3 -IB tools/observe_wine.py ci --objects --seconds 195
timeout 25s python3 -IB tools/object_probe.py ci "$ENGINE" "$RUN/first.log" "$RUN/first.sav"
~~~

Repeat with bw120. The original measurements used the same generated programs and a private copy of the isolated launcher. The optional `--signals "$CONTROL"` reads the saved timing runs under CASE-PROFILE/first.log and second.log for the two interrupted cases. The validator checks profile identity across restarts. Every repeated X query must match the property bits exactly. Numeric handles belong to their own process. Their distinctness, reuse order and stored values are checked within each run.

The first CI trial used the legacy operand representation and an extra initializer named slot. Both handles were saved but all three queries consumed null. The reader refused the extra global. A corrected trial used the reserved name and a binary32 slot index with type 7. Both changes were made together, so this comparison alone does not isolate a causal effect. Reordered reads succeeded and the zero request returned another object.

Truncation using a double-precision scale failed on 14 of the first 332 recorded samples. Rounding the scaled input to binary32 before truncation gave exact X results on those samples. The C++ implementation also matched the 68 previously excluded post-restart samples. These are 47 distinct X values per edition. Full coordinate conversion and lifecycle semantics remain open.

## Marker property experiment

The marker mode requires a new profile for each edition. It binds a generated 125-instruction program read-only over exactly one script path inside the mount namespace. Neither the backing files nor the normal recorder are changed. The single autorun script is our own. The game's named entry is deliberately absent. A successful named start invalidates this experiment. A zero return from a named start still invalidates an ordinary campaign observation.

Build the reader as below and run the first two commands separately. In each window select a fresh lab name, wait for the level to open, then exit normally via the menu. Use the private folders printed at launch as `BW` and `CI`.

~~~sh
timeout -k 10s 240s python3 -IB tools/observe_wine.py bw120 --marker --seconds 170
timeout -k 10s 240s python3 -IB tools/observe_wine.py ci --marker --seconds 170
timeout 45s python3 -IB tools/property_probe.py --engine "$WORK/chl-engine" --bw120 "$BW" --ci "$CI"
~~~

The last command needs no game process. For an additional cross-compiled check use a dedicated scratch WINEPREFIX and pass `--wine-reader PATH_TO_EXE`. Do not distribute any observation folder. The test only prints aggregate counts. No script, trace, ID table or snapshot belongs in Git.

The observation requires one thread, one nested update, matched calls and returns, bounded input, the expected operand words in order, and distinct nonzero handles. PUSH exposes the tag. POP exposes the word returned to the caller, without a verified input tag. In each of three groups, one marker yields a position vector. Two more markers created at the identical input point supply the scalar queries. The position control permits an absolute error of at most 1/1024 world unit from the requested horizontal coordinates. That bound only checks placement. Both X query results must match the control's X word bit for bit. Both calls on the null object must return positive zero. The exit snapshot must match the generated program prefix, final update number, instruction count and idle state. Its hash detects subsequent edits, without authenticating the recorder.

The independent host receives only the control positions, under new IDs. It must return all eight observed scalar words exactly per edition. This tests the read operation on stored positions. Object creation, lifetime, stale nonzero handles, other properties, campaign startup, rendering and human acceptance are separate questions.

This optional developer check needs an existing local Wine setup, its private read-only source, the reference ZIP with both programs, and KDE Wayland. The open SDK and the public tests need none of these. Never share the output directory, Wine traces, snapshots, names, addresses or derived data.

## Read the script companion

The [native script state](../engine/script_state.hpp) now retains the value bits, counters, task flags, handlers and dependencies. For accepted snapshots it reconstructs the script companion and checks every byte against the input. The [recovery verifier](../tools/check_recovery.py) exercises independent processes on original data and runs with an unpacked kit on both platforms. It checks refusal at a missing service, preserving both the original and the restored directory after a conflicting second restore.

Build once with C++20. An ordinary file holding a synthetic or privately supplied CHL goes to stdin. Each of the two inputs is bounded to 16 MiB. The reader prints JSON and never starts the program.

~~~bash
umask 077
WORK=$(mktemp -d)
timeout 35s g++ -std=c++20 -ffp-contract=off -O2 engine/main.cpp engine/reader.cpp engine/script.cpp -o "$WORK/chl-engine"
timeout 10s "$WORK/chl-engine" inspect-save bw120 "$SCRIPT_COPY" < "$PROGRAM_COPY"
~~~

The supported subset matches the byte prefix through program data for v7 or through the task table for v8. The v8 initializer section does not appear verbatim in these snapshots. The reader checks global and local names, variable widths, active task identities, code ranges, handlers, dependency cycles and the end of the stream. It accepts empty operand stacks only. It bounds active tasks to 4,096 and handlers per task to 1,024 to limit work on damaged input. These are inspection budgets. They are not inferred game limits. Opaque values and the world save are not interpreted. No script execution, conversion, editing or resume is performed by C++.

## Observe the host separately

Use a fresh throwaway player name. The recorder creates an exclusive test directory under `~/.local/share/black-and-white/observations`. A launch may use about 2 GiB for its private prefix. The launcher mounts the existing source read-only. Only a temporary launcher copy and its new Wine registry enable [Wine call tracing](https://github.com/wine-mirror/wine/blob/master/dlls/ntdll/relay.c). Normal launchers and personal profiles are outside this test.

~~~bash
edition=ci    # repeat independently with bw120
timeout -k 10s 580s python3 -IB tools/observe_wine.py "$edition" --seconds 495
~~~

Follow the intro and prompts. Move the camera, use Ctrl+S after gaining control, then Esc, Quit and Yes. Use the printed observation ID to restart the same lab profile and choose Continue Game. Make a visible change, quick-save, and exit through the menu again.

~~~bash
timeout -k 10s 240s python3 -IB tools/observe_wine.py "$edition" --resume "$ID" --seconds 160
obs="$HOME/.local/share/black-and-white/observations/$ID"
timeout 17s python3 -IB tools/start_events.py "$HOME/BW-Pentru-Chat/BW-Referinte-01.zip" "$edition" "$obs/first.log" \
    --engine "$WORK/chl-engine" --snapshot "$obs/first.sav" \
    --second-trace "$obs/second.log" --second-snapshot "$obs/second.sav" > "$WORK/$edition.json"
~~~

The comparison requires the matching entry task and script, the same test profile and exit slot, normal exits and an exact tick delta for the update calls before saving. It checks the observed return values and rejects unknown startup sequences. A different valid sequence may need its own evidence. The log cap is 32 MiB with at most 65,536 tracked calls. A timeout, failed save or ambiguous trace needs a new attempt. A newer slot alone cannot establish continuity.

Only the original host executes the commercial program. Static reachability counts direct call edges from explicit entry points. They do not measure executed code or campaign coverage. Repeatability of observed script counters does not establish full world state, learned behaviour, timing fidelity, completed play or native Windows compatibility.
