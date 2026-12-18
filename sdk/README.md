# Offline creator SDK · API 1

## Source 044

Run `python3 tools/first_run.py` from the repository root to exercise the kernel with two original fixtures. For the standalone gesture preview, the installed Linux or Windows kit accepts `python3 -m sdk.play_free_hand --preview /path/to/Data`. Only the supported neutral hand is recognized. See [getting started](../docs/START.md) and [the local guide](../docs/SESIUNE-NATIVA.md).

## Intro hand in 043

In **Lume nouă…** enable the camera, all 12 speech lines, animated models, the film, its music and post-movie effect. Select **Mâna din introducere**. For command-line use add `--bw-intro-hand /path/to/Data/Misc` to the effect import. This reads the local model and both clips. A new prepared world contains a 309,384-byte intro.bwhand. Reimporting a prepared world preserves it when applying a terrain mod. Keep this file and the source material private.

## Preparing a world in 042

Open the native tab with **Ctrl+4**, then select **Lume nouă…**. The installation mode can generate temporary reference inputs from the local data, or validate a supplied reference archive. Select a separate empty destination and a closed CI reference save. The optional calibration folder contains ci.opening.tsv and ci.strength.tsv. Local media stay outside the kit.

For the command line add `--bw-intro-effect /path/to/Data/Textures --bw-intro-sounds /path/to/Audio` to the film import. The effect uses three selected texture cells. The two mono cues have identifiers 101 and 152. Import a terrain edit into a fresh destination to retain these optional resources.

## Local media and building geometry in 041

Start from an existing prepared world with the camera and speech through 4419. Use a new destination. Keep the same timing and detail switches as the input. For the measured two-edition world use the following command.

~~~sh
python3 -BEs -m sdk.play REFERENCE.zip WORLD NEW_WORLD --bw-camera --ci-display --near --bw-intro GAME/Data/INTRO.bik --bw-intro-music GAME/Audio --ffmpeg /usr/bin/ffmpeg --ci-foundation GAME/CreatureIsle/Data
~~~

Each option uses local files. The music option needs the movie. The tested converter uses FFmpeg 8.1.4 with libtheora. Only the verified input and output variants are accepted. A different encoder build may produce a different digest and be refused. Video, music and geometry are preserved when preparing a terrain mod from this world. Keep these files outside mods and release archives. Changes to the media or geometry require a separate world and slot for the affected edition.

## Intro villagers

Use `python3 -BEs -m sdk.play_residents DATA_MISC_INTRO NEW_WORLD/residents` with a local copy of BW 1.20, or pass `--bw-residents DATA_MISC_INTRO` during world preparation. See [the import guide](../docs/IMPORT-SATENI.md). Roles 49, 53 and 52 are specific to this scene. The importer validates all three inputs before publishing the directory. Terrain reimport carries the display layer over. These files do not affect the save slot. Keep them out of shared mods.

Add `--bw-clips PATH_TO_AllAnims.anm` to either import command to create residents/intro.bwanm from the same local game. BWANM1 stores 31 clips with 22 joints per frame. The 12, 15 and 17 clip packs remain readable. A terrain reimport checks and carries the optional clip file forward. The model-only route remains available. Keep both layers private.

## Shore dialogue in 040

For both commands under “Optional BW speech in 036”, replace the single speech option with any prefix of this sequence. Keep the camera option on world preparation. Use fresh destinations for both imports.

~~~sh
--speech-4414 --speech-4413 --speech-4417 --speech-4415 --speech-4416 --speech-4418 --speech-4419 --speech-4420 --speech-4421 --speech-4422
~~~

The two initial lines and all ten options give twelve local bindings. The current opening requests nine. The extra channel carries samples 59 and 62. The prepared world keeps its audio set when applying an edited map. The original files stay outside shared packages.

## Private audio and display inputs

In an extracted kit, `python3 -B -m sdk.play_audio AUDIO_DIR INPUT_DIR/audio --ffmpeg ABSOLUTE_DECODER` reads only verified local Script and Villagers SAD layouts. Omitting the optional decoder imports three PCM effects. The speech sample is decoded from MPEG Layer II and clipped to the declared frame count. Audio, decoder binaries and the original banks remain outside this package.

