[![Black & White and Creature Isle • Community Reconstruction • C++20, Godot and mod SDK](site/cover.png)](https://b726710-a11y.github.io/black-and-white-reconstruction/)

# Black & White and Creature Isle · Reconstruction

[![Linux regression](https://github.com/b726710-a11y/black-and-white-reconstruction/actions/workflows/linux.yml/badge.svg)](https://github.com/b726710-a11y/black-and-white-reconstruction/actions/workflows/linux.yml)
[**Project site**](https://b726710-a11y.github.io/black-and-white-reconstruction/) · [**Română**](https://b726710-a11y.github.io/black-and-white-reconstruction/ro.html) · [**First tasks**](https://github.com/b726710-a11y/black-and-white-reconstruction/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22) · [**Build guide**](docs/START.md) · [**Evidence**](docs/PROGRESS.md)

**Help us get one island working from the opening scene to the final objective.** We're building an independent C++20 simulation, a Godot client and an offline SDK for creators. Our long-term goals are readable game logic, faithful play on modern PCs and tools that let other people change the world.

**Source milestone 044.** Both campaigns are incomplete. This repository includes code, original examples and tests. Game data, commercial executables and player saves stay on their owners' computers. You can try the example below without owning either game.

## Your first working change

Run this in a Linux shell with Git, Python 3.11+ and g++ with C++20.

```sh
git clone https://github.com/b726710-a11y/black-and-white-reconstruction.git
cd black-and-white-reconstruction
python3 tools/first_run.py
```

Look for **Counter 2 / Reward 3 / Replay unchanged**. This command builds the [kernel](runtime/kernel.cpp), loads an original [base package](sdk/fixtures/base) and a [bonus rule](sdk/fixtures/bonus), then opens the save in a second process. The second delivery of the same event must leave every byte intact. All generated files go in a temporary directory.

Try [building a rule of your own](sdk/README.md) or [running the full client with your local data](docs/START.md). For Romanian instructions, see [Primii pași](docs/START-RO.md).

## What works today

| Area | Observed on supported inputs | Still open |
| --- | --- | --- |
| Black & White 1.20 | Camera flight, swim, film, twelve spoken lines, scripted hand and return to shore | The welcome group stops before its first random placement. Free hand control, simulation and missions need work. |
| Creature Isle | Towns, a building site, three actors with orders and two inspectable lantern markers on a measured route | Foundation and timing data are required for that route. The next handler and the rest of the island are unfinished. |
| Persistence | Save, reload, previous generation and specific migrations in the opening scenes | Complete world and creature persistence across lands |
| Modding | Package rules, terrain changes, a beacon and collection objective, and twelve authored Skirmish recipes | General mission logic and broader compatibility |
| Platforms | Linux source checks for 044. Earlier Win64 exports ran through Wine. | Native Windows sessions and human playthroughs |

Read [the evidence and limitations](docs/PROGRESS.md) before comparing results. No percentage of historical binary matching or campaign completion is claimed.

## Pick a task

| If you enjoy… | Start here | Bring |
| --- | --- | --- |
| Explaining a complicated menu | [Write the English launcher walkthrough](https://github.com/b726710-a11y/black-and-white-reconstruction/issues/1) | English and a little Romanian |
| Testing on your own PC | [Try the first run on Windows](https://github.com/b726710-a11y/black-and-white-reconstruction/issues/2) | Windows and a C++20 compiler |
| Accessible interfaces | [Test keyboard focus when switching games](https://github.com/b726710-a11y/black-and-white-reconstruction/issues/3) | Python and Qt |
| Designing mod rules | [Show how a rule survives a restart](https://github.com/b726710-a11y/black-and-white-reconstruction/issues/4) | Python and the SDK |
| Understanding game logic | [Test two new lantern positions](https://github.com/b726710-a11y/black-and-white-reconstruction/issues/5) | C++20 and synthetic inputs |

[All issues](https://github.com/b726710-a11y/black-and-white-reconstruction/issues) · [How to contribute](CONTRIBUTING.md) · [Report a mismatch](https://github.com/b726710-a11y/black-and-white-reconstruction/issues/new/choose) · [Community guidelines](CODE_OF_CONDUCT.md)

## A world anyone can test

[![Insula izvoarelor, the project's original orchard demo, with six plots on an island](docs/insula.png)](docs/INSULA.md)

*Insula izvoarelor* is our separate orchard demo. Four [authored challenges](examples/insula) give us a small world for comparing simulation timing and testing save recovery without any commercial assets. The image shows that demo. The campaign work is documented separately.

## Explore the source

| Path | Good first question |
| --- | --- |
| [engine/](engine) | How does the script interpreter pause and resume a task? |
| [runtime/live.cpp](runtime/live.cpp) and [runtime/API.md](runtime/API.md) | How are commands, saves and state hashes connected? |
| [runtime/client/](runtime/client) | How does Godot turn a simulation snapshot into a scene? |
| [sdk/](sdk) | How do creators validate, package and load a change? |
| [mods/](mods) and [community/](community) | How can I edit an original Skirmish recipe? |
| [tests/](tests) and [tools/](tools) | How do we check behavior with small generated inputs? |

## Scope and credits

This independent preservation project has no affiliation with the original studios or publishers. We acknowledge [OpenBlack](https://github.com/openblack/openblack), [bw1-decomp](https://github.com/openblack/bw1-decomp) and [Daniels118](https://github.com/Daniels118) in the [research and dependency notes](docs/DEPENDENCIES.md). The public history starts at this reviewed source snapshot. Earlier revision IDs in reports identify development checkpoints.

Please read [rights and contributions](RIGHTS.md) before proposing code or reusing material. Keep commercial files and private diagnostics out of the repository, issues and pull requests.
