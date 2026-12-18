# modules/locomotion/

## Overview

Walking modules. Step 2 adds `locomotion.walker4_crank`: a four-legged
walker built only from the owner's kit (45544 + 45560), with a lambda leg
on each corner, one large motor per side driving both legs of that side
through a crankshaft, and the EV3 brick on top. Design:
[docs/design/02-legs.md](../../../../docs/design/02-legs.md).

*   `frame.py`: the side frame and body layout: hole positions, layers,
    rotations, masses and the centre-of-mass target.
*   `links.py`: whole-stud beams for each leg link, the leg's parts, and
    `place_leg`.
*   `walker4.py`: the module (`WALKER4`): params, `resolve`, `place`,
    `mechanism`, `planar`, `search_space`, `leg_sheet`.

## Interface

`WALKER4` is a `modules.base.Module` with, beside `resolve`:

*   `place(params) -> SubModel`, which raises `CannotPlace` when the parts
    are not collected or a leg does not close at the build angle.
*   `mechanism(params) -> MechanismFragment` and `planar(params) ->
    PlanarMechanism` (see `model/README.md`).
*   `search_space(params) -> SearchSpace`: the buildable values of each
    leg field, starting from `params`.
*   `leg_sheet(params) -> LegSheet`: the front leg, the side frame's holes
    and one leg's nine parts, for `foot_path.svg`.

Parameters (all `ParamSpec`, whole studs unless named): `crank_span_studs`
(2), `rocker_pivot_dx_studs` (4), `rocker_pivot_dy_studs` (8),
`rocker_span_studs` (10), `coupler_span_studs` (4), `foot_along_studs`
(5), `foot_across_studs` (3), `branch` (−1), `side_phase_deg` (180),
`build_angle_deg` (0).

## Invariants

*   Part counts come from placement, so `resolve` and `place` cannot
    disagree.
*   Every link is a real beam with holes at whole studs; a template no
    beam fits raises `UnbuildableLeg`.
*   The rocker pivot sits on the 9L horizontal beam's row (dy = 8), in a
    hole the frame does not already use: dx = ±4 (−4 for a back leg). Any
    other pivot is rejected with `UNBUILDABLE_LEG`. A frame with a movable
    pivot row is a later step.
*   The left crankshaft is placed at `build_angle_deg` and the right at
    `build_angle_deg − side_phase_deg`; back legs are mirrored.
*   The frame width is `W_STUDS = 22`; the centre of mass target is
    `COM_X_TARGET_STUDS = −0.4`, behind the crankshafts.

## Side Effects

None. Placement reads the geometry table, which the caller loads.

## Verification

`tests/test_walker4.py` (resolve, place, mechanism, the frame's holes,
unbuildable legs; geometry tests need the collected parts or the hand
outlines in `tests/hand_parts.py`), plus `tests/test_tier1.py`,
`tests/test_search.py` and `tests/test_sim_cli.py` for the walker under
tier 1, the search and the CLI.
