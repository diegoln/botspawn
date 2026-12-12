# Step 1, geometry: concepts brief

* **Author:** Elephant (Claude), for Diego
* **Date:** 2026-12-03
* **EGM phase:** Brainstorm, step 4 (hand-off gate). Waiting for the owner.
* **Input:** [brainstorm_intake.md](brainstorm_intake.md) (context, spike,
  anchored working hypothesis, the owner's four answers).

## Reviewer status

Every reviewer ran as a fresh general-purpose subagent with no conversation
history, reading its persona file from EGM at commit `41e31c5`, told to be
read-only, and pointed at the intake and the files it links (see
[../README.md](../README.md#where-we-adapt-egm-and-why) for why this route
and not the plugin).

| Reviewer | Persona | Mode | Status | Findings (B / M / N) |
|---|---|---|---|---|
| Adversarial contracts critic (owner's answer 4) | design_critic, scoped to contracts and checks | Review | completed | 3 / 13 / 7 |
| Structural brainstormer | structural | Brainstorm | completed | 1 / 14 / 4 |
| Inventive catalyst | inventive_catalyst | Brainstorm | completed | 0 / 5 / 3 |
| Codebase details | codebase_details | Brainstorm | completed | 3 / 10 / 2 |
| Comprehension (UX) | comprehension | Brainstorm | completed | 1 / 12 / 4 |
| Implementation readiness | implementation_readiness | Brainstorm | completed | 5 / 8 / 2 |
| Design critic | design_critic | Brainstorm | completed | 1 / 13 / 3 |
| Zoom out | zoom_out | Brainstorm | completed | 1 / 9 / 5 |

Many findings repeat across reviewers. Where five or more reviewers found
the same thing independently, the brief says so, because agreement between
reviewers that share no context is the signal EGM relies on.

## Overview

Step 1 makes the drive base exist as real geometry: an LDraw file, built
only from 31313 parts, that a viewer opens and a person recognises, plus
checks that approve it and reject deliberately broken copies with the exact
part and hole. The review did not challenge that goal. It challenged how the
intake proposed to get there, and it converged on five changes:

1. **Split who can fix a finding.** With one placed module, almost every
   geometry finding is a bug in the module, which the LLM cannot fix. Those
   go to the module author and never to the proposer or `Lessons` (8 of 8).
2. **Keep placement free of pyldraw3.** `place()` and the pose types are
   pure Python; pyldraw3 only checks and reads files. Otherwise the core
   install and today's tests break (6 of 8).
3. **Code places gears, so the LLM stops choosing gear distance.** The
   /32 bug is in nine places, and old traces will keep teaching the wrong
   rule unless lessons are versioned (8 of 8).
4. **Name the joint, not just the part.** `place()` declares every intended
   connection, so a missing pin is reported by hole even when the part is
   still held by a second pin (3 of 8).
5. **Never pass silently.** A check that could not run says so; a check
   that crashes becomes a finding; the trace records which checks ran
   (6 of 8).

## Analysis

### What the intake got right

- Placing by code from module parameters, not by LLM coordinates. Every
  reviewer kept this; several said the intake does not go far enough with it
  (gear distance and axle track are still LLM-chosen numbers).
- LDU and the LDraw frame as the only internal units and axes.
- Reusing the existing loop, trace and `Lessons` instead of building a
  second feedback path.
- Running geometry tests locally first. No reviewer asked for CI; four asked
  that cloud sessions also be able to run a small part of them (decision 2).

### What breaks as written

- **Collision.** Box overlap fires on every correct gear mesh, on the caster
  ball in its socket, and on the empty corners of L-beams, motors and the
  brick. The validator would reject the reference. Fix: skip declared contact
  classes, use finer shapes for mostly-empty parts, one named tolerance in LDU,
  and a must-pass test on a base with gears and the caster.
- **Missing pin.** Most joints have two pins, so removing one leaves the graph
  connected and the check silent, and graph reachability cannot name a hole.
  Fix: intended connections declared by `place()`, `GEOM_CONNECTION_MISSING`
  per joint, `GEOM_UNCONNECTED` as backstop.
- **Lessons.** `Lessons.rules()` counts every error with a hint and cannot
  exclude anything, and it groups by exact hint text, so hints that name
  instances or coordinates never reach the count of two. Fix: a module-author
  route that `Lessons` and the proposer never see; hints from fixed templates.
- **Finding shape.** `ValidationError` has no `stage`, `route` or `evidence`
  field, and pydantic drops unknown keyword arguments silently.
  `stage="geometry"` is not one of architecture.md's stages. Fix: optional
  fields with defaults, extras forbidden, `stage="designer"`, a test that an
  old trace still loads.
- **Gear fix.** The wrong divisor lives in `Part.pitch_radius_studs`, the
  prompt's rules line, three parameter descriptions, the defaults (1.0 on the
  drive base, 1.5 on gripper and lift), the drive base maximum of 3.0 (20:36
  needs 3.5), the unbuildable-distance hint and two tests. Old
  `.botspawn/trace.jsonl` lines carry "Set gear_center_distance_studs=1.5" as a
  lesson. Fix: one atomic change, a rules version on each attempt so `Lessons`
  ignores older attempts, the parameter removed for placed modules, one code
  per mistake.
- **Gear rule.** "Not parallel, fail" rejects the kit's double-bevel gears
  (12, 20 and 36 teeth) meshing at 90°, says nothing useful about the worm,
  and passes two parallel gears a stud apart along the axle. Fix: classify
  spur, bevel and worm, and check the gear planes overlap.
- **Axle track.** A float from 80 to 200 mm cannot be built on a 4 mm grid
  with the kit's beams (200 mm is wider than a 15-hole beam), and codegen reads
  the unrounded value. Fix: grid choices, and every geometry number codegen
  reads is measured from placed parts.
- **Real inventory.** The loader raises on any part not in the 49-part
  catalog, the real set has about 600 pieces, the cable ids are invented, and
  LDraw, Rebrickable and catalog ids already disagree in the repo. The drive
  base's caster (32474 with 92911) and wheels (56145c02) came from the seed
  written from memory and may not be in 31313 at all. Fix: import the
  inventory first, from one pinned snapshot, with an id table and a test; a
  tolerant catalog check; cables as BOM lines that are not placed; then fix the
  drive base's part list, then place it.
- **Silent skips.** Without the libraries the checks are skipped and the
  spec reads as approved. A check that throws loses the whole attempt from the
  trace. Fix: `GEOM_SKIPPED` warning, `checks_run` and library versions on each
  attempt, each check wrapped so an exception becomes `GEOM_CHECK_FAILED`, and
  `BOTSPAWN_REQUIRE_GEOMETRY=1` for the owner's acceptance run.
- **Owner's demo needs an API key.** `botspawn design` always calls Claude and
  writes files only on success. Fix: a deterministic `botspawn place` (or
  `botspawn validate spec.json --out DIR`) that writes `model.mpd`, `bom.json` and
  the findings with no model call, and `botspawn check model.mpd` for a hand-edited
  broken copy.
- **Ids in the file.** LDraw part lines have no id. Fix: a `0 !BOTSPAWN ID` comment
  before each line, sub-model names without "/", exact integer rotations.

### Smaller points the draft will settle

Socket facing convention and attach formula; one module per socket unless
slots are listed; retention (an axle needs a stop at both ends) as a warning;
rigidity (two non-colinear pins) as a warning; cable reach as a matching
against the kit's cables with a routing factor, or deferred; handedness and
determinant +1; per-part anchor connector and a test of the motor hub
offsets; a pose on each device for where it points; per-check timing; a
unique run id and a trace path from the project root; a cache of derived
per-part data keyed by library versions, with a budget of about 1 s per
validation once warm.

## Goals vs Non-Goals

**Goals of step 1**

- `drivebase.2wd` placed from real part geometry, written as `model.mpd`,
  opened in a viewer, recognised by the owner once.
- Every part in that file is in the real 31313 inventory, matched through an
  id table.
- The validator approves it, and rejects three broken copies (a pin removed,
  two parts overlapping, a gear off its mesh distance), naming the part and
  the hole.
- Findings in the shared shape, routed so the proposer only sees what it can
  fix, recorded in the trace with the checks that ran.
- The gear rule fixed everywhere at once, with old lessons retired.
- One setup path on the owner's machine; nothing passes silently when the
  libraries are missing.

**Non-goals**

- A physical build.
- Iterating on designs: the proposer loop learning from geometry findings is
  step 3. Step 1 only makes sure the findings already have the right shape and
  route.
- Legs, mechanisms, kinematic simulation (step 2), building instructions and
  rendering (step 5), CI.
- Extracting the loop engine and check registry that architecture.md lists
  for step 1. The draft defers it explicitly, as architecture.md allows, and
  keeps only `checks_run` and the rules version in the trace now.
- Geared drive bases, if the owner agrees to decision 4.

## Alternatives weighed

| Question | Options | Leaning, and why |
|---|---|---|
| Where `place()` gets coordinates | (a) hand-written in Python; (b) a reference `.ldr` built in LDCad or Studio, loaded and spread by `place()` | (b) for the fixed parts if the owner wants to build or approve one file; otherwise (a) with the declared-connection check catching mistakes. Decision 3. |
| How checks reach part geometry | (a) pyldraw3 at check time; (b) an offline extractor writes a per-part table (connectors, shapes) that the checks read | (b): checks behave the same everywhere and cloud sessions can test; pyldraw3 stays in the extractor and one local round-trip test. Needs licence attribution on derived data. Decision 2. |
| What runs inside `validate()` | (a) all geometry checks; (b) only checks between modules, with checks inside a module run as module tests over the parameter grid | (b), with the module-author route as the safety net for anything that slips through. |
| Second module | (a) none, cut `Mount` and attach from step 1; (b) one small sensor on a drive-base socket; (c) a test-only probe module | (b): five reviewers asked for it; without it the attach contract is frozen untested and step 3 builds on it. Decision 1. |
| Collision shape | (a) oriented boxes; (b) boxes plus allow-list of contacts; (c) mesh or convex pieces for mostly-empty parts | (b) first, measured on the reference; (c) only for the parts where (b) gives false hits. |
| Gear distance | (a) keep the LLM parameter, fix the divisor; (b) remove it, code places gears | (b): code places, one source of truth. |
| Rollout of the new codes | (a) errors at once; (b) warnings first, errors once the reference passes clean | (a) is enough: no LLM designer depends on them until step 3. |

## Key decisions and staging

The Elephant takes these into the draft unless the owner objects:

1. Findings: `stage="designer"`, optional `route` and `evidence` fields,
   a `module_author` route (added to architecture.md first) that the proposer
   and `Lessons` never see; the loop stops on it.
2. `geometry/` is split: pure types and math (`Pose`, `PlacedPart`,
   `SubModel`, units, gear rules) with no pyldraw3; an adapter imports
   pyldraw3 lazily. An import test enforces it.
3. Gear distance leaves the LLM's parameters; the divisor is fixed in one
   change; attempts carry a rules version and `Lessons` ignores older ones.
4. `place()` declares intended connections; `GEOM_CONNECTION_MISSING` names
   the hole.
5. Collision skips declared contact classes, with one named tolerance in LDU.
6. `GEOM_SKIPPED`, `GEOM_CHECK_FAILED`, `checks_run` and library versions on
   every attempt; `BOTSPAWN_REQUIRE_GEOMETRY=1` for acceptance.
7. A deterministic `botspawn place` / `botspawn check` path, no API key, writes
   `model.mpd` with ids, `bom.json` and findings.
8. Loop-engine extraction deferred, stated in the step doc and in
   architecture.md's step table.

Staging inside step 1, hardest and most valuable first:

1. Import the real 31313 inventory, id table, tolerant catalog; check the
   drive base's parts against it. This can change the module itself.
2. Pure geometry types and the gear fix (atomic, versioned lessons).
3. Per-part geometry data for the parts the drive base uses (about 15), with
   EV3 overrides checked against the official files.
4. `place()` for the drive base, declared connections, `botspawn place`.
5. Checks: connections, collision with contact classes, gears; the three
   broken copies.
6. Second module on a socket, if decision 1 is yes.
7. Owner's local acceptance run and one look in the viewer.

## Decisions for the owner

1. **A second module.** Place one small sensor on a drive-base socket in
   step 1, so sockets and collisions between modules are tested before the
   designer depends on them? Recommended: yes.
2. **Tests the cloud can run.** Commit a small set of data for the roughly
   15 parts the drive base uses (taken from the LDraw and shadow libraries,
   with their CC BY and CC BY-SA credits), so the sessions that write the code
   can test it too, while your local run stays the real acceptance check?
   Recommended: yes. This adds to answer 3, it does not replace it.
3. **The reference model.** Either the code writes the drive base and you
   look at it once in the viewer, or someone builds it by hand in LDCad or
   Studio first and the code reproduces it. Recommended: the code writes it,
   you look once.
4. **Gears.** Place only the direct-drive base in step 1 and test the gear
   rule on a separate two-gear model; geared bases come later. Recommended:
   yes, because the standard drive base is direct drive.

Then the hand-off gate itself: proceed to the draft, refine the brief
further, or stop here.

## Reviewer reports

Condensed by the Elephant from each reviewer's report, in the order they ran.
B, M and N are blocker, major and nit.

### Adversarial contracts critic

Adversarial contracts critic (design_critic persona, scoped to contracts + checks): 3 Blocker, 13 Major, 7 Nit.
B1 GEOM_COLLISION fires on meshing gears, caster ball-in-socket, axle in free hole; boxes too coarse for L-beams/motor/brick. Fix: allowed-contact classes (declared gear pairs, ball-socket override kind, axle-in-round-hole); mesh/convex collision for low fill-ratio parts; must-pass test with geared base + caster.
B2 removing one pin rarely disconnects the graph and reachability can't name the hole. Fix: place() emits intended connections; GEOM_CONNECTION_MISSING compares intended vs confirmed; GEOM_UNCONNECTED stays as backstop.
B3 stage="geometry" not a stage; no Lessons exclusion; module bugs reach proposer. Fix: stage=designer, geometry as tier/checks_run; route module_author excluded from feedback and Lessons; applies to every intra-module finding.
M1 attach formula facing convention undefined (normals both outward puts B inside A); clocking/offset. Fix: state convention, attach = A∘S∘Rx(180)∘inv(M); test mounted sensor ends outside; enumerated orientations.
M2 one pose per socket: two modules on drive.top collide. Fix: capacity/slots or single-occupancy in check_attachments.
M3 axle_track_mm continuous vs grid; geometry numbers echo params; codegen reads them. Fix: derive geometry from SubModel; quantize.
M4 gear rule: double-bevel right-angle meshes false positive; worm 4716 meaningless; axial offset false negative. Fix: classify spur/bevel/worm; plane overlap check.
M5 gear fix breaks params (20:36 needs 3.5 > max 3.0; defaults wrong); prompt /32; old traces poison Lessons; LLM shouldn't choose coordinate; two codes split counts. Fix: remove param, keep/retire one code, version filter, prompt update.
M6 hints with instance ids never become lessons. Fix: stable templates per (code, module, socket); specifics in message.
M7 pyldraw3 boundary breaks core install; silent skip. Fix: pure geometry vs geometry/ldraw lazy; GEOM_SKIPPED + checks_run. Licence nit: wrapping doesn't change GPL obligations.
M8 axis-aligned sockets exclude angled/moving mounts. Fix: socket has parent_part; non-axis-aligned sockets flagged, checked by snap residual.
M9 off-grid check necessary not sufficient. Fix: mount connectors seat on socket connectors; grid as prefilter.
M10 connected != held (axle slides); EV3 hub/axle-in-round-hole may read unconnected. Fix: retention rule (axial stops); unit-test these against pyldraw3; report optimistic-only.
M11 cable reach: pool of cables; straight line underestimates; cables not LDraw parts. Fix: matching, real port positions, routing factor, explicit BOM lines.
M12 LDraw vs Rebrickable ids; colour ignored. Fix: mapping table + test against pinned release.
M13 ids don't survive mpd; precision. Fix: `0 !BOTSPAWN ID` meta; integer matrices; tolerance compare.
N1 brick=24 LDU, grid per axis or studless-only. N2 state handedness, det +1. N3 orthonormal det+1, snap float noise. N4 part origins: anchor-connector table, test motor hub offsets. N5 devices carry a sensing/output pose. N6 no "/" in 0 FILE names. N7 sample parameter range.
Checked OK: gear arithmetic, 24 rotations, attach algebra apart from convention, cable lengths.

### Structural brainstormer

Structural Brainstormer: 19 findings (1 Blocker, 14 Major, 4 Nit). Key: (1 Blocker) place() vs pyldraw3 boundary: split geometry into pure types/math (no pyldraw3) and adapter; place() uses hand-authored poses; import test without pyldraw3. (2) gear fix must also cover Lessons from old trace (add rules version to Attempt), render_prompt RULES line, /32 wording in param descriptions of 3 modules, GEAR_DISTANCE_UNBUILDABLE hint (multiple of 16 -> 8), tests asserting 1.5 for 12:36. (3) drivebase caps gear_center_distance_studs at 3.0 but 20:36 needs 3.5. (4) two sources of truth for gear distance: derive from ratio for placed modules; GEAR_MESH_DISTANCE only for unported. (5) codegen reads axle_track_mm from params; must be measured from placed parts, snapped to grid. (6) hints keyed on exact text; instance ids make them unique so Lessons never counts them; use stable tokens in hint, run-specific in message. (7) route module bugs to a library route; stop loop; caught in module tests. (8) architecture says first new check extracts loop/ and check registry and adds stage/diff/checks_run/feedback to trace unless deferred; stage values don't include geometry: use stage=designer. (9) record checks_run; GEOM_SKIPPED warning; refuse to write validated model without geometry. (10) split tests: fixture-based (always run) vs library-backed (local) with committed stamp. (11) connectivity three-valued (connected/not/unknown); override entries carry expected connector count; collision uses same connection set. (12) OBB collision limits; per-module allow-list of touching pairs; one tolerance constant. (13) real inventory breaks loader (strict catalog); need Rebrickable->LDraw id map, versioned 31313.json, minimal catalog entries; decide part vs part+colour. (14) one canonical socket/mount frame convention; kind derived from connector; place one sensor on a socket in step 1. (15) mixed placed/unplaced modules: warn per unevaluated instance; deadline for porting. (16 Nit) socket/mount rotations as index into 24 rotations, integer LDU. (17 Nit) schema_version, hashes, deterministic .mpd, out/<run-id>/. (18 Nit) pin pyldraw3, adapter hides API. (19 Nit) cable reach straight line is a lower bound; BUILD_CABLE takes over later.

### Inventive catalyst

Inventive Catalyst: 5 Major, 3 Nit. (1) Extract per-part geometry table (connectors, collision shape) offline with pyldraw3 into data/geometry/<part>.json; loop checks read the table; pyldraw3 only in extractor + local mpd round-trip test; validate() same everywhere; cloud can test. Trade-offs: CC BY-SA attribution/share-alike for shadow-derived data, LDraw library licence check (CCAL 2.0 for official parts) before committing derived data; regeneration step; own connection matching. (2) Missing pin rarely disconnects; place() declares intended joints (pin joins beam hole 4 to motor hole 1); check compares declared vs confirmed joints -> names both parts and hole. (3) Drop gear_center_distance_studs param; place() derives from teeth; GEOM_GEAR_MESH a module assertion; version-stamp attempts; double-bevel 32270/32269/32498 mesh at 90 degrees (perpendicular branch). (4) Inversion: geometry numbers flow out of placement; placement params become discrete grid choices. (5) route for module author; Lessons counts only route=designer; intra-module checks in module tests over finite param grid; loop runs only inter-module checks; cache placed sub-models. (6 Nit) per-part few boxes or 10 LDU occupancy grid precomputed. (7 Nit) test-only probe module attached to every socket. (8 Nit) canonical part-id table mapping LDraw (incl assemblies) and Rebrickable ids.

### Codebase details

Codebase Details: 3 Blocker, 10 Major, 2 Nit. (B1) ValidationError has no stage/route/evidence fields; pydantic ignores extra kwargs silently; add optional fields, forbid extras, round-trip test; stage=designer. (B2) validate() has no try/except; trace written only after validate returns; wrap each check -> GEOM_CHECK_FAILED with check name, exception, part id, lib path; record attempt. (B3) silent skip reads as pass: checks_run, GEOM_SKIPPED warning (Lessons counts only errors, loop.py:107), CLI prints skipped, BOTSPAWN_REQUIRE_GEOMETRY=1 for local acceptance, pytest skip names missing path. (M4) environment fingerprint in Attempt and mpd/bom header (pyldraw3 version, LDraw release, shadow commit, hashes of overrides/parts/inventory, resolved paths and source). (M5) Lessons cannot exclude by route; loop runs max_iters on unfixable module bug; add route, Lessons counts only proposer-actionable, loop stops on unfixable hard finding, record decision. (M6) structured location: instance, part local id, ldraw id, LDU position; evidence -> model.mpd; keep coords out of LLM text (render_prompt sends str(e)). (M7) hints from stable names only (INVENTORY_SHORT already broken: "Used by {culprits}"). (M8) cmd_design writes only when ok and always needs ClaudeProposer; add deterministic `botspawn place`/`botspawn validate --out` writing model.mpd, bom.json, findings.json from a hand-written spec, no API key: owner's acceptance run; write model.mpd per attempt. (M9) /32 sites: Part.pitch_radius_studs parts.py:53-59, render_prompt RULES loop.py:221, 3 param descriptions, hint base.py:312, defaults (drive 1.0, gripper/lift 1.5), drive max 3.0, test_loop asserts; version attempts; one gear finding per pair for placed modules. (M10) connector count check at library load, routed to author; suppress follow-on; named collision tolerance; designer.md GEOM_COLLISION definition (module volumes) differs. (M11) importer mapping report; dump date/hash in Inventory.source; test every placed part in kit. (M12) where place() output lives (ResolvedSpec has no field); engine extraction in or deferred; place signature and link to resolve. (M13) place one sensor (sensor.color_down on drive.front) in step 1. (N14) per-check duration. (N15) run_id collision, TRACE_PATH relative, Lessons min_count=2 for test 5.

### Comprehension (UX)

Comprehension (UX): 1 Blocker, 12 Major, 4 Nit. (B1) skip must say so: GEOM_NOT_CHECKED warning; hard error with --geometry or BOTSPAWN_REQUIRE_GEOMETRY=1; CLI prints check groups ran/skipped. (M2) owner can't run demo: deterministic `botspawn place drivebase.2wd --out` / `botspawn validate spec.json --out`; `botspawn check out/model.mpd` for hand-edited models; broken_*.mpd fixtures; ids survive in mpd via sub-model names or `0 !BOTSPAWN id` meta. (M3) module-author route; stop loop at once. (M4) gear param: derive from ratio, retire GEAR_MESH_DISTANCE for ported, version lessons or a one-off command to drop them. (M5) grid params in studs/enums; snapped value reported, codegen uses it; warning on snap. (M6) hint stable, message in studs relative to landmark (not LDU), evidence path. (M7) stage=designer; geometry as tier/name; Lessons scoped by stage. (M8) GEOM_NO_CONNECTOR_DATA distinct code; tolerance number in LDU; per-module allowlist with reason. (M9) pose builders in studs with named directions; module frame convention (origin, forward, up, wheels on floor y=0); socket frame convention; debug markers in mpd. (M10) pure layer tests always run with fixture geometry; data layer local; `botspawn test-geometry` one speakable line. (M11) one setup path: `uv sync --extra geometry` then `botspawn setup-geometry` (idempotent, pinned, .botspawn/cache/ldraw/), `botspawn doctor`. README uses uv. (M12) place() pure, test without extra. (M13) place sensor.color_down on drive.front for a genuine spec-level finding. (M14) real 31313 may lack the ball caster 32474+92911 / wheels 56145c02: diff real inventory vs every module before the draft; agree reference part list with owner. (N15) name a tested macOS viewer, one sub-model per instance, floor plane, print open command, optional PNG. (N16) id grammar: / for parts, . for sockets/devices. (N17) cable distance model; chosen cable per device in bom.json.

### Implementation readiness

Implementation readiness (migration/compat lens): 5 Blocker, 8 Major, 2 Nit. (B1) gear fix poisons Lessons: ruleset version in Attempt (old lines = v0), Lessons ignores old versions for changed codes; or archive old trace by rename. (B2) gear fix atomic: render_prompt, param descriptions + gripper/lift defaults 1.5 invalid, drivebase max 3.0 vs 20:36=3.5, Part.pitch_radius_studs teeth/32, GEAR_DISTANCE_UNBUILDABLE hint, tests; saved spec.json fail (document). (B3) place() must not need pyldraw3; split geometry pure vs lazy pyldraw3; delete hand counts for placed modules (no fallback); import test. (B4) silent skips: checks_run/versions, GEOM_SKIPPED or refuse; named local merge gate for changes to geometry/, modules/, data/overrides/; option: commit tiny fixture set of .dat/shadow files (CC BY / CC BY-SA attribution) so cloud can run structural tests (owner approval, licence/README change). (B5) real inventory: ~600 pieces, loader raises; tolerant loader; mapping table for cable ids and c01 assemblies; spares excluded?; colour-aware or not; rb.db date/hash; re-baseline test_inventory_short_when_two_drive_bases; seed has 0 of 8t and 24t gears. (M6) axle_track snap or reject; derive geometry from placed wheels; change ParamSpec; same for gear_ratio choices. (M7) one finding per gear mistake; removing param breaks saved specs (resolve_with_defaults rejects unknown params) -> remove or deprecate-ignore; keep GEAR_MESH_DISTANCE for unplaced gripper/lift. (M8) mixed placed/unplaced: checks only on placed modules, mpd lists missing, BOM origin-tagged, test drivebase + unplaced sensor. (M9) additive optional fields; route default from code prefix; test loading committed old trace fixture; state loop/ extraction or defer. (M10) module_author route; filter before first geometry finding. (M11) shadow mode: GEOM_* ship as warnings with kill switch, promote to error once reference passes clean, record switch state. (M12) committed lock record (pyldraw3, LDraw release, shadow commit) read by setup; written into attempts and artifacts; upgrade procedure. (M13) mpd id encoding (meta lines, sub-model names; '/' unsafe in names); integer rotations/positions; tolerance; schema_version in mpd header and bom.json. (N14) key-free demo path; add model.mpd to botspawn design outputs without removing others. (N15) our own override schema with schema_version translated in geometry/.

### Design critic

Design critic brainstormer: 1 Blocker, 13 Major, 3 Nit.
B1 verification bottleneck: only owner's laptop runs geometry tests; commit pinned fixture subset of LDraw (CC BY) + shadow (CC BY-SA) with attribution; automate "looks right".
M2 module faults burn all max_iters calls; route=module, Lessons skips, loop stops; sweep params.
M3 old trace poisons Lessons; version trace; fix render_prompt and library.py 136/309/387; one gear code; tests use tmp trace.
M4 params vs placement: quantize/enum axle track (200 mm > 15-hole beam); drop gear distance; 20:36 needs 3.5; sweep.
M5 three id spaces (LDraw/Rebrickable/catalog) disagree; cables invented ids; loader raises; rb.db licence unstated; caster/wheels may not be in set. One-off pinned 31313.json, id table test, tolerant catalog, cables non-placed BOM lines, check parts first.
M6 collision false positives; broad + narrow phase; named LDU tolerance with tests.
M7 "looks right" unfalsifiable; hand-built reference .ldr in Studio/LDCad, place(defaults) matches it; one-time sign-off.
M8 silent partial checking: run geometry only after tier-0 clean; checks_run; GEOM_NOT_PLACED warning per unplaced instance.
M9 connected != rigid; rigidity warning (two non-colinear pins or axle+pin); name removed pin; infer EV3 connectors from .dat primitives, test overrides against them.
M10 CPU: cache derived per-part data keyed by release/shadow commit/overrides hash; session fixture; budget <1 s warm.
M11 findings blow up prompt; aggregate per (code, module pair), cap ~5, template hints.
M12 structured location fields (parts, at_ldu) added to shared format via architecture.md first.
M13 gear rule narrow: bevel right-angle, same plane.
M14 socket contract untested; place sensor.ir_front; integer signed-permutation rotations, integer LDU positions; 10 LDU excludes plate heights (state it).
N15 verify ldraw download --version; one user-level cache; pin pyldraw3 1.7.0; shallow clone shadow.
N16 cable routing factor + matching.
N17 state loop-engine deferral, keep checks_run.
Budget: no new LLM calls; stop on module faults; <=5 GEOM findings per attempt; <=1 s warm; ~0.5 GB libs per machine; few-MB fixtures; one human sign-off.

### Zoom out

Zoom out (skeptical architect): 1 Blocker, 9 Major, 5 Nit.
B1 with one placed module every GEOM finding is a module bug; Lessons pollution; test 5 only passes by breaking module. Split: intra-module checks as module tests ("pre-validated"); validate() gets only inter-module checks; needs a second placed module, else leave validate() alone.
M2 Mount/attach/prefixes/inter-module checks have no consumer. (a) place sensor.ir_front on drive.top (one beam, 4 pins, one override) or (b) cut them. Prefers (a).
M3 delete gear_center_distance_studs; one pure function; one code; old traces; place only ratios the reference uses.
M4 axle_track grid mismatch; codegen reads unrounded; derive geometry from placed parts.
M5 import inventory first as a one-off committed script; tolerant catalog check; fix drivebase part list against real inventory, then place.
M6 hand-coded coordinates bug-prone; build reference in LDCad/Studio, commit sub-model .ldr files, place() loads and spreads them; place only 1:1 in step 1; geared choices raise ModuleParamError "not placed yet".
M7 pure Pose/PlacedPart/SubModel module, lazy pyldraw3, import test.
M8 box collision false positives; measure first on reference; allow-list before oriented boxes/mesh; overrides only for ~15 used parts.
M9 no new finding fields; Lessons exclusion rule instead; state engine extraction deferred and update architecture.md step table.
M10 commit fixture subset (CC BY / CC BY-SA) so cloud can test.
N11 off-grid as pydantic invariant. N12 defer cable reach. N13 model.mpd from botspawn validate --out / botspawn place, reuse bom.json. N14 drop round-trip if writer isn't ours. N15 no botspawn setup-geometry, no core/ package yet.
Biggest cut: 1:1 only + one small sensor; intra-module checks as module tests; remove gear param; inventory first; defer cable reach, off-grid finding, engine extraction, new fields.
