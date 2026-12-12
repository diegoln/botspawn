# EGM review, Stage 7: Critic Review

Target: [design_draft.md](design_draft.md), FeatureRange 1..689, at commit 85844b5 (the style lens covered the whole file). Standards: feature-spec-standard for the design and structural lenses. Context: architecture.md, designer.md, prior-art.md, brainstorm_intake.md, concepts_brief.md, the pyldraw3 spike README, src/. Route: cloud session, three fresh general-purpose subagents given their EGM persona files, read-only by prompt, single pass (consolidated flow). Reports lightly condensed by the Elephant.

---

## Design Critic Goldfish, Stage 7 (lines 1–689)

The core numbers are correct: 1 stud = 20 LDU = 8 mm, −Y up, −Z front, right-handed; 24 signed-permutation rotations with det +1; pitch radius t/16 studs, centre distance (t1+t2)×1.25 LDU (8+24 → 40 LDU, 12+36 → 60 LDU); the attach formula is right if the frames are as stated. The defects are in the conventions and exemptions around that math, which in places let a wrong model pass every check.

## 🔴 Blocker
**B1. The attach convention puts mated beams in the same space, and no check catches it (L366–381, L404).** Both origins are hole centres and `P_B∘M = P_A∘S∘Rx(180°)` makes them coincide, so the IR module's beam, pinned face to face on `drive.top`, sits inside A's beam instead of one beam width (20 LDU) out along the normal. The guard test passes (holes coincide, sensor above brick), `GEOM_COLLISION` exempts the joined pair, the pin check passes on point coincidence. Neither frame defines X, so a sensor turned 180° to face rear also passes; the formula omits the socket's allowed turn. **Fix:** origins on the mating face (or state the normal offset); define X for both frames; `P_A∘S∘Rz(turn)∘Rx(180°)∘M⁻¹`; tests that B's boxes do not overlap A's and that the IR device points −Z.

**B2. The G4 gear test cannot pass as written (L405–406, L422–425).** The 12- and 36-tooth gears (32270, 32498) are double-bevel, so the pair raises `GEOM_GEAR_UNCHECKED`, not `GEOM_GEAR_MESH`. Correctly meshed gear boxes overlap by about twice the addendum (~5 LDU > 2), and declared meshes are not exempt from collision, so the passing case raises `GEOM_COLLISION` (the concepts brief asked for this exemption; the draft dropped it). **Fix:** treat a parallel double-bevel pair as spur-equivalent; exempt declared gear meshes from collision.

## 🟡 Major
**M1. Exempting every joined pair hides real overlaps (L404).** A wheel axled to the motor, or two pinned beams, can overlap fully. **Fix:** exempt only the joining part against each part it holds, plus direct joints; keep checking the held parts against each other. The 90% vertex test (L277) catches boxes too small, not too large; add a fill-ratio check.

**M2. The route rule sends module bugs to the LLM (L402–404).** Mount joints come from module-authored socket and mount poses and pins; a missing IR pin or wrong socket pose goes to `designer`, and `Lessons` learns "use another socket" (breaks G5). "Same rule" meaningless for `GEOM_UNCONNECTED`. **Fix:** when socket and mount kinds match, geometry mismatches go to `module_author`; `designer` only for collisions between instances; a module test attaching every compatible module to every socket.

**M3. LLM mistakes can stop the loop as module faults (L396–398, L481–483).** The gate omits `ROOT_COUNT`, `ROOT_ATTACHED`, `DUPLICATE_INSTANCE_ID`; with zero or two roots `assemble` raises → `DESIGN_CHECK_FAILED` (`module_author`) → loop halts on the LLM's own mistake. `place()` runs in `resolve`, outside the try/except, so a crash escapes and the attempt is not recorded. **Fix:** widen the gate; wrap `place()`.

**M4. "Integer pose" is not true (L231–243, L252, L503–509).** Connectors rounded to 0.5 LDU give half-LDU origins; the module-frame origin is undefined so the grid check has no reference; Studio-saved files can hold floats, mirrors, non-axis rotations. **Fix:** integer half-LDU or rationals; define the module origin; reader raises a finding on a rotation outside the table.

**M5. Committed-table failure modes uncovered (L253, L263–283, L535–543).** Hole numbers are list order; a library or pyldraw3 update can reorder connectors and silently renumber holes while every check passes. Nothing ties `parts.json` to `acceptance.json` or the extractor version; a cloud hand edit passes every cloud test. **Fix:** canonical connector order (kind, then position along the axis); record the `parts.json` fingerprint and extractor hash in `acceptance.json`; a cloud test that they match.