Use `--ci-display` to prepare a new world with frame input. The HelpSystemInfo reader validates the neighboring tables in a copy named ci.info.dat and stores only an integer duration. An imported ci.opening.tsv still supplies two conditional draws. This display mode and the fixed `--ci-timing` table are mutually exclusive. Preparing a terrain edit from an existing world carries these settings and the four local audio bindings over to the temporary copy.

## Players and altitude layers

The fourth tab of the center exports a terrain ZIP using the same `packages.create_terrain` and `packages.pack` functions as other authors. An optional `profile` limits a new layer to one edition. The default still supports both. The client shows the lower grid corner of the focused entity. A 2 by 2 positive footprint replaces the four corner altitudes of that cell. Reimport preserves optional display materials and CI timing from a prepared world.

Use `python3 -B -m sdk.play_client WORLD --player NAME` in a kit. Omit the name to retain the original save folder or use `--saves DIRECTORY` for an explicitly selected folder. Player names are NFC normalized and case sensitive. Their UTF-8 bytes are hex encoded under the local players folder. They do not enter the game data digest.

## Simultaneous BW voices in 037

Use another empty input copy and another world destination. Keep the same input archive. Append both `--speech-4414 --speech-4413` to **both** commands in the 036 section below. The added voice uses sample 59 and requires sample 60 as well as the earlier pair. Reimport of a prepared world preserves exactly its selected voice set, including when a terrain layer is active.

To offer prepared variants in Center, use one option per folder. This takes no files from neighboring folders. The selected folder stays in the normal world path field. The initial folder determines which BW saves open by default.

~~~sh
./center.sh --native --world "$TWO" --archive "$REFERENCE" --bw-variant "$TWO" --bw-variant "$THREE" --bw-variant "$FOUR"
~~~

## Optional BW speech in 036

To prepare a second world, use a fresh copy of the private inputs. Point AUDIO at your local BW 1.20 Audio directory. NEW_INPUTS should contain the original verified terrain and script inputs, with no audio directory yet.

~~~sh
python3 -B -m sdk.play_audio "$AUDIO" "$NEW_INPUTS/audio" --ffmpeg /usr/bin/ffmpeg --speech-4414
python3 -B -m sdk.play "$REFERENCE" "$NEW_INPUTS" "$NEW_WORLD" --near --bw-camera --speech-4414 --ci-display
~~~

The optional import requires the two preceding speech samples and a verified local decoder path. Omit the option for the original pair. A world prepared with all three lines preserves them when applying a terrain mod with the camera enabled. Keep the two folders separate. The BW save identity includes the decoded audio.

## Place a persistent beacon in BW 035

This author object works with or without altitude edits. It can count toward a collection objective. On a clean path run

~~~sh
python3 -B -m sdk create-terrain --id local.map.beacon --author Ana --license LicenseRef-Unassigned --profile bw120 --beacon x2490_z2220 --collect 2 -o Beacon
python3 -B -m sdk pack Beacon -o Beacon.zip
python3 -B -m sdk validate Beacon.zip
~~~

Select the ZIP under native play. Press B after the first pause and click the crystal. Click a distinct gold target and save. Load with the same player and ZIP. Confirm the light remains on, the two marks return and repeat clicks leave the count unchanged. Return to the base map by deselecting the ZIP.

The single API 1 change is `{"op":"add","id":"sample.beacon","fields":{"coord":"x2490_z2220"}}`. Only the BW profile is supported. A dependent patch can move this object or disable it. Resolve competing positions with `--choose sample.beacon.coord=PACKAGE`. The point must exist and be dry on the final terrain. The SDK and C++ check this separately. The session importer uses `resolve_session` to obtain the height changes, collection rule and optional coordinate together. Old adapters reject a beacon to avoid dropping it.

## A collection objective on Land 1

The optional API 1 object `sample.objective` is available in kit 034. Only a package limited to `["bw120"]` may supply it. The resolved layer must also contain active `sample.terrain` or, from 035 onwards, `sample.beacon`. Existing ZIPs require no changes. Older kits reject the new object. In a new folder, create a layer and pack it with the same SDK used by the local editor.

~~~sh
python3 -B -m sdk create-terrain --id local.map.two --author Ana --license LicenseRef-Unassigned --profile bw120 --set x2490_z2220=43 --set x2500_z2220=43 --set x2490_z2230=43 --set x2500_z2230=43 --collect 2 -o Two
python3 -B -m sdk pack Two -o Two.zip
python3 -B -m sdk validate Two.zip
~~~

