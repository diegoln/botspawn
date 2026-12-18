# model/

## Overview

The planar model of a module's moving parts, shared by the module that
places them and the simulator that moves them. Step 2 adds two files:

*   `linkage.py`: planar linkages (a ground, one crank, dyads, points) and
    their solver; the lambda leg template, its foot path and its planar
    metrics and gates.
*   `mechanism.py`: the mechanism contract. A module with legs returns a
    `MechanismFragment` beside its `SubModel`, a `PlanarMechanism` for
    tier 1, and a `LegSheet` for the printed foot path.

This answers [architecture.md](../../../docs/architecture.md)'s open
question 3: the mechanism model lives here, not under `sim/`. The full
design is [docs/design/02-legs.md](../../../docs/design/02-legs.md).

## Interface

`linkage.py`

*   `Linkage`, `Ground`, `Crank`, `Dyad`, `Link`, `Point`: a linkage in its
    leg frame (studs, crank at the origin, x forward, y up).
*   `solve(linkage, theta_deg) -> Solved | None`: every joint at one crank
    angle; `None` when a dyad does not close or is singular.
*   `classify(linkage) -> Classification`: crank-rocker or not, where it
    opens, the worst transmission angle.
*   `LegTemplate`, `DEFAULT_LEG`, `lambda_linkage(template)`: the lambda leg
    by its whole-stud fields.
*   `foot_path(template)`, `planar_metrics(template) -> LegMetrics` (stride,
    lift, planar duty, coupler clearance, transmission), `planar_gate(name)`,
    `nearest_passing(...)`: the cheap gates the search and the hints use.
*   Tolerances and minimums with units in the name: `SINGULAR_TOL_STUDS`,
    `LENGTH_TOL_STUDS`, `CONTACT_TOL_STUDS`, `MIN_TRANSMISSION_DEG`,
    `MIN_STRIDE_STUDS`, `MIN_LIFT_STUDS`, `MIN_PLANAR_DUTY`,
    `MIN_COUPLER_CLEARANCE_STUDS`.

`mechanism.py`

*   `MechanismFragment` (`legs`, `crankshafts`, `side_phase_deg`,
    `build_angles`, `param_of`), `LegInstance`, `Crankshaft`, `Rider`.
*   `pose_moving(fragment, angles) -> dict[part, PlanarPose]`: every
    mechanism part at the given crankshaft angles.
*   `PlanarMechanism` and `LegSpot`: the legs, side phase, `param_of` and
    centre of mass from the parameters alone, for tier 1 without placement.
*   `foot_at(spot, shaft_deg)`: one foot in the module frame.
*   `LegSheet`, `SheetHole`: one leg's template, the side frame's holes and
    its parts, for `foot_path.svg`.

## Invariants

*   Pure functions of their inputs: no I/O, no globals, no randomness.
*   Imports only `geometry.pose` and pydantic; nothing from `modules/`,
    `sim/` or `loop/`.
*   One solver: `place()` and tier 1 both call `solve()`, so the placed
    model and the simulated motion cannot disagree.
*   A back leg's plane is turned 180° about its y, so it is solved at
    `180 − θ` of its crankshaft.
*   A rider keeps its part's pose relative to its link; `pose_moving` needs
    no geometry table.
*   Every model is frozen and rejects unknown fields.

## Side Effects

None.

## Verification

`tests/test_linkage.py` (solver, classification, branches, singular
positions, planar metrics; pylinkage as a dev-only oracle),
`tests/test_planar_geometry.py` (planar poses, riders), and the
mechanism tests in `tests/test_walker4.py` and `tests/test_tier1.py`.
