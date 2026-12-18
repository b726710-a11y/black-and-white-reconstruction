# Offline executable study

## Indirect memory operands · 17 December 2026

Use `timeout 21s "$PY" -IB tools/pe_receivers.py "$edition" "$image" "$work" "$db"` inside the bounded worker below. Add `--output "$r/new-origins.json"` for a new private file. The analysis retains all owners of each site and checks direct forwarding before crossing a function boundary. A join keeps equal field paths, reports disagreement and forgets unknown register writes and calls. An offset identifies a location to read. It cannot establish the contents, the receiver type or the callee.

Of 62 sites in the base edition, 26 had a load path and four depended on input registers. Of 64 sites in the expansion, 28 had a load path and four depended on inputs. Each profile retained 32 unknown origins and three incomplete control-flow contexts. All 126 final jump instructions were checked against two synthetic tables each. Execution stopped before the destination. None of the actual runtime addresses have been certified.

## Secondary entries · 17 December 2026

Run `timeout 35s "$PY" -IB tools/pe_entries.py "$edition" "$image" "$work" "$db"` inside the same bounded worker after the seventh pass. The reader checks the entry and table inventory from the pinned input. It considers 32-bit near calls, direct conditional and unconditional branches and short jumps, then asks whether decoding from a nominated start actually reaches the instruction. It separately scans file-aligned 32-bit words. These filters cannot exclude indirect entries, unaligned data pointers, constructed addresses or unseen paths.

There were 101 direct transfers to the candidate starts in the base edition and 93 in the expansion. No confirmed direct transfer from other code into a studied interior remained. Three and five candidate branches respectively begin on bytes classified as local tables under the full routine decode. These conflicting legacy interpretations remain visible. In each edition 64 aligned interior addresses belong to the routines' ranges. One additional aligned word in the base edition coincides with instruction bytes.

## Additional bounded passes · 17 December 2026

The original four-pass ledger below remains unchanged. A new overlay contains 2,817 outputs. Some have the same entry as an older result or cover the same bytes. An output is a pseudocode hypothesis with a matching digest. Calling conventions, types, behavior and the original source have not been established. All addresses, labels, tables, databases and generated C/C++ stay private. No game, DLL or campaign was started.

| Additional evidence | bw120 | ci |
|---|---:|---:|
| Alternate regions near the five disputed labels | 1 | 8 |
| Extensions of truncated intervals and additional candidates | 662 | 1,095 |
| Continued sequences and mapped tail jumps | 303 | 129 |
| Functions with additional computed edges | 279 | 289 |
| Bodies crossing old non-instruction labels | 3 | 12 |
| Short returns reached from four observed slots | 16 | 16 |
| Discontinuous bodies with verified index bounds | 2 | 2 |
| Additional outputs in total | 1,266 | 1,551 |
| Of those flagged by Ghidra | 406 | 651 |
| Instruction boundaries checked with iced-x86 and GNU objdump | 115,939 | 138,683 |
| Original warning rows with a short import forward | 568 | 538 |
| Original warning rows with a short receiver forward | 311 | 204 |
| Two synthetic transfers per distinct encoding | 1,686 | 1,414 |
| Original dispatch warning rows outside these short shapes | 130 | 132 |
| Distinct branch sites for those rows | 101 | 105 |
| Checked selector sites in complete local regions | 329 | 344 |
| Selections including two out-of-range values per site | 7,826 | 8,551 |

For each linear pair, the emulator ran the wrapper and the initializer separately on five generated inputs. All 20 returned within their budgets and matched the compiled C++ memory span. Only a narrow instruction whitelist, synthetic data and a separate stack are used. Synthetic dispatch probes stop before executing a destination. They check the target and selected register state. They cannot establish actual receiver identity, DLL behavior or persistence. Calls in static flow fall through. Direct outside jumps are permitted only as explicit mapped tail candidates. Guard recognition rejects intervening index and flag changes. Bounds and all discovered edges must fit the declared region. FINIT can group WAIT prefixes with FNINIT in GNU objdump. Both prefixes and the final instruction were independently re-decoded for the two affected functions.

The 206 distinct sites outside the short shapes include 32 additional import slots, six absolute references, eight register jumps, 126 memory operands and 34 indexed jumps. Seven of the 34 have a recognized guard. These seven checks overlap the earlier selector study at one site in the expansion. Four observed slots at the other 27 jumps produced 108 matching synthetic destinations. The separate entry analysis below tests their bounds under explicit assumptions. All 32 return blocks still have review flags. One expansion function still has a Ghidra dispatch warning even though the independent selector check agrees.