Use `Two.zip` in the native play tab with a local archive. Click an eligible gold marker, save and reopen the same layer. Click it again, then visit the next one with Tab and click. The persistent mark counts once per distinct ID. The rule stops counting at two. Other script events still receive the player's input. Save once more for a completed objective.

The public field is `{"op":"add","id":"sample.objective","fields":{"collect":2}}`. Use integers 1 through 3. In a standalone layer, zero in the editor or CLI omits the object. A dependent layer can patch an existing objective, resolve conflicts using `--choose sample.objective.collect=PACKAGE` or remove it with `{"op":"disable","id":"sample.objective"}`. Omitting the field from a patch leaves the underlying objective intact. The SDK rejects this object for CI, the terrain viewer and the counter runtime. The author declaration in this example grants no distribution rights.

## Play inputs

`python3 -B -m sdk.play REFERENCE.zip INPUT_DIR WORLD --profile bw120 --mod LAYER.zip` builds a **new** private directory. Omit the mod for a baseline. The same resolved corner heights are used for both LND queries in C++ and the indexed Godot surface. Use `--choose OBJECT.FIELD=PACKAGE` for conflicting providers. The selected edition alone receives the edits. The slot directory keeps one journal per edition, entry and simulation input digest so restoring the baseline reopens its previous progress.

The optional `--near` switch needs NumPy and Pillow. It bakes the local RGB555 base materials and writes a per-edition SHA-256 sidecar over the terrain, indexed surface and PNG. The client checks the sidecar and the exact PNG it decodes. Appearance does not change the simulation slot. Dynamic lighting, shadows and animation are still incomplete.

See [local inputs and controls](../docs/SESIUNE-NATIVA.md). The optional `--ci-timing` flag imports external calibration data for a separate experiment. It does not initialize an autonomous world clock.

## SDK samples

When saving the sample counter, the CLI checks the response size, checksum and counters. It reopens the returned state in a fresh kernel process and requires an identical result with no new commands. A failed check leaves both the current file and its previous version intact.

Use the SDK to author an independent counter, import an original triangle mesh, and change a rule without rebuilding the client. The two selectable profiles, `bw120` and `ci`, run the same synthetic acceptance inputs. Their results describe SDK behavior only. Game assets, commercial executables and accounts are unnecessary.

## First project

For private recovery from an existing test profile, use the separate [profile and slot commands](../docs/SLOTS.md). They have no role in running original SDK projects.

Run Python 3.10+ in the directory containing `sdk/`. The command line uses the standard library. The optional graphical editor uses PySide6 Essentials. Work outside your installation and saves. Each output must have an existing parent and a fresh name.

These commands use a Linux shell. On Windows use `py -3 -m sdk` and a fresh directory, for example `$work = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))` in PowerShell. Use one line per command.

```sh
work=$(mktemp -d)
python3 -m sdk create --id org.example.counter --author Ana --license LicenseRef-Unassigned --step 8 --height 2 -o "$work/În lucru"
python3 -m sdk validate "$work/În lucru"
python3 -m sdk pack "$work/În lucru" -o "$work/Contor.zip"
python3 -m sdk install "$work/Contor.zip" -o "$work/Instalat"
python3 -m sdk create --id org.example.bonus --patch org.example.counter --reward 3 --author Ana --license LicenseRef-Unassigned -o "$work/Bonus"
python3 -m sdk preview --profile bw120 "$work/Bonus" "$work/Instalat"
python3 -m sdk export --profile bw120 -o "$work/Runtime" "$work/Instalat" "$work/Bonus"
```

The preview shows step 8, the rule `counter.changed` and amount 3. Replace `--height 2` with `--model "/path/to/your shape.gltf"` to use your own supported geometry. `LicenseRef-Unassigned` is a local placeholder. Declare rights you can grant before distributing a package. The SDK makes no ownership determination.

Export creates `runtime.json`, `runtime.plan`, `model.gltf` and any explicitly selected media. Restart the exported client with the new runtime directory. With the client executable set in `CLIENT`, these commands exercise a single stable ID twice.

```sh
printf 'commands\nfirst add\nfirst add\n' > "$work/commands.txt"
"$CLIENT" -- --session "$work/Runtime" "$work/commands.txt"
```

