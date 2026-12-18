# Session handoff · 17 December 2026

For a synchronization check, compare the tracked tree with a fresh export from the main project using `python3 -IB tools/export_modkit.py NEW_DIRECTORY` there. Check the two revisions in [STATUS.json](../STATUS.json) before relying on the historical comparison. Run `timeout 40s env QT_QPA_PLATFORM=offscreen python3 -B -m unittest mods.test_core mods.test_editor -q` in the standalone checkout. Preserve the existing ZIP digests when reviewing documentation changes.

The earlier private Linux release was v0.2.1. The public tree includes its source and original examples. Use [the regression guide](ANTI-REGRESSION.md) and check the Actions run for the commit being tested. Start with [the setup guide](../README.md) and [the data format](BIBLIA.md). The editor and CLI support eight base landscapes and four optional landscapes from an installed Creature Isle expansion. Use Black & White 1.20 for all twelve scenarios. This repository contains the authoring tools and original recipes. Each player supplies the installation.

## Verified

Twelve model, CLI and archive tests and eight offscreen UI tests passed on Linux. They cover pending numeric edits, concurrent draft changes, installation selection, and complete input SHA-256 calculations. Use [the test commands](../CONTRIBUTING.md). The standalone editor opened all twelve templates and rebuilt the same packages as the integrated edition. All twelve packages retain the exact bytes verified with v0.2.0.

In the local game under Wine, every example reached the 3D world, accepted camera input, showed the intended population in Town Stats → Numeric and quit normally. Golful de chihlimbar displayed 14 villagers and the other eleven showed 12 each. Wait for the simulation to advance before measuring. Câmpia cu izvoare showed 2,400 food and 1,800 wood. After moving the settlement on Arcul de piatră, its opening camera showed the village.

## Remaining checks

Compare all inventories and forest positions at a defined simulation time and check whether Skirmish can resume after exiting. Verify a second Linux installation independently. On the machine tested here the expansion executable stopped during map loading even with a stock base game map. Keep that target disabled pending a working session. The GitHub repository is private. Public distribution and licensing are pending the owner's decision. Preserve archive compatibility in future releases.
