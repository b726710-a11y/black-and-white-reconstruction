# Build your first change

[Project overview](../README.md) · [Romanian guide](START-RO.md) · [Test matrix](PROGRESS.md)

Choose the smallest path that answers your question. The first three paths use authored fixtures. Only the last one needs local game data.

## 1. Run the SDK offline

From a clean checkout on Linux, use Git, Python 3.11+ and g++ with C++20.

```sh
git clone https://github.com/b726710-a11y/black-and-white-reconstruction.git
cd black-and-white-reconstruction
python3 tools/first_run.py
```

The example builds the SDK kernel, exports a base and bonus package, and submits the same action ID in two separate processes. The first process changes the slot. The second must leave its bytes unchanged.

```text
Counter 2   /   Reward 3   /   Replay unchanged
State SHA-256 50ead9a0670335fc88ed9ab09da25f28d2eb6bba8b690f7d681897e5d835e341
```

If your compiler has a different name, try `python3 tools/first_run.py --compiler g++-14`. To inspect the two packages, start in [sdk/fixtures](../sdk/fixtures). Inspect the [event and replay code](../sdk/session.py) to see how the second invocation is recognized.

## 2. Make a change

Create a temporary base package, add a reward rule and inspect the resolved settings. Try changing the reward to 4 in another fresh directory.

```sh
work=$(mktemp -d)
python3 -m sdk create --id org.example.counter --author Alex --license LicenseRef-Unassigned --step 8 --height 2 -o "$work/base"
python3 -m sdk create --id org.example.bonus --patch org.example.counter --reward 3 --author Alex --license LicenseRef-Unassigned -o "$work/bonus"
python3 -m sdk preview --profile bw120 "$work/bonus" "$work/base"
```

The preview includes step 8 and an amount of 3 for the counter change. The license marker is a placeholder for a local experiment. See [SDK authoring](../sdk/README.md) for manifests, permissions, exports and installation.

## 3. Run a focused check

```sh
python3 -m unittest discover -s tests -p test_sdk_packages.py -v
python3 -m unittest discover -s tests -p test_ci_offset_loop.py -v
python3 -IB tools/progress.py check
```

The first command exercises package validation and export. The second uses g++ to check a synthetic Creature Isle control. The last reconciles evidence with the status ledger. Use the [contribution guide](../CONTRIBUTING.md) for the full test environment.

## 4. Build the client and import your own data

Target Linux x86-64. The [build guide](../runtime/README.md#rebuild-on-linux-x86-64) covers the locked Godot toolchain and Win64 cross-build. Set up Python with the Qt and image dependencies in [CONTRIBUTING.md](../CONTRIBUTING.md). Use a clean Git checkout for a revision-labelled kit. Each destination must be new.

```sh
work=$(mktemp -d)
python3 runtime/prepare.py 4.8 "$work/toolchain" --download
python3 runtime/build.py "$work/build" --toolchain "$work/toolchain"
python3 runtime/package.py "$work/build" Linux "$work/kit"
(cd "$work/kit" && sha256sum --check --quiet SHA256SUMS)
"$work/kit/center.sh" --native
```

The prepare step downloads public tools. See [runtime/toolchain.json](../runtime/toolchain.json) for files and hashes. Reuse an existing verified toolchain by passing its path to the build command. The target directory includes the native library and Godot registration files.

The current launcher uses Romanian labels. **Ctrl+4** opens **Sesiune nativă**. Use **Lume nouă…** to create a new world outside the game installation and your existing saves. Choose **Ediție** for the game, **Jucător** for the player, and **Pornește sesiunea** to begin. **F5** saves and **F9** reloads. Preserve a separate backup before migrating anything. See [the full local guide](SESIUNE-NATIVA.md) for supported inputs.

A supported copy is necessary but may be insufficient for calibrated routes. Some checks need measurements or an exit save collected privately. Unsupported inputs stop with a diagnostic. Report the edition, action and first error with identifying details removed.

The independent client does not require the original executable to run its simulation. Historical comparison launchers and Wine tools in this tree are separate optional research paths.