All eight original `halt_baddata` outputs were investigated. Four starts overlap possible dispatch data, three point to arrays with matching external descriptors and one lies inside an instruction under the alternate decode. These are competing interpretations. The four initializer rows have two shared C++ transforms, one per edition. Three disputed starts still fall inside alternate instructions and two within table ranges. No label was rewritten.

### Four discontinuous byte-copy candidates

The seventh pass follows the 27 earlier indexed sites back to four possible entries. For each, the two x86 decoders agree on 231 instructions in 21 code intervals. Six interleaved tables remain outside the instruction set. Ghidra accepted precisely those intervals and emitted four additional bodies. Two entries in each edition were checked independently.

A conservative data-flow check unions possible register bits at merges and forgets bounds after an unknown write. A separate Z3 bit-vector test walks each acyclic path from the nominated entry, follows unsigned branches and rejects unmodeled transfers, unproved index ranges and solver timeouts. It treats memory inputs as fresh values. Among 64 indirect jumps, 40 use a register bounded to 0 through 3. Across the four routines, 272 of 280 proposed edges were observed. The eight remaining edges are infeasible from those entries. A strict backward overlap of whole byte addresses needs a length greater than one. The two shorter cases at that branch are excluded for each routine.

The emulator compared 45 lengths, four source alignments and 11 destination offsets per routine. All 7,920 runs matched a snapshot copy in the 1,024-byte test window and checked the return address, destination pointer, stack adjustment and direction flag. No assertion covers a caller entering midway, invalid memory, external aliases, exact source types or whole-program equivalence. The four pseudocode outputs remain distinct from all earlier partial bodies.

### Bytes outside the original intervals

| Assignment | bw120 | ci |
|---|---:|---:|
| Candidate instruction ranges | 100,933 | 132,811 |
| Table ranges | 1,772 | 2,333 |
| Record arrays | 103 | 798 |
| Contradictory table and instruction evidence | 0 | 32 |
| Possible padding | 32,945 | 37,878 |
| Unclassified | 11,173 | 16,052 |
| Total outside the map | 146,926 | 189,904 |

The table partitions only bytes outside the earlier map. A mapped byte has no automatic guarantee of correct decoding. Two candidate functions in the expansion begin on bytes independently read as destination tables. Their 32 bytes are counted once under conflict, regardless of pass order. The original warning rows and both interpretations remain searchable.

### Inspect a private catalog

Python 3 with SQLite can inspect a closed copy. The `find` command searches labels and issues literally, limited to 50 rows. Use the hexadecimal address in `show`. Output can contain private code. Keep the terminal, redirected text and files private. Verify the separate SHA-256 manifest first. SQLite integrity and payload digests detect many forms of drift but cannot authenticate a modified catalog or establish correctness.

~~~sh
timeout 15s python3 -IB tools/pe_catalog.py verify "$db"
timeout 10s python3 -IB tools/pe_catalog.py find "$db" halt
timeout 10s python3 -IB tools/pe_catalog.py show "$db" "$hex_address"
~~~

The `code_span` table contains the exact code intervals of each discontinuous body. The `mapped` table preserves the original inventory. `item` stores separate layers, code and digests. `dispute`, `intervals`, `dispatch`, `transfer`, `site`, `site_owner` and `exit_slot` record boundaries, attribution and partial transfers. Slot −1 identifies a guard's default. No default is assumed for an unbounded four-slot observation. Catalog payload counts include both rows of each shared effects translation.

### Repeat with the pinned inputs

Use Linux x86-64, Python 3.12 with the optional [wheel pins](../tools/pe-requirements.txt), g++ with C++20, GNU objdump and the original Ghidra 12.2 distribution. No optional library is part of the reader. The public fixtures need neither Ghidra nor private files. Run in an isolated Python environment.

~~~sh
timeout 60s python3 -m pip install --only-binary=:all: -r tools/pe-requirements.txt
timeout 15s python3 -B -m unittest discover -s tests -p test_pe_plan.py -q
timeout 28s python3 -B -m unittest discover -s tests -p pe_optional.py -q
~~~

