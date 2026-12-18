# Offline build and acceptance

## Build and verification in 044

Start with [the first-run example](../docs/START.md) and [the Linux build](#rebuild-on-linux-x86-64). The two measured CI placements, BW pick path and workshop are described in [the public report](../docs/PROGRESS.md). Earlier sections below use version-specific checkpoints and private inputs.

## Hand and site acceptance in 043

Use `tools/check_hand_upgrade.py OLD_LIVE LIVE WORLD` on a private world with the film, effect, both cues, hand and all 12 speech clips. It compares the interrupted turn with an uninterrupted step and tests six restarts. The hand in the scene follows the script. It accepts no mouse input. The BW live instruction limit increases to 150,000 after the hand sequence starts. All other entry budgets remain in force.

Use `tools/check_route_upgrade.py --workers OLD_LIVE LIVE WORLD` with calibrated CI and the foundation. The third order has no completion field until the script has read its status. The check covers the first dispatch after a restart. Tests without the foundation retain the previous boundary.

## Post-movie acceptance in 042

Use `tools/check_movie_upgrade.py` to compare a film saved in 041 with the corresponding world containing the effect and audio. For the last two cues use `tools/bw_intro_sound_probe.py` on a private installation. Restart restores the script, movie frame and cue requests. The two mono players use nominal tick time after restart. Their exact sample and spatial placement remain open.

On CI use `tools/check_route_upgrade.py --site OLD_LIVE LIVE WORLD` with and without the calibrated foundation. The two cases reach different instructions. Compare the work orders with `tools/ci_site_action_probe.py` and its separate distance check.

## Movie and worker acceptance in 041

Use `python3 -IB tools/check_intro_session.py LIVE WORLD_WITH_FILM` on a private world with both tracks. It tests a stopped clock, frame 820, restart, the previous generation, the final frame and the complete journal. The terminal request is SYS326 at 46150. Run the older dialogue check below on a world without the movie. The film journal BW-PLAY-6 adds the frame to each event. Only the pending dispatch can accept a nonzero frame. Acknowledging 1601 resumes that dispatch exactly once.

Use `python3 -IB tools/check_route_upgrade.py --watch OLD_LIVE LIVE WORLD` with the unchanged calibrated CI world from 040. For the optional geometry use a fresh slot. The verified model is type 2, subtype 42 only. The first work command at PC 105229 remains pending.

## Shore dialogue and CI town membership in 040

For BW with nine or more local lines run `python3 -IB tools/check_sea_audio.py LIVE WORLD`. With a nominal mixer, two channels resume at turn 499 and the next speaker resumes behind the fade at 575. The fade is a presentation field outside the saved simulation hash. The timing follows the VM. The exact visual match of intermediate frames is unverified. In the client press C to leave the script camera at the video request.

For CI use `tools/check_route_upgrade.py --abode` with the previous and current live binaries and the same calibrated world. The new building records horizontal position, health and town. The ten transferred buildings retain both town identifiers. The flags and buildings may share coordinates, so the client raises the flags for picking.

## Shoreline and CI structures in 039

With four local lines the first swim changes the camera at 372, 382 and 401. The position and focus use separate clocks. A redirect carries forward the position derivative before ground clearance. Run tools/bw_shore_view_probe.py ENGINE WORLD OBSERVED --live LIVE for both measured paths and a native replay of the first one. Timing is inferred from a coordinate. A measured match does not establish an independent clock.

The calibrated CI opening resolves six piers and five other buildings. Symbols are raised to terrain for picking. The VM retains the queried position. Fire and damage flags alone establish no burn simulation. Check tools/check_route_upgrade.py --piers and tools/check_listener_upgrade.py --shore with the previous and current live binaries followed by the corresponding world.

## Moving listeners, two paths and the CI marker in 038

With four local speech bindings, the two listeners walk at separate rates. The saved frame comparison recognizes the old walk action only when the corresponding speaker state matches. Run tools/check_listener_upgrade.py using the previous and current live executables and the same prepared world. In CI, tools/check_route_upgrade.py accepts --relative for the previous terminal cast. The release also supports presentation-only BWRIG1 files. The client checks the digest and the full bone hierarchy before drawing a textured mesh. The two whale silhouettes are approximations. The path probe compares tracks 21 and 20 against local observations. The first unhandled placement and the next CI reference still halt execution.

## Concurrent voices and a nested handler in 037

A fourth binding enables BW-PLAY-5. A mix request uses six tab-separated fields, in order, `mix`, completed turn count, selection, display phase, main PCM position and extra PCM position. The journal adds the last position after a comma on every frame. Positions are one-based. Zero means stopped. Both positions must be valid before updating the camera or consuming input. Each voice retains its own latest request and may finish independently. The Godot players for 60 and 59 use half linear gain in this profile to leave mixing headroom. The gain is a local presentation choice. Older input fingerprints and formats stay intact.

The visible gesture for 207 is an original placeholder timed with 591 and 592. The repeated writer path checks its previous task has actually ended before consuming another slot. A cumulative history of completed children can otherwise exhaust the task budget. The synthetic restart case includes 32 handoffs.

On the calibrated CI opening, the parent registers an inner handler and resets two scalar variables. It then queues a marker worker and yields. No signal branch or continuation of this handler is assumed. The active task changes before the worker gets its turn. Use `tools/check_route_upgrade.py --guard OLD_LIVE NEW_LIVE WORLD` with 036 to check the previous terminal and rollback.

## A redirected walk and a home in 036

The BW speaker is relocated during the reset. His walk advances with the new fixed-point speed. On the next update the camera and its target move with independent durations and a shared display clock. The second speech test reads the mixer cursor. When a third binding is present the next four updates run up to the extra voice request. Two voices at once are still pending. Test an upgrade from 035 with `tools/check_follow_upgrade.py --speed OLD_LIVE NEW_LIVE WORLD`. Use the same world with two speech bindings for both versions.

The calibrated CI opening assigns a home point and distance to the third peer, queues its worker and requests script release. Tab shows the separate home marker. `tools/check_route_upgrade.py --home OLD_LIVE NEW_LIVE WORLD` verifies the earlier terminal and rollback. The original task bodies and the nested condition are still pending.

## A moving camera, a beacon and a creature link in 035

The BW client feeds the saved display phase to the second walk. The follow center interpolates the last two completed positions in whole milliseconds. The orbit uses the route direction in 2048 units per turn and applies ground clearance to both vectors. Only the paired request for the measured speaker, scale, walk and timing is admitted. SYS1 and SYS2 request a reset after the 25th follow sample. The current script stops at the subsequent speed write before another pose is displayed. The temporary Godot figures use a 70 degree vertical field of view during tracking to leave room for the toolbar. This framing is a presentation choice.

The optional ASCII file `bw120.beacon` consists of `BW-BEACON-1`, X and Z separated by tabs, then a single LF. It participates in the BW input digest. Its journal ID 1073741824 is outside the VM handle range. Lighting it counts at most once and submits an empty pick to the script. Test with `timeout 55s python3 -IB tools/check_play_goal.py Linux/live WORLD_WITH_BEACON`.

CI SYS473 links the third placed creature to the second after three worker requests. The parent stops on SYS216 before the workers run. Check both former terminal states using `timeout 60s python3 -IB tools/check_follow_upgrade.py OLD_LIVE NEW_LIVE WORLD` and `timeout 30s python3 -IB tools/check_route_upgrade.py --link OLD_LIVE NEW_LIVE WORLD` with 034 and 035.

## Collection rules and companion workers in 034

A single SDK resolution writes the terrain, matching mesh and optional `bw120.objective`. The latter contains ASCII `BW-GOAL-1`, `collect` and one digit from 1 to 3, separated by tabs, with a final LF. Its exact bytes participate in the BW input digest. A missing file keeps old identities, state and journal formats unchanged. A validated pick appends a previously unseen ID until the threshold. Only accepted inputs change the rule. Replay regenerates the ordered list, completion and solid rings. The temporary sound and pulse do not replay. Test with `timeout 45s python3 -IB tools/check_play_goal.py Linux/live WORLD` using the dual voice world and a temporary player.

CI keeps the third placed creature's scale, property 20 and action weight separate. The original task starts one worker with three creature handles, then two instances of a shared worker with a creature, its own marker and a numeric argument. The measured call sequence and the worker headers are checked before dispatch. Synthetic tests exercise binding, yield and release. In the actual opening the parent still stops at SYS473 before the queued workers can run. Check the CI upgrade from 033 with `timeout 28s python3 -IB tools/check_route_upgrade.py --peer OLD_LIVE NEW_LIVE WORLD`. The existing command without that option checks the 032 boundaries on both islands.

## Second walk and per-creature commands in 033

A second BW route can start on the measured subtype 52 after arrival. Updating the stride alone leaves the old pose untouched. The route replaces the height with the filtered surface on departure. Movement along the two controlled paths keeps the integer X/Z positions, and the shoreline cutoff applies before interpolation. A walk request copies the destination. Its action code is 379 while moving and 385 after arrival. Two listeners receive replacements with distinct durations of 45 and 40 steps. A negative count has 96 measured status samples per listener. The next 0.7 second interval starts on successful completion of the speaker gesture. A parked session after dispatch 267 already shows the first displacement for world tick 268.

With the exact opening workload, CI adds five ordered requests to the named companion. Two other companions retain separate handles, scale, strength, alignment and two groups of actions. The predicted initial strengths for the two subtype 12 members depend on that workload. They are calculated from the opening state. The visible counters are requests, with no established AI behavior. The names and script coordinates stay in the local inputs.

Replay accepts terminal 032 journal entries only after checking the old digest before the first newly supported command in each edition. No new input files are required. Verify with `timeout 85s python3 -IB tools/check_route_upgrade.py "$OLD/Linux/live" "$KIT/Linux/live" "$WORLD"`.

## Speaker gesture and optional CI calibration in 032

After mode 7 on the current detailed resident, the measured requests disable mode 8 and enable mode 9. The host tracks the requested changes and times clip 407 for 15 updates on the stationary speaker. The Godot gesture is illustrative. During a final-event replay the worker hashes the precise state at the earlier 031 stop before applying the first mode-8 request. Only an exact match of the entire earlier journal can promote that terminal event. Disk publication still requires an explicit save. Verify both input paths and rollback using `timeout 65s python3 -IB tools/check_detail_upgrade.py "$OLD/Linux/live" "$KIT/Linux/live" "$DIALOGUE_WORLD"`.

In a CI display world the optional `ci.strength.tsv` supplies the constructor calibration for the specific measured workload. One row contains the turn, the state after the opening draws, the state before creation and the subtype parameter as a binary32 word. Use unsigned decimal, tabs, LF. Both the clock relation and the specific placement activity must match. A calibrated world hashes this additional input into the slot identity. Uncalibrated worlds keep their previous behavior.

## Mixer feedback in 031

For a camera world with a second BW line, both WAVs must be canonical mono PCM16 at 22050 Hz. The client includes both digests in the input identity. A `mix` command supplies the previous turn, pick, camera phase in microseconds and a one-based PCM position, separated by tabs. Zero marks an idle mixer. The cursor cannot move backwards or restart before a new request. `BW-PLAY-4` journals the three inputs with the resulting state digest. The client resumes a pending line on a manual step or play. It never starts a completed line during replay. Earlier journals retain their separate input identities.

Run `timeout 65s python3 -IB tools/check_voice_upgrade.py "$OLD/Linux/live" "$KIT/Linux/live" "$CAMERA_WORLD" "$DIALOGUE_WORLD"` with 030 and 031. This checks the old path, resumable offsets, delayed mixer completion and rejected changes. The executable reference with a silent driver established control flow for an idle mixer only. Positive feedback is tested with the local mixer and injected cursors.

## Timed residents and mod switching in 030

The BW journal retains previous digests until behavior changes. For a stationary resident with a measured animation, a status read appends a row to `resident_played` containing the turn, task, resident, clip and completion bit. An unmeasured replacement or a new walking order invalidates that clock. Rendering the gesture has no effect on the script. Check an upgrade from 029 with `timeout 55s python3 -IB tools/check_writer_upgrade.py "$OLD/Linux/live" "$KIT/Linux/live" "$WORLD"` on the camera-enabled world.

To check the SDK route on Linux, run `timeout 55s python3 -IB tools/check_play_mod_entry.py "$KIT" "$REFERENCE" "$WORLD" "$BW_MOD" "$CI_MOD"` with the independent terrain ZIPs created by the verification example. This uses a temporary player. It checks the CLI handoff and substitutes the kit's live process for the renderer. It verifies both save generations after switching between edited and original terrain twice. For an independent check of rendering, use `tools/check_play_client.py` on each prepared variant.

## BW camera clock in 029

Import with `--bw-camera` to create `bw120.camera` containing exactly `frame-us-v1\n`. The BW input digest changes and this world uses a separate slot. Send `shot TURNS PICK PHASE` separated by tabs. The last field is an integer from 0 to 99999 in microseconds. A simulation tick samples the prior trajectory after 100000 plus the phase difference. The next command can redirect that trajectory using its current position and velocity. Manual steps use phase zero. The viewer can switch between the sampled camera and free movement independently.

`BW-PLAY-3` stores a pick and phase separated by a comma before each state digest. A manual world retains its v1 journal. Test both profiles with `timeout 70s python3 -IB tools/check_flight_upgrade.py "$OLD/Linux/live" "$KIT/Linux/live" "$MANUAL" "$TIMED"` using the 028 and 029 clients. The CI display clock still uses v2. Reading a CI journal that ended at the old turn 16 limit requires recovery of an earlier generation or the older client.

## Live presentation and checks in 028

Each successful session response exposes a read-only `residents` array next to `state`. Each entry carries a VM handle, subtype, position, movement flag and a `walk` triple. The triple contains a path direction in fixed-point units and a stride estimate for the visual pose. The client never advances a route. It projects feet and contact shadows onto the rendered triangles separately from the reported VM height. This derived view is outside the journal digest.

The state includes `resident_focus` and `resident_animations` only after a command. A focus row records turn, task, resident, target, yaw from +X toward +Z, angle in 2048 units per revolution and movement flag. A clip request records turn, task, resident, clip and repeat count. It does not report completion. The CI `created_towns` list contains active requests with ID, player, tribe and X/Z. Flags are client overlays. None of these view nodes sends a game selection.

In the repository, run `timeout 70s python3 -IB tools/check_opening_upgrade.py "$OLD/Linux/live" "$KIT/Linux/live" "$WORLD"` with 027 and 028 on the private display-clock world. The probe writes disposable slots only. It also checks the recovery path for an old terminal turn.

The opt-in play check samples intervals between completed frames while the opening runs, synchronous dispatch plus presentation work, and the save request. Durations use microseconds. A resumed run skips automatic playback and saving. Missing frame samples or a zero memory counter provide no performance evidence. The Godot allocator counter does not measure total process or GPU memory.

## Frame input and speech

Only a CI world containing `ci.display.ms` uses `BW-PLAY-2`. Send `frame TURNS PHASE` separated by tabs, one dispatch at a time. PHASE is the integer number of milliseconds from 0 to 99 after the previous completed turn. The renderer samples its last completed frame and records the phase in each event instead of an object selection. A manual step uses zero. Pause does not advance either clock. The stored phases drive replay, including the display field in the state hash. A synthetic timing table remains a separate input mode with its existing format. Neither mode derives random draws from the display clock.

Non-spatial BW speech is a separate ordered state field, emitted only after the first command. Each row gives the tick, task, text reference, bank and sample. The initial local binding uses a 2D audio player. The existing effects use positional voices. Audio playback is outside the state digest. A successful reset or reload stops active voices without replaying earlier samples. The automated test samples the speech bus through the Dummy driver.

## Build provenance

A clean Git checkout records HEAD in each build entry if the same clean revision is still checked out at the end. Use an external build folder and run `runtime/package.py` from that checkout. Packaging rejects a different or dirty revision for such a build. An unversioned build has an explicit unverified label. Verify the extracted kit with `sha256sum --quiet -c SHA256SUMS` from its root.

## Persistent play session

Build with the locked Godot toolchain below. Both exports and the live executable link the same live, reader and script objects for their platform. For GCC, inspect the LOAD entries in Linux-session.map and Windows-session.map in the build directory. The old exchange API and terrain viewer retain their original entry points. The new play_v1 method runs a persistent interpreter. The rendering thread may read or change the scene only while the VM is parked at a dispatch boundary or has completed. Application pacing is independent of rendering frames. The default 100 ms dispatch interval is a client setting, with no claim about the original display clock.

Use the [local guide](../docs/SESIUNE-NATIVA.md) to prepare private inputs. The following commands run on copies. Verification creates disposable slots and starts a second process to compare the next update.

~~~sh
timeout 35s python3 -IB tools/check_live_session.py "$KIT/Linux/live" "$WORLD"
timeout 18s python3 -IB tools/check_bw_live.py "$KIT/Linux/live" "$WORLD"
timeout 65s python3 -IB tools/check_play_client.py "$KIT/Linux/session.x86_64" "$WORLD" --display
timeout 32s python3 -IB tools/check_play_mod.py "$KIT/Linux/live" "$REFERENCE" "$INPUTS"
~~~

The last command takes the reference ZIP and the six local inputs. Append `--keep NEW_DIR` to retain editable private terrain examples. Use `--ci-timing` only with the extra lab inputs. No generated private content belongs in a package.

**Protocol.** Send one UTF-8 line to live, using tabs between fields. The Godot method takes the same string without its final LF. Each reply is one JSON object. Start with `open EDITION ENTRY WORLD SAVES` or `restore EDITION ENTRY WORLD SAVES`. Use absolute paths and either an existing separate save directory or a .bwslot path. The current starting pairs are bw120 510 and ci 452. Commands are `state`, `step TURNS COUNT`, `pick TURNS ID`, `save`, `load`, `previous`, `restart` and `close`. TURNS must equal the current response. A batch contains 1–64 dispatches. A pick advances once. Only BW has VM selection input at this stage. No dispatch occurs during a pause. A stopped VM reports script, PC and reason. An empty stop on a completed interpreter is distinct from a missing service.

**BW-PLAY-1.** The header binds edition, entry and digests of the simulation inputs. Event rows hold the selection and SHA-256 of canonical visible state after each dispatch. Loading reconstructs the supported tasks by running the same program and inputs, comparing every row and the final checksum before replacing the current session. It cannot prove equivalence of unobserved internals. No native handles, pointers, private paths or VM code are written to the journal. The 4,096-event cap and existing interpreter budgets are explicit limits. Close, restart and successful profile changes do not write until save. The lock and previous generation are per slot. Recovery rechecks both files and retains the good generation through publication. A primary file over 4 MiB remains refused. See the [API](API.md) for the separate synthetic SDK format.

## Standalone SDK kernel

For creators using a prepared kit, start with [the SDK](../sdk/README.md). Contributors can build the standalone C++20 CLI with a compiler and the standard library alone. Use a fresh output directory for each command. No commercial games, third-party SDKs, accounts, GDExtension, graphics driver, GUI, Wine or Qt are needed by the kernel.

```sh
g++ -std=c++20 -O2 runtime/kernel.cpp runtime/main.cpp -o kernel
python3 -m sdk export --profile bw120 -o Example sdk/fixtures/base sdk/fixtures/bonus
python3 -m sdk.session --core ./kernel --runtime Example --slot Example.state --command "first add"
```

Repeat the last line to reopen the slot. The result remains 2 with reward 3. See [the retained data and ABI](API.md).

## Rebuild on Linux x86-64

Use Python 3.11+ and g++ with C++20. Use [the lock](toolchain.json) for exact versions and digests, including Linux, Win64 and template downloads. This records the actual compiler builds for comparison. Compatible compilers are permitted. Godot editor and header hashes and template contents are enforced. No godot-cpp or online account is involved. Keep the toolchain outside the checkout. The explicit download step contacts upstream only for the public inputs. For a disconnected machine replace `--download` with `--files /path/to/verified-downloads` containing the named zip, tpz and notices. No other step needs network access.

```sh
work=$(mktemp -d)
v=4.8
python3 runtime/prepare.py "$v" "$work/toolchain" --download
editor="$work/toolchain/Godot_v$v-stable_linux.x86_64"
timeout 70s env GODOT="$editor" python3 tools/probe_clock.py
timeout 285s python3 runtime/build.py "$work/build" --toolchain "$work/toolchain"
timeout 150s python3 -I tools/check_sessions.py --build "$work/build" --editor "$editor" --display
```

Omit `--display` on a headless host. The graphical measurement requires a 1920 × 1080 X11 viewport and checks rendered model samples. Use the generated project under build/project in the editor. A fresh bare runtime/client directory lacks the native library and the startup registration list. The builder creates both before the first import. Late registration during first scan caused SIGABRT in both tested editors. Do not copy the temporary editor state or absolute export presets to another machine.

To add Win64 on Linux, pass `--cross` to prepare, `--cross x86_64-w64-mingw32-g++` to build and optionally `--wine` to check_sessions. Wine uses a new prefix with a separate home and reports a different category of results. It does not validate native Windows. Use the entire Linux or Windows binary subdirectory alongside the Python sdk folder. Check [notices](../docs/DEPENDENCIES.md) before any distribution.

## Offline upgrade and rollback

Keep the previous source checkout and both native build directories from
`runtime/build.py`. Use trusted trees and binaries. The hash checks detect
changes relative to each local manifest. The manifests cannot establish
who built the files. Run this command from the new checkout on Linux.

~~~sh
timeout 90s python3 -IB tools/check_session_upgrade.py \
  --previous-tree "$prior_source" --previous-build "$prior_build" --build "$work/build"
~~~

The check uses temporary slots under a path with spaces and diacritics.
For each profile it exports the previous SDK's base and bonus fixtures,
leaves an event queued, restarts in the new application and delivers the
event once. It compares all save bytes to an uninterrupted control, then
opens the updated slot with the previous application and verifies both
generations again. The command reports the platform and file hashes.
It tests the SDK counter sample with the same save schema throughout.
Native Windows execution and campaign save compatibility need separate
evidence. The tool selects the native build for the current host.

## Resident detail preview

When the [measured fade sequence](../docs/NATIVE-LEVEL.md#bw-screen-fade-and-detailed-resident-mode) is present, the inspector plays the recorded opacity samples at one tenth of a second per sample. It uses no timing feedback from the renderer. The mode 7 label identifies a script request. Its original visual effect remains unverified. A scene that stops before its first opacity query shows a pending indication.

Run `session.x86_64 -- --detail-preview /absolute/report.json /absolute/base.gltf /absolute/high.gltf`. Use the Windows executable with absolute Windows paths on Win64. The report comes from the [BW 1.20 scene reader](../docs/NATIVE-LEVEL.md#bw-120-presentation-commands). Only the ordered detail commands and the final selections are consumed. Each handle receives its own model. Escape closes the preview. It fits up to eight handles in a row for inspection, independently of the camera or world positions.

Use the [SDK](../sdk/README.md) to validate both files before selection. Supply single, inline float32 POSITION triangle meshes, with more vertices in the high detail model. The client checks the layout, sizes and finite coordinates, ignores other scene attributes and uses no external resource resolver. Only the SDK checks the complete package and declared bounds. The inspector does not substitute original models or measure the original renderer.

Run `timeout 60s python3 -IB tools/check_detail.py "$work/build/Linux/chl-engine" "$work/build/Linux/session.x86_64" --editor "$editor" --project "$work/build/project"`. This uses two SDK-validated shapes. On a dedicated Linux Wayland test display add `--frame` to exercise actual pixel output at 960×540. The pixel test depends on the known geometry of these two shapes.

On a dedicated X11 or Xwayland display use `--frame --display-driver x11`.
The test checks the image, input integrity, process status and exit within
ten seconds per launch. An intermittent Wayland timeout on the virtual
display occurred after Godot reported a valid frame. A printed frame result
alone does not pass the test. Xwayland completed both editor and export runs.

## Script music preview

Use your own WAV to audition a BW 1.20 command report. Assign a track explicitly with `session.x86_64 -- --music-preview /absolute/report.json 54 /absolute/clip.wav` or the same arguments to `session.exe`. Choose 53 or 54 to match the request. The input must be a single RIFF PCM16 file, mono or stereo, 8000–96000 Hz, at most 16 MiB including the canonical 44-byte header. Extra chunks, compressed audio and archive loading are outside this importer. Nothing in the command report can select a file.

The client reads the ordered `presentation_commands` batch produced by the C++ scene reader. It checks the update order, track, widescreen transitions and final `music_request` before playing. An audition plays the clip once. It does not infer a wall-clock duration for an update. The node's `advance_to` method accepts repeated updates without starting playback twice and rejects backward time. This batch interface is separate from the SDK save and replay protocol.

Run `timeout 45s python3 -IB tools/check_music.py "$work/build/Linux/chl-engine" "$work/build/Linux/session.x86_64" --editor "$editor" --project "$work/build/project"`. This feeds an authored CHL program through the compiled reader, then checks the project and exported build with the Dummy audio driver. The test captures nonzero digital samples after start and 1024 quiet frames after stop. It rejects a wrong track, wrong profile, reordered or duplicate events, an incomplete verification batch and truncated audio. It provides no evidence of speaker output or original soundtrack timing.

## Positional sounds

Use an ordered BW 1.20 [sound command report](../docs/NATIVE-LEVEL.md#bw-positional-sounds-and-effect-references)
and one explicit PCM16 WAV binding for each distinct cue.

~~~sh
session.x86_64 -- --sound-preview "/absolute/report.json" 49 "/absolute/my sound.wav"
~~~

Append cue and file pairs as needed. The 1 MiB report contains up to
32 voices with updates 1–4096. Cue IDs 46 and 49–56 are accepted once
per binding. Files follow the music reader's PCM rules, up to 16 MiB per
file and 32 MiB of sample data in total. The client validates the full batch
before playback. The listener starts one unit behind the first source.
Audition spaces updates 100 ms apart. This does not establish the scene's
original timing, listener position, falloff, mix or samples.

The music test above also sends a positional batch from the C++ interpreter,
checks duplicate cues, multiple updates, digital output and nine rejected
inputs. Its Dummy driver advances commands without wall-clock spacing.

## Slot reader and optional desktop center

When building with a toolchain, both platform directories also receive a C++20 script reader. Rebuild older export directories before packaging. The allowlist checks the reader hash in build.json along with the kernel and export. Use `center.sh` on Linux or `center.cmd` on Windows with PySide6. [Slot format, recovery and limits](../docs/SLOTS.md). Direct terrain launchers remain available.

## Windows x64 native build

Windows 11 x64 was tested with CPython 3.12.10 and Zig 0.15.2. Use a fresh directory in PowerShell from the checkout. Place the Zig executable on PATH or specify its absolute path. Keep the editor and its console wrapper together. The Python environment for GUI checks used PySide6-Essentials 6.11.2 and Pillow 12.3.0. Activate it before starting center.cmd. Keep build dependencies outside the kit.

```powershell
$work = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))
py -3 runtime/prepare.py 4.8 "$work/toolchain" --download
$zig = (Get-Command zig.exe).Source
py -3 runtime/build.py "$work/build" --toolchain "$work/toolchain" --compiler $zig
python -IB tools/check_sessions.py --build "$work/build" --editor "$work/toolchain/Godot_v4.8-stable_win64.exe" --compiler $zig --display
```

For native transfer acceptance, take the ZIP and original state produced by the [creator guide](../sdk/README.md) from Linux to Windows under a path containing spaces and non-ASCII letters. Install into a new directory, export with the same profile and choices, repeat the same ID against a copy, and compare the entire state. Repeat in reverse with a Windows-created ZIP. Test keyboard and mouse controls and report any layout differences. No remote session, package upload or Windows results are assumed.

## Version changes and rollback

Select 4.8 for this SDK. Repeat with 4.7.2 in a different directory for rollback. Preserve old clients, notices, exported configurations, packages and slots. Only try updates on new copies. Switch back to the old binary directory and original slot if a comparison fails. [Native results](../evidence/sdk-native.json) cover original data in the editor, standalone core and exported client on both systems. Windows ran in a non-interactive session. See the [Godot release policy](https://docs.godotengine.org/en/stable/about/release_policy.html) and [4.8 archive](https://godotengine.org/download/archive/4.8-stable/).

## What the tests measure

`probe_clock.py` reproduces the supplied synthetic timing and glTF annex. `check_sessions.py` creates a two-module configuration and adds a third data package via ZIP. It changes step 2 to 8 and vertex height 1 to 2, then switches back. Both profiles carry independent configuration hashes. Query and replay use exact integer comparisons and full save equality, including pending events, ordered IDs and RNG. No interpolation or Godot node ID enters state.

For each measured profile, the standalone and graphical calls repeat the same replay query. Native times exclude process startup. Adapter times include the kernel, string conversion and dispatch. Frame times are wall intervals between post-draw callbacks with vsync disabled. The GPU and CPU rendering timers are Godot viewport measurements. The target for a slow frame is above 1000/60 ms. These figures describe one unlit triangle and a label, not a game workload. The RSS peak and Godot memory estimates have different scopes. An estimated VRAM counter does not measure total board allocation. Clock inputs at 24–144 fps are synthetic, not a physical display-rate study. Real suspension, input-to-photon timing and extended game performance are open.

## Prepare a private kit

Run the following on the host that built and verified the client. The second command needs the Windows target in build.json. The assembler selects a fixed file list and verifies client, kernel, extension and notice hashes. Refuse all third-party native binaries you did not explicitly approve. The data SDK works offline. A local ZIP with original terrain also requires Pillow with DDS/BC2 support. Fedora testing used 12.3.0.

~~~sh
python3 runtime/package.py "$work/build" Linux "$work/linux-kit"
python3 runtime/package.py "$work/build" Windows "$work/windows-kit"
(cd "$work/linux-kit" && sha256sum --check SHA256SUMS)
~~~

Run the shipped start.sh on Linux with the path to your private input archive. Use the same argument with start.cmd on Windows. The source checkout includes additional documentation and tests referenced by the runtime guides. Keep publication separate from building a personal kit.