Look for counter 8 and reward 3. The second identical command must leave them unchanged. For the other profile, export with `--profile ci` to another new directory. A counter and a triangle establish only this integration point.

### Save and resume on a copy

Set `CORE` to your trusted kernel executable. The separate `sdk.session` command runs a transaction and checks the returned state before writing a slot. Supply `--client "$CLIENT"` as well to require agreement with the exported application. Use a fresh slot per configuration.

```sh
python3 -m sdk.session --core "$CORE" --runtime "$work/Runtime" --slot "$work/First.state" --command "first add"
python3 -m sdk.session --core "$CORE" --runtime "$work/Runtime" --slot "$work/First.state" --command "first add"
python3 -m sdk duplicate "$work/Bonus" --version 2.0.0 --state-version 2 -o "$work/Bonus v2"
python3 -m sdk export --profile bw120 -o "$work/Runtime v2" "$work/Instalat" "$work/Bonus v2"
python3 -m sdk.session --core "$CORE" --runtime "$work/Runtime v2" --copy-from "$work/First.state" --slot "$work/Second.state" --command "second add"
```

The repeat returns the same state and `updated=false`. The new slot should contain counter 16 and reward 6. This narrow migration preserves a rule's stored values across version 1.0.0 and state 1 to version 2.0.0 and state 2. Keep the profile, model, applied rules, module identities and order fixed. To roll back, load `First.state` with the first runtime. Other transitions need their own verified converters.

### Graphical workflow

Run `python3 -m sdk editor`. Choose **New package**, enter a dotted ID and author, set **Counter step** and **Triangle height**, then **Save to new folder**. **Browse** imports a self-contained glTF instead of generating geometry. For a rule extension, start another package, select the first ID in **Patch provider** and set **Reward amount**. Leave step and height at their defaults to change only the rule.

**Open folder** and **Open ZIP** add packages to the list. Select one to populate the editing form. **Save to new folder** duplicates it with the edited values and unchecks the older copy. **Validate**, **Pack ZIP** and **Install copy** use that selection. Check the packages you want to run, then use **Preview and export**. Choose a profile, select an object in **Inspector** and press **Preview** to see its origin, source locations, applied fields, skipped alternatives and final values. **All objects** also shows dependencies. Use **Export runtime** to stage the chosen set. Use the command line for importing optional images, sound or translations.

### Combine, resolve and reverse

A fresh extension can touch just one field. Distinct fields combine. The following preview intentionally reports both sources of a collision.

```sh
python3 -m sdk create --id org.example.a --patch org.example.counter --step 5 --author Ana --license LicenseRef-Unassigned -o "$work/A"
python3 -m sdk create --id org.example.b --patch org.example.counter --step 9 --author Ana --license LicenseRef-Unassigned -o "$work/B"
python3 -m sdk preview --profile ci "$work/A" "$work/Instalat" "$work/B"
```

Choose one source without changing either package. Replace `org.example.a` with `org.example.b` to switch back and forth.

```sh
python3 -m sdk preview --profile ci --choose sample.counter.step=org.example.a --inspect sample.counter "$work/A" "$work/Instalat" "$work/B"
python3 -m sdk export --profile ci --choose sample.counter.step=org.example.b -o "$work/Selected" "$work/B" "$work/A" "$work/Instalat"
```

Repeat `--choose` for independent conflicts. In the editor use comma-separated choices. Unused, repeated and invalid choices fail. Incompatible writes to a field require a choice even when one package depends on the other. Resource equality includes the bytes and relative name. Whole-object `replace` and `disable` exclude competing replacements or field patches. Choose `'sample.reward.*=org.example.replacement'` or `'sample.reward.*=@patches'` for the combined patch set when present. Duplicate object providers fail and require selecting just one provider.

### Update, disable and restore

```sh
python3 -m sdk duplicate "$work/Instalat" --version 1.1.0 --step 12 -o "$work/Candidate"
python3 -m sdk preview --profile bw120 "$work/Candidate" "$work/Bonus"
python3 -m sdk export --profile bw120 -o "$work/Updated" "$work/Candidate" "$work/Bonus"
python3 -m sdk export --profile bw120 -o "$work/Without bonus" "$work/Candidate"
```

Activate one version per ID. Omit an extension to disable it, keep its ZIP, and preserve the original runtime and saves. To restore, reuse the old directory or export the same package bytes with the same profile and choices. Packing a directory again preserves its package fingerprint. Editing whitespace inside a file changes that fingerprint. Save the original ZIP when transferring between machines to preserve line endings.