**M6. "Joint held" under-specified (L315–321).** Point coincidence ignores `length`; "parallel" vs anti-parallel; which connector of the joining part. **Fix:** held when the hole centre lies on the joining connector's axis segment, axes parallel or anti-parallel.

**M7. No Risks & Mitigations section** (table staleness, connector ordering, Studio rewriting the file, false collisions, Rebrickable terms).

## 🟢 Nit
- N1. CUJ 3 expects `SOCKET_CROWDED` on a `beam_face` socket; today it fires only for `front_mount` (`validators/base.py:242`); state the slots change in the design. A crowded socket also duplicates collision findings.
- N2. G6 misses `README.md:99` (/32) and the `loop.py:12` docstring ("12:20 gears need 1.0 studs").
- N3. `Location.hole` holds one value; a joint has two holes.
- N4. Deleting a part line in `.mpd` leaves an orphan `!BOTSPAWN ID`; Studio re-saves may strip `!BOTSPAWN` lines.
- N5. `extra="forbid"` means one trace line with a newer field breaks the whole trace.
- N6. No check that wheels and caster touch the same floor plane.

---

## Structural Goldfish, Stage 7 (lines 1–689)

### 🔴 Blocker
1. **Import cycles against architecture.md's layer rules (lines 197–212, 302–311, 386–391, 395–398).** `geometry/checks.py` takes `ResolvedSpec` and returns `ValidationError` (both in `validators/base.py`, which would import `geometry.checks`): cycle. `geometry/assemble.py` walks the spec and calls `place()` (needs `RobotSpec`, `LIBRARY`) while `modules/library.py` imports `geometry.seat`/`types`: second cycle. `SubModel` holds `PosedSocket`/`PosedDevice` built from `modules/base.py` types: geometry imports upward. **Fix:** move `ValidationError` and `Location` to `core/findings.py` now; checks take `(assembly, table) -> findings`; assembly in `model/assemble.py` (architecture.md's home) or `validators/`; `PosedSocket` carries only name, kind, pose, or move base `Socket`/`Device` below geometry.
2. **The standard's "Risks & Mitigations" section is missing.** Scattered risks: false collisions from hand-split boxes, Rebrickable terms, cloud cannot regenerate the table, drift between overrides and libraries. **Fix:** H2 section, each with a mitigation.

### 🟡 Major
3. **Check contract does not fit `botspawn check` (395 vs 530–534).** Checks take `ResolvedSpec`; `botspawn check` has only an `Assembly`. **Fix:** checks over `Assembly` + table; `validate()` adapts.
4. **Facts stored twice (302–333, 405, 487–498).** `ResolvedModule.sockets/devices/mounts_on` written apart from `SubModel.sockets/devices/mount`; gear pairs as `GearPair` and `GearMesh` (both `GEAR_MESH_DISTANCE` and `GEOM_GEAR_MESH` could fire); gear rule in `pitch_radius_studs` and in the LDU check. **Fix:** derive all from `SubModel`; one gear-distance function; say which gear check runs for placed modules.
5. **Departures from architecture.md not recorded (224–226, 245–248, 386–391, 518–519).** `geometry/units.py` vs `core/units.py`; `geometry/assemble.py` vs `model/assemble.py`; new `data/geometry/parts.json` vs extending `data/parts.json`; `inventory/rebrickable.py` dropped; `GEOM_SOCKET_OFF_GRID` becomes construction-time but designer.md lists it as a finding; designer.md names `build() -> LDrawSubmodel`; architecture.md open question 1 leaves `ResolvedSpec`→`ResolvedDesign` and `resolve_spec`→`model/resolve.py` to this doc, unanswered. **Fix:** a section listing every change to architecture.md and designer.md; answer the `ResolvedSpec` question.
6. **Socket and mount types do not match descriptions (238 vs 309–310, 382–384).** No `Mount` object (mount is a bare `Pose`); allowed turns have no field; "slots" undefined. **Fix:** define `PosedSocket` and `Mount` fully.
7. **Routing contradicts the contract (403–409, 439–449).** `GEOM_NOT_PLACED` → `designer` (LLM sees what it cannot fix); `DESIGN_CHECK_FAILED` departs from prefix default unstated; `route` is free `str`; `tier` and `scenario` left out. **Fix:** `GEOM_NOT_PLACED` → `module_author`; list exceptions; `Literal`; add or explain fields.
8. **Alternatives break attribution rule (578, 597).** A and C rejected on "owner's decision 2/3" with no link; no alternatives for where assembly lives, separate table vs extending the catalog, keeping `ResolvedSpec`. **Fix:** link concepts_brief.md decisions, state the technical trade-off, add those alternatives.
9. **Artifacts lack `schema_version` and refs (247–263, 535–537),** per architecture.md Principle 4: `findings.json`, `bom.json`, `parts.json`. **Fix:** add `schema_version`; input refs (spec hash, geometry fingerprint) on findings and BOM.