For private analysis use the verified work directory, including `symbols.txt`, the four original passes, `linear.tsv` and the previously recorded alternative intervals in `candidate.tsv` and `candidate/`. Create a new private directory outside the clone for each run. Keep one worker on the workstation, with the entire process tree under the memory and time limits below. Set `PY` to an absolute path in the analysis environment. Use the local editor distribution in `GHIDRA`. Set `edition` to one profile at a time. Here `work` is the original edition directory and `image` the verified executable. A directory for a Ghidra project must not have a hidden path component.

~~~sh
set -euo pipefail
umask 077
r=$(mktemp -d)
f="$r/$edition"
bounded_pe() {
  timeout 190s systemd-run --user --wait --collect --pipe -p MemoryHigh=4G -p MemoryMax=6G \
    -p MemorySwapMax=512M -p RuntimeMaxSec=180 -p OOMPolicy=kill -p Nice=10 -p UMask=0077 \
    --working-directory="$PWD" "$@"
}
bounded_pe "$PY" -IB tools/pe_machine.py "$edition" "$image" "$work" > "$r/machine-$edition.json"
run_regions() {
  local mode="$1" layer="$2" project
  shift 2
  local plan="$f.$mode" tool="tools/pe_$mode.py"
  bounded_pe "$PY" -IB "$tool" "$edition" "$image" "$work" "$@" "$plan"
  project=$(mktemp -d /tmp/BWprivateXXXXXX)
  bounded_pe env HOME="$r" JAVA_TOOL_OPTIONS="-Duser.home=$r -Djava.io.tmpdir=$r -XX:ActiveProcessorCount=2" \
    "$GHIDRA/support/analyzeHeadless" "$project" "study-$edition" -import "$image" \
    -noanalysis -deleteProject -max-cpu 1 -scriptPath "$PWD/tools/ghidra" -postScript BWPrivatePass.java \
    "$plan" "$(sha256sum "$plan" | cut -c1-64)" "$(sha256sum "$image" | cut -c1-64)" "$f.$layer" 1 8 0 regions
  bounded_pe "$PY" -IB "$tool" "$edition" "$image" "$work" "$@" "$plan" --check "$f.$layer"
}
run_regions regions owners
run_regions sweep extra
run_regions frontier chain
run_regions switches guards
bounded_pe "$PY" -IB tools/pe_catalog.py create "$edition" "$image" "$work" "$r" "$f.base.sqlite"
run_regions triage splits "$f.base.sqlite"
bounded_pe "$PY" -IB tools/pe_catalog.py create --triaged "$edition" "$image" "$work" "$r" "$f.triaged.sqlite"
run_regions exits returns "$f.triaged.sqlite"
bounded_pe "$PY" -IB tools/pe_catalog.py create --with-exits "$edition" "$image" "$work" "$r" "$f.exits.sqlite"
run_regions paths islands "$f.exits.sqlite"
bounded_pe "$PY" -IB tools/pe_catalog.py create --with-paths "$edition" "$image" "$work" "$r" "$f.sqlite"
bounded_pe "$PY" -IB tools/pe_selections.py "$edition" "$image" "$work" "$f.sqlite" "$f.selections.cpp"
~~~

On the measured workstation the largest new Ghidra service used 591.4 MiB with no swap and took 23.55 seconds. Temporary projects were isolated from the active game and discarded. Stop on any unsuccessful pass, missing completion record, coverage disagreement or digest mismatch. A previous backup remains usable without the new overlays.

## Additional checks after the four original passes

Use separate private directories. Run each edition in turn on the verified input and the original plan directory. The generator needs g++ with C++20. Boundary evidence uses GNU objdump.

~~~sh
timeout 15s python3 -IB tools/pe_evidence.py "$edition" "$image" "$work"
timeout 55s systemd-run --user --wait --collect --pipe -p MemoryHigh=4G -p MemoryMax=6G -p MemorySwapMax=512M -p RuntimeMaxSec=50 -p OOMPolicy=kill -p UMask=0077 --working-directory="$PWD" python3 -IB tools/pe_initializers.py "$edition" "$image" "$work" "$private/new-$edition"
~~~

The generator verifies the original linear listing byte for byte against both pinned inputs. It tracks byte provenance, including partial register writes, overlapping forward copies and register restores. It emits two private functions per profile for a bounded span of data. No address is executed. Do not copy the generated transformations or metadata to Git or release packages.

| Measured property | Base | Expansion |
| --- | ---: | ---: |
| Input statements | 7,214 | 8,230 |
| Bytes written | 64,368 | 73,584 |
| Contiguous copies and fills | 3,846 | 4,389 |
| Complete span compared in bytes | 73,717 | 84,441 |
| Input patterns matching | 5 | 5 |

