# EGM review of the step 1 design draft: consolidated report

*   **Target:** [design_draft.md](design_draft.md) at commit 85844b5 (1054 lines; FeatureRange 1..689, DetailedRange 690..1054, boundary at `## Detailed Implementation Plan`).
*   **Flow:** consolidated (uninterrupted). Nothing was edited between stages. Because every stage read the same text, stages 5, 6, 7 and 9 ran at the same time; stage 8 ran after stage 5 and read the stage 5 and 6 reports and the structural and style sections of stage 7.
*   **Route:** cloud session. Each reviewer was a fresh general-purpose subagent, given its EGM persona file and standard (EGM commit 41e31c5) by absolute path, read-only by prompt.
*   **Verdict:** not ready to approve. Eight blockers, all fixable inside the current design. No reviewer questioned the goals or the owner's four decisions.

| Stage | Report | Reviewers | Status |
|---|---|---|---|
| 5 Initial zoom out | [zoom_out_report.md](zoom_out_report.md) | zoom out, inventive catalyst | ran |
| 6 Comprehension | [comprehension_report.md](comprehension_report.md) | comprehension | ran |
| 7 Critic | [critic_report.md](critic_report.md) | design critic, structural, style | ran |
| 8 Intermediate zoom out | [intermediate_zoom_out_report.md](intermediate_zoom_out_report.md) | zoom out | ran (without the design-critic section) |
| 9 Implementation readiness | [implementation_readiness_report.md](implementation_readiness_report.md) | implementation readiness, codebase details, style | ran |

Each task below carries the Elephant's classification from EGM's resolve step: **FIX** (apply as proposed), **CONTEST** (the Elephant disagrees, reason given), **ESCALATE** (the owner decides) or **DECLINE** (out of scope for step 1). Nothing has been applied yet.

## 🔴 Blockers

**T1. Import cycles between `geometry/`, `modules/` and `validators/`.** FIX. Move `ValidationError` and `Location` to `core/findings.py` (re-exported from the old path). Geometry exposes only `check_assembly(assembly, table)`. `assemble(rs)` and the `(rs)` wrappers live in `validators/geometry.py`. `SubModel` holds socket names, poses and the mount pose, and imports nothing from `modules/`.

**T2. The attach convention puts mated beams in the same space.** FIX. Socket and mount origins sit on the mating face, not at hole centres; both frames define their X axis; the formula becomes `P_A ∘ S ∘ Rz(turn) ∘ Rx(180°) ∘ inverse(M)`; the socket origin is defined from module A's own parts. New tests: B's boxes do not overlap A's, and the IR sensor points toward −Z.

**T3. The G4 gear test cannot pass as written.** FIX. The 12- and 36-tooth gears are double-bevel parts, so a parallel double-bevel pair is treated as a spur pair; declared gear meshes are exempt from the collision check; the gear case runs on the synthetic test table (the real gears are not in any placed module).

**T4. Assembly runs before the attachment checks and outside the error wrapper.** FIX. `assemble` moves into `validate()` after `check_attachments`, wrapped like a check (as is `place()`). One skip list: `UNKNOWN_MODULE`, `BAD_PARAMS`, `DUPLICATE_INSTANCE_ID`, `ATTACH_*`, `ROOT_*`. `CheckRun.status` gains `skipped`.

**T5. Existing tests that break are not all listed.** FIX. Name the replacement designer-route mistake for the loop's convergence and lessons tests, the new codegen assertion (drive gear ratio 1.0), `test_lift_torque_check`, and how the gear-distance check is tested once modules compute it (a fake module in the test).

**T6. The `model.mpd` format is undefined and loses data when read back.** ESCALATE (see E1). Recommended: drop the reader, `botspawn check` and the JOINT/GEAR lines; write the file only, keep `0 !BOTSPAWN ID`, build broken copies in memory in the tests.

**T7. Stage 4 has no defined part list.** FIX. `lock.json` lists the parts to extract: the drive base, the IR module, the beams for every axle-track choice, and the two gears.

**T8. No Risks & Mitigations section.** FIX. Five bullets: box false hits, inventory terms, the cloud cannot regenerate the table (see E2), overrides drifting from the libraries, connector reordering.

## 🟡 Major

**T9. Cut tooling no goal needs.** FIX. Replace `botspawn geometry setup/extract/accept` with `scripts/extract_geometry.py` plus `pytest -m ldraw_library`; fetch with pyldraw3's own `ldraw download` at the pinned release; drop `acceptance.json` and `setup.py`.

