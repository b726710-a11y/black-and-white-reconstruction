# Contributing

Try a new layout by editing a copy of an example. Keep the setting original. Share the JSON recipe with a description of the intended result, the terrain identifier, game edition and what you observed. For a terrain starting with ci-, state that the recipient needs the installed Creature Isle landscape and must play in Black & White 1.20. Describe which placements, population and resources you checked. State whether you tested in a live game or only in the editor.

## Check a contribution

Use the [regression guide](docs/ANTI-REGRESSION.md) before merging to main. Preserve verified ZIP hashes unless an intentional format or content change has been tested. Keep the editor independent of the workstation launcher.

## Changes to code

Use a feature branch. Keep JSON data separate from command generation. A new parameter needs finite bounds or a fixed set of choices, a visible control, a renderer change, positive and negative tests and documentation. Changing the emitted bytes requires a format compatibility decision. Old archives are compared byte for byte with their regenerated version.

Run the shortest check relevant to your change. Run the second command with PySide6 installed.

    timeout 15s python3 -m unittest mods.test_core -q
    timeout 15s env QT_QPA_PLATFORM=offscreen python3 -m unittest mods.test_editor -q
    git diff --check

Use only generated fixtures in public tests. Keep all game files, captures and profiles outside this repository. Do not send installation archives when reporting an issue.