Package `version` and persistent `state_version` are independent. `duplicate --state-version 2` changes a declaration only. A compatible save migration requires a verified converter. Keep the prior configuration and work on a copy if a client offers a migration. This package tool never opens or changes player saves. No hot reload is currently supported. Restart the application for every exported change.

## Package format

Each package is a directory or a ZIP with UTF-8 `manifest.json` at its root. Only declared resources are allowed. Keep paths relative and use `/`. The two original examples are [base](fixtures/base/manifest.json) and [bonus](fixtures/bonus/manifest.json). Both are generated through the same public `create` operation. The tests compare all generated bytes to these fixtures.

Associate [the manifest schema](schema/manifest.schema.json) and [messages schema](schema/translations.schema.json) in a JSON editor for local completion. Keep schema settings outside the package. Run `validate` for byte, filesystem, reference and geometry checks. Syntax errors identify line and column. Semantic errors identify the file and a JSON pointer or failed resource. A failed CLI operation exits with code 2 and a diagnostic on stderr. A successful operation returns JSON on stdout.

| Field | Contract |
| --- | --- |
| `id` | Stable lowercase ASCII dotted ID, up to 96 characters. Each segment starts with a letter and continues with letters, digits or hyphens. |
| `version` | Stable semantic version `MAJOR.MINOR.PATCH` with 1 to 9 digits per component and no leading zeros except zero itself. Pre-release labels and build metadata are unsupported. |
| `api`, `state_version` | Integer 1 for the data API. State version is a separate integer from 1 to 2147483647. |
| `profiles` | Nonempty unique subset of `bw120` and `ci`. |
| `author`, `license` | Human-readable strings of 1 to 128 printable characters. Keep third-party rights separate. |
| `permissions` | Empty array. Data gets no host services, filesystem calls or executable entry points. |
| `dependencies` | Up to 32 entries with `id`, `version` and optional Boolean `optional`, default false. |
| `changes` | One operation per object in a package. Each has `id`, `op` and, except for `disable`, nonempty `fields`. |

A dependency accepts an exact stable version or a caret range. `^1.2.3` accepts releases from 1.2.3 below 2.0.0. `^0.2.3` stops before 0.3.0 and `^0.0.3` accepts only 0.0.3. An absent optional dependency appears as unresolved. When present it must match. Select all packages explicitly. The resolver starts at consumers in ascending ID order and visits dependencies in ascending ID order before applying the consumer. It checks every remaining component for cycles. A failure includes the dependency path. Discovery order carries no priority.

Use `add` for one complete provider. A `patch` changes specified fields only, `replace` provides the entire new object and `disable` removes the object. All three require a dependency path to its provider. The preview retains disabled objects in `trace`. The terrain adapter uses its own package set. Counter runtime export requires an enabled `sample.counter`. Additional object types require a versioned host implementation.

| Object | Supported fields |
| --- | --- |
| `sample.counter` | Integer `step` from 1 through 1000 and a relative `model` path. |
| `sample.reward` | Fixed public event `counter.changed` and integer `amount` from 1 through 100. The native kernel applies the reward for each effective counter change. |
| `sample.terrain` | Absolute coordinate fields such as `x160_z320` and height bytes 0 through 255. See [terrain layers](../docs/TERRAIN.md) for `create-terrain` and the dedicated viewer. |
| `sample.media` | One or more of `image`, `audio` and `translations`. These are validated and staged only. Playback and translated UI remain open. |

The creator can import optional resources with `create --image icon.png --audio note.wav --translations ro.json` alongside the required creation options.

| Resource | Accepted subset |
| --- | --- |
| `.gltf` | glTF 2.0 with one scene, node, mesh, TRIANGLES primitive and tightly packed, unindexed float32 VEC3 POSITION accessor. One inline `data:application/octet-stream;base64,` buffer and one view, zero offsets. Require 3 to 65535 vertices in triples and finite coordinates within ±1000000. Bounds must match vertices within relative tolerance 0.000001 or absolute tolerance 0.0000001. External references, GLB, materials, transforms, textures and animations are unsupported. |
| `.png` | Non-interlaced RGB or RGBA 8-bit, up to 1024 × 1024, with only IHDR, IDAT and IEND chunks. The validator checks CRC, decompressed size and row filter IDs. |
| `.wav` | Canonical 44-byte header followed by integral frames of little-endian PCM16 mono or stereo at 8000 to 96000 Hz. |
| `.json` messages | UTF-8 up to 64 KiB, locale such as `ro-RO`, 1 to 256 dotted message IDs, each with a single printable plain string up to 512 characters. Example `{"locale":"ro","messages":{"sample.title":"Contor"}}`. |

