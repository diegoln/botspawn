# EGM review, Stage 8: Intermediate Zoom Out

Target: [design_draft.md](design_draft.md), whole file, at commit 85844b5 (unchanged since Stage 5: the review ran in EGM's consolidated flow). The reviewer also read [zoom_out_report.md](zoom_out_report.md), [comprehension_report.md](comprehension_report.md) and the structural and style sections of [critic_report.md](critic_report.md). The design-critic section of Stage 7 finished after this stage started and was not in its input. Route: cloud session, fresh general-purpose subagent given agents/zoom_out.md and zoom-out-standard, read-only by prompt. Report lightly condensed by the Elephant.

**Context sufficiency:** passes. **Verdict:** needs changes. One blocker stands (the import cycle), fixable without a new package. About a third of the fixes proposed in Stages 6 and 7 add scope or go away once Stage 5's cuts are made.

### 1. 🔴 Blocker: the import cycle (Stage 5 #1, Stage 7 structural #1, #3). Agreed, checked in code.
`validators/base.py:17-18` imports `modules.base` and `modules.library`; geometry checks would return its `ValidationError` while it imports them back; `PosedSocket`/`PosedDevice` pull `modules.base` into `geometry/`. **Smallest fix:** move `ValidationError` and `Location` to `core/findings.py` with a re-export at the old path; geometry exposes only `check_assembly(assembly, table) -> findings`; `assemble(rs)` and the `(rs)` wrappers go in `validators/geometry.py`, not a new `model/` package; `SubModel` keeps socket names with poses and the mount pose, nothing from `modules/`. Stage 5's alternative (a neutral issue type) is rejected: a second finding type.

### 2. 🟡 Major: fixes that conflict with Stage 5 #2 (drop `read_mpd`, `botspawn check`, JOINT/GEAR lines, plain-LDraw mode).
Agree with Stage 5 #2. G4 says "rejected", not "rejected from a file"; owner answer 1 is met by broken copies built in memory; `botspawn check` was the Elephant's choice, not the owner's. Do not apply: second half of Stage 6 #3, the `botspawn check` motivation in Stage 7 #3, style #23. Keep `0 !BOTSPAWN ID` (the `ldraw_library` test needs it to map pyldraw3's connections to declared joints). Rewrite CUJ 2 as a test journey.

### 3. 🟡 Major: style #11 conflicts with Stage 5 #9.
Do Stage 5's version (one line per target file) with Stage 6 #7's stage tag on each line; most drift findings then go away.

### 4. 🟡 Major: Stage 7 fixes that add scope step 1 does not need.
- #7 `tier`, `scenario`: simulator-only (architecture.md L482-483); don't add. Do make `route` a `Literal` and list `DESIGN_CHECK_FAILED` as an exception to the `DESIGN_` default.
- #9 input refs: implies `core/artifacts.py`. Add only `schema_version` to `parts.json`, `bom.json`, `findings.json`.
- #13 root anchor: drop `GEOM_UNCONNECTED` instead (G4 does not use it); a module test asserts the declared joint graph is one component. Removes Stage 6 #2, the suppression rule and the root question.
- #8 extra alternatives: one line each at most; linking the owner's decisions is the requirement.

### 5. 🟡 Major: all Catalyst fixes add scope. Reject for step 1:
compatibility matrix (#1), committing raw library closures (#2, contradicts how decision 2 was applied), `seat` emitting joints (#3; drift already fails `GEOM_CONNECTION_MISSING`), quarantine (#4), per-code versions (#5). Matrix and quarantine go to Future Improvements for step 3.

### 6. 🟡 Major: Stage 5 #3 (geometry CLI group). Agreed.
The spike README (L66-67) confirms `ldraw download`. Use `scripts/extract_geometry.py`; acceptance is `pytest -m ldraw_library`; drop `acceptance.json` and `setup.py` (removes Stage 7 #11). "Done when" records the pytest run and the commit in the Status line.

### 7. 🟡 Major: Stage 5 #4 (gears). Mostly agreed.
One spur mesh-distance function in `inventory/parts.py`, used by all three sites; drop `GEOM_GEAR_UNCHECKED`, `double_bevel`/`worm`, face width and the axial-offset test. Disagree with turning `GEAR_MESH_DISTANCE` into a module test now; the draft's re-route is smaller. State that `GEOM_GEAR_MESH` checks `SubModel.gears` and `GEAR_*` checks unplaced `GearPair`s only.

### 8. 🟡 Major: one routing decision answers three reports.
`GEOM_NOT_PLACED` → `module_author` (Stage 5 #10, Stage 6 #1, Stage 7 #7); a warning, so it never stops the loop. State that warnings never enter `previous_errors`.

### 9. 🟡 Major: Stage 6 fixes that G1/G3 need.
#3 first half (a `via` part counts as joined to both its holes; otherwise the reference fails `GEOM_COLLISION`); #6 (socket origin from A's own parts); #5 (`skipped` status, one skip list); #4 (link architecture.md's prefix table, L489-500).

### 10. 🟡 Major: Stage 5 #5 and Stage 7 #5. Agreed.
Add designer.md to the target files; state that `ResolvedSpec` stays, carrying `.assembly`, until step 2.

### 11. 🟢 Nit: more YAGNI
`botspawn design` writing `model.mpd`; the `run_id` change; `geometry_fingerprint` on `Attempt` (keep it in the `.mpd` header only); `checks_run` seconds and the timing assertion (fragile in the cloud); `Socket.slots` (a doubled sensor can produce a designer-routed `GEOM_COLLISION`).

### 12. 🟢 Nit: Stage 5 #6 agreed, except the hand-written split boxes can stay in `boxes.json`. Drop the 90% coverage test, the four named turns, `Device.part`/`Device.pose`.

### 13. 🟢 Nit: Stage 5 #7 partly disagreed. Keep `rules_version` (renaming the trace is an untested manual step on the owner's machine); state that it resets every lesson.

### 14. 🟢 Nit: Risks & Mitigations in four bullets: box false hits, Rebrickable terms, the cloud cannot regenerate the table, overrides drifting from the libraries. Take the other style rewrites.

## Smallest change set that meets G1–G7
1. Break the cycle.
2. Three rulings: `via` counts as joined; socket origin defined from its own module; `GEOM_NOT_PLACED` → `module_author`, warnings kept from the proposer.
3. Drop the `.mpd` reader, `botspawn check`, JOINT/GEAR lines; broken copies in memory; keep `!BOTSPAWN ID`.
4. Replace `botspawn geometry` with one extract script plus `pytest -m ldraw_library`.
5. Gears: one spur function and the distance check; drop `GEOM_UNCONNECTED`, `GEOM_GEAR_UNCHECKED`, face width.
6. One line per target file, stage-tagged; designer.md as a target.
7. Drift and wording: `checks_run` statuses, one skip list, G6 measurable, "looks right" → the G1 parts list, 31313 defined at first use.
