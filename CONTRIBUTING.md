# Contribute to the reconstruction

We welcome reproducible observations, testing, English and Romanian documentation, and small proposals for the C++ runtime, Godot client and offline tools. Read [rights and scope](RIGHTS.md) and [community guidelines](CODE_OF_CONDUCT.md) first.

## Start with one question

1. Check [open tasks](https://github.com/b726710-a11y/black-and-white-reconstruction/issues) and comment on the one you want to take. Include the edition, your platform and a sentence about the result you expect. Ask for help if a prerequisite is unclear.
2. Run [the first example](docs/START.md). A game installation is optional for the public tests. Work on a separate branch and keep your game installation, output and saves outside the checkout.
3. Choose the smallest case that demonstrates the difference. Use your own synthetic inputs and public interfaces. Keep an existing happy path alongside a failing case. For a state change, test a restart, a previous generation, an interrupted save and a migration that must fail.
4. Send a focused pull request with your expected result, the actual result, the checks you ran and anything still unverified. Separate new observation from interpretation. For code, art or data, identify its origin and applicable permissions.

A clear report is useful without a patch. **Never upload original game files, commercial imagery, saves, memory dumps, product keys, proprietary SDKs or private logs.** Use a short description or a tiny example you authored.

## Good starting points

| Area | Read | Small check from the repository root |
| --- | --- | --- |
| Rules and packages | [SDK](sdk/README.md) | `python3 tools/first_run.py` |
| Hand importer | [Local import](sdk/play_free_hand.py) | `python3 -m unittest discover -s tests -p test_play_free_hand.py` |
| Creature Isle object placement | [Offset loop](engine/ci_offset_loop.hpp) | `python3 -m unittest discover -s tests -p test_ci_offset_loop.py` |
| Keyboard and launcher | [Qt center](sdk/center.py) | `QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -p test_center.py` |
| Map recipes | [Map workshop](community/README.md) | `python3 -m unittest mods.test_core` |
| Status and evidence | [Progress](docs/PROGRESS.md) | `python3 -IB tools/progress.py check` |

## Linux checks

Use Python 3.11+, g++ with C++20, CMake, Make, GNU binutils, desktop-file-utils and the Qt platform libraries. The commands below assume a Linux shell and a Python installation with virtual environments. Only dependency setup needs internet access.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install PySide6-Essentials==6.8.3 Pillow numpy
python3 -Es -c "from PIL import Image; import numpy, PySide6"
QT_QPA_PLATFORM=offscreen timeout 348s python3 tools/anti_regression.py
```

The runner uses a temporary home. The import dialog runs an isolated interpreter, so install image libraries in that interpreter's environment. CI also runs optional authored PE fixtures with [separate requirements](tools/pe-requirements.txt). See [the workflow](.github/workflows/linux.yml) for Linux packages.

For client changes use the [build and export checks](runtime/README.md). For UI changes include keyboard, pointer, return paths, cancellation and a small window. For a new mod setting, include validation, a visible result and recovery of the previous configuration.

## Before opening a pull request

- Check `git diff --check` and every staged path. Leave generated game content and local identifiers outside Git.
- Update the closest user guide and a focused regression. Preserve the separation between BW 1.20 and Creature Isle.
- Label evidence as synthetic, local data, native, Wine or untested. Explicitly record the first unsupported action.
- Keep external code and assets separate. Link to the public source revision you studied and explain the behavior in your own words.

Use [a private security report](SECURITY.md) for a sensitive issue.
