# Project guide

The public record starts with source 044. [Current evidence](PROGRESS.md) describes the two campaign boundaries and known limitations. See [getting started](START.md), [project rights](../RIGHTS.md) and [the contributor guide](../CONTRIBUTING.md).

The C++ interpreter in [engine](../engine) evaluates scripts through the native host. [The live runtime](../runtime/live.cpp) coordinates input, persistence and state. [The Godot client](../runtime/client) presents that state. [The SDK](../sdk) prepares and validates data. [Map authoring](../community) and [the original orchard demo](INSULA.md) have separate checks.

The historical source study, independent client and modding tools have separate acceptance criteria. Reports in this repository may reference earlier internal revisions. [The next milestones](NEXT-SESSION.md) describe what still needs to be demonstrated.