The comparison covers four address-byte patterns plus a complemented pattern. The C++ result is checked against concrete interpretation of the same operations. A deliberately altered transform fails the public test. Both paths share the original instruction decoder. Machine equivalence and reconstruction of original source remain open. The earlier linear-only counts below describe the Ghidra stage.

Three disputed starts lie within instructions under the tested alternative starts. The other two overlap seven direct table entries and twelve entries selected through a 34-element index, respectively. All five remain disputed. The evidence tool verifies the range checks, destinations, alternate output digests and independent instruction lengths. It does not change the original plan or convert an ambiguous start to success.

Keep inputs, symbol maps, databases, logs and outputs in a private directory outside the checkout. The tools do not launch the inputs. No generated game code belongs in a distributable kit. The two executable hashes and the exact symbol revision are pinned in `tools/pe_plan.py`. The external symbol inventory is from [bw1-decomp](https://github.com/openblack/bw1-decomp/tree/e8b8f6a2896c8360db247ac94b4e8e56f3837e5c/config). Its labels are hypotheses. No third-party implementation has been imported.

On Fedora x64 we used Java 25 and Ghidra 12.2 PUBLIC, archive SHA-256 `2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67`. Use a new directory for each run. Given an edition, a verified image, the corresponding symbols.txt and a private work directory, run the following from the source checkout.

~~~sh
umask 077
timeout 15s python3 -IB tools/pe_plan.py "$edition" "$image" "$work/symbols.txt" "$work/functions.tsv" >"$work/plan.json"
timeout 90s python3 -IB tools/pe_results.py "$edition" "$image" "$work"
~~~

The second command checks the existing four passes. Supply `--linear-output NEW_FILE` for a new private data-flow listing. The complete checks on the original evidence took under three seconds and 236 MiB per edition. They rederive the plan, verify membership of retries and recompute every indexed output digest. A local digest detects drift relative to the index. It does not authenticate origin.

For a new pass use one worker per machine. A previous attempt at parallel long retries exhausted memory on the workstation. Confirm the limits on a small job first. Do not retry long initializers in Ghidra. The dedicated linear reader checks the jump, every operation, register saves and the final return. It models forward memory operations only. The first run used `functions.tsv` and output `analysis`. Copy the original plan rows still failing into `retry.tsv` for `second`. Use failures from that run in `remaining.tsv` for `normalized` with the extra argument `normalize`. Only named unresolved rows went to `extended.tsv` for `extended`. The original time budgets were 8, 44, a short normalization pass and 155 seconds. New jobs have a 60-second per-function cap and can differ. The following example is a bounded first pass. Do not merge an incomplete run.

~~~sh
project=$(mktemp -d)
plan="$work/functions.tsv"
timeout 300s systemd-run --user --wait --collect --pipe -p MemoryHigh=4G -p MemoryMax=6G -p MemorySwapMax=512M -p RuntimeMaxSec=295 -p OOMPolicy=kill -p UMask=0077 \
  "$GHIDRA/support/analyzeHeadless" "$project" "study-$edition" -import "$image" -noanalysis -deleteProject \
  -scriptPath "$PWD/tools/ghidra" -postScript BWPrivatePass.java "$plan" "$(sha256sum "$plan" | cut -c1-64)" \
  "$(sha256sum "$image" | cut -c1-64)" "$work/analysis" 1 8 0
~~~

| Observation | bw120 | ci |
| --- | ---: | ---: |
| Mapped entries attempted | 30383 | 29652 |
| Pseudocode with matching digest | 30380 | 29646 |
| Of those flagged for review | 10464 | 12155 |
| Decoded size differs from mapped interval | 21882 | 21384 |
| Only a linear effects listing | 2 | 2 |
| Unresolved mapped starts | 1 | 4 |
| File-backed text bytes outside intervals | 146926 | 189904 |
| Inferred ends / clipped overlaps | 72 / 5 | 135 / 12 |

Ghidra reported debug metadata beyond the file during import of the base edition. Flow disassembly can cross a proposed end or omit padding. Short and warning-free output may be wrong. Three unresolved addresses appear inside instructions and two within tables of addresses. Six nearby starts yielded separate candidate outputs with a single bounded worker (peak 415 MiB or less). They do not replace the five disputed rows. The unknown bytes, types, boundaries and behavior still require independent checks. No full rebuild, execution equivalence or campaign acceptance is claimed.