**T10. Gear rule in three places.** FIX. One spur mesh-distance function in `inventory/parts.py` used everywhere; `GEOM_GEAR_MESH` checks placed gears, `GEAR_*` unplaced ones; drop `GEOM_GEAR_UNCHECKED`, worm and face width. CONTEST turning `GEAR_MESH_DISTANCE` into a module test now: rerouting it is smaller.

**T11. Routing.** FIX. `GEOM_NOT_PLACED` goes to `module_author`; warnings never reach the proposer; `route` is a `Literal`; `DESIGN_CHECK_FAILED` listed as an exception to its prefix default; a mount-joint mismatch between compatible socket and mount kinds goes to `module_author`, and `designer` keeps collisions between instances. A module test attaches every placed module to every compatible socket.

**T12. Collision exemptions.** FIX. A joining part is exempt only against the parts it holds; the held parts are still checked against each other; declared joints with no joining part (axle hub, ball) are exempt.

**T13. Drop `GEOM_UNCONNECTED`.** FIX. G4 does not use it; a module test asserts the declared joint graph is one piece.

**T14. Half-LDU positions.** FIX. Positions stored as integers in half-LDU; the module origin is defined.

**T15. Committed table failure modes.** FIX. Canonical connector order (kind, then position along the part's axis); merge order shadow, then official hole primitives, then overrides, with a `primitive` source; pydantic models as schemas with one example record per file; a cloud test that the table's fingerprint matches the one recorded at the last library run.

**T16. When a joint is held.** FIX. The hole centre lies on the joining connector's axis segment, axes parallel or anti-parallel; each connector has a full frame so `seat` fixes rotation about its axis.

**T17. Placement contract.** FIX. Field-by-field mapping from `SubModel` to `ResolvedModule`; `Mount` and `PosedSocket` defined with their holes; how `resolve` calls `place`; new `Device` fields dropped (`PosedDevice` carries them); a `renamed` map so `BAD_PARAMS` names the replacement parameter.

**T18. Record changes to architecture.md and designer.md.** FIX. designer.md becomes a target file; `ResolvedSpec` stays, carrying `.assembly`, until step 2; a short section lists each departure (units file, assembly home, separate table, no `rebrickable.py`, off-grid as a construction error).

**T19. Implementation plan shape.** FIX. One line per target file, tagged with its stage; a "Blocks on owner" list; the test gaps the readiness reviewers listed.

**T20. Artifacts.** FIX. `schema_version` on `parts.json`, `bom.json`, `findings.json`. DECLINE input refs (they imply `core/artifacts.py`, planned for later).

**T21. Wording.** FIX. "Looks right" becomes the G1 parts list; G6 made measurable; 31313 defined at first use; owner decisions summarised in a clause and linked; the style reviewer's rewrites.

## 🟢 Nits

**T22. YAGNI cuts.** FIX: named socket turns beyond one, per-check seconds and the timing assertion, `botspawn design` writing `model.mpd`, the 90% coverage test, `geometry_fingerprint` on `Attempt` (kept in the file header). CONTEST `Socket.slots` removal: CUJ 3 needs a designer-route socket finding, and slots is one field.

**T23. `rules_version`.** FIX: keep it and state that it resets every lesson. DECLINE per-code versions.

**T24. Naming and stale text.** FIX: rename the table to `data/geometry/table.json`; fix hint templates (`GEAR_MESH_DISTANCE`, `SOCKET_CROWDED`); `place(params)` for the IR module; the stale lines in README, architecture.md, designer.md, `modules/base.py` and the `loop.py` docstring; `Location` holds two holes; trace loading tolerates newer fields.

## Declined or deferred

*   Compatibility matrix and quarantine of faulty modules (catalyst #1, #4): Future Improvements for step 3. The smaller T11 module test covers step 1.
*   `seat` emitting joints (catalyst #3): drift already fails `GEOM_CONNECTION_MISSING`.
*   `tier` and `scenario` fields (structural #7): simulator-only in architecture.md.
*   Floor-plane check for wheels and caster (critic N6): Future Improvements.

## Escalations for the owner

*   **E1. Drop the model reader and `botspawn check`.** The broken-model journey (CUJ 2) becomes a test built in memory. No goal is lost; about eight files and three commands go. Recommended: yes.
*   **E2. Commit the raw LDraw and shadow files for the step 1 parts.** The inventive catalyst proposes committing the dependency closure (the part files, the primitives they use, their shadow files; a few MB, CC BY and CC BY-SA with attribution), used only by the extractor and the library tests. Cloud sessions could then run the extractor and fix it without the owner; the owner would still fetch files for a new part and do the visual check. Stage 8 rejects it as scope. The Elephant recommends it: stage 4 and 5 will likely need several extraction runs, and each one without these files is a round trip through the owner's Mac.
*   **E3. Inventory source (open question Q1).** Unchanged: settled in implementation stage 2.

## Traceability matrix

| Raw finding | Task |
|---|---|
| Stage 5 zoom out #1 | T1 |
| Stage 5 zoom out #2 | T6, E1 |
| Stage 5 zoom out #3 | T9 |
| Stage 5 zoom out #4 | T10 |
| Stage 5 zoom out #5 | T18 |
| Stage 5 zoom out #6 | T22 |
| Stage 5 zoom out #7 | T23 |
| Stage 5 zoom out #8 | T24 |
| Stage 5 zoom out #9 | T19 |
| Stage 5 zoom out #10 | T11 |
| Stage 5 catalyst #1 | T11 (small part); rest declined |
| Stage 5 catalyst #2 | E2 |
| Stage 5 catalyst #3, #4 | declined |
| Stage 5 catalyst #5 | T23 |
| Stage 6 #1, #2, #4 | T11, T13 |
| Stage 6 #3 | T12 (first half); second half dropped with E1 |
| Stage 6 #5 | T4 |
| Stage 6 #6 | T2 |
| Stage 6 #7 | T19 |
| Stage 6 #8, #13 | T21 |
| Stage 6 #9, #10, #11, #12 | T17, T21, T24 |
| Stage 6 #14 | T23 |
| Stage 7 critic B1 | T2 |
| Stage 7 critic B2 | T3 |
| Stage 7 critic M1 | T12 |
| Stage 7 critic M2 | T11 |
| Stage 7 critic M3 | T4 |
| Stage 7 critic M4 | T14 |
| Stage 7 critic M5 | T15 |
| Stage 7 critic M6 | T16 |
| Stage 7 critic M7 | T8 |
| Stage 7 critic N1–N5 | T22, T21, T24, E1, T24 |
| Stage 7 critic N6 | declined (future) |
| Stage 7 structural #1, #3 | T1 |
| Stage 7 structural #2 | T8 |
| Stage 7 structural #4 | T10, T17 |
| Stage 7 structural #5 | T18 |
| Stage 7 structural #6 | T17 |
| Stage 7 structural #7 | T11; `tier`/`scenario` declined |
| Stage 7 structural #8 | T21 |
| Stage 7 structural #9 | T20 |
| Stage 7 structural #10, #11, #12, #13 | T22, T9, T21, T13 |
| Stage 7 style #1 | T4 |
| Stage 7 style #2–#8, #12–#26 | T21, T24 (#23 dropped with E1) |
| Stage 7 style #9 | T24 |
| Stage 7 style #10 | T2 |
| Stage 7 style #11 | T19 (one line per file instead) |
| Stage 8 #1 | T1 |
| Stage 8 #2 | T6, E1 |
| Stage 8 #3 | T19 |
| Stage 8 #4 | T11, T20, T13, T21 |
| Stage 8 #5 | declined items, E2 |
| Stage 8 #6 | T9 |
| Stage 8 #7 | T10 |
| Stage 8 #8 | T11 |
| Stage 8 #9 | T12, T2, T4, T11 |
| Stage 8 #10 | T18 |
| Stage 8 #11, #12 | T22 |
| Stage 8 #13 | T23 |
| Stage 8 #14 | T8, T21 |
| Stage 9 readiness B1 | T7 |
| Stage 9 readiness B2 | T6, E1 |
| Stage 9 readiness #3 | T19 |
| Stage 9 readiness #4 | T1 |
| Stage 9 readiness #5 | T14 |
| Stage 9 readiness #6 | T16, T17 |
| Stage 9 readiness #7, #8 | T15 |
| Stage 9 readiness #9, #10 | T19 |
| Stage 9 readiness #11 | T17 |
| Stage 9 readiness nits | T4, T11, T24, T9, T22 |
| Stage 9 codebase #1 | T1 |
| Stage 9 codebase #2 | T4 |
| Stage 9 codebase #3 | T5 |
| Stage 9 codebase #4, #5 | T17 |
| Stage 9 codebase #6, #9 | T4, T1 |
| Stage 9 codebase #7 | T3 |
| Stage 9 codebase #8 | T15 |
| Stage 9 codebase #10 | T19 |
| Stage 9 codebase #11–#16 | T24, T17, T18, E1 |
