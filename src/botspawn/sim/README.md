# sim/

## Overview

Component 3, the simulator. Step 2 builds tier 1, the kinematic tier: it
turns the cranks with no forces and checks that every leg closes, nothing
collides, the robot rests on its feet without rocking too far, and the feet
step far and high enough. Tier 2 (MuJoCo) arrives in step 4. Design:
[docs/simulator.md](../../../docs/simulator.md) and
[docs/design/02-legs.md](../../../docs/design/02-legs.md).

*   `kinematic.py`: tier 1 (`run_tier1`) and its constants.
*   `rest.py`: the quasi-static rest on a stable facet of the contact hull.
*   `tune.py`: the walker's gates, objective and `tune()` for the search.
*   `report.py`: `tier1.json`, `mechanism.json` and `foot_path.svg`.

The validator that calls tier 1 is `validators/tier1.py` (`check_tier1`).

## Interface

*   `run_tier1(mech, instance, *, fragment, assembly, table, missing_parts,
    known_collisions, body, sample_deg, refine) -> Tier1Result`: findings,
    sub-checks (`classify`, `solve`, `collide`, `rest`, `clearance`,
    `metrics`, `refine`) and the rest samples.
*   `rest(contacts, com, body, contact_tol_studs) -> Rest | None`: the
    stable facet with the least tilt, which feet carry the robot, and any
    body point on it.
*   `best_change(...)`: the one field change, among buildable values, that
    clears a gate; names the parameter and its direction in a finding.
*   `tune(spec, instance, budget_s, keep) -> TuneResult`: searches one
    module instance with `loop.search` and reports the winner, the
    reference and whether the winner rocks no more than the reference.
*   `tier1_json`, `mechanism_json`, `foot_path_svg`, `spec_hash`.
*   Findings (stage `simulator`, `tier = 1`, routed to `designer`):
    `SIM_LINKAGE_LOCK`, `SIM_BRANCH_FLIP`, `SIM_LOW_TRANSMISSION`,
    `SIM_SELF_COLLISION`, `SIM_RANGE_SHORT`, `SIM_ROCK`, `SIM_TIPS`,
    `SIM_BELLY_CONTACT`.
*   Constants with units in the name, in `kinematic.py`: `SAMPLE_DEG`,
    `REFINE_SAMPLE_DEG`, `SIDE_PHASE_BAND_DEG`, `SIDE_PHASE_STEP_DEG`,
    `FOOT_DROP_STUDS`, `MAX_ROCK_DEG`, `MIN_BELLY_CLEARANCE_STUDS`,
    `COM_X_BAND_STUDS`, `BODY_BAND_STUDS`; `SEARCH_KEEP` and
    `SEARCH_BUDGET_S` in `tune.py`.

## Invariants

*   Deterministic: the same spec gives the same findings and the same
    files, byte for byte.
*   Pure Python: no `sim` extra in step 2. pylinkage is a dev-only test
    oracle; leggedsnake is not used.
*   `kinematic.py`, `rest.py` and `report.py` import nothing from
    `modules/`; a parameter is named through `param_of`. `tune.py` is the
    one file that reaches the module library, to build gates for a spec.
*   Without the collected parts, `collide` and `clearance` are skipped with
    `missing parts <ids>` and `rest` uses the feet only, so a cloud session
    still runs classify, solve, rest and metrics.
*   A lock skips every later step with `an earlier step failed`.
*   Hints only name values the side frame can build.

## Side Effects

`report.py` returns strings and dicts; `cli.py` writes them. Nothing here
writes files, reads the network or changes global state.

## Verification

`tests/test_tier1.py` (each step and finding, the cloud path without
parts), `tests/test_search.py` (gates, objective, `tune` on the lock spec
and with hand parts), `tests/test_sim_cli.py` (`botspawn sim` and `tune`,
the files they write, the 1:1 sheet).
