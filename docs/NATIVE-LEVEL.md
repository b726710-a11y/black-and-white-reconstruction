# Initial level queries and the CHL entry probe

## CI relative positions

[The public description of the service](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/ScriptFunctions.cpp#L1811-L1830)
informed an independent CHL 8 test. SYS130 in the CI host preserves the
marker destination and its two type tags. It places the result relative to
the second point using a unit direction in three dimensions and a yaw around Y.
Reject a zero direction, nonfinite components, distance outside 0–4096 or
angle outside 0–180 degrees. A successful call consumes eight words and
returns a vector. It does not create the marker until SYS24.

Three original inputs in `tools/relative_probe.py` cover horizontal,
diagonal and sloped directions. The three closed profiles (307–309)
match 315 stack operations including all nine vectors and the following
update's reads. These comparisons use binary32 words without tolerance.
They do not determine the random generator state at the recorded entry.

Controls 310–314 add three-element arrays in two creation orders,
marker heights at low elevations, mixed triangles and later reads.
Across the eight closed profiles all 814 stack operations and 28 retained
marker offsets match. A release happens in local slot order even when
creation is permuted. Only in CI scene probes with terrain, suffix
`,trace,markers` adds `marker_offsets` rows containing handle, fixed X,
fixed Z and binary32 Y offset. Compare the latter three words with a
unique class 124 record in the paired world. This check covers the
global references still held in these profiles.

For CI markers, discard vertex elevations below 4 before interpolation,
then store the requested height relative to that surface. Adding that
binary32 offset back can change the final height. A direct copy missed
by two units in the last place in 310. The terrain renderer and other
object types keep their own surface rules. The [map coordinate reference](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/MapCoords.cpp#L1333)
suggested testing the height sum. The cutoff and its scope come from the
local controls.

### CI type 8/7 from a marker

Run `tools/ci_placed_probe.py` with the engine, level, camera, terrain and
private observation directory. Controls 315–317 create two objects from
markers, assign the second local first, then read the type, subtype,
validity and coordinates immediately and after one to four yields.
Control 318 feeds all six points as literals, reusing one slot. Four of
the six literal heights differed before the per-vertex cutoff was applied
to type 8/7. SYS20 and `inspect-placements ci` now agree for both paths.
The tag 105 reader has a separate height rule.

The four closed controls match 436 stack operations including assignment
and release. The world reader checks 12 paired records and reconstructs
their height using the supplied terrain. No serialized handle or full
world lifetime follows from those checks. The host accepts two distinct,
previously empty scalar destinations for marker-based creation. It
rejects an unrelated source, a reused destination or a duplicate cell.

### Checking a shoreline change

Run `tools/ci_shore_probe.py ENGINE LEVEL CAMERA TERRAIN OBSERVED PREVIOUS CURRENT`
with the two independent, uncalibrated private entry traces from builds 008
and 009. The probe reconstructs an authored measurement program from the
eleven input triples, checks it against the program actually used in control
335 and compares every stack word and all eleven saved positions. No input
triple is distributed with the verifier. Exactly the Y words at zero-based
rows 3, 4 and 5 changed. All other fields must match the archived trace.
This tests the specific migration. A future change needs its own comparison.

### CI name assignments

The [CHL 8 service catalogue](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/src/it/ld/bw/chl/model/NativeFunction.java#L380)
identifies SYS336 as a name assignment. In the measured sequence, one
update after creation, it takes a live subtype 12 placement handle and
one integer text ID. The last successful assignment for each handle
appears in `placement105_names`. Other targets, ages and unmeasured IDs
stop with the operands intact. The engine does not supply localized text.

Run `tools/ci_names_probe.py` with the same arguments as the placement
probe. Control 319 has no explicit assignments. Control 320 establishes
three local text associations. Runs 321 and 322 check two different
orders and repeated assignments. Each run validates the script, stack,
world record indices and companion files from its closed exit slot.

`chl-engine inspect-companion ci --placed < SavedCreature0` selects
the single-name layout with 6, 8 or 9 measured two-byte units. The
reader validates the prefix, both row groups, action tables, learning
flags and suffix. It reports the length and numeric fields only. The
verifier compares private strings in memory. A successful inspection
does not establish general text decoding, AI parity or a world restore.

### CI companion calls

Run `tools/ci_child_probe.py` with the same arguments as the placement
probe. Synchronous CHL 8 calls can pass one named placement to a kind 1
callee. Validate the first binding before consuming the caller's stack.
The child releases its copy on exit. The caller retains its handle and
resumes on the following update. Controls 323–325 exercise seven calls
with zero, one or two child yields. They check class, subtype and validity
through age ten. Position reads retain the earlier one-update bound.

Control 326 creates two type 8/7 objects per sibling. A scene-wide
counter falsely rejected the second sibling. Each invocation now tracks
its own destinations. The scene still rejects duplicate cells. The four
controls match 408 operations, including the reference release order.

`tools/ci_calls_probe.py` tests two pending invocations of the same
callee by separate parents. Controls 332–334 check both start orders,
an immediate return and a one-update delay. The two invocations bind
distinct named objects before either returns. Reusing the same pending
handle is outside this scope. The resumed parents observe the same
subtypes and handles. The validity and type checks for named subtypes 8
and 16 cover up to two updates. The trace and the six indexed companion
files come from three closed controls with 180 matching operations.

### CI marker-based companions

Run `tools/ci_batch_probe.py` with the same arguments as the placement
probe. Local type 47 creations from markers support subtypes 8 and 16.
Their measured name assignments occur on creation. The single-name
prefix uses 7 or 9 units for subtype 8 and 5 or 6 for subtype 16.
Controls 327–331 check ten indexed companion files across closed saves.

Use `--layout=105-switch` with `inspect-placements ci` for the measured
switch layout. It returns `switches` and `subtypes` in input cell order.
The three accepted codes are 0xa3c, 0xa38 and 0xa34 for subtypes 8, 12
and 16 respectively. The switch bit is inverted. The checked word
is 0x40000000 for true and 0x48000000 for false. Control 331 assigns
opposite values in one scene. Unknown layouts stop the reader. These
observations cover persistence of the flag after SYS418, without
claiming a visual effect, autonomous behavior or full restoration.

### CI assigned position

After an unsuccessful import, assignment, stage 13 and release, the
measured CHL 8 sequence refreshes the same handle two updates after
creation. SYS21 consumes that handle and three coordinates once. SYS20
returns the position immediately and on the next two updates. Convert X
and Z to fixed point using binary32 multiplication, truncate, then sample
the filtered terrain. At a shoreline point an input height of 53 gave
0.67. The supported input range is 0 through 53 vertically and 0 through
4096 horizontally. This limit describes the probe, not the file format.

`inspect-assigned ci level.txt terrain.lnd world.sav` checks the level
and world header, one assigned tag 105 record, its repeated X/Z pair,
zero vertical offsets and nonzero saved ID. This layout differs from
the other tag 105 placements. It returns the integer cell and the three
binary32 words. `tools/ci_move_probe.py` compares three moves and a
stationary control with the full stack trace and closed slots. Further
movement, autonomous behavior and restoration remain unverified.

### CI town lookup by ID

Use the [public CHL 8 service table](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/src/it/ld/bw/chl/model/NativeFunction.java#L405)
for the signature. Three independent Wine runs check the behavior.
SYS361 takes an integer-valued float ID, including zero. A retained
SYS48 result for that town is reused. Two named local references can
share a second town. An absent ID returns object zero when discarded.
An attempt to assign a missing town, a fractional ID, an indexed write
across local names or several active handles for the same ID stops.
`tools/ci_town_id_probe.py` compares all stack words and checks saved
slot 6 boosts on every town after two successive writes to one town.

### CI resident cells

SYS24 creates class 4 subtypes 36, 78, 83 and 85 in distinct named
local slots. SYS20 reads filtered ground immediately and one update
later. A later query stops because a resident may have moved. The
observed input range for height was 0 through 127.

`inspect-residents ci level.txt world.sav` emits `moving_residents` in
stream order. Each row gives the saved ID, subtype, origin X/Z,
previous X/Z, current X/Z, signed last step X/Z and elapsed count.
Positions use integer cells. The reader checks the tag 6 or 118 form
including a possible 84-byte nested reference, uniqueness and the
paired stream links. It rejects a last step inconsistent with either
axis. The supported form has fields 457 and 4. Other resident forms
are outside this inspection. The BW reader retains its own layout.

`tools/ci_resident_probe.py` compares three exit saves, including
13 distinct handles in one update. The stored origins match the
creations. Previous and current cells differ from the origins. A
single signed step cannot reproduce the turns during the interval.

### CI resident focus

The [CHL 8 service list](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/src/it/ld/bw/chl/model/NativeFunction.java#L80)
supplied the signature. SYS31 sets a horizontal direction on a newly
created subtype 36. Each `island_focus` row carries the update, handle,
three input words and requested heading in radians as a binary32 word.
Coincident points, a repeated focus, another subtype or a later update
are outside this control. Angular state is independent of rendering.

`inspect-steering ci level.txt world.sav` checks subtype 36 velocity
against the saved angle. One integer cell per component covers truncation.
`resident_headings` pairs the ID with its saved binary32 angle.
`resident_destinations` reports ID, destination X/Z and whether the
velocity equals the latest displacement. Before movement this flag is
null and all three cell pairs must agree. On a turn the velocity can
already point elsewhere. Control 352 contains one such resident.
`inspect-residents` retains the strict previous-step check.

`tools/ci_focus_probe.py` compares ordered commands and starting cells
exactly. Test each effect against the no-command control from the same
update, pairing by saved ID. `--target-only` checks the rotation of the
destination vector from the initial cell with a limit of 0.00005 radians.
That check requires a vector at least 80,000 cells long. The report
also counts differences over 0.01 radians for the saved heading. Use
`--continuous` to enforce that check. The initial autonomous turn,
subsequent route and rendered orientation remain open.

### CI initial direction from a separate control

`project-focus ci level.txt initial-control.sav x_bits z_bits` accepts
two unsigned decimal binary32 words. Use the no-command control from
the same creation update. The reader rejects moved residents, missing
or short destination vectors and an inconsistent initial angle.
The output maps each saved ID to a projected binary32 heading.

Rotate the initial destination vector by the requested focus angle.
Round the resulting offsets to integer cells. In the first octant
truncate 256 times the smaller absolute component divided by the
larger. Take the arctangent of this ratio over 256, truncate to a
sector of a 2,048-step turn, then reflect into the original octant.
The final conversion uses a binary32 step of π/1024. This projection
requires the initial vector. It does not generate autonomous movement.

The default `tools/ci_focus_probe.py` comparison obtains each projection
without reading the target slot into the engine. A single different
heading word fails the comparison. The previous continuous-angle
comparison remains available through `--continuous` with its original
0.01-radian threshold. It ignores the discrete turn and still fails.

### Conditional CI comparison

`tools/ci_prefix_probe.py` always checks the uncalibrated prefix first.
Optional `--calibration clock.tsv` arguments each start another process.
The initial worlds of the short random service probes gave different
results if their interleaving counts were used directly. Among 600 trial
positions starting from their first measured generator word, three produced
the first two results on update 8. They agree for 1,988 operations through
13 resident creations, seven focus requests, a music binding, three moves,
three height changes, a clock change, a rotation, a widescreen request,
one influence display switch, eleven detail commands, three clip requests,
the first transition query and a highlight. Script 58 requests display
time at PC 14450 on update 9. The totals include
the two calibration results. The actual world state remains unknown.
Only 1,503 complete operations plus two pending operands are reported
without conditioning on the results.

## CI opening activity

Use `--ci-opening counts.tsv` in place of `--draw-state` for the first
draw batch on update 8. The file has four decimal pairs in key order,
one tab per line and LF termination. Row 0 supplies the state of a
no-action control before the batch. The remaining rows supply additional
advance counts relative to that state, each between 1 and 4096.

| Key | Measured activity |
|---|---|
| 1 | Request at 3 and assignment at 6 |
| 2 | Two placements of class 47 then one of class 12, all subtype 12 at 7 |
| 3 | Both sequences, measured together |

The counts were 570, 1709 and 2282. Adding the first two would miss three
advances. The model accepts only the observed timing and order of these
groups. Other services may change real scheduling. Later draws on another
turn require new evidence. Without an explicit clock the first request
still returns `random_state_required`.

`tools/ci_opening_probe.py ENGINE LEVEL EDT LND OBSERVED` measures the
no-action row by removing the script draws from an earlier independent
control. Three wide results per workload identify a unique simulation
word and three more must match. The table is fixed before checking the
other interval families, including a no-action run and changed placement
heights. All 572 stack operations and final script states match over six
controls. Optional `--world PATH --script PATH --log PATH` checks the
unmodified entry. Both requested results match without using either
result to pick the state. This finding is conditional on the measured
clock. It cannot certify the full world state or later randomness.

## CI resident relocation and time

For CI subtypes 78 and 83 the observed move is a one-time relocation
during the creation update. Horizontal coordinates are truncated to map
cells. The position query adds the value of property 26 to the filtered
ground height. A paired read returns zero before a write. The authored
controls cover positive offsets between 8 and 13, with zero Y on the
move itself. A subsequent focus command uses the new origin.

`inspect-relocated ci level.txt world.sav` requires the same vertical
offset in current, previous and origin records. The last displacement
must agree with both positions and the velocity must align with the saved
heading. The original ground-only reader retains its stricter zero test.
`tools/ci_relocate_probe.py` compares stack traces and closed origins.
The lift-only control preserved all horizontal movement. The direction
test compares the final heading difference against the requested turn.
All three pairs exceed the preselected 0.01 radian limit. Full motion
prediction and heading fidelity remain open.

`inspect-day bw120|ci level.txt world.sav` reads only the selected
profile's settings. CI services 106, 107 and 281 set, read and switch
the clock. The two measured CI sky parameters are 0.105 and 0.211.
BW retains 0.07 and 0.083. `tools/ci_day_probe.py` checks 88 exact
binary32 responses and four closed clocks, including pausing and crossing
midnight. These checks cover model time. Lighting and rendering remain
separate.

## CI scripted rotation and widescreen

For CI class 3 subtype 70, property 2 reads and writes degrees in the
script. Record 116 stores radians. An initial paired read returns zero,
then a single positive write in the measured interval 38.5 to 125 is
accepted. Reading back 125 yields 124.99999237060547 after the binary32
round trip. `inspect-feature-cells` reports the saved angle words by save
ID. `tools/ci_angle_probe.py` checks swapped values, unchanged objects,
positions, five writes and eight saved angles across four closed slots.

The [community name for service 29](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/src/it/ld/bw/chl/model/NativeFunction.java#L73)
informed the CI presentation controls. Dialogue, camera and speed
ownership precede the boolean switches. The same task must disable the
mode before release. `tools/ci_presentation_probe.py` checks six switches,
ten observed stack operations and the final task state. Calls with no
stack traffic are checked for order in the native trace. The resulting
pixels in the reference program remain unverified.

## CI influence display and resident detail

The measured scope is an active widescreen task with dialogue, speed
and camera control. SYS 319 takes an integer key. Key 31 enables the
influence display and 32 disables it. The optional `influence_visible`
field records the last setting. Six private tests of the isolated
switch in the supplied executable found one byte written for either
starting state and no write for a control key. The host rejects other
keys with their operands intact. Influence calculations are unchanged.

SYS 283 accepts a boolean and a resident handle of subtype 36, 78 or 83
on the creation update. `detail_commands` contains the update, handle,
subtype and flag. `resident_detail` is the final selection in handle order.
The two authored programs in `tools/ci_visibility_probe.py` reverse the
display switch order and exercise both detail settings. Their 156 stack
operations, 18 position reads and six saved movement records match. The
final flags are checked against the requested order in the native host.
The reference renderer and the persistence of its flags remain unverified.

Run `tools/check_detail.py ENGINE CLIENT --ci-report REPORT` to inspect
an additional external CI trace containing eleven high detail requests.
The public cases use two SDK shapes with mixed and repeated calls.
The client checks the order, final flags and edition-specific subtypes
before selecting meshes. The comparison covers choices and test pixels
when `--frame` is enabled. The next unresolved operation is identified
by the [community CI service list](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/src/it/ld/bw/chl/model/NativeFunction.java#L500)
as a request to play an animation. See the measured state below.

## CI resident animation and display time

For SYS 456 the measured inputs are a fresh high-detail resident, an
integer clip and a binary32 loop argument of -1. In the active camera,
speed, dialogue and widescreen task the measured pairs are subtype 78
with clip 403 and subtype 83 with clip 371. `clip_commands` records
update, handle and clip. `resident_clips` records handle, clip and counter.
The initial counter of -1 became -2 by the next update and was still -2
in the late control. Replacing a running clip remains unsupported.

`inspect-animations ci level.txt world.sav` emits `animation_residents`
rows containing saved identity, subtype, clip, signed counter, motion
age, previous X and Z, current X and Z. An active clip uses resident
state 200 and clears both origin fields. The reader checks the second
state field, movement and record links. The original origin is unknown.
Four closed copies cover 16 residents and six clip requests. With the
same start, all four measured final movements agree with the untreated
run. Decoding the state does not establish full restoration, the poses
or the rendered frames.

For `probe-scene ci`, supply `--ci-transition clock.tsv` either alone
or after the seeded draw options. Use unsigned decimal numbers separated
by one tab and terminate every row with LF. The first row contains zero
and a positive full transition duration in milliseconds. Use one row
per relevant update with its one-based index and nondecreasing absolute
display milliseconds. Up to 4,096 samples are accepted per probe.
Reversals keep the current distance. The first query in the activation
update returns false even without a clock. A later query with no time
sample stops with `widescreen_clock_required`. A false result can yield
to siblings before returning to the query through an empty handler.

`tools/ci_transition_probe.py` compares five captures including the
yielding loop. A two-second duration and 100 ms per update disagree
on two of 164 queries. The switch back finishes one step early in
402 and one late in 404. Pass `--uniform` to require equality and
reproduce the failure. `tools/ci_opening_probe.py` uses just one such
synthetic step after the separate run without display time. With that
step the first nine updates and 36 operations of update ten match.
Another clock sample is required after 3,912 instructions and 2,081
stack operations. See the separate three-interval comparison below.

`tools/ci_local_highlight_probe.py` checks labels created by a child
receiving a marker and two numeric arguments. The child retains a local
reference, sets the identifier and category, then releases control.
Both saved additions match, including position and height offset.
The original 17 entries are unchanged. Category 3 in CI is accepted
only for a scripted record of the verified class with a nonzero label.

### CI companion settings

The [CHL 8 service catalogue](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/src/it/ld/bw/chl/model/NativeFunction.java#L545-L547)
identifies SYS 498 as leash permission and SYS 496 as a tattoo request.
The saved representations below were tested separately against closed
copies. Use `tools/ci_settings_probe.py` for the comparison.

* `inspect-placements ci LEVEL TERRAIN WORLD_COPY --layout=105-settings`
  takes the same fixed X/Z pairs as `--layout=105-switch`. The sign bit
  on the flags before the first position is set when leash permission
  is disabled. The older switch has its own bit. Unknown combinations
  fail. Output is ordered by the supplied cells and includes slot indices.
* `inspect-companion ci --placed-settings < SavedCreatureN` checks a
  separate v50 file from the same slot. For measured subtypes 1, 8, 12
  and 16, tattoo index 1 toggles bit 1 in the first settings word.
  The second copy must agree. Neither the name nor other private
  contents are exported.

Run `tools/ci_relative_creature_probe.py --delayed` to include two
closed slots with a second companion. One case cancels the requests
after a yield. Both checks retain the player's original identity and
position. The subtype comparison stores one scalar per invocation.

`tools/ci_knowledge_probe.py` checks SYS 484 for actions 0 through 5
after switching the contents of the first list. Across two trials and
nine updates each, 108 replies agree with the list. A missing target
returns false for the 18 measured requests for action 0. Other actions
on a missing target remain unsupported.

Permission does not establish that a leash is attached. The tests do
not demonstrate rendering the tattoo, physical handling or learning.

### CI asynchronous companion handoff

`tools/ci_dispatch_probe.py` checks four independent programs. A
secondary task can start one worker with a named placement and two
distinct markers. Before transferring the arguments the scheduler
checks the target and the three parameter bindings. A producer can
finish immediately or test a scalar global for equality to one. A
failed test yields through its empty handler only while that same
worker is queued. Other guards remain unsupported. The measurements
include both marker orders, releases by each task, and the instruction
count saved after termination. They do not prove a mid-task reload.

In a separate comparison `tools/ci_opening_probe.py` supplies three
synthetic 100 ms display intervals. Script 271 binds all three
arguments and creates two markers. At revision `6e3a7fa` ten updates
and 13 stack operations in update eleven matched. That build stopped
at DUP in script 136, PC 43420 after 4,104 instructions and 2,140
stack operations. See the following section for the current boundary.

### CI second companion values

Use the following commands on closed copies from the same CI test slot.
The first compares the three binary32 values before emitting a result.
Omit the last path to inspect the world alone. The second reads only
the initial placed subtype 1 layout. Both commands are read-only.

~~~sh
timeout 10s chl-engine inspect-relative ci LEVEL TERRAIN WORLD --relative-values SavedCreature1
timeout 10s chl-engine inspect-companion ci --relative-values < SavedCreature1
~~~

The keys in `relative_values` are decimal property numbers. Values are
the unsigned binary32 bit patterns. The second file has a variable-length
name and a different field order. The word at offset 4 from its stage
anchor stores key 19 for this layout. A mismatched pair fails with
`relative_mismatch`. Matching values alone cannot authenticate a slot.
Keep the profile manifest and the rest of the save together.

In the expansion, `tools/ci_relative_values_probe.py` compares 18 original
test programs against closed private runs. Controls 448–453 vary the
creation delay, property order, values and initial settings. A paired
DUP preserves the number and handle for the typed SYS 18 read and
SYS 19 write. Values are sampled on five consecutive updates. The
implemented writes cover .75 and 1 for key 18, .25 and .51 for key 19
and .4 and .5 for key 20. Other writes stop with their operands intact.

Controls 454–461 separate the reference refresh, movement, dialogue,
camera, speed and widescreen commands. Creation two through four
updates after release gives a measured change of −88 binary32 units per
update on key 18 and +27 on key 20. When widescreen starts at age two,
creation one and two updates later copies the age-two values in both
cases. This affects the measured copying operation only. The display
clock and global simulation time remain separate.

In 462–465 the [service catalogue](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/src/it/ld/bw/chl/model/NativeFunction.java#L573)
identifies SYS 524 as the spell immunity switch. Both toggle orders
were checked against bit 3 in the second world record. Spell interaction
is unverified. In the 449, 461 and 462 restarts the original process
closed completely, the replacement process called RestoreState and
closed again. Both files retained all three values in each run. The
world flag survived as well. The player's observed state byte changed
from 1 to 0. No script task remained active at these checkpoints.

### CI marker action

Run `tools/ci_action_probe.py ENGINE LEVEL CAMERA TERRAIN OBSERVED` with
closed copies. Four authored programs change the target and toggle a
single request. All 896 stack operations agree. SYS 72 consumes the
second companion, code 189, a marker and a null reference in that order.
The [community table](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/src/it/ld/bw/chl/model/NativeFunction.java#L121)
helps identify the call. The test checks its arguments, the five
unchanged position samples and the caller's next reading independently.

`inspect-relative ci LEVEL TERRAIN WORLD --relative-action [SavedCreature1]`
also checks the saved properties when the companion file is supplied.
An empty record yields `relative_action: null`. A measured request yields
`code`, `target` and `effect_verified: false`. The target holds two fixed
ground coordinates in X,Z order followed by the binary32 bits of the
vertical offset. The transient marker number changed after reopening.
The coordinates and offset survived in both original process restarts.
Movement, learning and restoration of the entire world remain unverified.

Run the same verifier with `--wait` for four separate closed runs.
The one-second wait begins in update 11. When the child receives the
companion in update 9 it resumes in update 19. When the child starts
in update 8 and creates the companion in update 9 it resumes in update
18. In both pairs the caller reads the position one update later.
The same schedule holds with and without action 189. Compare the 648
stack operations and the four exit counters before changing this rule.
These observations apply to these two contexts only.

### CI relative marker arrays

Run `tools/relative_probe.py ENGINE LEVEL CAMERA TERRAIN OBSERVED --arrays`.
Three programs each write 14 local positions derived from two global
markers. The radius can be a literal or a separate local scalar. The
destination must be a declared array. The verifier compares 1,344 stack
operations including signed angles, reads after a yield and the release
order after forward and reverse writes. It checks both retained global
offsets per closed world. For these programs the maximum batch is 378
operations, consisting of two initial groups of 7 and 14 groups of 26.
The existing limit for other marker cases remains 256.

SYS 130 accepts angles from 0 to 180 degrees plus the measured values
−95, −90, 225, 270, 315 and 360. Keep the original argument when computing
the binary32 result. Wrapping the angle first can affect the final bits.

### CI indexed placements

The [community catalogue](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/src/it/ld/bw/chl/model/NativeFunction.java#L289)
identifies SYS 245. Four independent programs exercise zero angle,
unit scale and type 8/59. The first array retains 14 markers and the
second receives the results. Each backwards branch yields. The two
controls with identical cells at indices 3 and 4 returned null on the
second request. It consumed no identity. This does not establish a
general collision radius or a rule about pre-existing objects.

Run `tools/ci_scale_probe.py ENGINE LEVEL CAMERA TERRAIN OBSERVED`. The
four closed sessions compare 2,600 stack operations, two null results
and 54 saved objects. The first update with geometry is bounded by
378 marker operations plus 19 for the first placement and its settings.
`inspect-placements ci LEVEL TERRAIN WORLD --layout=254 < cells.tsv`
accepts up to 14 distinct fixed X,Z cell pairs, tab separated. It
requires two matching copies per object, unique nonzero saved IDs,
the measured layout and unit fields. Each `scaled_rows` entry holds
the saved ID, X, Z and the combined byte. In SYS 291, 162, 161 order,
the tuple (1,0,0) yielded 240. The tuple (0,1,1) and the control
without settings yielded 128. The individual bit meanings, rendering
and full restoration are unverified.

Run `tools/ci_settings_probe.py ENGINE LEVEL CAMERA TERRAIN OBSERVED --later`
to compare two delayed callers. For a named subtype 12 companion, the
leash permission and tattoo index 1 are now checked at ages two through
four updates. Delaying one caller leaves the other on update four.
Four saved companion files and both closed worlds agree. Appearance
and interaction remain unverified.

In build 021 with three synthetic 100 ms display intervals, ten complete updates
and 427 additional stack operations agree with the private entry log.
At instruction count 4,425 the total is 2,554. The first loop iteration
in script 353 has yielded. Script 271 stops at its nested handler at
PC 88397. Without display input the boundary remains update nine.
The original frame clock is unverified.

### CI transferred property 32

A named 47/8 object and two different markers pass to a child task.
Three or four updates after creation the child can enter a second
protected block, read property 32, assign binary32 zero or one and read
it again. The handler itself is never executed in these comparisons.
The measured block rejects a yield, a mismatched handle, broken
read/discard/write sequences and repeat writes. Keep the two markers
in call order even if the second one was created first.

Run `tools/ci_dispatch_value_probe.py ENGINE LEVEL CAMERA TERRAIN OBSERVED`.
The five independent inputs compare 289 stack operations including
both release orders, the read-only control and both values. Closed
worlds retain the placement. In the corresponding individual file,
`inspect-companion ci --transfer-value < SavedCreature0` checks the
subtype 8, seven-unit name layout, initial stage and empty action lists.
It requires complementary binary32 values at property 32 and key 14
in the first table. No persistent effect outside those fields or
full restoration is established. The default reader is unchanged.

At a32a72e with the same three simulated display intervals, ten updates and
437 more operations agree at instruction count 4,438. The 2,564
operations exclude the five pending arguments at PC 88410.
The command names come from the community
[CHL 8 service list](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/src/it/ld/bw/chl/model/NativeFunction.java#L64).
Only comparisons against the supplied inputs establish local support.

### CI companion timing and saved records

The interpreter processes each task's own wait. The following comparisons
use author-written CHL 8 programs, closed copies and the same public CLI.
Run the commands in [the session handoff](NEXT-SESSION.md) with the private
test folder. The source-only tests use new fixtures.

| Probe | Original observations | Scope |
|---|---|---|
| `ci_transfer_position_probe.py --pause` | 497–502, 622 operations | After the near check, a two-second pause retries both handlers for 20 updates. The parent observes the signal one update later. A true cancellation guard stops execution. |
| `ci_settings_probe.py --deferred` | 504–506, 210 operations | At ages 5, 6 and 7, a named subtype 12 receives leash off then tattoo 1 on from the same caller in the same update. |
| `ci_calls_probe.py --shared` | 507–509, 177 operations | A scalar global holds a marker-based companion after the caller returns. Two local controls (333, 334) provide the comparison. |
| `ci_action_probe.py --nested` | 510–518, 1,495 operations | The current task can be blocked on a synchronous call. Later synchronous returns advance its one-second wait. The measured cases cover up to six such returns. A recipient can read the original handle after yielding. |
| `ci_action_probe.py --guarded` | Two local variants compared to closed copies 517 and 518 | Each variant validates the received handle, reads three fields in its own order, and releases it in the same update as the unchanged control. The variants ran only in the independent interpreter. |

For a closed CI copy, supply exactly two tab-separated X/Z cell pairs,
one per line, to `chl-engine inspect-placements ci LEVEL TERRAIN WORLD
--layout=105-shared`. Coordinates are unsigned fixed-point values. The
first saved slot must be subtype 12 and variant zero. The second must be
subtype 8 or 16 and variant six. The latter record contains a 56-byte
extension in these controls. The reader checks its extent and measured
markers, leaves the trailing value uninterpreted and reports
`record_variants` in input order. The ordinary readers still reject the
extended record. No world is loaded or written.

The opening trace previously lost a release at operation 52 of update
13. The matched controls place the companion wake at update 12 and the
caller's handoff at 13. The three simulated display intervals now give
2,609 matching operations. The separate `--diagnose-next` comparison with
six intervals reaches 2,777 (13 complete updates plus 75 operations)
and one outstanding argument on update 14. A mismatch returns status
3 with the first differing operation. A different stop or malformed
trace fails validation. The two draws remain conditional. Neither the
real display clock nor a complete campaign run has been verified.

The receiving task checks the second handle, then reads initial fields
1, 32 and 35 once each. Their binary32 values match the separate closed
companion records. The interpreter rejects writes, repeated keys and
branches outside the protected block. A three-second request parks the
task at the sleep instruction with its operand intact. A sibling can
check the primary handle in the same update. The interpreter stops at
its unresolved SYS 163 with `follower_query_unverified`. Only the argument
counts as pending. The response is excluded. Without that sibling the
next dispatch reports `recipient_clock_required`. The `parked_recipient`
diagnostic records the original turn, task, PC, handle and duration bits.
Neither exit consumes the request or assigns a wake time.

For BW 1.20, `bw_worker_probe.py --wake` measures 75 empty queries on a
listener during 25 turns. Only the final turn of the second countdown
admits the later sibling in the same group. The parent still stops in
update 34 on the supplied 510 input with explicit empty choices.

### CI transfer requests and distance

Use `tools/ci_transfer_position_probe.py ENGINE LEVEL CAMERA TERRAIN OBSERVED`
for six comparisons and 453 observed operations. SYS 30 records a zero-radius
request to the first marker of the transferred child. Each `transfer_requests`
row contains the child object handle, marker handle, X, Y, Z and radius
as CHL words. The source position still applies on this update.
`transfer_motion_simulated` remains false. If the measured distance
is less than one unit, the disjunction with the 20-second timer falls
through on the same update. A false first comparison leaves the guard
pending. The following two-second wait still needs a scheduling test.

`inspect-placements ci LEVEL TERRAIN WORLD --layout=105-motion < cell.tsv`
accepts one initial cell as two decimal fixed-point words separated by a tab.
In the single unextended subtype 8, index zero record, it validates the
saved ID and reads the first two copies as `paired_cell`. Only the distant
command changed both of them. The third pair still matched `initial_cell`.
The original stationary check still rejects these divergent records.
The reader cannot recover the trajectory from an endpoint.

The [script query](https://github.com/openblack/bw1-decomp/blob/e8b8f6a2896c8360db247ac94b4e8e56f3837e5c/src/Black/ScriptFunctions.cpp#L906-L924)
and [distance helper](https://github.com/openblack/bw1-decomp/blob/e8b8f6a2896c8360db247ac94b4e8e56f3837e5c/src/Black/UtilsMath.cpp#L39-L64)
suggested testing quantized reciprocals and a small-distance cutoff.
Our implementation uses arithmetic on exponents and fractions. SYS 22
accepts two finite XYZ points in the measured domain of 0 through 4096.
Only X and Z contribute. Round both squares separately to binary32,
keep nine fraction bits of their sum, quantize its inverse square root
to ten fraction bits, then invert again. Results below 0.5 return zero.
The cutoff is after quantization. The axis input 0.4999 already returns
0.5. Run `tools/ci_distance_probe.py ENGINE LEVEL CAMERA TERRAIN OBSERVED`
to compare 104 distances in three sessions, including 24 separate pairs
with a nonzero origin. The longest turn uses exactly 56 times seven
operations. Each case caps its own log at the expected batch size.

In build 022, at instruction 4,451 of the conditional display run, ten full updates
and 457 more operations now agree. The 2,584 operations stop before
the two-second timer at PC 88423, script 271. Clock and initial
world random state remain unverified.

### CI marker creation and saved tag 117

Run `tools/ci_spawn_probe.py` for six comparisons on closed copies.
SYS 24 accepts the creation pair 41/16 at a marker position. The
result answers type queries as 3 and subtype queries as the unsigned
word for −1664. Positions follow the filtered terrain for the measured
points. Queries cover the creation update and up to four further
updates. SYS 291 is limited to one setting at creation.

`inspect-feature-cells ci LEVEL WORLD_COPY --layout=117` reads only
the measured scripted records. It verifies both copies of the cell,
the layout code, and distinct saved identities. Join by cell across
the live and saved results. The identifiers come from separate spaces.
The setting bit varies independently of the two lower bits reported
as `reference_bits`. These bits were 6 for global targets and 0 for
released locals in the paired trials. This correlation does not
establish a general reference count. No rendering effect is claimed.

### CI placed property 8

Use `tools/ci_attribute_probe.py` with six closed, private trials.
A paired DUP preserves the key and handle during SYS 18. The VM accepts
a discarded getter followed by a literal setter through SYS 19. For
subtypes 8, 12 and 16 the initial binary32 values were 0.28, 0.20 and
0.25 respectively. The two measured overrides were 0.6 and 0.8. Both
remain visible to the script immediately and across three further
updates. Reads outside the observed window fail explicitly.

`inspect-placements ci LEVEL TERRAIN WORLD_COPY --layout=105-property8`
requires two equal finite words from an unextended tag 105 record.
`inspect-companion ci --placed-settings` returns the corresponding
`property8_bits` from the individual file for the measured subtypes.
These fields all retained the initial value on exit. SYS 68 added
action 21 to group 1 in three corresponding companion files. An action
on a named placement never changes the assigned player's list. The
checks do not establish how the original reloads a live override or
what effect the action has on behaviour.

### CI second companion

Use `chl-engine inspect-relative ci LEVEL TERRAIN WORLD_COPY` on a copy
of a closed CI world with the measured pair of tag 105 records. It
requires distinct saved IDs, two matching player coordinate pairs and
three matching pairs for slot 1. A truncated, ambiguous or unknown
layout fails. The coordinates come from the supplied terrain. To read
the stage and elapsed counter, pass the separate `SavedCreature1` file
on standard input to `chl-engine inspect-companion ci --placed`.
Keep all inputs private. This operation does not restore a running world.

`tools/ci_relative_creature_probe.py` compares seven independent exit
slots with the native command trace. SYS 66 uses the measured model,
scale 1, subtype 1 and enabled flag with an empty destination. SYS 336
uses the measured text IDs at creation. The default name and two explicit
names are compared locally across positions without emitting their text.
Learning and other source models remain open. After SYS 152, a retained
marker survives even if its script number is reused. Reuse requires the
last slot to expire without a reference in globals, frames or callers.

`tools/ci_calls_probe.py --staggered` checks both caller orders when one
invocation is already suspended at its first yield. Each resumes with
its own argument. `tools/ci_field_probe.py` compares three SYS 58
assignments with the saved radius, height offset, flags and cell in
tag 73. Two updates agree for type, subtype, position and validity.
Influence on surrounding entities remains unmeasured.

## CI west of the grid

The local constructor for class 3, subtype 68 accepts an optional sign
on X. Conversion uses binary32 followed by truncation towards zero in a
signed 32-bit cell. The two negative locations in the controls returned
zero height. The positive locations used the filtered ground height even
when the input height was nonzero. The measured query window covers the
creation update and the next one.

`inspect-feature-cells ci level.txt world.sav` checks the scripted form
of record 116 in a closed copy. It requires two identical coordinate
triples, a known layout and unique references and IDs. Rows are ordered
by save ID. The X word is the unsigned encoding of a signed cell. The
reader makes no claim to infer a CHL handle or subtype from disk.

`tools/ci_feature_probe.py ENGINE LEVEL EDT LND OBSERVED` compares four
authored programs, their complete stack traces and the pairs on disk.
The [community signature for service 43](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/src/it/ld/bw/chl/model/NativeFunction.java#L87)
informed the test. The two attachment controls consume a key and the
selected object. `feature_music` carries the update, key and handle. The
trace cannot establish sound playback, attenuation or persistence.

## BW positional sounds and effect references

The [service table](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/ScriptFunctionTable.cpp#L78-L92)
suggested the shapes to measure. Six authored BW 1.20 profiles (298–303)
cover 1,377 observed operations, including repeated cues in one update,
an effect without sound, and sound without an effect. SYS43 consumes six
words. `sound_commands` rows contain update, task, cue (46 or 49–56), bank
5, X/Y/Z as binary32 words and flag 1. See the [Godot client](../runtime/README.md#positional-sounds).

SYS53 takes type 10, a live type 8 subtype 5 target and the binary32
parameter 0.1 or 0.5. `effect_commands` rows carry update, task, these
three values and the new reference. Its release follows the target local
in these tasks. The saved field can refer to an object already defined
beside the effect. Compare the field and effect references, cell, class,
retention flags and heading before accepting the record. Drawing, duration,
later handle reuse and restoration of a running effect remain open.

## BW countdown order

For the tested BW task group, allow polling beyond 18 iterations while
a related timer is live. Count one more tick for each later task in
that group ending during the sleep. Resume only on a scheduled update.
The controls 293–297 cover 2,073 stack operations and respectively
18+4, 18+3, 20+2, 19+2 and 20+2 retries. Compare each update and
the final instruction count. A fixed delay matched the count in 295
but misplaced operations by two updates. Validate later task shapes
separately before extending this model.

## BW placed object handoff

At the wake of a six-parameter countdown, one asynchronous call can
transfer a live type 8 subtype 5 handle. Validate the callee and its
first local binding before consuming the argument. Its first yield is
in the start update. It can compare or read that reference in the next
update. Local release at the end of the update leaves global aliases intact.

Controls 287–292 cover 1,474 observed stack operations. In 287 and 290
the initial half-second pause took three retries while the parent was
still polling. Control 291, with an earlier signal, needed two. A second
half-second pause immediately after starting the child needed four
retries in 288, 289 and 292. The uninterrupted chain still needed five.
These are measured scheduling cases, not a general clock calibration.
The [community VM](https://github.com/openblack/openblack/blob/744c0febf53b128bebc82ba3782dac7be08ee3e6/components/ScriptLibrary/src/LHVM.cpp#L1258-L1270)
documents a tick-based comparison. The retry counts above come from the
local controls. The probe never fabricates a positive user selection.

## Selection in the BW scene probe

The optional `--clicks input.tsv` argument goes immediately before
`--session=0000,dialogue,waits,trace` on `probe-scene` or `probe-zone`
with profile `bw120`. The file is ASCII, one decimal update, a tab,
the selected handle and a final LF per row. Updates are strictly
increasing from 1 to 4,096. Limits are 8 KiB and 512 rows. The
handle belongs to this replay and is never a pointer or a portable
world ID. Zero explicitly supplies no selection. Omitting an update
stops on the first query needing it. The selected and queried
objects must be live type 8 subtype 5 handles when nonzero.

SYS16 compares the supplied selection for this update with the
queried handle. The probe records [update, task, queried, selected]
in `click_queries`. Repeated reads use the same snapshot until
[SYS156](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/ScriptFunctionTable.cpp#L219)
consumes it. Require a query by that task in the same update, an empty
stack and no earlier clear for that query. The host records update,
task and prior selection in `click_clears`. Later reads return zero until
the next update. This interface accepts the result of picking. It does not
perform a screen-space hit test. Positive inputs are synthetic and
must not be counted as verified clicks in the original game.

Controls 269–274 compare six closed profiles with 41 negative queries,
an early exit before any queries and both orders of the conditional
group. All 1,282 stack operations match. Without the host input the
installed entry stops in worker 212 at PC 52459. With update 9 supplied
as empty, the interpreter can follow four false branches into worker
214 and then 215. A supplied selection of handle 98 triggers SYS43 and SYS53
in the listener and clears the selection. This input is an explicit test
assumption. Controls 304–306 match 977 stack operations including 87
negative queries across 28 updates. A zero-argument, zero-result call is
invisible in the stack log. The instruction counts and closed saves were
checked separately. Positive results and clearing a live selection are
covered by automated inputs only.

Controls 275–277 measure equality in a polling worker using type 8
subtype 5 references. An empty numeric slot and a live handle compare
unequal in both orders. Two live handles are equal only when they bind
the same creation in this scope. The tests expose the boolean through
an existing flag call. Nonzero scalar operands and other object types
are rejected when compared with a reference.

Controls 278–281 use a worker without local variables. It keeps polling
while the first global is zero or the second is one. The body clears
the second signal and queries the live reference and the cleared slot.
The four closed runs recorded 0, 1, 3 and 3 iterations, with 798 stack
operations in total. The guard requires distinct global indices and
the observed scalar constants. This does not enable arbitrary handlers.
With a single empty selection at update 9 the installed input reaches
the next selection request at update 10 in worker 212.

## BW worker batches and concurrent waits

The six-argument worker checks a scalar global on each pass through
a nested handler. A failed validity check on an empty slot can create
a type 8 subtype 5 object, bind a field and release the field while
keeping the object. Later passes must reuse the global. A worker can
also receive a populated slot from its parent.

SYS34 accepts a target of that subtype and a point obtained from one
of the six marker parameters. Its heading uses the difference of the
two binary32 world coordinates, not the difference of integer grid
coordinates. A negative angle wraps by one binary32 turn. Coincident
points have no observed heading and fail explicitly. The probe lists
the ordered commands in `placed_focus` and the last angle per handle
in `placed_yaw`. These are angular states. The rendered pose, motion
and transitions between poses still need independent checks.

For each of the seven controls 253–259 the saved world must contain
two unambiguous records with the same cell, original vertical offset,
distinct identities and exactly matching binary32 headings. The field
at offset 42 is relative to the live horizontal cell pair. A marker
and an optional attached field at the same cell do not count as extra
objects. Controls 256–258 change only the requested focus. The first
formula failed for negative directions in 258. A separate mixed pair
in 259 checked both signs after normalization.

BW 1.20 workers can pass six marker references into consecutive local
slots of another task. The first six POP destinations and reference
types are checked before the caller loses its operands. Two such calls
can be followed by up to three parameterless siblings. Local references
are released in completion order at the end of the update. A parent can
poll two scalar flags after the batch. A dispatch allows at most 32 starts.
Beyond five retries the parent must have its own six-parameter child
sleeping on a recognized countdown. The parent runs before that child
on the wake update. A different task's timer cannot extend this wait.
The 100,000 instruction limit still covers the entire invocation.

Controls 282–284 delay the signal during a countdown. The old host
stopped at five in every case. The reference resumed the parent after
6, 11 and 18 retries. The revised host matches all 993 stack operations
and the final instruction counts of 544, 972 and 1,761. Case 284 also
compares 32 negative click queries. To retain the observation budget the
longer controls use at most 360 words per update over 32 active updates.

Controls 285–286 expose each counter reset through a separate marker
read. The placement worker compares its local scalar with a threshold,
assigns minus one on the taken branch and increments on the common path.
With a threshold of four the extra reads occur at updates 8 and 13.
With a threshold of two and a different start they occur at 7, 10, 13,
16 and 19. The 524 stack operations and both exit counts match.
The installed BW input with empty selection snapshots for updates 9–40
stops on the asynchronous single-object call at update 26. The 63
negative selection queries in that replay use explicit test inputs.

`tools/bw_worker_probe.py` compares all 602 stack operations from five
closed profiles. The controls include two permutations and two workers
each receiving six references to the same marker. The parent woke after
two or five retries depending on the signaling sibling.

The additional cases in `tools/bw_belief_probe.py` compare a ten-second
poll and an overlapping synchronous 8.5-second wait. In isolation the
poll retried for 100 updates. Overlap reduced the first interval to 99
and left the following interval at 100. The callee timer counts from
creation, even with one or two prior yields. These timings apply only
to the measured worker shape. Other overlapping waits stop explicitly.
Four independent slots have 928, 924, 919 and 1,478 instructions.

Worker 216 can combine a scalar exit signal and a local countdown
with OR. In nine closed profiles (260–268, 1,674 stack operations)
the initial two-second pause retried 17 times. The initial half-second
pause retried twice. A half-second pause chained directly after two
seconds retried five times. These observations apply to the first
iteration after the six-parameter handoff. Other durations, later
iterations or an unrecognized guard must stop explicitly.

The lifetime of a field and its script number can differ. The last
number became available to a new object after the local was released
in 263 and 267. A global alias kept it reserved in 266. In 268 a
sibling allocated before end-of-update cleanup and received the next
number. Both field records must remain in the world. The checks include
the flags for a held field and the two final object headings.

The unmodified 510 entry reaches update 9 with `,waits`. Worker 217
reuses an existing reference, issues a focus request and yields to
worker 216. Its countdown suspends without blocking worker 212.
Worker 212 now enters its nested handler and needs a selection snapshot.
The complete prefix has no independent reference trace. In particular
the three pending timers have not been compared together on the original.

## BW fixed and attached fields

The BW scene probe accepts SYS61 with radius 50 and both options
zero, plus SYS60 with scalar 1 and both options zero on a created
type 8 subtype 5 object. It returns handles with query results 14
and 9999 and supports SYS23 and validity. The fixed form reports
its input binding and the offset from terrain at the quantized cell.
The attached form records its target, and SYS159 relinquishes the
creating task's claim. Further changes in a moving target are untested.

`tools/bw_influence_probe.py` compares four closed runs, 588 stack
operations and the final task counts. Six successive assignments to
one slot preserved the creation records with and without explicit
release. The last held reference had flags 2 after release and 6
otherwise. Overwritten ones had flags 0. Check these values from
the initial records before attempting a cold restart. Actual sampled
influence, range falloff and impact on the simulation remain open.

## BW placed objects

The BW 1.20 scene host can now place two subtypes via SYS27, class 8.
Subtype 5 reports class 8, subtype 5. It sits on terrain while the initial
offset remains in a separate field. Subtype 6 returns 0 and 9999 for
the same queries and keeps the supplied height in the live position.
Both quantize X and Z on the level grid. The private control checks
the current and initial offsets in each closed slot against the two
different live responses. A single coordinate pair is insufficient to
identify the record.

`placed_objects` contains one row per creation with the returned handle,
requested subtype, grid X and Z, initial offset bits and interaction bits.
`placed_commands` records SYS168 and SYS169 calls to subtype 5. Zero
sets the corresponding 16 or 32 mask and one clears it. These flags are
per instance. They do not update the existing subtype 52 level object.
The initial low bit is unknown. A constant initial subtype 5 byte failed
on nine out of eleven objects. An independent run without commands
reproduced those same nine zero bits. The comparator retains the observed
baseline and checks the **full** resulting byte for 14 paired objects.
The engine only supplies the bits controlled by the two commands.
Only settings on subtype 5 have been exercised. The comparator
`tools/bw_placed_probe.py` reads private inputs at runtime and checks
each returned stack word and each task count. The public test builds
its own scene. No collision, rendering, general lifetime or cold recovery
is inferred from the placement controls.

## BW town belief and polling

The BW 1.20 scene probe reads the explicit starting value of the declared
owner in `SET_TOWN_BELIEF`. It needs one known initial owner per queried
town. SYS247 consumes a town reference and a binary32 player index (0 or
1). SYS325 additionally takes a scalar in [0,2]. The measured writes scale
the current owner's value, with a ceiling of 10. The event array
`town_beliefs` gives update, declaration ID, player, service and result bits.
Town state is shared by declaration ID even if two references differ.

The bounded model covers the early two-player observations. A reduced
neutral value returned to its declared floor on the next update. After
several towns crossed the threshold, one new player value per update
increased by half in level order. Reversing all five writes preserved
the sequence. One isolated write to a later town changed its value on
the next update. Declaration order and numeric ID order coincide in the
reference level. Ownership transitions here are a model of those reads.
There is no independent proof of land control, influence, conversion
effects, other players, a full economic cycle or recovery from a save.

With `,waits` an asynchronous worker can enter a nested empty handler,
read the guarded value and optionally reset it before a ten-second wait.
The wait consumes 100 updates and the back edge yields once. The longer
control observed the value on updates 4, 105 and 206. The earlier parent
exit did not discard the worker. Other wait lengths and general exception
bodies are outside the measured scope.

`tools/bw_belief_probe.py` compares nine closed BW controls, including
the exact 1,491 observed stack operations, their updates, assigned handles
and the final saved instruction counts. The saved program and task
inventory are checked separately from live values. On the supplied
unmodified entry 510 this gets past the initial check in script 115.
No completion of that worker or its caller is implied.

## BW highlight lifetime

BW SYS272 creates a type 37 subtype 1 marker from a vector and a zero
final argument. SYS334 accepts the measured categories 0 to 3. Converting
an exact nonnegative binary32 integer for this call keeps the marker
reference intact. SYS21 and SYS22 for property 24 read the live offset and
clear it. The creation offset remains in the closed world record. A local
reference alone does not survive END. A global reference or explicit
release through SYS159 kept the marker in the measured cases.

`inspect-highlights bw120 level.txt world.sav` checks the level and the
counted tag 63 group. Each output row contains creation ID, info ID, fixed X
and Z, script ID, category, scripted flag, creation offset bits and bit 2 of
the saved high flags byte. Its interpretation outside these controls is open.
BW uses 99 bytes including the reference, with info ID 2087. CI keeps its
103 byte layout with info ID 2170 and a final sentinel.

`tools/bw_highlight_probe.py` compares typed arguments, assignments, release
order and the closed inventory to a separate baseline. Six runs (216–221)
contained 762 stack operations, 30 creations, 28 retained markers and six
unchanged baseline objects. Two runs used all eleven positions from a private
zone trace. This does not establish a full restart or interactive behavior.

## BW synchronous call timing

The explicit `,waits` policy gives a BW synchronous child its own task and
resumes the caller on the next update after return. It can start a sibling
while its own caller is waiting. The measured 8.5 second wait in an empty
handler retries the instruction loop each update. Earlier yields count against
the initial task's deadline. A newly called task has its own origin.

`tools/bw_wait_probe.py` compares ordered signals and terminal instruction
counts for controls 212–215. The root signaled at 6 and 86. A chain started
at 6 woke at 91, then returned to successive callers at 92 and 93. Starting a
sibling in either caller preserved the signal order. The plain diagnostic
mode can visit script 185 before other tasks run. The concurrent mode needs
the earlier services used by those tasks. Do not combine their instruction
counts as a single execution.

## BW camera flight

Paired position and focus commands (3, 4) follow immediate setters (1, 2)
in the same update. The caller must own the camera, dialogue and speed.
The host retains the old pose during that update and starts from the pending
pair. For the measured 2 and 24 seconds, it evaluates a quartic with zero
velocity at both ends and zero final acceleration. The mathematical comparison
used [OpenBlack's zoom interpolator](https://github.com/openblack/openblack/blob/744c0febf53b128bebc82ba3782dac7be08ee3e6/src/Common/ZoomInterpolator.cpp#L70-L92).
This host implements only the stationary endpoint case.

On BW `probe-scene`, insert `--camera-time samples.tsv pose.bin` before the
session flag. Supply six little-endian binary32 components for initial position
and focus. TSV rows contain a positive relative update and elapsed integer
milliseconds, separated by a tab and terminated with LF. Time is nondecreasing
and capped at the duration. At most 512 rows, 8192 bytes and 4096 updates are
accepted. The log stores the issue update, service, milliseconds, three start
words and three target words. A later query with no time sample fails unless
the final pose was already reached. Overrides and overlapping moves are open.

The private comparison estimates elapsed time from the position X alone.
It checks the five remaining axes against a preselected absolute 0.0005 limit
and all six final components exactly. In runs 208 and 209 the first final
samples were at updates 25 and 26 despite identical commands. Runs 210 and
211 finished by sample 248. Run 210 failed on focus X at update 242 by
0.0006103515625 world units. The shorter path over the same duration stayed
within 0.0000611. The clock and full equivalence are still unverified.

The optional first line `seconds-bits` switches the second column to
unsigned decimal IEEE 754 binary32 words in seconds. Negative zero,
nonfinite values, decreasing clocks and overruns are rejected. This
path solves for each axis using the quadratic, cubic and quartic Taylor
terms with zero initial speed, final speed and final acceleration. The
ordering of binary32 operations matters. Existing headerless files keep
the millisecond path.

`tools/camera_flight_probe.py ENGINE LEVEL EDT LND OBSERVED` estimates the
clock from X alone. It picks the nearest representable time by increasing
distance in float steps from the rounded inverse, trying the lower value
first at each distance and stopping after 64 steps. Failure to reproduce X
exactly stops the comparison. More than one time may reproduce the same X.
The five other components must stay within 0.0005, with exact endpoints.

The original four controls and two more (`--holdout`) informed this
calculation. Two fresh controls (`--blind`) were recorded after the
formula and search order were fixed. There were zero exceptions across
1,180 development comparisons and 410 fresh comparisons. `--milliseconds`
replays the older input and computation, which missed the limit five
times across these eight recordings. Interactive timing remains open.

## BW resident motion

`probe-scene` and `probe-zone` accept BW SYS33 for live residents 49, 53 and 52.
The host stores fixed X/Z, samples the ground after each step and uses the
requested Y on arrival. SYS23 before and immediately after an order returns
the same position. The direction uses 256 slope bins per octant, a 2048 unit
turn and a signed fixed product. Negative steps round down. The first long
route needed a new bearing after 127 steps. These are measured rules for
unobstructed movement. Collision response and general navigation are open.

`resident_motion` rows hold update, handle, fixed X, fixed Z and the height as
binary32 bits. `resident_arrivals` omit height. Admission is limited to three
orders on distinct handles with zero final argument, distances of about 2–31,
Y in 0–17.5, and 160 steps per order. A failure retains the input stack.
The trace records at most 480 positions. `inspect-residents` pairs each ID
with the observed action word. Only stationary rows may enter `resume-residents`.

`tools/resident_motion_probe.py` uses a private, unmodified entry 510 report to
get the three origins and destinations. The eight isolated Wine runs 197–204 on
the BW 1.20 executable matched 602 typed live vectors and 18 destinations in
closed saves. Short moves were read every update. Two sloped runs sampled every
fourth and third update respectively, including arrival at update 150 in the
second run. These controlled scripts exercise motion past the point where the
unmodified entry is currently blocked. They do not prove the entire scene.

Property 11 reads the integer rate in world units. The initial values were
1311 for type 49 and 1475 for types 52 and 53. One write in [0.15, 0.3125]
before the first step replans the trip. The original property read must
preserve any arguments below its own pair. `resident_rates` records update,
handle, service and integer rate. Runs 205–207 checked the initial value,
immediate readback, first update and last sample. The last run repeated all
three routes from the supplied entry on the same terrain. Totals across all
11 runs are 974 vectors, 36 rate queries and 27 arrivals. We have no evidence
for an interrupted move, a second order or obstacle avoidance.

## BW screen fade and detailed resident mode

The [community service definitions](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/ScriptFunctions.cpp#L2709-L2727) identify the fade requests and the completion result. The host accepts an immediate black overlay, followed on the same update by a return to the scene lasting 7, 10 or 12 seconds. It subtracts a binary32 step once per active update. Completion occurs when the next subtraction crosses below zero. At exactly zero the overlay is invisible while the query can still be false. Other colours, interruptions, paused operation and unmeasured durations are outside this scope.

Three fresh BW 1.20 sessions under Wine yielded 347 boolean results. In duration order 7, 10 and 12 the first positive results occurred after 71, 100 and 121 updates. The C++ worker matched every response, argument, update and final instruction count. `fade_queries` contains [update, finished, alpha word]. A long trace opts into 146 active frames of 80 operations each, below the ordinary 64 × 256 operation budget. Byte and line limits still apply. The [inspector](../runtime/README.md#resident-detail-preview) samples the C++ output directly.

For SYS349 the host accepts mode 7 only on a current high-detail subtype 52. This marks the current instance and preserves the flag argument for inspection. Releasing the instance removes its mark. Both argument values appeared in the controls, with no stack result. The local program inventory indicates an additional conditional drawing operation. Its original appearance and activation conditions remain unverified. A mode label is the only representation of this flag in the inspector.

## BW resident continuation

`inspect-residents bw120 level.txt world.sav` checks the level, town tables and stationary tag 6 layout. Each result in `resident_records` contains the creation ID, measured script subtype, fixed X and Z, float32 scale word, signed age origin as a raw word, and elapsed updates. The changing stream references are local integrity checks only. The reader covers the observed forms of subtypes 49, 53 and 52. Empty output does not establish that the world has no inhabitants.

`resume-residents bw120 level.txt camera.edt terrain.lnd world.sav script.sav < worker.chl` matches a single CHL 7 worker suspended after creating three residents and assigning age and scales. A bounded replay reaches the saved yield and checks the task, globals and instruction history. The host then binds each handle to exactly one saved type and position, checks its scale and clocks against the assignments, discards the setup values and executes the remaining instructions with properties from the world. The binding rows prepend the script handle to the record fields. The measured birth word is the creation update minus 1500 times the age. Age readback covers the initialized subtype 52 at ages 6 and 8. The two other subtypes only expose scale.

In two independent BW 1.20 launches under Wine, the first credits for elapsed resident time were 40 updates at exit. Creation shifted from update 2 to 3 along with the first save from update 42 to 43. The second process reached 73 and 79 respectively. The same six creation IDs and properties survived their corresponding restarts, despite changed file offsets. Both scripts resumed for 62 instructions including 22 visits to the handler. All four reads per run matched the host arguments and replies on relative update 22, 62 updates after creation. Swapping the worlds fails. The measured interval is the only supported long read. Neither path advances autonomous residents, the full scheduler or the rest of the world. Run `timeout 38s python3 -B -m unittest discover -s tests -p test_chl_engine.py -k resident_resume` or the [private comparisons](NEXT-SESSION.md).

## Resuming a CI draw sequence

Run `timeout 10s ./build/chl-engine resume-draws ci level.txt world.sav script.sav gaps.tsv < worker.chl` using closed test copies. This is a read-only continuation for one yielded CHL 8 worker with one scalar global. It verifies the level and town tables, a unique clock record with two related identifiers, the first-session counters, the matching script prefix, the saved frame, its handler and the value produced by the preceding draw. Equal last results are possible for distinct states. This consistency check cannot authenticate a pair. The [comparison tool](../tools/draw_resume_probe.py) also checks the slot metadata, companion hashes and both original exits.

The world supplies the generator word. Each row, **including the first**, supplies a relative script update and a count of non-script advances separated by one tab and terminated with LF. At most 4096 rows and 4096 advances per row are accepted. A missing turn stops before its first draw. `script_updates` counts active turns of the interpreter. The general scheduler and the rest of the world stay stopped.

Two independent CI processes under Wine wrote the first slot at update 42. A fresh process resumed each slot. On the first pair we measured the intervening host advances. With the same counts and changed intervals on the second pair, all 126 returned values and both operands of each request matched the new trace, in order, over 21 updates. Both continuations executed 1052 instructions. The original exits occurred at total updates 160 and 91. The comparison ends when the worker finishes, before the idle portions of these sessions. No campaign state was resumed. The synthetic regression is `timeout 35s python3 -B -m unittest discover -s tests -p test_chl_engine.py -k draw_resume`.

## CI building identity and startup comparison

SYS23 now resolves a retained building by its unique level declaration. A variable keeps the same script identity alive through subsequent lookups. A validity test alone does not. Releasing the last temporary result at the update boundary allows that tail number to be reused. In four closed CI runs with two distinct buildings and two sets of query offsets, all 32 handles and 28 validity results matched. A stable script reference is still distinct from a saved world record. Finished task locals release after the other tasks in that update. The trace lists changes as [number of preceding requests, update, old handle, new handle].

Five initial properties of a newly assigned CI creature now return their measured float values before their first write. The duplicate stack operands survive the query. The script subsequently discards the result. The host checks the same assignment, action and initialization context as before. Eight closed runs checked 40 initial readbacks in addition to the later values. Arbitrary pre-existing creatures remain outside this scope.

The [private comparison](NEXT-SESSION.md) runs the supplied CHL on the current C++ host and compares the underlying POP words and typed PUSH replies against the first eight paired updates of a separate Wine log. Exact agreement includes 1503 operations through the last supported call, then two matching input operands on the pending request. All seven earlier update batches are complete. No result is claimed for the draw, for calls without any observable stack traffic, or for the remainder of update eight. No trace values feed the interpreter. On mismatches the verifier reports the first affected update and index. No exit, graphical, save or campaign acceptance is implied by the interrupted trace.

## CI conditional child waits

The [community VM](https://github.com/openblack/openblack/blob/744c0febf53b128bebc82ba3782dac7be08ee3e6/components/ScriptLibrary/src/LHVM.cpp#L714-L720) suggested testing the timer after a forward boolean branch. Ten fresh exit slots on the local CI installation through Wine distinguish a plain 0.3 s loop from the successful check for a missing creature. The latter starts its interval on the update of the check. When the child is the only runnable task one turn before its deadline it wakes on that turn. With a sibling ending at update 4 or 5 the conditional case wakes at 5 or 6 respectively. The controls compare the order of task signals, actual coordinate bits, instruction counts and the closed script state. These findings are scoped to this short wait. Earlier long and nested timings remain separate.

The actual CI startup trace was **interrupted at 198 seconds** in an isolated profile. Its first eight paired updates show the second player lookup at update 6 and the first pair of draw arguments at 8. The earlier host issued them at 5 and 7. To inspect the prefix, `parse_startup_prefix` requires a successful named entry and a complete return for every requested update. It cannot certify an exit or save. The optional `,trace` mode now records parallel stack transitions for attempts, distinguishes an unused return from a measured value and limits stack recording to 65536 values. Diagnostic tracing is independent of play state.

## CI script draws

SYS25 pops the upper and lower bounds, then returns an integral binary32 value. In this host both operands must be exact integers in [0,65534] and the range must be ordered. The general simulation service advances one unsigned word even for equal endpoints. A draw produces an inclusive result using binary32 rounding before truncation. For example, initial word 34 and interval [0,65534] give 4655, one less than scaling in exact real arithmetic. This is separate from the SDK demonstration clock and generator.

The [script service](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/ScriptFunctions.cpp#L926-L932) and [game data reference](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/Data.cpp#L52-L61) informed the comparison. The native implementation was checked against four CHL 8 runs in the supplied CI installation using Wine. They each covered 12 draws on each of 12 updates and 1180 instructions. The wide-interval session supplied the starting word and interleaving counts. Its 144 observations count as calibration. The remaining 432 compare two repeats and another set of intervals with that same fixed input. All operand words, results, turns and instruction counts matched. Precision and order are exact requirements.

For private comparison, add `--draw-state clock.tsv` before the session flag. This file has two canonical unsigned decimal values per line, separated by one tab and terminated with LF. The first column is the one-based update of a draw, strictly increasing. The first row supplies the starting word before any draws. Later rows give the number of advances by other systems since the last draw on the preceding active update. The first draw on an unlisted update stops before consuming operands. Unused rows are visible through `draw_rows_used`. Reuse `random_state` in a new first row to continue the generator in a fresh process. Limits of 4096 rows, 4096 intervening advances per gap and 4096 script draws bound work and diagnostic memory. These are comparison budgets.

Run `timeout 35s python3 -B -m unittest discover -s tests -p test_chl_engine.py -k draw_clock` or the [closed slot comparisons](NEXT-SESSION.md). The installed entry stops without an authoritative world state. The independent program used for calibration is a different workload. Its input cannot validate the original world's clock, save restoration or random outcomes.

## BW 1.20 presentation commands

The [public BW service table](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/ScriptFunctionTable.cpp) identifies service 290 as a detail request. Four controls in separate BW 1.20 processes verified the 16 argument pairs, their updates, ordering, and the retained scales. Assignments can be reversed independently. `detail_commands` contains [update, handle, subtype, flag]. `resident_detail` gives [handle, flag] in handle order. This applies only to existing script-created residents in the measured presentation host. Inverting all flags left the measured saved fields unchanged, so the detail setting stays in presentation memory. Its persistence and exact original appearance are unknown.

The [Godot client](../runtime/README.md#resident-detail-preview) uses two user-selected meshes. The installed zone probe now submits a detail request at update 6 for handle 26 of subtype 52. It stops with the arguments to SYS349 intact at PC 45186. The zone probe does not establish that the presentation was identical on the original engine.

Two further 27-instruction controls exercised [music start and stop](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/ScriptFunctionTable.cpp#L81-L86). The script owns camera, dialogue and speed, requests wide screen, starts track 53 or 54, and returns to the previous aspect before stopping. The C++ host emits the requested ID, then zero for a stop. Unknown IDs and invalid owners stop with a diagnostic. In the actual zone input the first cue is requested at update 6. SYS290 remains unresolved. See [the Godot audio test](../runtime/README.md#script-music-preview) for the separate synthetic signal check.

Two independent 24-instruction programs ran in the BW 1.20 executable via Wine and the native Linux host. The camera can be acquired before dialogue in the measured scope after SYS445. The opposite order still works. Each test changes the wide screen flag on two subsequent updates while the same script controls the camera, dialogue and speed. Both acquisitions returned true. The saved program, instruction count and closed slot are checked separately from the input arguments and order. The new event list contains the update (one-based), service and flag. This tests the **script boundary**. Audio output, rendered aspect ratio and visible transitions remain unverified.

The [service table](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/ScriptFunctionTable.cpp#L538) and [ownership check](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/ScriptFunctions.cpp#L115-L125) informed the test design. Run `timeout 32s python3 -B -m unittest discover -s tests -p test_chl_engine.py -k presentation`. The [private comparison](NEXT-SESSION.md) also uses a real zone input. The first unsupported request moves from 445 to 44. Append `,trace` to a scene session to see at most 16384 attempted calls as [update, task, script, instruction, service]. A final failed request is still an attempt.

## CI marker expressions

The host can create a marker relative to an existing position via vector addition or subtraction. A signed scalar and a swapped pair may form the offset while two reference words remain on the stack. Each creation rounds horizontal coordinates again. In five-element local marker arrays, a zero-based integral displacement must stay within the contiguous declaration. The next named slot is never a continuation. A player lookup via SYS190 can refresh an existing global only when both handles identify the same assigned object.

Run `timeout 30s python3 -B -m unittest discover -s tests -p test_chl_engine.py -k marker_shift`. Two signed offset controls and two local orders gave bit-identical components for 34 positions on Linux and CI through Wine. The array was read again in reverse on the following update. Another control checked the handle before and after the assignment and all 292 instructions. See [the private commands](NEXT-SESSION.md). This covers script positions, with no inference about visible motion or the identity of arbitrary local objects.

## Companion permissions and action queries

Run `timeout 10s ./build/chl-engine inspect-companion ci --learning < SavedCreature0` on a closed test copy. The reader accepts the observed four- and seven-unit profile layouts, checks both row groups and the learning table, and exposes the first two measured flags. The default report retains its prior shape. The [CI call table](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/src/it/ld/bw/chl/model/NativeFunction.java#L528-L554) and [enumeration](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/headers/Enum.h#L2303-L2325) suggested separate tests for ordinary and magic permissions.

The measured empty-profile sequence assigns a new creature, sets stage 13, populates four ordinary and three magic entries, writes the measured properties and releases script control. At ages 1 through 3, SYS484 can query ordinary keys 0 through 5. The scalar null target was measured only for key 0. SYS510 writes a boolean permission independently of those entries. A nested guard can query the two targets on one turn and retest its condition on the next. Invalid input, a live target outside the measured context and unsupported keys are rejected.

In eight authored Wine sessions the switches produced the same companion results as the host. Swapping ordinary key 5 for key 0 reversed the two corresponding answers. A first closed slot retained the disabled ordinary flag and seven entries. After a cold Continue the program had still finished at 451 instructions, while a second companion file had stage 0, both flags enabled and empty lists. These are observations of different files. The live world state on reload, learning from feedback, behavior selection and the effect of rewards remain unverified. Run `timeout 30s python3 -B -m unittest discover -s tests -p test_chl_engine.py -k companion_learning` for the generated cases or follow [the private comparison](NEXT-SESSION.md).

## Nested CI waits

The measured asynchronous worker yields once, enters an inner exception region and waits five seconds. The scheduler retries the instruction in queue order, visiting both empty handlers each time. The sibling still runs. This scope covers the first wait of the measured form. Other durations, handler side effects and repeated waits inside the same loop require separate tests. The result is expressed in script updates, independent of render cadence.

Run `timeout 30s python3 -B -m unittest discover -s tests -p test_chl_engine.py -k nested_wait`. The [private comparison](NEXT-SESSION.md) checks two starts, five host signals per run, the instruction totals and byte-exact reconstruction of the closed script states. The named reserved initializer is accepted after the null sentinel only for a matching initializer and a finished worker group. Pending tasks still stop the reader.

## CI highlights

Use `--import-highlights world.sav` with a CI scene to supply a counted inventory of stationary highlights, or `--seed-ci initial.sav` to also identify feature types. For the latter, provide a closed control before any scripted highlights have been added. The host rejects flagged additions here. It cannot certify the provenance of a file. The legacy `--identify` still binds types alone. A search without inventory stops explicitly. The reader checks the tag 63 group, consecutive references, paired positions, flags, measured class and distinct identities before reuse. A saved ID, a table index, an object reference and the script's text ID are separate fields.

SYS23 selects in X/Z cells around the search point. The [map traversal](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/MapCoords.cpp#L1066-L1109) and [filter](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/ScriptFind.cpp#L147-L165) suggested tests on opposite sides of a cell edge. Searches at +4.5 m and +7 m in the generated case respectively hit and missed. Changing only Y preserved the hit. The host stops on an unresolved distance tie or shared ownership. Distance ordering among several close candidates still needs an original comparison.

The [archive layout](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/ScriptHighlight.cpp#L601-L634) and [release path](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/ScriptRelease.cpp#L12-L21) informed independent controls. CI SYS265 creates a 0/0 highlight at the requested height. The next update uses terrain height. The signed difference survives in a separate field. SYS327 changes the script ID and category. In the measured single-owner lifetime, SYS152 allows the row to outlive its task. A held reference still excludes it from a filtered search. With no SYS152 the new row disappeared on exit. Reference transfers, global aliases and other classes remain unverified.

Run `timeout 30s python3 -B -m unittest discover -s tests -p test_chl_engine.py -k highlight` for the generated control. The [private comparison](NEXT-SESSION.md) reproduces five authored programs including one built from the stopped query and three independently saved positions. It checks all four result types, instruction counts, unchanged pre-existing rows and the presence or absence of additions. New script handles never predict a saved creation ID. None of the private files are needed for the generated test.

## CI flowers

The scene owns plants independently of temporary object references. CI SYS24 accepts type 48 with subtypes 0, 1 or 2. Multiply X and Z in binary32 by 6553.6 and truncate to a cell coordinate. SYS20 returns the terrain height there, even when the caller supplied a different Y. SYS213 and SYS214 return integer type and subtype, SYS249 returns validity. The 4,096 row ceiling and the 16 MiB input budget bound diagnostic memory. Exhaustion stops execution.

~~~sh
timeout 30s python3 -B -m unittest discover -s tests -p test_chl_engine.py -k flower
timeout 10s ./build/chl-engine inspect-flowers ci level.txt terrain.lnd world.sav
timeout 10s ./build/chl-engine probe-scene ci auto level.txt camera.edt terrain.lnd --import-flowers world.sav --session=0000,dialogue,empty-player,no-import,waits < own.chl
~~~

The last two commands require compatible private copies. Inspection checks the world envelope and reports the measured stationary tag 266 layout. A matching row has a saved identity, a table index, two fixed coordinates and binary32 life, scale and angle. Import reconstructs this component only. A table index is specific to the installation. Imported subtypes stay unknown. New IDs are component-local and allocation starts above all imported IDs. No inventory of moving objects, script continuations, save writer or general world loading is implied.

On Fedora x64, compare four authored programs with isolated CI Wine recordings with `tools/flower_probe.py` as in [the session commands](NEXT-SESSION.md). Match the complete author program first. Compare the typed answers, instruction counts and closed slots. The four programs created 1, 5, 7 and 5 instances. The third dropped the returned handles, including two at the same position. After full process exit, Continue and another 30 updates, all seven retained the same properties and IDs. A fresh C++ import kept them when creating another plant. The installed entry 452 advanced from the 48/2 stop to the next query for 37/0 with `--identify`. The test option `no-import` concerns the player import prompt.

### Community cross-checks

The [CI enumeration](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/headers/Enum.h#L669-L676) and [script types](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/headers/ScriptEnums.h) suggested the three subtype tests. The [native table](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/src/it/ld/bw/chl/model/NativeFunction.java) is a lead for call signatures. The measured SYS23 return tag is 4 (object), even on a miss. No source was imported from this GPL project.

The [profile guard](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/include/chlasm/ScriptEnums.h#L162-L172), [creation branch](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/ScriptCreateOrCall.cpp#L509-L511), [archive tag](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/GameThing.h#L283) and [BW 1.20 call table](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/src/Black/ScriptFunctionTable.cpp#L294-L295) helped isolate the two profiles. BW 1.20 uses 220/221 for these type queries and excludes type 48. The upstream CC0 dedication for community work confers no license on installed inputs. No binaries, original programs, observations or derived resources belong in source packages.

## Tag 105 records in closed CI copies

Run `timeout 25s python3 -IB tools/check_placement105.py build/chl-engine` for the generated cases. An isolated CHL 8 scene may create up to five distinct positions with SYS 24, classes 47 or 12 and subtype 12. The two classes have the same measured position layout. Only the creation probe reports `placement105_classes` in command order. Horizontal inputs use the same fixed coordinates as the earlier placement probe. The supplied height must be finite and in [0,128]. The resulting Y comes from the supplied terrain. Checked operations cover the immediate stack discard, local assignment, validity and position in the creation update or one update later. Handles are local to a run.

With a matching private set, send one unsigned X/Z fixed coordinate pair per line, separated by a tab. Use the pairs in `placement105_cells`.

~~~sh
./build/chl-engine inspect-placements ci level.txt terrain.lnd world.sav --layout=105 < cells.tsv
~~~

The result follows input order. Each record requires tag 105, three matching positions, checked flags and offsets, an unambiguous nonzero saved ID, and a distinct observed record index from 0 to 4. A single optional pair may precede the inner header. The reader rejects other counts and incomplete data. It reports `saved_ids`, `record_indices` and `placement_positions`. The ID belongs to the saved record. It cannot replace a live script handle. No class, external file ownership or complete behavior can be inferred from that record alone. These limits correspond to six closed controls with 22 positions. No saved game or private interpretation belongs in a distributable package.

## Queued calls with arguments

Run `timeout 25s python3 -IB tools/check_join.py build/chl-engine`. The two independent CHL 7 and 8 controls create markers, call a worker with that marker and two distinct finite scalars, and read the results back as horizontal coordinates. Use `--session=0000,dialogue,waits` with `probe-level` to enable this scheduling probe. An ordinary caller has a single frame and an empty exception handler. Each kind 2 worker receives its three arguments through consecutive POPs to its own first three local slots. A suspended parent retains its locals and resumes on the update after its child ends. Concurrent and nested calls have independent task IDs. A failure leaves pending caller/child pairs visible as `blocked_calls`. The existing instruction limit and a maximum of 32 suspended callers bound work and memory. This is a shared diagnostic budget, separate from the on-disk script count.

For each edition we checked a 5-task control (196 instructions, 12 signals) and an 11-task control (504 instructions, 32 signals). The latter reverses the order of the two starts, calls a nested worker and repeats the calls. The reference checks compare the ordered property results per update, the highest task number and the script state at exit. Task attribution within the native reader is also tested against the authored schedule. Wine alone does not provide direct evidence for each internal task ID. To check a private measurement run `python3 -IB tools/join_probe.py READER PROFILE FOLDER` with `--nested` for the larger control. The inputs are copies of an isolated laboratory session. This does not restore a saved scheduler or implement arbitrary host operations.

## Expansion placements on terrain

Use `timeout 40s python3 -IB tools/check_placement.py ./build/chl-engine` to run the generated cases without a game. The fresh CHL 8 scene probe tracks the measured class 8, subtype 7 SYS 24 assignment to the first scalar local of a parameterless script. It accepts up to eleven distinct horizontal cells. The horizontal inputs must be finite and in [0,4096]. The measured vertical input range is [0,170]. In the controls, varying this input at fixed X/Z left the returned height unchanged. Use the same initial terrain to reconstruct positions.

The JSON fields `placement_cells`, `placement_positions` and `placement_changes` contain fixed horizontal pairs, triples of IEEE 754 binary32 words in X/Y/Z order and previous/new temporary handles. Zero means unbound for a handle. The key on each axis is the truncated result of multiplying the input by 65536/10 with binary32 rounding. Keep the integer pairs intact. The reader can check those exact cells against a closed world copy without running a script.

~~~sh
python3 -c 'import json,sys; print("\n".join("%d\t%d"%tuple(p) for p in json.load(sys.stdin)["placement_cells"]))' < probe.json > cells.tsv
./build/chl-engine inspect-placements ci level.txt terrain.lnd world.sav < cells.tsv
~~~

The TSV input contains unsigned decimal pairs separated by one tab, at most 32 bytes per line before LF. Full validation precedes output. A matching record requires both horizontal copies, the measured class and flags, two zero offsets, and a distinct nonzero saved ID. Many other records use the same tag. A match verifies the supplied positions and does not establish their creator, movement, behavior or equivalence of the entire world. The result uses the supplied terrain for Y. A different terrain can produce a different height. Keep all derived outputs private.

## Expansion feature queries and vertical offsets

Use a closed copy of a supported world. The following commands open inputs read-only. The first reports a narrow set of fields. The second runs a fresh script probe and only uses the copy to identify types. It discards saved flags, offsets and VM identities. A diagnostic stop returns 3. Input errors return 2.

~~~sh
timeout 40s python3 -IB tools/check_point.py ./build/chl-engine
./build/chl-engine inspect-features ci level.txt --identify world.sav
./build/chl-engine probe-scene ci auto level.txt camera.edt terrain.lnd --identify world.sav --session=0000,dialogue,empty-player,no-import,waits < input.chl
~~~

Automatic binding requires the measured group of 43 records, a compatible header and town tables. It checks paired horizontal positions, record classes, unique identities and the same declaration labels across all matches. Detection never writes names or follows paths. For smaller author-controlled sets, replace `--identify world.sav` in the scene command with `types.tsv`, or use `inspect-features ci level.txt types.tsv world.sav`. Use one two-digit code, one horizontal tab and an ASCII declaration label per line. Labels are case insensitive, up to 128 characters from letters, digits, spaces, underscores, parentheses or hyphens. No leading or trailing spaces. Codes and labels must be unique. The 2 KiB budget exceeds four maximum lines. A generated example follows.

~~~tsv
90	Test Ring
89	Test Hub
43	Test Peg
44	Test Post
~~~

The JSON array `feature_records` contains subtype, one-based row across ordinary and animated feature declarations, and the primary mask. A fourth element is present for the switch or vertical word where measured.

| Code | Limit | Verified interpretation |
| --- | ---: | --- |
| 90 | 32 | Exact X/Z match through SYS 23. One direct local may be reused. SYS 291 selects 0 or 64. |
| 89 | 1 | SYS 48 with radius 15, observed horizontal distances up to 5 and Y from 0 to 3. SYS 291 precedes SYS 418. Both copies of the latter mask must agree on 8 for false or 0 for true. |
| 43 | 1 | Indexed SYS 23. The fourth field holds a binary32 offset as an unsigned word. |
| 44 | 9 | Shares the ten-element array with type 43. Only the first Y word changes. The second stays at positive zero. |

The limits describe the measured sample. For type 90 the two negative validity controls were more than 1,400 units away. A closer miss or a competing candidate within ten units is inconclusive. These distances are conservative exclusions. No collision radius was inferred. The indexed loop accepts a declared ten-element local array, a fresh adjacent cursor and paired reads and writes of property 26 with measured deductions of 2 or 8. The engine rejects unsupported variants before entering the loop. `array_changes` records handle acquisition and release in slot order at return. `offset_reads` and `offset_writes` pair declaration rows with binary32 words in execution order. All these checks leave `world_loaded` false.

## Expansion local references and world records

Run `timeout 40s python3 -IB tools/check_local.py ./build/chl-engine` to test generated scenes and saves. Use a closed copy of a level and its matching world file for the two read-only queries below.

~~~sh
./build/chl-engine inspect-animated ci level.txt world.sav
./build/chl-engine inspect-abodes ci level.txt world.sav
~~~

Both commands verify the world header and town tables. Each record in `animated_records` or `abode_records` contains the class (3 or 2), one-based declaration row and the measured mask (0 or 64). Feature numbering includes ordinary and animated feature declarations. Building numbering counts only abode declarations. The queries cover up to five unit-scale animated declarations and 25 isolated buildings in the observed record classes. A building must be inside the 20-unit margin and more than 20 units from other buildings. A coordinate can occur in unrelated records. The query requires paired coordinates, a matching record class, finite heights and unique IDs. Unknown or ambiguous candidates fail the whole query. No save is written.

The fresh CHL 8 scene probe tracks one direct local, the first slot of an unparameterized frame. It accepts a zero displacement followed by the measured seven-argument radius query, a single candidate within 1.5 units (0.001 rounding allowance), radius 10, height 0 through 6 and no exclusions. Array offsets, multiple active bindings and copying the handle through a different variable are outside this scope. The 7-write and 5-row limits match the largest separate controls. For buildings, the observed settings require a radius-2 search and a unique isolated result. The ordinary point query has no verified building setting.

`local_changes` contains previous and new temporary numbers. Zero denotes the unbound slot. `local_rows` records the feature row for each assignment, including self-assignment. Within one update a repeated query can return the same number. Across updates the held number remains valid and a released tail number can refer to a different object. For example, in one control the same number was observed on three different rows. Never use these numbers as persistent IDs. The probe models this limited case only. The observations do not establish a general allocation algorithm.

`animated_settings` and `abode_settings` contain row and mask pairs in command order. A single SYS 291 write per selected row is supported. The 15 generated programs in isolated host profiles compared 89 changes including release, 77 feature and 58 building readbacks and 73 writes. Four cold starts checked the completed scripts without replay. In total 195 records matched in 19 saves. These checks cover one saved bit and no physical or visible effect. The opt-in expansion trace reaches 940 instructions before a different local assignment at PC 2642. It leaves the world unloaded.

## Reading expansion static settings

Use `timeout 40s python3 -IB tools/check_static.py ./build/chl-engine` to test generated files offline. For a closed test copy run `./build/chl-engine inspect-static ci level.txt world.sav`. The two inputs must belong together. This check is read-only and cannot authenticate the origin of a pair.

`static_records` contains triples of subtype, one-based row within that subtype in declaration order, and a mask from the saved record. Only isolated supported declarations of subtypes 30 and 34 within the measured coordinate range are considered. Objects within 20 units of another declaration of the same subtype are skipped. The inspector checks up to 12 isolated declarations in a world of up to 16 MiB. It requires two identical positions 18 bytes apart, a matching height, subtype tag, recognized flag layout and unique record identifiers. Missing or ambiguous positions fail the entire inspection. The rows have meaning only with this level.

Three controlled assignments on 12 objects gave the same three fields on five exits, including two cold starts. SYS 291 set bit 6 when its argument was one. Bits 4 and 5 were set when the corresponding arguments to SYS 161 and 162 were zero. The inspector returns only those bits, masked by 112. A saved mask alone cannot prove which commands ran. Other bits, presentation and physical interaction were not evaluated.

In the fresh scene probe, `static_commands` records opcode, temporary handle and value. `static_settings` emits the predicted mask only after a full 291, 161, 162 sequence for the same object. Partial sequences, repeated writes and unsupported references stop explicitly. The commands do not update a file or restore a complete scene.

## CHL 8 object arguments and simultaneous callers

Run `timeout 40s python3 -IB tools/check_handoff.py ./build/chl-engine` to exercise this subset without a game. The test generates a level, a camera and a terrain. It checks both town orders, a local reassignment before dispatch, a child writing across a yield, and a second caller while a previous call still waits. Unsupported targets, aliases, parameter bindings and unfinished snapshots must fail before consuming an unsupported operation.

In the measured update six, four tasks were already queued. Only the first new asynchronous child receives a town reference in its first local. Up to seven argument-free siblings can follow. The caller can change its own variable without redirecting the child. Two controls with five siblings start a second synchronous call at the tail. The root resumes first on update seven or eight, depending on whether that call yields. The two handlers and task IDs remain distinct. At an early stop, `queued_tasks` counts ready and deferred tasks. A separately waiting root reports its dependency in `root_waiting_for`. The identifiers belong to one invocation. They cannot be used as pointers or as persistent entity IDs.

Five private runs of generated scripts in isolated test profiles gave 408, 563, 625, 595 and 581 instructions. The reference verifier checks all 157 coordinate signals in update and task order, both assignments, the slot 6 changes and both local releases. Only the finished three-entry global tables with the checked sentinel, guard, initializer and measured task shapes are supported. The verifier never binds a saved handle to a running instance.

Two other runs stored distinct, unambiguous building results from SYS 23 in empty scalar globals. Three reading orders matched on validity and X across two yields. The reader rejects an ambiguous lookup and a second reference write into an occupied building slot. There is no proof of persistent interaction flags or a complete building lifecycle.

## Reading an expansion companion

Run `timeout 40s python3 -IB tools/check_stage.py ./build/chl-engine` for generated inputs. For a private copy of a closed test slot run `./build/chl-engine inspect-companion ci < SavedCreature0`. Input is binary. Use cmd.exe for redirection on Windows. The reader accepts a narrowly measured revision 50 layout with a seven-unit name and two 40-row tables. It consumes at most 6,007 bytes, including one excess byte. The measured layout uses 5,978 bytes plus four bytes per distinct entry in two lists, up to seven entries in total. The reader checks row boundaries, unique keys, list sizes, local anchors and trailing flags. It cannot authenticate ownership, verify all opaque bytes or attach a saved handle to a new scene.

`stage`, `elapsed`, `active_rows`, `nonzero_rows`, `tail_flags`, `action_lists` and `property_bits` describe one exit. The three property values retain their binary32 words. Two controls at different positions gave the same 33 active rows after stage 13. Stage 12 gave 31. Five cold starts showed a distinction between the first and second exit. The stage and active row count were zero on the second exit, and previously populated lists were empty. The three trailing flags retained their first values. In the inverted control the field correlated with key 1 retained zero, while keys 32 and 35 reverted. These observations refer to the closed files. They cannot establish which process changed a value or whether every slot follows this pattern.

The scene probe accepts SYS 201 for stages 12 and 13 immediately after an observed assignment and key 20 write. Stage 13 permits distinct enabled, unit-weight SYS 68 commands. The probe preserves order within each group. Four additional keys were checked after writing. A request to set key 4 to one returned zero in the host, so the reader stops on this request. A release through SYS 152 is restricted to the measured initial settings. Within the first nine updates after release, keys 20 and 32 step by +27 and −1302 binary32 units respectively near 1.0. With contextual hints disabled neither change disappeared. These observations give no general rule for learning or future updates.

The public test also covers nested starts after a wait. The second task wakes on update five. Up to three parameterless children join the current queue after the existing siblings. An earlier synchronous call keeps its own ID while suspended. The four measured orderings used 324, 293, 325 and 353 instructions. Independent scalar and array controls checked 38 readbacks after direct positive-zero writes. A nonzero immediate remains unsupported.

## Expansion point and radius queries

The native reader checks the declaration class, radius, height range and exclusion flag before a lookup. SYS 48 is limited to radius 2 for isolated class 2 declarations and radius 10 for the two measured class 33 subtypes. Cases within 0.01 of the boundary, ambiguous matches and nearby clusters are refused. Returned row indices start at one within each declaration group. Zero indicates a miss. An engine handle has no cross-update identity guarantee in the original host.

For SYS 23 in an expansion scene, the accepted point region covers offsets up to 1.75 plus 0.001 for input rounding, at heights from 0 to 160. It covers center declarations as well as other buildings. Coincident declarations in one town can supply the same immediate X read. Requests for an ambiguous object ID still stop. Do not extrapolate this region to a building footprint. The 1,026 private checks compared success or absence and included 876 X readbacks. No graphics, navigation, or changes to building geometry were verified.

## Expansion state and identity

Run `timeout 40s python3 -IB tools/check_ci.py ./build/chl-engine` without any game files. In a separate private folder use `./build/chl-engine inspect-scene ci level.txt world.sav` to read a matched expansion slot. The command accepts copied inputs, checks the level, town tables and measured suffix structure, and returns `help_enabled` as 0, 1 or null for unknown. Ambiguous tags and out-of-range values are errors. A matching suffix on its own cannot authenticate a save. Always keep the script, level and world companions from the same closed profile together.

In two opposite sequences SYS 246 was read back by SYS 193 immediately and on the next update. Two separate cold starts confirmed both values. In each, a new process read the field 139 updates after the first exit, with 178 prior and 561 remaining instructions. The read-only probe checks the result against the second exit. It makes no claim about which hints appear on screen or the lifetime of unrelated state.

Seven synthetic probes cover a class 12, subtype 0 request at the original request position after two or three updates. Only a scoped opaque handle is allocated. Validity and player assignment are distinct. With no SYS 80 command, player 1 still returned zero. With explicit assignment the same handle was returned through age four. SYS 18 and 19 for key 20 are restricted to the observed write of 1 and readbacks. An adjacent discard consumes the initial read without guessing its value. Live uses of the unknown value stop. A single measured DUP pair preserves the typed arguments across that query.

The handle has no presentation, position, behavior or portable save identity. Do not treat it as a reconstructed entity.

## Cooperative CHL 8 controls

Use `timeout 40s python3 -IB tools/check_schedule.py ./build/chl-engine` to check the public fixtures offline. No game installation, graphical host or account is required. The command checks the normal CLI and its rejected inputs. For a private, matching set of copied inputs the additional policy is explicit.

~~~sh
timeout 15s "$ENGINE" probe-scene ci 452 "$LEVEL" "$EDITOR_DATA" "$TERRAIN" \
  --session=0000,dialogue,empty-player,no-import,waits < "$CHL"
~~~

The flags assume an empty player and an unavailable import. The result is a diagnostic trace. The earlier reader d0189aa stopped before SYS 24 at 378 instructions. Reader db69b71 stopped before SYS 201 after 396 instructions. Reader 45b68c8 stopped before the first asynchronous town argument after 803 instructions. Reader 9601e2a stopped at SYS 291 after 857 instructions. The current reader stops before resolving a local reference at PC 2576 in update six after 874 instructions. Task 5 is active and ten tasks are queued. The root is waiting for task 14. The probe leaves the arguments on the stack and returns status 3. The earlier options still stop before SYS 190, SYS 243 or the first sleep. The original host was observed separately with fresh synthetic scripts. Its campaign was not used as a trace oracle.

The following results are exact. `x_dispatch` pairs each marker X word with its update and task ID, starting at update one. After a restore, updates are relative to the exit snapshot. The C++ queue never advances the world's clock. Its only cooperative waits cover an argument-free child of two starts, an empty handler, and the measured literal loop. Durations are discrete observations. Interpolation between the two delays is unverified.

| Control | Observed updates | Total instructions |
| --- | --- | ---: |
| 0.3 seconds entered at update 2 | 5 and 6 | 233 |
| 0.3 seconds entered at update 3 | 5 and 6 | 231 |
| 9 seconds entered at update 3 | 91 and 92 | 575 |
| Same control closed at 42, then restored | 49 and 50 after restart | 350 + 225 |
| Parent tests object validity until available | 4 misses, success at 6 | 200 |
| Same guard with one synchronous call | caller resumes one update after return | 232 |

The exit script includes a timer value of 43. Only one task remains. Its restored, empty handler may yield once after waking. The engine requires an independently checked world companion for the two marker queries. A finished guard script can retain a trailing reserved initializer after the declared object. The reader checks the null sentinel, name, type, value and absence of live tasks before accepting that form. It preserves those bytes on rebuild.

Separate probes verify three zero timers at ages zero and one update, 19 scalar and 19 indexed readbacks, and an 18-iteration loop. Array offsets must stay within the following LHVMA slots. Only the measured integer conversions, zero-initialized destinations, two local counters and nested empty handlers are supported. Each measured loop back edge yields and visits both handlers. The 18 marker values were read at update 20 after 719 instructions. No general scheduler, object factory, creature state or complete saved world is claimed.

## Missing import in an explicitly empty expansion profile

`probe-scene ci` accepts `--session=0000,dialogue,empty-player,no-import` for the measured case of player 1 with no import available. After a negative presence check the reader consumes one position request and reports missing_import_at. Both test copies stayed empty before, immediately after and for four subsequent updates. See `tools/profile_probe.py`. There is no filesystem lookup or successful import. Without the second assumption the probe stops at SYS 243. Without either assumption it stops at SYS 190. No profile is selected automatically.

## Empty groups, resident settings and time of day

In the base scene, SYS 56 updates an empty group with the observed pairs (1, 3) or (2, 4) and calm zero. The inspector reports matching empty records in save order with fixed x, fixed z, height bits, inner, outer and calm values. It checks all three copies of the position. It does not reconstruct membership.

For the three measured resident subtypes the host uses float values for keys 8 and 16. The latter is only bound on subtype 52 for ages 6 and 8. Scale writes have a range of 0.7 to 1. Reads after a write are limited to that update and the next. The age setter invalidates the previous scale. The diagnostic interpreter treats an unknown initial read and its adjacent plain discard as one pair, counts both instructions and lists each handle and key under discarded_initial_reads. It supplies no substitute number. If the script uses an unknown result it stops.

The default 1.20 profile maps script hours and internal hours on two piecewise linear scales. Each intermediate rounds to binary32. The reader accepts hours in [0,24), maintains a separate day switch and compares exact bits through two updates. The saved day field is only recognized for the observed default settings. A stopped clock was tested across a cold restart. No claim is made for visual sky rendering, lighting, long-term clock drift or custom day lengths.

`python3 -IB tools/check_scene_host.py ENGINE LEVEL EDITOR LANDSCAPE OBSERVED` verifies six isolated programs and eight exit copies, including two restarts. A successful comparison does not imply full playability.

## Explicit camera exclusion input for version 1.20

~~~sh
chl-engine probe-zone bw120 auto level.txt camera.edt terrain.lnd near.exc far.exc --session=0000,dialogue < own.chl
chl-engine inspect-scene bw120 level.txt world.sav
~~~

Pass one to four local files. SYS 142 looks up a whole NUL-terminated name at the start of a string in the CHL data section. Only ASCII letters, digits and underscore plus .exc are accepted. Names are case insensitive. Duplicate names fail. No file is opened on behalf of the script. Missing inputs stop execution before a change.

The reader accepts v1 point tables with 3 to 1,024 points (a 12 KiB coordinate buffer), finite components in 0 through 5,120, two bounds in 0 through 500 and an empty auxiliary object list. The four-file limit bounds this diagnostic invocation. A command replaces the current table and enables both leading switches. The output contains the point counts in command order and the final unsigned 32-bit words. Store outputs privately.

The read-only scene inspector validates revision 183, the initial map and towns without executing CHL. It omits mobile validation explicitly. An empty zone array means that no active table matching the measured layout was identified. Ambiguous active tables fail. The two host controls in `tools/zone_probe.py` compare the saved settings and coordinates after a single change, a replacement and a cold restart. Camera movement, clipping and populated dynamic exclusion lists are outside this check.

## Visibility of empty camera bookmarks in 1.20

In a bound scene, SYS 326 accepts integer selectors 14 (show) and 15 (hide). SYS 327 returns a true boolean for either selector in both states. The reader reports commands, query keys, replies and the final flag separately. Before a command or a recognized saved value, visibility is unknown. Other selectors stop the probe.

Supply a closed world copy before the session option to recover the initial flag. For revision 183 the reader requires the existing town and mobile checks plus a 640-byte trailer with eleven empty records, sentinel fields, a boolean and a specific settings layout. An unfamiliar trailer leaves visibility unknown. A non-boolean flag in a recognized layout fails the read. The reader does not infer a drawn marker or a target.

`python3 -IB tools/bookmark_probe.py ENGINE LEVEL EDITOR LANDSCAPE OBSERVED` compares two private host traces, two cold restarts, four matching exit slots and fresh reader processes. It needs no writable installation. The public counterpart is in `tools/check_world.py`.

## Mobile object controls after 48f2985

For the initial 1.20 level only, the reader binds a unique stationary type 8, subtype 52 candidate. Fourteen requests under the original host yielded ten hits and four misses. All 42 position components and the handle sequence match the C++ probe. It refuses overlapping candidates, unmeasured transforms, unknown radii and points within 0.01 of the boundary. The first request can exclude scripted objects. After a setting change, that exclusion is unverified. No general nearest-neighbor rule is claimed.

The following form also recovers the two interaction settings on a matching closed world copy. It requires the complete town index, revision and map, two matching positions at a measured distance within the record, the observed record tags and a supported flag combination. A changed location, an unknown record shape or unsupported bits cause rejection. Selection uses the initial scene. No movement, general inventory or whole save is restored. The optional world here restores selected fields before executing a **fresh** probe. It never advances an existing save file.

~~~sh
timeout 15s "$ENGINE" probe-scene bw120 auto "$LEVEL" "$CAMERA" "$LND" "$WORLD" --session=0000,dialogue < "$TEST_PROGRAM"
timeout 20s python3 -IB tools/mobile_probe.py "$LEVEL" "$STOP_AT_51" "$OBSERVED/mobile/bw120" "$ENGINE" "$CAMERA" "$LND"
~~~

The second check uses the archived stop from 48f2985, the original trace and four sibling controls. A separate reader process inspects each closed world without replaying the commands that set the two flags. All four combinations agree. The 6b793ef trace stopped at SYS 326 after 1,225 instructions. The earlier preview below describes 48f2985.

## External scene inputs

~~~sh
timeout 15s "$ENGINE" probe-scene "$PROFILE" "$ID" "$LEVEL" "$CAMERA" "$LND" --session=0000,dialogue < "$CHL"
timeout 20s python3 -IB tools/bindings_probe.py "$PROFILE" "$ENGINE" "$LEVEL" "$CAMERA" "$LND" "$PRIVATE/observed"
~~~

The first command consumes caller-provided files read-only. Source all four from one verified installation and level. The directory, dimensions and entry checks cannot authenticate which landscape the caller selected. The CLI reports a completed probe with exit 0, an input error with 2 and a partial trace with 3. Treat the JSON as private. It contains operand and position values. The second command replays locally recorded controls. For a public check use `tools/check_world.py` and an engine path alone.

* The first EDT block supplies 556 or 597 indexed focus records in the two measured layouts. Reads use the stored binary32 components. Eight indices were requested in both orders per edition. Other editor layouts, address fields, camera animation and later blocks are outside this reader.
* Geometry uses the same block ownership as the SDK. It requires a consistent 32 × 32 directory, at most 255 blocks, 256 pages and 16 MiB. Missing neighbors contribute zero. Material data is skipped. On measured 1.20 ground queries, choose the terrain triangle using 16 fractional bits and interpolate using the top eight. Continuous interpolation missed the predefined 0.0003 height tolerance on three slopes. The revised queries match exactly, including the near-diagonal case. Only three measured type 4 subtypes have placement bindings. No movement or flock simulation runs.
* For 1.20 the scene accepts isolated building queries within 1.5 units and up to 32 units of vertical input. Require no second declared building within 20 units of the center. All 63 lookups on seven buildings agree in X/Z. One building had a different Y from the initial terrain. The reduced reader check compares identity without claiming dynamic building height. Zero-duration timers expose the observed values at creation and one update later. Further elapsed-time queries stop.
* Creature Isle supports offset-zero indirect marker writes to declared globals. The optional suffix `,empty-player` explicitly selects the measured empty test profile for player 1. Omit it for an unknown profile. It never establishes whether a real save has a creature.
* With explicit policy and both extra inputs the 1.20 entry stops at SYS 51 after 1,216 instructions. With level text alone it stops at SYS 27 after 449. Creature Isle stops at SYS 190 after 104 in either case. Under the additional empty-player assumption it stops at SYS 243 after 113. These are native partial traces with a synthetic session policy. No whole world or playable campaign is loaded.

## World fields, camera commands and script dispatch

Build with `cmake -S engine -B build -DCMAKE_BUILD_TYPE=Release` and `cmake --build build --target chl-engine -j1`. The reader needs C++20 and no graphical engine. These probes are read-only. Work from a copy of one closed slot. A CHL script companion and world from different saves can have matching headers. Use a verified slot archive and keep its entire tree. The standalone reader cannot authenticate this association.

~~~sh
timeout 35s python3 -IB tools/check_world.py "$ENGINE"
timeout 20s python3 -IB tools/world_probe.py "$PROFILE" "$ENGINE" "$LEVEL" "$PRIVATE/observed"
timeout 15s python3 -IB tools/dispatch_probe.py "$PROFILE" "$ENGINE" "$PRIVATE/observed"
"$ENGINE" probe-world "$PROFILE" auto "$LEVEL" "$WORLD" < "$TEST_PROGRAM"
"$ENGINE" probe-world "$PROFILE" 1 "$LEVEL" "$WORLD" "$SCRIPT_SNAPSHOT" < "$TEST_PROGRAM"
"$ENGINE" probe-camera "$PROFILE" auto "$POSE" < "$CAMERA_PROGRAM"
~~~

The first command generates its own data. The next two replay private host observations. The examples on the last three lines require matching test inputs. Task 1 is specific to the sleeping control. Success exits with 0. Bad inputs exit with 2. A recognized but unsupported operation returns a partial trace and exits with 3. No command writes a game save.

* For matching first levels and revisions 183 or 199, the bounded 16 MiB reader checks the map name, the complete set of town IDs, fixed-point position matches within two units per axis and sixteen repeated field counts. The table detector is a partial structural recognizer. It cannot certify a whole world. `town_desires` reports [town ID, slot, saved base bits or null, current boost bits]. Values are unsigned representations of binary32. `boost_changes` stores the ordered [ID, slot, requested bits] writes. A later boost replaces the earlier one. Reads require a base. Slot 5 changes on its own and reads after a step are refused. Slots 5, 6 and 8 have write controls. The 24-second restart comparison measures reads only for slot 6. Other simulation state is unknown.
* Camera input is six little-endian binary32 words in position XYZ then focus XYZ order. The first six reads seed a test. The next 24 must match the independent host trace bit for bit. Commands apply on the next update. No rendered image or user camera feel is inferred. A position influence binding records typed arguments only. Its field has no model.
* The entry interpreter runs a bounded queue of up to eleven three-argument starts and two zero-argument starts from a root task. Local frames and object handles are isolated per invocation. A particular four-operation backwards validity guard yields at most twice. The single-sleeper path rejects saved handles and unrelated handler shapes. The extra reserved pair observed in CHL 8 is checked against the program and accepted only after tasks finish. This does not support arbitrary task trees, suspended operand stacks, or a full host.
* The independent counts for dispatch are 115 instructions for three tasks, 461 for twelve and 499 for fourteen in both editions. The full town control runs 1,173 instructions. A separate process resumes using the first exit only. The independently observed second exit is used solely for comparison.

At 3bd3668, with level text and explicit session policy only, the two entries stopped after 449 and 100 instructions. Later readers can resolve the measured CHL 8 reference setup. These counts are historical. Synthetic controls never raise a campaign coverage grade.

Build the independent command-line reader with CMake and a C++20 compiler. The offline preview ships a reader and the black-box checks for each host. It accepts files supplied by the caller. Never put a level, a generated probe derived from it, or a trace in a source checkout.

~~~sh
cmake -S engine -B build/native -DCMAKE_BUILD_TYPE=Release
cmake --build build/native --target chl-engine -j2
ENGINE="$PWD/build/native/chl-engine"
python3 -IB tools/check_level.py "$ENGINE"
~~~

In the extracted Windows kit use `py -3 -IB -X utf8 tools/check_level.py Windows/chl-engine.exe`. The same check works on Linux with `python3 -IB tools/check_level.py Linux/chl-engine`. It generates its own levels, including names with spaces and non-ASCII characters, and never opens a game installation.

## Reader contract

### A saved task

~~~sh
"$ENGINE" inspect-save "$PROFILE" "$SNAPSHOT" < "$CHL"
"$ENGINE" probe-task "$PROFILE" "$TASK" "$SNAPSHOT" < "$CHL"
timeout 95s python3 -IB tools/check_tasks.py "$ENGINE" "$PROFILE" "$CHL" "$SNAPSHOT"
~~~

Work on copies. Select the decimal task ID from the same snapshot. The loader matches the edition and program prefix, reconstructs the saved bytes, and then supplies the verified program, PC, globals and locals to the same interpreter used by the entry probe. An ID is scoped to one snapshot. A saved object handle stays opaque. No handle is rebound to a new scene object.

The probe steps one cursor in private memory without emitting an updated save. A waiting parent stops before its call. Sleep, calls, handler transitions and backward branches that require scheduling stop in place. Unsupported task kinds and operands produce a typed stop without consuming the offending instruction. Finite float comparisons use the existing scalar operations. Positive and negative zero compare equal and retain their distinct bits on a read. No timer advances. The saved counters and isolated instruction count remain separate. The batch check uses a fresh process for each selected task and accepts 1–128 tasks per snapshot to bound launches. Logs containing returned stack values must stay private.

Recovery checks exercise a saved local whose value differs from a fresh start and a suspended parent with a child. The private checks also compare the restored profile tree to the original copy. A matching directory proves byte preservation. Execution of concurrent tasks and world restoration in the independent engine are still open.

### A single sleeping task

Use `"$ENGINE" probe-wake "$PROFILE" "$TASK" "$SNAPSHOT" < "$CHL"` on a private copy. This opt-in probe predicts a wake boundary for exactly one saved task. It requires the observed sleep flags, an empty stack, an empty iteration handler, no pending child and a literal PUSH, SLEEP, JZ loop. A mismatched sequence, expired timer or unsupported duration stops before changing the cursor. The short delay sweep covers positive values through two seconds. A separate experiment verifies the 18-second case. Longer waits and intermediate durations above two seconds remain outside the probe.

The timer includes two units of bookkeeping. The probe subtracts the elapsed count from the truncated binary32 product of the duration and ten. Each remaining update accounts for a return from the handler and the three loop instructions. `wake_updates` is a relative prediction. The VM follows the fall-through path until the next boundary in private memory. Neither the global clock nor the saved file changes. Code 3 still denotes an unresolved operation, even when the wake prediction agrees.

### Host controls

The Wine recorder runs silently. It receives no host PulseAudio socket or
sound device. Selecting a playback sink alone still allowed input streams.
Use the same silent sandbox for private test wrappers. The interactive
launcher keeps its own audio setup.

The two experiments use separate, freshly generated programs. The recorder writes only to disposable laboratory profiles. Use a fresh profile for each edition and each control. Close the first influence run normally during the wait, then reopen the same observation once. Keep both exit snapshots, the program, logs and hashes private. For the scope control, close after the fourth signal.

~~~sh
timeout -k 8s 230s python3 -IB tools/observe_wine.py "$PROFILE" --objects --control influence --seconds 195
timeout -k 8s 230s python3 -IB tools/observe_wine.py "$PROFILE" --resume-influence "$ID" --seconds 195
timeout 20s python3 -IB tools/influence_probe.py "$PROFILE" "$RUN" "$ENGINE"
timeout -k 8s 230s python3 -IB tools/observe_wine.py "$PROFILE" --objects --control scope --seconds 195
timeout 20s python3 -IB tools/time_scope.py "$PROFILE" "$SCOPE_RUN" "$ENGINE" "$LEVEL"
~~~

For the marker experiment both original hosts under Wine reported a distinct object, radius 30 and two zero flags. The three offsets returned zero before creation. The center, a point 15 units away and a point 32 units away returned 1, approximately 0.399512 and 0, for both raw flags. All six result words matched at the next update and after a complete restart. From two separate exit states at tick 71 the independent reader predicted an additional 110 updates before the next host query. Both reopened hosts emitted the signal at that update and ended with 977 instructions. The native object table binds a new typed handle to the marker in this case. It refuses field queries without world state. No interpolation rule is inferred from three samples.

With `--session=0000,dialogue,waits`, the level probe can count up to 32 simple short waits in one automatic task with a trivial handler and one initial yield. Each delay is bounded to two seconds. For three half-second waits before, during and after a game speed scope, both hosts emitted four markers at updates 2, 6, 11 and 16. The reader reproduced the intervals, 12 coordinate words and 131 instructions per edition. The first wait already has one elapsed update. The speed scope requires the same camera owner for its lifetime. The experiment does not establish a real-time speed multiplier, the behavior of speed changes or frame pacing. Ordinary level entry keeps delay evaluation disabled.

### An initial level

~~~sh
"$ENGINE" probe-level "$PROFILE" "$ENTRY" "$LEVEL" < "$CHL"
"$ENGINE" probe-level "$PROFILE" "$ENTRY" "$LEVEL" --session=0000,dialogue < "$CHL"
~~~

Use `bw120` or `ci` with `auto` or an independently identified positive entry ID. Omit the optional session flag to stop before profile queries. Four binary digits supply the caller's answers for skipping the tutorial, skipping training, retaining a prior companion and already having one. The two isolated fresh profiles returned four false values. No personal settings are detected or written. The optional suffix enables an in-memory dialogue session. The active script may acquire the camera once, and must release it before closing the session. A second request while occupied returns false. Ownership only governs these calls. There are no rendered messages, animations, camera transforms or clock updates.

The native reader extracts the initial declarations from a bounded text stream. A single matching LOAD_LANDSCAPE declaration identifies the terrain convention. Its string is never followed. The level must contain a town. Accepted data includes CREATE_TOWN, CREATE_ABODE, CREATE_ANIMATED_STATIC and CREATE_NEW_FEATURE with the operand layouts exercised by the tests. Other directives are outside this index. The index represents initial coordinates only. The reader does not apply world changes, execute the level file, pair an arbitrary program to a revision automatically, or restore a running world.

The byte budget is 2 MiB. The initial limits of 256 towns and 2,048 buildings and features each bound linear searches over untrusted input. The declaration range is the 32 × 16 × 10 grid on each axis. Requests for new markers retain the narrower tested interval 0–4,096. A single entry has a 100,000 instruction budget including handler visits. Histories and object tables are bounded at 4,096 entries each.

| Service | bw120 | ci | Scope |
|---|---|---|---|
| Player setting | 254 | 247 | Ordered boolean requests for player 1. No influence calculation. |
| Town search | 51 | 48 | Class 9, subtype 5000, inclusion enabled. One horizontal candidate or a verified empty selection. Overlap and distances within 0.01 of the boundary stop execution. |
| Building or feature search | 26 | 23 | Class 2 within one unit of a unique declared center or class 3 at an exact unique center. Subtype 5000. No guessed footprint. |
| Marker position | 23 | 20 | Three coordinate words. X and Z use the measured horizontal conversion. Y preserves the request. |
| Profile questions | 460–463 | 452–455 | Explicit four-bit host input. |
| Dialogue | 120–121 | 114–115 | Acquire, repeat and release for the same script. |
| Camera | 30–31 | 27–28 | Exclusive ownership within a dialogue. |

Use the exit status and the JSON stop field together. Code 0 means the selected entry reached its end, code 2 indicates an invalid input or exhausted structural budget, and code 3 identifies an unsupported operation with the unconsumed stack. The `town_ids` array uses declared keys, including zero. A missing candidate appears as JSON null. Feature rows are numbered from one in declaration order. Script handles live in a single invocation. The host trace confirms the presence and type of returned objects. It cannot certify the identity of every world object by a transient handle.

## Laboratory reproduction

Use a fresh scratch profile for each control. The isolated recorder overlays only the program generated by this repository. For `LEVEL`, supply a read-only copy of the exact initial declaration file from the same edition. The modes are `towns`, `select`, `buildings`, `policy`, `scene` and `height`. Preserve the private observation path printed by the recorder as `RUN`. Exit normally once.

~~~sh
timeout -k 8s 230s python3 -IB tools/observe_wine.py "$PROFILE" --objects --control "$CASE" --seconds 195
timeout 15s python3 -IB tools/town_probe.py "$PROFILE" "$LEVEL" "$CASE" "$RUN" "$ENGINE"
~~~

| Observation on Fedora under Wine | bw120 | ci |
|---|---|---|
| Direct town controls at two heights, positive / total | 12 / 13 | 18 / 19 |
| Independent selections including offsets, matched / total | 15 / 15 | 21 / 21 |
| Saved and native selection instructions | 195 | 267 |
| Building results present / attempted | 17 / 21 | 12 / 21 |
| Feature centers before unsupported offset | 14 | 15 |
| Exact marker XYZ words | 36 / 36 | 36 / 36 |
| Session instructions in both readers | 22 | 22 |

The catalog calls the class 2/3 lookup result a float. Both actual hosts returned object tag 4, including for the null handle. Searching for script-created markers produced five null handles per edition despite successful direct reads. Querying the marker X property on returned towns gave zero throughout. These observations prevent extending one object's property rules to another class. On the building sweep the native reader stops at the third request, 1.25 units away. The engine's true footprint remains unresolved. The scene sweep stops before assuming an empty distant match. Synthetic tests exercise camera release independently.

With the initial declarations and measured fresh-session flags the base entry stops before SYS 341 after 210 main-path and three handler instructions. The expansion stops before SYS 1 after 60 main-path and one handler instruction. Earlier reader a1f2980 stopped at SYS 60 and SYS 122 respectively. Neither result establishes campaign play. The [cross-platform evidence](../evidence/sdk-level.json) covers original test data only.