## API, limits and verification

The public calls in `sdk.packages` mirror the CLI. `validate(source)` returns the manifest. `create(dest, package_id, author=..., license=..., ...)`, `duplicate(source, dest, ...)`, `pack(source, dest)` and `install(source, dest)` return an inventory record. `resolve(paths, profile, choices=None)` returns the active inventory, objects, field ownership, dependency plan, choices and history as JSON-compatible values. `export_runtime(paths, profile, dest, choices=None)` also writes the selected files to a new directory. It rewrites active references to the exported relative names and keeps the original names in the trace. Invalid data raises `PackageError`, a `ValueError` subclass. Output errors can raise `OSError`.

Each inventory record contains `id`, `version`, `state_version` and `sha256`. For each file in case-sensitive path order, hash the big-endian unsigned 32-bit UTF-8 path length and content length, followed by path bytes and raw contents. Use a single SHA-256 stream. ZIP metadata is excluded. The configuration SHA-256 covers `api`, `profile`, ordered `packages` and `choices` serialized with sorted keys and compact JSON. This detects changes and does not authenticate authors.

Input limits bound work before publication. Each package allows 32 entries, 4 MiB uncompressed and a 64 KiB manifest. The compressed archive may include up to 64 KiB extra for ZIP metadata. A set accepts 32 packages and 16 MiB total uncompressed. Ordinary stored or deflated ZIP members are supported. Encrypted members, links, hidden names, Windows device names, ambiguous case, duplicate JSON keys and unknown files fail. Paths use normalized NFC, at most six components, 180 characters total and 200 UTF-8 bytes per component. Use a stable working directory while reading a package. The loader snapshots bytes and writes only validated files to new paths. It provides no process sandbox. Keep native extensions separately installed and explicitly trusted. Lua and arbitrary package scripts remain outside API 1.

The [native ABI](../runtime/sdk.h) exposes one versioned exchange for trusted compiled hosts. The SDK data path uses [the adapter](bridge.py) to construct an ASCII plan. For an independent check from the repository root run the following command.

```sh
timeout 35s python3 -m unittest discover -s tests -p 'test_sdk_packages*.py' -v
```

The suite includes a clean CLI copy with Python site packages disabled, discovery permutations, conflicting edits, ZIP round trips, interrupted publication, concurrent installs and optional offscreen editor controls. These automated checks leave native Windows transfer, real first-time participants and the proposed 15-minute target unverified. Keep those results separate from game compatibility and fidelity.

## Read stored marker coordinates

Use the bundled C++ reader for a read-only query on your own data. A text file has one nonzero unsigned 32-bit ID and one finite X coordinate per line, separated by a single tab. The reader accepts LF and CRLF, decimal points and scientific notation. It rejects duplicate definitions, extra fields and nonfinite numbers. A null reference (ID 0) reads positive zero. A missing nonzero ID rejects the entire request.

~~~sh
work=$(mktemp -d)
printf '7\t512.25\n9\t300\n' > "$work/repere țintă.tsv"
python3 -B -m sdk marker-x --profile ci "$work/repere țintă.tsv" 9 7 0
~~~

Expect the coordinates 300, 512.25 and 0, in request order. Repeat with `--profile bw120`. From a source checkout, add `--reader build/native/chl-engine` to select an explicitly trusted executable. A packaged kit selects its own reader. The Python entry point is `sdk.markers.read(profile, source, identifiers, reader=None)`, where identifiers is a list of integers. It generates an independent single-entry CHL program with two call encodings per ID and verifies exact equality of the returned binary32 words before displaying numbers.

The per-request limits are 4096 stored points, 64 bytes per row including any CR, and 2048 requested IDs. The last limit permits 4096 queries with two encodings per ID. These budgets bound snapshot memory and output size. The command reads already stored coordinates. It does not create objects, quantize world coordinates or run arbitrary scripts. Files are local inputs and are never added to a mod or loaded as code.
