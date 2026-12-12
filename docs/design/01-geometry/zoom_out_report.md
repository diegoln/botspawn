# EGM review, Stage 5: Initial Zoom Out

Target: [design_draft.md](design_draft.md), whole file, at commit 85844b5. Context: architecture.md, designer.md, prior-art.md, brainstorm_intake.md, concepts_brief.md, the pyldraw3 spike README, src/. Route: cloud session, each reviewer a fresh general-purpose subagent given its EGM persona file (commit 41e31c5), read-only by prompt. Reports below are the reviewers' own, lightly condensed by the Elephant.

---

## Zoom Out Goldfish (zoom-out-standard)

**Context sufficiency:** passes. **Verdict:** needs changes. One layering blocker; several input paths and gear checks nothing in step 1 uses; much of the 47-file plan could be cut.

#### 1. 🔴 Blocker: geometry reaches up into validators (import cycle)
L197–212, L395–396, files 3, 16, 17. `geometry/checks.py` and `assemble.py` take `ResolvedSpec` and return `ValidationError` (both in `validators/base.py`, which imports `geometry.checks`). Breaks architecture.md's layer rule; architecture.md puts `assemble` in `model/`. **Fix:** `check_assembly(assembly, table)` as the only geometry API; thin `(rs)` wrappers and `assemble(rs)` in `validators/` or `model/`; move `ValidationError`/`Location` to `core/findings.py` or return a neutral issue type; record in architecture.md.

#### 2. 🟡 Major: `botspawn check` and `read_mpd` are a second way into the checks with no need
CUJ 2 (L145–154), L523–534, files 18, 40. `!BOTSPAWN JOINT/GEAR` lines make the file a second source of joints, against principle 2 ("re-derived, never patched downstream"). G4's broken models can be built in memory. **Fix:** write the `.mpd` only, keep `!BOTSPAWN ID`; build broken copies in memory; drop `botspawn check`, JOINT/GEAR lines and plain-LDraw mode.

#### 3. 🟡 Major: `botspawn geometry setup/extract/accept` rebuild tooling pyldraw3 has
CUJ 5, L542–567, files 20, 24. Custom downloader, three commands and `acceptance.json` for ~15 parts regenerated rarely by the owner; pyldraw3's `ldraw download --version` fetches a pinned release; the inventory import is a one-off script. **Fix:** `scripts/extract_geometry.py`; README documents `ldraw download` at the pinned release plus a `git clone` of the shadow library; acceptance is `pytest -m ldraw_library` plus the commit; drop `acceptance.json`.

#### 4. 🟡 Major: the gear rule lives in three places; none checks a placed gear
L405–406, L260–261, L487–499. `/16` in `pitch_radius_studs`, `check_gears`, `GEOM_GEAR_MESH`; once gripper/lift compute their distance, `GEAR_MESH_DISTANCE` checks the formula against itself; `GEOM_GEAR_UNCHECKED`, `double_bevel`, `worm`, face width serve no step-1 part. **Fix:** one pure mesh-distance function; `GEAR_MESH_DISTANCE` becomes a module test; limit `gear_ratio` to buildable choices or keep `GEAR_DISTANCE_UNBUILDABLE` on the designer route; keep only the spur check G4 needs.

#### 5. 🟡 Major: shared contract changes not made upstream first
File 1 (L710–722), L400–409, L238–243, L98–99. designer.md defines `GEOM_COLLISION` over module volumes and lists `GEOM_SOCKET_OFF_GRID` and `GEOM_CABLE_REACH`; the draft changes all three but does not list designer.md. Closes architecture.md open question 1 without saying whether `ResolvedSpec` becomes `ResolvedDesign`. **Fix:** add designer.md to the target files; state `ResolvedSpec` stays, carrying `.assembly`, until step 2.

#### 6. 🟢 Nit: YAGNI fields
Four named socket turns (each step-1 socket allows one); `Device.part`/`Device.pose` (no reader until step 4); per-check run time; split planes plus a 90% coverage test (write the boxes by hand in the override file instead).

