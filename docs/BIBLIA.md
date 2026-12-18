# Project guide

Source 044 was cloned anonymously and built with the locked Godot 4.8 toolchain on Linux. All 87 packaged checksums matched. The Qt center checks covered both editions. The private hand preview check covered 26 tracks and 89 keys. The version string in local packages now follows the development version, with a regression against STATUS.json.

The first clean Godot export exposed a missing dependency of the launcher. The staged project now includes `free_hand.gd`. The offline packaging check examines the files used for a real export and resolves literal script, shader and scene references. Local editor presets and addons remain excluded.

The public record starts with source 044. [Current evidence](PROGRESS.md) describes the two campaign boundaries and known limitations. See [getting started](START.md), [project rights](../RIGHTS.md) and [the contributor guide](../CONTRIBUTING.md).

The C++ interpreter in [engine](../engine) evaluates scripts through the native host. [The live runtime](../runtime/live.cpp) coordinates input, persistence and state. [The Godot client](../runtime/client) presents that state. [The SDK](../sdk) prepares and validates data. [Map authoring](../community) and [the original orchard demo](INSULA.md) have separate checks.

The historical source study, independent client and modding tools have separate acceptance criteria. Reports in this repository may reference earlier internal revisions. [The next milestones](NEXT-SESSION.md) describe what still needs to be demonstrated.
