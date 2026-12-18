# Project Bible · Atelier de hărți

## Integration check · 17 December 2026

All 35 tracked files at standalone revision `612460a` matched the export from main project revision `09df5f7` byte for byte. The twelve model and packaging tests and eight offscreen editor tests passed on Linux. Only documentation and the validation record changed in this update. The map format, editor version, and package hashes remain unchanged. The separate profile comparison tool belongs to the local center. No new in-game session was used to validate this sync.

## Scope and compatibility

This is a Linux map editor for original Black & White 1.20 Skirmish scenarios. A local installation is required to validate a design. The editor runs with Qt 6. The CLI has no Qt dependency. Game rendering, interface and gameplay stay with the player's installed game. The editor cannot open commercial campaigns, arbitrary game scripts or campaign saves. The optional expansion provides four landscapes for new scenarios played in the base game.

## Data flow

1. The entry points are mods/launch.py and mods/cli.py. The interface language is Romanian. The standalone build exports a package for manual installation. A workstation integration can supply its own local terrain reader and launcher.
2. mods/terrain.py reads a bounded landscape file from Data/Landscape. It checks block indices and dimensions, skips texture payloads and derives a dry grid for planning. It never writes landscape bytes to output. Eight identifiers select base terrain files. Four more (ci-bays, ci-arch, ci-reef, ci-island) use fixed paths below CreatureIsle/Data/Landscape. Select the game root to see both sets. Path matching ignores case and rejects ambiguous or escaping paths. The arch template ranks clearings by the height of the near bank to keep the village visible from the initial camera.
3. mods/model.py owns schema bw-skirmish/1. A JSON object has version, title, author, land and items. Each item has kind, x, z and options. Coordinates are integers from 0 to 5110 in steps of 10. Unknown keys, freeform commands, arbitrary paths and duplicate keys are rejected. The model defines tribe and power choices. The examples show every item type.
4. An incomplete recipe can be saved as JSON. A playable design needs one home and one temple within 250 units. At most seven additional villages, twelve forests and sixteen fields are allowed. The editor enforces radii, slopes and proximity to water on the grid. These are authoring heuristics. The game determines the final placements and simulation.
5. mods/compiler.py writes a new ASCII text file with CRLF line endings. A town supplies housing, villagers, resources and a miracle. Each field belongs to its nearest town. Forest placement uses a deterministic spiral. Non-ASCII names retain their spelling in JSON and use a simplified ASCII spelling in the game.
6. mods/package.py writes a ZIP with fixed metadata and three members. They are project.json, Scripts/Playgrounds/A_<name>_<id>.txt and README.txt. The ID is the first eight hex characters of SHA-256 over canonical project JSON. It helps distinguish revisions. It is not proof of authorship. Imported ZIPs are bounded to 256 KiB and recipes to 48 KiB. No archive member is extracted. Only a reconstructed, byte-identical archive is accepted.
7. mods/canvas.py and mods/editor.py provide the schematic view, tool states, selection, zoom, panning, history and file dialogs. A saved project and a play or export result have separate lifetimes. Saving from an example or imported ZIP asks for a new file.

## Editing and recovery in 0.2.1

The portable editor offers **Instalare…** (Ctrl+L) to select a working installation after a loading error. The new reader is only retained upon successful loading. Switching terrain folders preserves the draft and undo history. Keyboard actions finish the current numeric input before preparing a file. For an existing JSON draft, a normal save compares the disk version with the editor's last saved project. A moved or changed file prompts the user to save a separate copy. Writers do not hold a lock across different editors.

A check command uses the SHA-256 of the bytes actually read, even for JSON with custom formatting. The [regression guide](ANTI-REGRESSION.md) describes the twenty tests, including all twelve verified ZIPs. The private repository uses GitHub Actions on main and pull requests. The existing map format and the original twelve ZIPs are unchanged.

## Test boundaries

Use the generated LND fixtures in mods/test_core.py. The UI tests run offscreen with temporary folders. Inspect a live game separately and document the profile state, exact map ID and the statistics observed after simulation has advanced. Check navigation back to the game and a normal exit. Network multiplayer, campaign conversion and compatibility with other game versions are outside the verified scope.

## Interoperability references

The public [map editing guide](https://www.bwgame.net/threads/okapidragons-guide-on-how-to-awesome-map.5734/) describes map commands. The [LND format declarations](https://github.com/openblack/openblack/blob/744c0febf53b128bebc82ba3782dac7be08ee3e6/components/lnd/include/LNDFile.h) document the terrain layout. The editor implements its own bounded reader and uses original scenario recipes.