#### 7. 🟢 Nit: `rules_version` wipes every lesson to fix one rule
Drops correct lessons; permanent filter for a one-time migration; architecture.md plans lesson retirement in step 3. **Fix:** rename the old trace once, or keep the field and say it resets all lessons.

#### 8. 🟢 Nit: two files named `parts.json`
State why the table is separate (generated, CC BY-SA) and rename, e.g. `data/geometry/table.json`.

#### 9. 🟢 Nit: the plan repeats the design, and the copies already drift
Skip list (L397 vs L744), `Mount` type vs `mount: Pose`, where `Location` lives, `allowed_contacts` reason; low-level detail in target files. **Fix:** one line per target file; details in the Technical Plan only.

#### 10. 🟢 Nit: `GEOM_NOT_PLACED` goes to the designer
Every gripper/lift spec warns every run. **Fix:** report-only or `module_author`.

**Biggest simplification:** drop the `.mpd` reader and `botspawn check`, the geometry CLI group and the extra gear checks: about 8 files and 3 commands, no goal lost.

---

## Inventive Catalyst Goldfish (Mode: REVIEW)

Five real contradictions; none is a blocker.

#### 1. 🟡 Major: Mount and collision faults between modules reach the LLM even when module code caused them
Lines 402–404 (route rule), 614–617 (Alternative E). The route depends only on whether both parts are in one instance, but the LLM controls neither socket pose, mount pose nor the Rx(180°) formula. A wrong convention or misplaced socket reaches the proposer and `Lessons` — the failure G5 exists to prevent. Module tests sweep each module alone, not module-and-socket pairs.
**Resolution:** a compatibility matrix in module tests (module × socket × allowed turn × parameter choice, assembled and checked, keyed on `geometry_fingerprint`). At run time a fault in a pair the matrix marks good goes to `module_author`; a pair marked bad is refused before geometry checks with a fixed-template `designer` finding. In step 3 the matrix becomes the list of legal attachments shown to the proposer.
**Liabilities:** grows multiplicatively; must be rebuilt on change; stale matrix misroutes, needs a fingerprint check.

#### 2. 🟡 Major: The extractor is written where it cannot run
Lines 565–567, 581–588 (Alternative B), stage 4 line 702. Cloud sessions cannot regenerate `parts.json`, so extractor code, override fixes and any part swap Q2 forces are owner round trips. Alternative B conflates two uses of raw files: input to `extract` (once, offline) and input to the checks (every run); its objection applies only to the second.
**Resolution (segmentation + extraction):** commit only the dependency closure of the ~15 placed parts (.dat files, referenced primitives, shadow files), pinned by hash in `lock.json`, used only by `extract` and `ldraw_library` tests. Checks still read `parts.json`. Cloud runs `extract` and most acceptance tests; the owner fetches the closure for new parts and does the visual sign-off.
**Liabilities:** more licensed files to attribute; a few MB; a closure script.

#### 3. 🟢 Nit: Each joint is stated twice (seat placement and Joint list)
Lines 315–327. They can drift. **Resolution (inversion):** seating records the joint, e.g. `seat(pin, at=(beam_left, 3), into=(motor_left, 1))` emits the `Joint`; the check still verifies the far hole. **Liabilities:** `seat` becomes stateful; an explicit escape for jointless placement.

#### 4. 🟢 Nit: One module fault stops the whole run
Lines 472–475. **Resolution:** quarantine the faulty (module type, parameters) for the run, tell the proposer it is unavailable with a fixed-template `designer` finding, keep the `module_author` finding, stop only when nothing usable is left. Matters from step 3; the `stopped_reason` contract is set now. **Liabilities:** a run can succeed by avoiding a bug, so the result must show the fault; more loop states.

#### 5. 🟢 Nit: Changing one rule throws away every lesson
Lines 464–471, 499. **Resolution:** a version per finding code (map or hash of each hint template); `Lessons` drops only lessons whose code version changed. **Liabilities:** bookkeeping; a forgotten bump leaves a stale lesson.
