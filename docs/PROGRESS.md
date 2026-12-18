# What the current evidence supports

**Source 044 · 18 December 2026.** This public tree starts with an export of development checkpoint `572b6c6` and the Linux runner dependency correction in `83a1332`. Earlier revision identifiers in technical notes describe the separate development history. The current public commit is available through `git rev-parse HEAD`. [Return to the project](../README.md)

## Three goals

| Goal | Reproducible now | Work still needed |
| --- | --- | --- |
| Understand and reconstruct the historical game logic | A CHL 7/8 reader and interpreter, typed service implementations, targeted experiments and an evidence ledger | Complete reference toolchain, inventory of reconstructed functions and linked modules, and separate binary matching and behavior studies |
| Play both campaigns on modern PCs | Partial native openings using supported local data on Linux | One complete island, creature and village behavior, full hand control, missions, camera transitions, cross-land persistence, endings and native Windows acceptance |
| Let creators change the world | Standalone rule example, tested SDK packages, map recipes, terrain changes and a collection objective | Broader rule and object authoring, community evaluation and complete release terms |

## What a fresh checkout can verify

The first public export attempt found that the workshop script was missing from the staged Godot project. Use the corrected source on main or the source-044 tag. The packaging regression checks the actual staging function against the resources referenced by the project.

| Check | Result on the 044 Linux source export |
| --- | --- |
| Main regression | 600 tests passed with GCC 14.3 and Python, including synthetic format and session fixtures |
| Editor and mod checks | 25 tests passed, with 12 known package hashes and 24 simulation timing comparisons |
| First-run example | Counter 2, reward 3 and identical bytes when reopening and repeating the event |
| Clean Linux export | 87 packaged checksums, both Qt edition selectors and the isolated hand preview. The preview needs local data. |
| Record consistency | 44 subsystem rows and 154 historical game observations across two profiles |

These figures count tests, rows and observations. They do not measure campaign completion. The [ledger](../metadata/progress/games.json) ends at the earlier recorded acceptance run. The separate `development_source` field in [STATUS.json](../STATUS.json) describes the 044 increment. Reconcile the historical records with `python3 -IB tools/progress.py check`.

## What required local data

- **Black & White 1.20**. Twelve voice lines, scripted movement, a film, the intro hand and a return to the shore were exercised in the independent client. In the manual test at turn 804, the welcome group was reserved. The next unverified request is a random displacement at script 185, PC 46556. The selected path did 108,313 instructions, while the path without a pick did 108,304. A separate workshop imported the player's neutral hand, with seven gestures and 26 populated animation tracks. It does not enable free hand control in the campaign.
- **Creature Isle**. With the measured foundation and timing inputs, the three orders remain visible and two lanterns can be inspected with Tab or a click. Steps 18 and 19 create the placements. At step 20, the next unsupported handler is script 313, PC 109413, after 7,471 instructions. With no measured foundation the earlier test stops at PC 105318. The lamp meshes are temporary markers. The migration test covers reopening both placements, rollback and two altered records.
- **Earlier exports**. Checkpoint 043 was packaged for Linux x64 and Windows x64, with cross-client save checks under Wine. See [the historical report in Romanian](RECEPTIE-043.md). Interactive native Windows acceptance remains open. The public release supplies source only.

## Where a contribution has the biggest impact

1. **Repeat a test independently.** Use a clean checkout. Help identify host-specific behavior, especially on native Windows and at smaller display sizes.
2. **Turn observations into general rules.** Test that timing, random decisions and object ownership behave correctly on fresh synthetic inputs. Avoid teaching the implementation a single recorded answer.
3. **Prove persistence.** Run an action, save, reopen in a separate process and compare the next action against uninterrupted execution. Check rollback and malformed inputs.
4. **Complete one island.** The next large milestone spans creature control, villagers and their needs, building, influence, tutorial objectives, loss conditions and resumption.

The nine acceptance criteria remain six partial, one blocked and two unassessed. Historical reference building remains blocked. Binary coverage and complete campaign acceptance are unassessed. See [the matrix](../metadata/subsystems.csv), [the runtime](../runtime/README.md), [the SDK](../sdk/README.md) and [the contributor guide](../CONTRIBUTING.md).
