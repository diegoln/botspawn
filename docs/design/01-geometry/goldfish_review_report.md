# Goldfish Annotated Review Report

Status: resolved

**Target:** `docs/design/01-geometry/design_draft.md` (whole file)

The review ran in the consolidated flow, so the findings below are the tasks
of [consolidated_review_report.md](consolidated_review_report.md), which maps
every raw reviewer finding to one task. The owner approved every proposed fix
and the three escalations on 2026-12-03 ("Sim, aplica tudo"). Each entry says
what the revised draft now does and where. Section names refer to the revised
draft.

## Escalations

### [E1] [`zoom out`, `readiness`, `codebase`] - Severity: Blocker (with T6)
*   **Discrepancy Description:** the `model.mpd` reader, `botspawn check` and the
    JOINT/GEAR meta lines are undefined and lose data on read-back; no goal
    needs them.
*   ***AI Suggestion:*** ESCALATE (recommended: drop them). **Owner: yes.**
*   ***Change:*** Non-Goals, "Files written" and Alternative H. The file is
    written only, keeps `0 !BOTSPAWN ID` lines, and broken models are built in
    memory (CUJ 2, `tests/test_broken_models.py`).

### [E2] [`inventive catalyst`] - Severity: Major
*   **Discrepancy Description:** without the raw library files, only the
    owner's Mac can regenerate the table.
*   ***AI Suggestion:*** ESCALATE (recommended: commit the closure). **Owner:
    yes.**
*   ***Change:*** "The committed library files" section, `data/ldraw/` with a
    manifest and notice, `extract_geometry.py collect` (owner) and `extract`
    (any session), G7, CUJ 4, CUJ 5, Alternative B rewritten, library tests in
    the cloud.

### [E3] [`readiness`] - Severity: Major
*   **Discrepancy Description:** the inventory source and its terms are open.
*   ***AI Suggestion:*** ESCALATE (keep open until implementation stage 2).
    **Owner: yes.**
*   ***Change:*** none; Q1 unchanged and listed under "Blocks on owner".

## Blockers

### [T1] [`zoom out`, `structural`, `codebase`] - Severity: Blocker
*   **Discrepancy Description:** import cycles between `geometry/`,
    `modules/` and `validators/`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** "Where the pieces sit": findings move to
    `core/findings.py`; `geometry/` imports only `core`; `check_assembly` is
    its only check entry point; `assemble` and `check_geometry` live in
    `validators/geometry.py`; `SubModel` holds no `modules` types; the gear
    function lives in `geometry/units.py`.

### [T2] [`design critic`, `comprehension`, `style`] - Severity: Blocker
*   **Discrepancy Description:** the attach convention put mated beams in the
    same space.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** "Attaching a module to a socket": origins on the mating
    face, +Z out of the module, +X toward higher hole numbers,
    `P_A ∘ S ∘ Rz(turn) ∘ Rx(180°) ∘ inverse(M)`, tests for no overlap and the
    sensor facing −Z.

### [T3] [`design critic`, `codebase`] - Severity: Blocker
*   **Discrepancy Description:** the G4 gear test could not pass: the gears
    are double-bevel and their boxes overlap.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** "Checks", gears note: parallel double-bevel pairs count as
    spur; declared meshes are exempt from collisions; centre planes must
    coincide; non-parallel pairs are errors; the case runs on the synthetic
    table in stage 3 and on the real gears in stage 4.

### [T4] [`design critic`, `codebase`, `style`] - Severity: Blocker
*   **Discrepancy Description:** assembly ran before the attachment checks and
    outside the error wrapper.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** "Checks" and "Placement": `check_geometry` runs last, with
    one skip list; `place()` is wrapped; `CheckRun.status` is `ran`, `failed`
    or `skipped`.

### [T5] [`codebase`] - Severity: Blocker
*   **Discrepancy Description:** existing tests that break were not all
    listed.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** `tests/test_loop.py` and `tests/test_validators.py` lines in
    the plan name each change, including the codegen assertion (1.0), the
    lift torque test and the fake module for the gear-distance check.

### [T6] [`zoom out`, `readiness`] - Severity: Blocker
*   ***AI Suggestion:*** ESCALATE, resolved by E1.

