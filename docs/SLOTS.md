# Private slot copies on Linux and Windows

In **Profil complet**, select a directory copy or .bwprofile and choose **Compară cu o copie…**. Select a different, trusted .bwprofile as the baseline. The reader checks the baseline slots and compares every relative path, directory and file byte, including unknown data. Added, missing and changed paths are relative to that baseline. A file replacing a directory counts as changed. The selected folder may be missing a required save file. Run **Verifică** separately to validate its slots. Keep the report private. It can contain personal filenames.

The CLI command below returns zero for a completed comparison. Check `identical` for equality and `differences` for the path lists. An unreadable, mismatched or damaged baseline fails the command. No restore is performed. Metadata such as timestamps, permissions and external registry entries is outside the format.

The optional desktop entry is `./center.sh` (Linux) or `center.cmd` (Windows). It uses the public Python commands below. The UI needs PySide6. The CLI needs Python 3.11+ and the trusted reader built with this kit. Use a private, encrypted working directory outside the repository. No game is needed for the original SDK examples.

## Preserve a whole test profile

The profile command requires a reader that reports a byte-exact state reconstruction. Use `python -IB check_recovery.py KIT` to test a prepared kit with the standalone verifier. It uses only original input, an empty directory, a Unicode filename and synthetic slot contents. Older single-slot ZIPs remain readable through the original commands below.

Close the game. Select the offline **copy** of one profile containing `Saved Games` and at least one complete slot 19 or 20. Use the **Profil complet** tab or run the following in a prepared kit. Use a fresh output name outside all Profiles and Saved Games directories. On Windows use the activated Python interpreter.

~~~sh
REF="/private/reference.zip"
python3 -BEs -m sdk.profile check ci "/private/test" --archive "$REF"
python3 -BEs -m sdk.profile backup ci "/private/test" --archive "$REF" -o "/private/copy.bwprofile"
python3 -BEs -m sdk.profile check ci "/private/copy.bwprofile" --archive "$REF"
python3 -BEs -m sdk.profile restore ci "/private/copy.bwprofile" --archive "$REF" -o "/private/recovered"
python3 -BEs -m sdk.profile compare ci "/private/recovered" --archive "$REF" --against "/private/copy.bwprofile"
~~~

The tool checks the matching slot number in a 260-byte SaveGame.inf and recognizes two observed world headers. It accepts revision 183 with Land1 for bw120 and revision 199 with Isle01 for ci. It compares a fixed map name without opening a path from the save. The reference ZIP supplies the CHL and terrain digests. These identify the reference selection. The save header alone cannot prove which terrain bytes were in use or whether the events and world agree. Each supported slot must also pass the script reader. Other entries are copied as opaque bytes, including empty files and directories. No user-supplied code is run.

BWPROFILE1 starts with ASCII `BWPROFILE1` and LF, then a little-endian uint32 header length, UTF-8 JSON, file bytes in index order and a 32-byte SHA-256 digest of everything preceding it. JSON contains an array of edition, CHL digest, terrain digest and entries. Digests use lowercase hexadecimal. Entries contain a relative, slash-separated path and a byte count or null for a directory. Parents must be declared. The digest detects corruption. It supplies neither encryption nor authentication. Only open trusted private copies. Preserve the registry, settings and installation separately. The archive excludes filesystem metadata, permissions, alternate streams and external files.

Budgets limit work on damaged inputs to 2048 entries, 16 levels, 768 UTF-8 bytes per path, 1 MiB of JSON, 16 MiB per file and 64 MiB total payload. The bounded in-memory copies keep the writer independent of live source files during publication. Names that collide after normalization or case folding, links, junctions and device names are refused. Use an offline local tree with exclusive access. Two reads detect changes during inspection. Concurrent changes to the external directory tree cannot be locked out by this protocol. Restoration compares the staged bytes before publishing without replacement, then rereads the new copy.

On Fedora both laboratory copies matched the input trees byte for byte. The original engines in separate disposable Wine prefixes then reloaded the exit slot and saved again. The script clock advanced by exactly the observed number of updates in each edition. The remaining object state in the numbered world file is opaque. This test provides no independent world reconstruction or Windows gameplay result.

## Copy a slot safely

Close the game. Keep a separate full copy of the edition, including its Wine prefix and overlay. Choose a **copy** of one completed slot and the reference ZIP with the corresponding CHL. These operations never install a slot into a profile. Do not mix files across saves. The tool cannot prove that the world and script files came from the same instant.

~~~sh
REF="/private/reference.zip"
SOURCE="/private/test/Saved Games/20"
python3 -BEs -m sdk.slots check ci "$SOURCE" --archive "$REF"
python3 -BEs -m sdk.slots backup ci "$SOURCE/Script_20.sav" --archive "$REF" -o "/private/before.zip"
python3 -BEs -m sdk.slots check ci "/private/before.zip" --archive "$REF"
python3 -BEs -m sdk.slots restore ci "/private/before.zip" --archive "$REF" -o "/private/recovered"
~~~

Repeat independently with `bw120`. From a checkout, pass `--reader /absolute/path/to/chl-engine`. This is a trusted executable and must never come from the selected package. The kit resolves its own bundled executable by default. Windows uses `py -3` and the Windows kit. Native Windows acceptance is pending.

The output of restore in the example is `/private/recovered/20/`. A failed operation does not authorize replacing an existing path. On a reported filesystem error after publication, check any visible result before retrying with a fresh name. The read-only check prints the edition, slot, saved script clock, active task count and file count. A script prefix match only verifies the supported subset of the script companion. It cannot certify world logic or recover an entire player installation.

## Supported layout and limits

* Only the observed quick and exit layouts (19, 20) are supported. Each includes the matching numbered world file, script companion and SaveGame.inf. The tested CI layout also includes SavedCreature0 through SavedCreature7. Missing files, unknown extra entries and indirect paths are refused. Keep unsupported layouts intact.
* Backups use an uncompressed ZIP with schema 1, flat filenames and SHA-256 for the program and each file. No usernames or absolute paths are added. The payload itself is private. Repacking or changing even one entry invalidates this exact format. Checksums check integrity. They cannot authenticate the writer. Only open your own backups. Never put an archive in a mod or a public release.
* The tool caps a file at 16 MiB, a slot at 32 MiB and ZIP overhead at 64 KiB for bounded inspection and read-back. The local reference ZIP must fit the separate 96 MiB input budget. A valid larger save needs separate investigation.
* On Fedora the reader shares the launcher's existing file lock and rejects an active play session. Other programs may ignore the lock. The tool checks the set again after inspection, verifies the archive, and publishes completed writes without replacement. Restoration reads back all staged files before an exclusive directory rename. Use a local filesystem supporting hard links and exclusive directory rename. Interrupted work may leave a hidden staging directory. Never use staged data as a completed backup.
* To test a restore, use only a separately prepared disposable copy of a known working test installation. Retain its own profile name, pictures, settings and registry. Populate the matching empty slot in the isolated copy, then check in-game continuation and a subsequent clean exit. Our Fedora test copied both restored slots into a disposable clone that initially omitted both. This does not establish a fresh installation restore, a migration across game versions or the ability to load these saves in the open engine.

The independent SDK's portable state and package migrations use `sdk.session`. It never interprets these private ZIPs as SDK game state.
