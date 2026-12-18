# Regression checks · Linux

Run the following command at the root of the standalone repository with Python 3.11+ and PySide6 installed.

    timeout 40s env QT_QPA_PLATFORM=offscreen python3 -m unittest mods.test_core mods.test_editor -v

[Linux regression](../.github/workflows/linux.yml) runs the same tests on pushes to main and pull requests with read-only repository access. The test data is generated locally. No game files, player profiles, commercial installers or Wine sessions are needed.

## Release criteria

1. Rebuild the twelve scenarios from their JSON recipes and compare each complete ZIP against the SHA-256 recorded in [STATUS.json](../STATUS.json). Check the file names, terrain identifiers, population and canonical recipe after reopening. Do not refresh hashes automatically after a failure.
2. Keep the eight base terrain paths and the four optional expansion paths distinct. Test a missing installation, an escape by symlink, invalid structure, truncated data, extra archive members and duplicate keys.
3. Exercise move, delete, undo, redo, save, reopen, export and cancel. Enter a number, then immediately press Ctrl+S, Ctrl+E or F5 without leaving the field. Check the stored value. The F5 test intercepts the workstation launch before a process starts.
4. Save an external revision while editing. Verify that a regular save leaves it intact. Use Ctrl+Shift+S to preserve the local draft separately. Use Ctrl+L to change the terrain folder without resetting a draft or its undo history.

## Local game acceptance

For a changed scenario, confirm that the installed base game reaches a controllable 3D scene, compare the numeric population after the settlement stabilizes, then quit normally. Record the edition and package hash separately. An editor test and a wrapper exit code alone cannot establish gameplay. The previous private release is tagged v0.2.0.