### 🟢 Nit
10. Trace fields: lines 97, 626 say "only `rules_version` and `checks_run`"; 216, 466 also add `geometry_fingerprint`.
11. `botspawn geometry accept` runs pytest from the CLI (runtime dependency). Make it a script or list pytest in the extra.
12. "Additional Resources", "Future Improvements" are H3 after a rule (fall under NFRs) → H2; standard names "Problem Statement", "Proposed Architecture", "Risks & Mitigations".
13. `GEOM_UNCONNECTED` anchor ("the root module's brick") undefined; add a root anchor field to `SubModel`.

---

## Style Goldfish (stages 7 and 9)

Mode: REVIEW. No Blockers.

### 🟡 Major
1. FeatureRange L397–398 vs DetailedRange L744–746: skip lists differ (L397 omits `DUPLICATE_INSTANCE_ID`); "noise" is vague. Rewrite L397: "…found no `UNKNOWN_MODULE`, `BAD_PARAMS`, `DUPLICATE_INSTANCE_ID` or `ATTACH_*` error, because an unresolved spec has no assembly to check."
2. FeatureRange L142–143, DetailedRange L1046: "looks right" is a subjective pass criterion. Rewrite: "the owner confirms the model shows the G1 parts: a two-wheel base, the EV3 brick, two large motors, a rear caster and the IR sensor on top."
3. L143: "Later changes are covered by the tests" (no test checks the visual shape). Rewrite: "Later changes are checked by the geometry tests. The visual sign-off is not repeated."
4. L42–44: "Every past run … will keep putting it in front of the LLM" is unsupported. Rewrite: "Runs that tripped this check recorded hints based on the /32 rule in `.botspawn/trace.jsonl`, and `Lessons` includes repeated hints in later prompts."
5. L28–29: "only the findings the LLM can act on" — the route depends on instance membership, not on whether the LLM can act. Rewrite: "only findings with route `designer` reach the proposer and `Lessons`."
6. L127–129: "the only change is the README line" is false (G1, CUJ 1, Verification Plan also name Studio).
7. L78: G6 not measurable. Rewrite naming `check_gears`, `Part.pitch_radius_studs`, `render_prompt`, module summaries, one stage, `Lessons` ignores old hints.
8. L432: heading "One finding per mistake." contradicts its body. Rewrite: "Avoiding duplicate findings."
9. L753–754: "the instances go in `location.parts`" mixes instance ids into a part-id field. Add a list field or say so.
10. L986–988: "sensor outside the base" vaguer than L379–381; say what to assert for `drive.rear` (larger Z than every brick part).
11. Items 10–47 (L822–1035) drop the template's "Proposed Changes" field. Split each entry.
12. L614–617: "should never reach a real run" unsupported. Rewrite: "Module tests sweep every `axle_track_studs` choice, so a bug in a swept configuration is caught before a run."

### 🟢 Nit
13. L234 "equality is equality" → "poses compare by exact equality".
14. L236–237 "the one tolerance already defined" vs L320 already using `POSE_TOLERANCE_LDU`.
15. L173 "passes or fails for real" → "runs against the committed table without skipping".
16. L45–48 "burn all six attempts…" → "retry until the six-attempt limit, and `Lessons` would count a hint the LLM cannot act on".
17. L429–430 "to another socket than" → "to a socket other than".
18. L193, L248, L632: "~15", "about 15", "15 parts" — one wording; L643 "60 placed part instances".
19. L644 "a handful of box tests" → "at most 16 box tests (4 × 4 boxes)".
20. L692–693 "except stages 4 and 6" omits stage 2.
21. L721 "Close open question 1" → "Close architecture.md's open question 1".
22. L375 vs L862: `Rx(180°)` vs `RX180`; use one.
23. L996, L1001: name exit codes; name the `ev3cable25/35/50` ids.
24. L1047–1048: ruff line names no decision; add template's Coverage and E2E lines ("None").
25. L4–5: Status takes one value ("In Review"); move the stage note to Inputs.
26. L266, L360, L523: link the spike README at "spike finding"; drop "anyway"; "so tests cover the format".