### [T7] [`readiness`] - Severity: Blocker
*   **Discrepancy Description:** stage 4 had no defined part list.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** `lock.json` lists the parts to extract ("The committed
    library files").

### [T8] [`design critic`, `structural`] - Severity: Blocker
*   **Discrepancy Description:** no Risks and Mitigations section.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** new "Risks and Mitigations" section with six risks,
    including pyldraw3 refusing a partial library.

## Majors

### [T9] [`zoom out`, `structural`] - Severity: Major
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** `botspawn geometry setup/extract/accept`, `setup.py` and
    `acceptance.json` are gone; `scripts/extract_geometry.py` and
    `pytest -m ldraw_library` replace them.

### [T10] [`zoom out`, `structural`, `stage 8`] - Severity: Major
*   ***AI Suggestion:*** PROPOSE FIX; CONTEST turning `GEAR_MESH_DISTANCE`
    into a module test now (rerouting is smaller).
*   ***Change:*** "The gear fix, all sites at once": one function;
    `GEOM_GEAR_MESH` for placed gears, `GEAR_*` for unplaced pairs;
    `GEOM_GEAR_UNCHECKED`, worm and face width removed;
    `GEAR_MESH_DISTANCE` routed `module_author`.

### [T11] [`zoom out`, `comprehension`, `design critic`] - Severity: Major
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** "The finding shape" (`Route` literal, default-route
    exceptions), "Checks" table and notes (`GEOM_NOT_PLACED` to
    `module_author`, mount mismatches to `module_author`, collisions between
    instances to `designer`), "The loop" (warnings never reach the proposer),
    module test over every compatible socket.

### [T12] [`design critic`, `comprehension`] - Severity: Major
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** "Checks", collision exemptions note; `Contact` carries a
    reason.

### [T13] [`comprehension`, `structural`] - Severity: Major
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** `GEOM_UNCONNECTED` removed; a module test asserts the
    declared joints connect all parts.

### [T14] [`design critic`, `readiness`] - Severity: Major
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** "Units, frame and poses": integer half-LDU positions; the
    module frame is defined by the first part's anchor; socket and mount
    origins grid-checked in that frame.

### [T15] [`design critic`, `readiness`, `codebase`] - Severity: Major
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** "Per-part geometry": canonical order, merge order with
    `primitive` source, pydantic schemas with example records, the table
    renamed `table.json`. The fingerprint test became the byte-for-byte
    re-extraction test under E2.

### [T16] [`design critic`, `readiness`] - Severity: Major
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** "Placement": full connector frames; the held-joint rule for
    joints with and without a `via`; `seat` uses the full frame.

### [T17] [`structural`, `comprehension`, `readiness`, `codebase`] - Severity: Major
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** "Placement": `SubModel` fields, how
    `resolve_with_defaults` calls `place` and maps each field, the name
    checks, no new `Device` fields, `renamed_params` for `BAD_PARAMS`.

### [T18] [`zoom out`, `structural`, `codebase`] - Severity: Major
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** new "Departures from architecture.md and designer.md";
    `docs/designer.md` added as a target file.

### [T19] [`zoom out`, `readiness`, `codebase`] - Severity: Major
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** "Detailed Implementation Plan": stages, a "Blocks on owner"
    list, one line per target file tagged with its stage, the missing tests
    (seat, assemble, table, extract, `BAD_PARAMS` replacement, tolerant
    `load_inventory`, `validate --out`, `INVENTORY_SHORT` location).

### [T20] [`structural`] - Severity: Major
*   ***AI Suggestion:*** PROPOSE FIX; DECLINE input refs (they belong to
    `core/artifacts.py`, planned later).
*   ***Change:*** `schema_version` on `table.json`, `bom.json` and
    `findings.json` ("Files written").

### [T21] [`comprehension`, `style`, `structural`] - Severity: Major
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** G1 is a parts list; G6 is measurable; 31313 defined at first
    use; owner decisions summarised and linked; new "Terms" section (socket
    kinds, codegen, `GearPair` and `GearMesh`, id notation, route); style
    rewrites throughout.

## Nits

### [T22] [`zoom out`, `stage 8`] - Severity: Nit
*   ***AI Suggestion:*** PROPOSE FIX; CONTEST removing `Socket.slots` (CUJ 3
    needs a designer-route socket finding).
*   ***Change:*** removed per-check seconds and the timing test, `botspawn design`
    writing `model.mpd`, the 90% coverage test, `geometry_fingerprint` on
    `Attempt` (kept in the mpd header), the `run_id` change.
    `SOCKET_CROWDED` covers every socket.

### [T23] [`zoom out`, `catalyst`] - Severity: Nit
*   ***AI Suggestion:*** PROPOSE FIX; DECLINE per-code versions.
*   ***Change:*** "The loop" states that raising `RULES_VERSION` drops every
    lesson.

### [T24] [`style`, `codebase`, `readiness`] - Severity: Nit
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Change:*** hint templates fixed; `place(params)` for the IR module;
    stale `/ 32` lines listed in the gear fix and the plan; `Location` holds
    instances, parts, holes and a position; broken trace lines are skipped
    and counted.

## Declined

*   Compatibility matrix and quarantine; floor-plane check: moved to Future
    Improvements.
*   `seat` emitting joints: a drifted joint already fails
    `GEOM_CONNECTION_MISSING`.
*   `tier` and `scenario` fields: simulator-only in architecture.md.
