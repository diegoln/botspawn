# Step 2, legs and kinematic simulation: design draft 2

*   **Author:** Elephant (Claude), for Diego
*   **Status:** Draft 2, waiting for the second Goldfish review. Draft 1
    (commit 880ac62) was reviewed and found two blockers in the leg
    ([draft_review_report.md](draft_review_report.md)); the owner chose the
    adjusted lambda ("Lambda ajustada", 2026-12-18) and this draft is
    rewritten around it.
*   **Date:** 2026-12-18
*   **Inputs:** [brainstorm_intake.md](brainstorm_intake.md),
    [concepts_brief.md](concepts_brief.md),
    [draft_review_report.md](draft_review_report.md), and the lattice spike
    ([../../../spikes/02-legs-pylinkage/lattice/](../../../spikes/02-legs-pylinkage/lattice/),
    results in the spike's README).
*   **Approved previous step:** [../01-geometry.md](../01-geometry.md). Its
    contracts stay in force unless this doc lists a departure.

--------------------------------------------------------------------------------

## Overview

Step 2 teaches Botspawn to build a robot that walks. It adds one root
module, `locomotion.walker4_crank`: four lambda-family legs, two per side.
Each side has one crankshaft that carries both of that side's legs, one on
each face of the side frame, and one large motor that turns it through a
gear pair. It adds the first simulator tier, a kinematic check that turns
the cranks through a full cycle and answers, without physics: does every
linkage close, do parts hit each other, how far and how high do the feet
move, and how much does the body rock as it rests on its lowest feet. It
adds a search that tunes the leg's whole-stud dimensions against hard gates.

Everything stays inside the owner's kit (45544 + 45560 + extras), and the
result is still an LDraw file the owner can open.

The owner's decisions that shape this draft:

*   **Success** is one generated four-leg walker that passes geometry at
    rest, completes its cycle in tier 1, has a stride and a lift of at least
    one stud, and stays balanced; broken copies are rejected with a finding
    that names the parameter; the search improves an infeasible leg (intake,
    answer 1, "Sim, todas").
*   **A lambda-family leg first**, Klann later (answer 2).
*   **The owner builds one leg by hand at the end** and compares it with the
    printed foot path (answer 3).
*   **Balance is a controlled rock** ("Sim, as duas"): the body may tilt as
    it rests on its lowest feet, up to about 8°, and never touches the
    ground.
*   **The loop-engine extraction and the stagnation and repetition stops
    move to step 3** (same answer).
*   **Adjusted lambda** ("Lambda ajustada"): keep a four-bar leg, tilt it so
    the rocker pivot sits above and in front of the crank, and put the foot
    at the corner of an L-shaped coupler. Fall back to Klann only if this
    does not pass with margin. It passes (section "The default leg").

## The Problem

Step 1 can only build robots whose parts sit at right angles and never
move. A walker breaks both assumptions: a leg always has beams at odd
angles, and the point of the robot is that its parts move. Today Botspawn
cannot place an angled beam, cannot move a mechanism through its cycle,
and cannot say why a leg fails in terms a designer can act on.

Two traps were found on the way and shape the design:

1.  **Four point feet in diagonal pairs are not always statically stable**
    (concepts brief): part of every cycle stands on two feet. The owner
    accepted a controlled rock instead.
2.  **The textbook Chebyshev lambda stands on its arc, not its straight
    segment** (draft 1 review, blocker 1). The straight segment of its foot
    path faces the pivots, so with the body above the legs the ground
    touches the arc: duty 0.05, stride 2.7. No straight-coupler
    crank-rocker stands on a flat far side at any tilt (spike
    `review/far.py`, `far2.py`). The fix is a tilted frame and a foot off
    the coupler line, found by a search on a stud lattice (spike
    `lattice/`).

## Goals

1.  **G1. Angled parts.** A part in a mechanism can sit at any angle about
    its leg plane's normal, and geometry checks handle it. Step 1's
    reference outputs keep the bytes listed in "Byte identity".
2.  **G2. One linkage solver.** A closed-form four-bar solver with an
    explicit branch, used by both placement and tier 1, so they cannot
    disagree.
3.  **G3. The walker module.** `locomotion.walker4_crank` places a
    four-leg walker from kit parts at any crank angle, with its frame,
    drive train and body, and describes its mechanism.
4.  **G4. Tier 1.** A kinematic check over a full crank cycle that reports
    lock, branch flip, poor transmission, self-collision, short stride or
    lift, too much rock, tipping and belly contact, as findings with a
    phase angle and the parameter to change.
5.  **G5. The search.** Tunes the leg over the whole-stud space the kit can
    build, with hard gates and one objective, cheapest checks first.
6.  **G6. Outputs for people.** `mechanism.json`, `tier1.json` and a 1:1
    foot-path SVG the owner can print and hold against a built leg.

### Success criterion (with numbers)

The generated walker, with default parameters:

*   Opens in a viewer and looks right to the owner (once, as in step 1).
*   Passes every applicable step-1 geometry check at its build angle and at
    every tier-1 sample.
*   In tier 1: closes at every sample with no branch flip; minimum
    transmission angle at least 20°; stride at least 4 studs; lift at least
    1 stud; rock at most 8° at every side phase within ±30° of the nominal
    and every centre-of-mass position in the ±1 stud band; body clearance
    at least 0.5 stud.
*   Deliberately broken copies (Verification Plan, item 6) are rejected
    with the expected code, the parameter name and the phase angle.
*   The search, started from a leg that locks, returns a candidate that
    passes every check above.
*   The owner's hand-built leg traces the printed foot path within about
    one stud (manual, last stage).

## Non-Goals

*   **No forces, motors or contact physics.** Torque is an estimate (a
    warning) and slip is a metric with no finding. Real balance waits for
    MuJoCo in step 4.
*   **No program.** The side phase is a parameter the program must hold;
    step 2 records it and checks a band around it.
*   **Nothing for the LLM designer.** The LLM does not compose walkers
    until step 3. So these move to step 3 with it: routing tier-1 findings
    by reproducing them on the module defaults, search records in the main
    trace and `Attempt.origin`, the prompt and hint change to "drivebase.*
    or locomotion.*", and `RULES_VERSION = 2`.
*   **No loop-engine extraction, no stagnation or repetition stops**
    (owner). Moved to step 3.
*   **No mass model.** The centre of mass is a fixed point with a ±1 stud
    fore-and-aft band (section "Body and centre of mass"). A mass table and
    a computed centre of mass wait until a second walker needs them.
*   **Only the lambda family.** Klann, Jansen and six legs are future work.
    `LegTemplate.leg_type` keeps room for them.
*   **No turning.** Turning by speed difference sweeps through every side
    phase; step 2 checks walking straight.

## Open Questions

1.  **The drive's clearance** (stage 1). The transfer axle passes through
    the inner leg's layers at the one lattice point near the crankshaft
    that no leg sweeps (section "Drive"), with 0.35 stud to spare after
    its own radius. Stage 1 confirms this on the parts' real outlines; if
    it fails, the fallback is Alternative E.
2.  **`MAX_ROCK_DEG`.** The owner said "about 8°". The default walker rocks
    4.2° to 5.7° depending on track (table in "The walker"), so 8° leaves
    margin. It is a named constant the owner can change after the
    hand-built leg.
3.  **The lift margin.** The default leg lifts 1.25 studs against a
    1-stud gate. The alternative with a 1.87-stud lift rocks 8.5° to 8.9°,
    over the limit. The draft keeps the default and shows the lift on the
    printed path, so the owner judges it on the built leg.
4.  **Friction at the coupler-rocker joint.** The joint passes three layers,
    and the kit's 3L pins (`6558`) have friction ridges. The hand-cranked
    side (stage 3) shows whether it binds; the fallback is a 3L axle
    (`4519`) with bushes, which turns freely in round holes.

## Critical User Journeys (CUJs)

### CUJ 1: The owner looks at the walker once

*   **Given**: the repository on the owner's Mac, `uv sync --extra geometry`
    run, the collected part files committed, and LeoCAD installed.
*   **When**: the owner runs `botspawn sim examples/walker4.json --out
    out/walker4`.
*   **Then**: the command prints a one-line verdict and the check list with
    statuses; it writes `model.mpd`, `bom.json`, `findings.json`,
    `mechanism.json`, `tier1.json` and `foot_path.svg`; `model.mpd` opens
    in LeoCAD showing two side frames, four legs, two motors and the brick
    on top. One-time sign-off, as in step 1.

### CUJ 2: A broken walker is rejected with the parameter to change

*   **Given**: a spec that sets `rocker_span_studs` to 4, so the leg cannot
    close.
*   **When**: `botspawn sim` runs on it.
*   **Then**: it exits non-zero with one `SIM_LINKAGE_LOCK` finding whose
    `param` is `rocker_span_studs`, `direction` is `increase`, the hint
    gives the nearest passing value found by trying neighbouring values,
    and `location.phase_deg` is the first crank angle where it fails.
    Tests assert on fields, not text.

### CUJ 3: The search fixes a leg

*   **Given**: `examples/walker4-lock.json`, the spec from CUJ 2.
*   **When**: the owner runs `botspawn tune examples/walker4-lock.json
    --module walk --out out/tune`.
*   **Then**: it prints how many candidates it tried, how many passed each
    gate, the winner's parameters and metrics, the time taken and whether
    the space was exhausted; it writes `SPEC.tuned.json` and
    `search.jsonl`; `botspawn sim` on the tuned spec exits zero.

### CUJ 4: The owner checks a real leg

*   **Given**: `foot_path.svg` from CUJ 1 and the parts list for one leg on
    it.
*   **When**: the owner prints the SVG at 100 %, checks its 10-stud scale
    bar measures 80 mm, builds one leg on a side frame and turns the crank
    by hand over the print.
*   **Then**: the foot follows the printed path within about one stud, and
    the owner's result is recorded in this doc's Status line.

### CUJ 5: A cloud session works on tier 1 without the LDraw library

*   **Given**: a cloud session with a core install (no extras) and no
    collected files for the new parts.
*   **When**: it runs `pytest`.
*   **Then**: the solver, the planar leg metrics, the rest check and the
    search's tests run and pass; tests that need a new part's geometry skip
    with a warning naming the missing part (section "Catalog and library").

## Technical Plan (Architecture)

### Terms

| Term | Meaning |
|---|---|
| Stud | 8 mm, 20 LDU. Spans and planar positions are in studs; layer offsets are in LDU. |
| Span | Hole-to-hole distance in studs. A straight beam with n holes offers spans up to n − 1 by using two of its holes; spare holes overhang. |
| Leg plane | The vertical plane a leg moves in, parallel to the walking direction. |
| Leg frame | Planar coordinates in studs: crank axle at (0, 0), x forward (the walking direction), y up. |
| Front leg, back leg | The front leg's rocker pivot and foot are ahead of the crank; the back leg is the front leg reflected in the plane x = 0. |
| Knee B, joint C | B: where crank and coupler join. C: where coupler and rocker join. |
| Branch | Which of the two positions of C the four-bar takes. Fixed by the template. |
| Crank angle θ | Angle of the crank arm, from +x toward +y, in the leg frame. |
| Crank-arm offset | Angle between the two crank arms keyed on one axle, back minus front, in crank degrees. Axle holes allow 0, 90, 180, 270. |
| Side phase | θ_left − θ_right, in crank degrees. Held by the program. |
| Contact point | Where a foot touches the ground: `FOOT_DROP_STUDS` below the foot hole's centre. |
| Planar stance | Used only in the leg search: the samples where the foot is within `CONTACT_TOL_STUDS` of its own path's lowest point, gravity along −y. |
| Rest facet | Used for the robot: the facet of the lower convex hull of all contact points and the body's low points that the line of gravity through the centre of mass meets. |
| Rock | The rest facet's tilt from horizontal. |
| Duty factor | Share of the cycle a foot is in planar stance (leg search) or on the rest facet (robot). Reports say which. |
| Transmission angle | The acute angle between the coupler line B–C and the rocker at C. Small values jam real LEGO. |

### Conventions

*   **World and module frames**: x forward, y up, z to the robot's left
    (right-handed). `place()` converts to LDraw's −y-up frame through
    step 1's `Pose`, as the drive base does.
*   **Both sides measure θ about the left-pointing axis**, so walking
    straight both crankshafts turn the same way. The spike shows the front
    foot moves backward while down when θ decreases (clockwise seen from
    the robot's left), so forward walking is decreasing θ. Stage 0 asserts
    this sign from the template.
*   **Motor degrees** are crank degrees times the drive ratio, with its
    sign: each external mesh reverses (section "Drive").
*   **Crank-arm offset 0** means the front and back crank arms on one axle
    point the same way, so both crank pins are at the same θ.

### Where the pieces sit

```
src/botspawn/
  geometry/
    pose.py         # + PlanarPose (float), see below
    obb.py          # NEW: oriented-box overlap (separating axis)
    checks.py       # PlanarPose-aware joints, collisions, on-grid
    mpd.py          # float matrices for PlanarPose parts
    gears.py        # + gear_ratio(meshes, from, to), signed
  model/            # NEW package, pure Python
    linkage.py      # four_bar(), classify(), LegTemplate, planar leg metrics
    mechanism.py    # MechanismFragment, pose_moving()
  modules/
    locomotion/
      walker4.py    # locomotion.walker4_crank: params, place(), mechanism()
      frame.py      # side frame, drive and body placement
      links.py      # link role -> kit part and connectors
  sim/              # NEW package, pure Python
    kinematic.py    # tier 1
    rest.py         # rest facet, rock, tipping, clearance
    report.py       # tier1.json and foot_path.svg
  design/           # NEW package
    tune.py         # the search; receives checks, never imports sim/
  core/findings.py  # schema additions
  cli.py            # botspawn sim, botspawn tune
data/
  parts.json, ldraw/, geometry/table.json   # + the new parts
```

Tier 1 is pure Python (`math` only), like the rest of the core; no new
runtime dependency. pylinkage is a dev dependency used only as a test
oracle for the solver.

### Angled parts: `PlanarPose`

Draft 1's hinge pose could not pose the coupler, whose pivot moves. Draft 2
uses a float pose inside a grid plane:

```python
class PlanarPose(BaseModel):
    model_config = ConfigDict(frozen=True)
    plane: Pose          # step-1 Pose: the leg frame's origin and axes, on the grid
    u_studs: float       # translation along the plane's x
    v_studs: float       # translation along the plane's y
    angle_deg: float     # rotation about the plane's z, applied first
```

For a point q in the part's own frame (LDU), its world position is

```
world(q) = plane.apply( T(20·u, 20·v, 0) · Rz(angle) · q )
```

with `Rz` the rotation about the plane's z axis (half-LDU internally, as
`Pose`). `Pose.compose(PlanarPose)` returns a `PlanarPose` whose `plane` is
the composed step-1 pose, so a module frame or a socket frame can carry a
planar part; a `PlanarPose` is never composed into another `PlanarPose`.
`matrix()` returns floats.

Rules:

*   `PlacedPart.pose` becomes `Pose | PlanarPose`. A `PlanarPose` is allowed
    only on parts listed in `SubModel.mechanism_parts` (new field, default
    empty); the `SubModel` validator rejects it elsewhere, so step-1
    modules cannot use it by accident.
*   `plane.pos` must be on the 20-LDU grid; `u`, `v` and `angle` are free.
*   Joint coincidence: a joint with a `PlanarPose` part on either side
    matches when hole centres are within `POSE_TOLERANCE_LDU` and axes are
    parallel within `AXIS_TOLERANCE = 1e-6` (on |dot| − 1). Joints between
    plain parts keep step 1's exact test.

Call sites that read `PlacedPart.pose` today and must accept both types:

| File | What changes |
|---|---|
| `geometry/types.py` | `PlacedPart.pose` union; `SubModel.mechanism_parts` and its validator |
| `geometry/seat.py` | `connector_world` returns float positions for `PlanarPose` |
| `geometry/checks.py` | `_parallel` gains the tolerance path; the joint check uses `POSE_TOLERANCE_LDU`; collision dispatches to `obb.py` when either part is planar |
| `geometry/mpd.py` | writes `PlanarPose` matrices with 6 decimals |
| `modules/placed.py` (`_Builder`) | adds `place_planar(...)` next to the existing placement calls |
| `validators/geometry.py` | assembles module poses into world poses for both types |

### Collision: one oriented-box primitive

`geometry/obb.py`: `overlap(box_a, xform_a, box_b, xform_b) -> float`
(penetration depth in LDU, 0 when apart), separating-axis test on the
parts' existing boxes. `GEOM_COLLISION` calls it when at least one part is
planar; pairs of plain parts keep the axis-aligned path. Exemptions are
step 1's: parts joined by a joint, the pin or axle `via` of a joint and
each part it joins, and pairs in `allowed_contacts`. Tier 1 calls the same
function at every sample. Spare holes lie inside the beam's box, so they
are covered.

### The linkage solver (`model/linkage.py`)

```python
def four_bar(theta_deg: float, t: LegTemplate) -> FourBarPose | None
```

Leg frame, studs, float. The crank pin is B = c·(cos θ, sin θ); the rocker
pivot is D = (dx, dy); C is the intersection of the circle of radius k
about B and the circle of radius r about D, on the template's branch. The
foot is F = B + a·û + b·n̂, where û is the unit vector from B to C and n̂
is û turned 90° toward the side away from D. `four_bar` returns B, C, F,
the transmission angle, and `singular=True` when |BD| is within
`SINGULAR_TOL_STUDS = 0.05` of |k − r| or k + r. It returns `None` when the
circles do not meet. (Draft 1's straight coupler is b = 0.)

`classify(t)` runs before sampling: the leg must be a crank-rocker (the
crank turns fully and the rocker does not). It solves at 1° steps and
rejects a `None`, a singular sample, or a rocker that turns through 360°.
The finding's hint carries the nearest passing value of each span, found
by trying ±1 and ±2.

At every sample tier 1 also checks the branch (`SIM_BRANCH_FLIP`), every
link length against the template within `LENGTH_TOL_STUDS = 0.01` (a guard
against solver bugs) and the transmission angle.

`place()` and tier 1 both call `four_bar`, so the LDraw file at the build
angle is the state tier 1 starts from.

### The leg template

```python
class LegTemplate(BaseModel):
    leg_type: Literal["lambda"] = "lambda"
    crank_span: int          # c
    pivot_dx: int            # rocker pivot, front leg frame
    pivot_dy: int
    rocker_span: int         # r
    coupler_span: int        # k, B to C
    foot_along: int          # a, from B along B->C
    foot_across: int         # b, away from the rocker pivot
    branch: Literal[1, -1]
```

The back leg is the same template reflected (x → −x); `mechanism()`
records which leg is reflected. The rocker pivot is an integer lattice
point so both pivots are holes of the side frame.

### The default leg

From the lattice spike (`lattice2.py`, `pick.py`, `coupler.py`), in the
front leg's frame:

| Quantity | Value |
|---|---|
| Crank c | 2 |
| Rocker pivot (dx, dy) | (4, 8): 4 ahead of the crank axle, 8 above |
| Rocker r | 10 |
| Coupler k (B to C) | 4 |
| Foot (a, b) | 5 along from B (1 past C), 3 away from the pivot |
| Stride (planar stance) | 4.27 studs |
| Lift | 1.25 studs |
| Duty (planar stance) | 0.51 |
| Minimum transmission angle | 32.1° |
| Foot path height | from 5.02 to 3.76 studs below the crank axle |
| Foot stance, fore and aft | from 1.75 to 6.02 studs ahead of the crank axle |
| Lowest joint (B or C) | 2.0 below the crank axle, so 3.5 studs above the contact |

The spike's frame has x pointing backwards; the numbers above are
converted. Stage 0 reproduces them from the template and fixes the branch
value in the leg frame.

Alternatives the spike found: (c 2, pivot 4, 8, r 9, k 4, a 4, b 4) has a
47° transmission angle and 5.4° rock, but its rocker uses two holes 9 apart
on an 11-hole beam with a spare hole overhanging; (r 10, a 5, b 4) lifts
1.87 but rocks 8.5° to 8.9°. The search can reach both.

### Leg parts and joints

Per leg, all in the kit (45544 + 45560). "Need" is for four legs.

| Role | Part | Need / have | Joint and connector |
|---|---|---|---|
| Crank | `6632` thin liftarm 1×3, axle holes at both ends | 4 / 10 | keyed on the crankshaft |
| Coupler, main | `32524` beam 7 holes, holes −1 to 5 on the B–C line | 4 / 20 | B: smooth axle-pin `3749`, axle end in the crank, pin end in the coupler |
| Coupler, foot arm | `32140` L-beam 2×4: corner at hole 5, short arm over holes 4 and 5, long arm the 3 holes on to the foot | 4 / 18 | stacked on the main beam: pin at hole 5 (`2780`) and the 3L pin at C |
| Rocker | `32525` beam 11 holes, span 10, no spare hole | 4 / 10 | C: 3L pin `6558` through main beam, foot arm and rocker (Open Question 4); pivot: see "Side frame" |
| Foot | the end hole of the foot arm's long arm | | contact 0.5 stud below the hole's centre |

`coupler.py` shows every other hole of the coupler stays at least 0.88
stud above the foot's stance height at every angle, so the foot is the
lowest point of the leg.

`modules/locomotion/links.py` maps each role and span to a part: crank
`6632` (span 2) or `60483` (span 1) (`32449`, span 3, has only two in the
kit, not enough for four legs); rocker and coupler main, the straight
beams 3 to 15 holes; foot arm, `32140` (across 1 or 3) or `32526` L 3×5
(across 2 or 4). The search proposes only what this table offers, and the
inventory check counts the parts.

### Side frame and layer stack

Each side has one side frame. Its centre plane is at lateral z = ±W/2 (W
from "Body and centre of mass"), and its holes, in the leg frame, are:
crankshaft (0, 0), transfer axle (0, 4), front rocker pivot (4, 8) used
from the outer face, back rocker pivot (−4, 8) used from the inner face.

Layers, as the lateral offset from the frame's centre plane, positive
outward (LDU; a beam is 20 thick, a thin liftarm 10):

| Offset (LDU) | Part | Where in the leg plane |
|---|---|---|
| 90 to 110 | front rocker `32525` | swings from (4, 8) |
| 70 to 90 | front foot arm `32140` | |
| 50 to 70 | front coupler main `32524` | |
| 40 to 50 | front crank `6632` | on the crankshaft |
| 30 to 50 | T-beam `60484`: bar over (−1, 8) to (1, 8), stem over (0, 7) and (0, 6) | above y = 5.5; the crank's sweep stays within 3 studs of (0, 0) |
| 10 to 30 | vertical beam `40490`, 9 holes, (0, 0) to (0, 8) | bearings for the crankshaft and the transfer axle |
| −10 to 10 | horizontal beam `40490`, 9 holes, (−4, 8) to (4, 8); 40T gear on the crankshaft; 24T gear on the transfer axle | beam above y = 7.5, gears below y = 5.7 |
| −30 to −10 | vertical beam `40490` | bearings |
| −50 to −30 | T-beam `60484` and back crank, mirrored | |
| −110 to −50 | back leg, the same stack mirrored | swings from (−4, 8) |

Why it is rigid: each T-beam pins to the horizontal beam at three holes
(3L pins at x = ±1, which cross the vertical beam's layer where it has no
part, and at x = 0 through the vertical beam) and to its vertical beam at
(0, 7) and (0, 6), so no beam can turn about a single pin.

Why the legs miss each other and the frame (`lattice/` numbers, re-checked
on placed parts in stage 1):

*   The two legs of one side are on opposite faces and never share a
    layer. This removes draft 1's blocker 2.
*   Coupler holes pass over the crankshaft's centre, so the crankshaft ends
    inside the cranks: a 5L axle (`32073`) from −50 to 50 LDU.
*   The crank's axle-pin protrudes 10 LDU toward the frame (40 to 30 LDU);
    the only part in that layer is the T-beam, which stays above y = 5.5.
*   Each rocker pivot is an axle through rocker, foot arm, coupler, crank
    layer, T layer and vertical-beam layer into the horizontal beam. No
    coupler hole comes within 6.35 studs of the pivot, the crank stays
    within 3 studs of (0, 0), and the T-beam ends at x = ±1.5. The axle
    needs retention at both ends; stage 1 picks its length and bushes
    from the kit (7L `44294`: 7, 8L `3707`: 3, bush `3713`: 55).

### Drive

One large motor per side turns its crankshaft through a 24T gear on a
transfer axle at (0, 4) and a 40T gear on the crankshaft, both in the
frame's middle layer: centre distance 1.5 + 2.5 = 4 studs, ratio 40/24 =
5/3 reduction, one external mesh, so the crankshaft turns opposite to the
transfer axle. `gear_ratio()` computes this from the module's `GearMesh`
list (it is never typed by hand), and `GEOM_GEAR_MESH` checks the
distance.

Why (0, 4): it is the only lattice point at a valid mesh distance from the
crankshaft that no leg sweeps. The transfer axle passes through the inner
leg's layers there with 0.59 stud to the nearest link edge, 0.35 after the
axle's own radius. Every point 3 studs away (an 8T gear) is swept. The
24T's tips reach y = 5.61; the middle layer holds nothing else below
y = 7.5, so the gear is clear (the T-beam stem, which reaches down to 5.5,
is in another layer).

The transfer axle runs inward from the middle layer to the motor's output,
beyond the inner leg's layers (inside −110 LDU). The motor sits under the
brick with its body along x. Its outline and output position come from the
collected part file and `MOTOR_SPECS`; stage 1 places it and the swept
check confirms the clearance (Open Question 1).

### Body and centre of mass

*   **Brick on top.** The EV3 brick lies flat above the side frames, on
    cross beams pinned to both horizontal beams at y = 8. No leg part
    reaches above y = 8.5 (the rocker pivots are the legs' highest
    points), so nothing touches the brick.
*   **Frame spacing W** follows from what must fit between the frames'
    centre planes: two inner leg stacks (110 LDU each) and the two motors
    side by side. `place()` computes W and reports it in `measured`; it is
    not searched. With the foot arm's centre 80 LDU (4 studs) from the
    frame's centre plane, the outer feet are at ±(W/2 + 4) studs and the
    inner feet at ±(W/2 − 4).
*   **Centre of mass** is a fixed point: x = 0 (over the crankshafts),
    z = 0, `COM_HEIGHT_STUDS` above the crankshafts (default 8, the top of
    the frame, where the brick sits; the brick and motors carry most of
    the mass). Tier 1 checks rock and tipping for x within
    `COM_X_BAND_STUDS = 1` of that point.
*   **Sensor socket.** The front cross beam provides a `beam_face` socket,
    so `sensor.ir_front` (which mounts on `beam_face`) attaches unchanged,
    and a test proves it.

### The walker

A front leg and a back leg on each crankshaft, crank-arm offset 0, sides
180° apart. Rock from `rock2.py` (planar feet, rest on the lower facet),
for side phases 150° to 210° and the centre of mass at x = −1, 0 and +1:

| Track, outer / inner feet (studs) | 150° | 165° | 180° | 195° | 210° | x = ±1, 180° |
|---|---|---|---|---|---|---|
| 16 / 8 | 5.7 | 5.6 | 5.5 | 5.6 | 5.7 | 5.5 |
| 18 / 10 | 5.0 | 4.9 | 4.8 | 4.9 | 5.0 | 4.8 |
| 22 / 14 | 4.0 | 3.9 | 3.9 | 3.9 | 4.0 | 3.9 |
| 26 / 10 | 4.5 | 4.3 | 4.2 | 4.3 | 4.5 | 4.2 |

At track 26 / 10, crank-arm offset 90° rocks 15.6°, 180° rocks 9.4° and
270° rocks 9.6°; side phase 0° tips. So the default fixes the offset at 0,
and the search may try the others.

`rock2.py` keeps the centre of mass at ground level; tier 1 raises it to
`COM_HEIGHT_STUDS` (step 6 of "Tier 1").

### The mechanism contract

New fields and entry points:

```python
class SubModel(BaseModel):            # geometry/types.py, addition
    mechanism_parts: list[str] = []   # parts that may carry a PlanarPose

class Module:                         # modules/base.py, additions
    mechanism: Callable[[dict], MechanismFragment] | None = None
    place_at: Callable[[dict, dict[str, float]], SubModel] | None = None
    # place_at(params, {crankshaft_id: theta_deg}) places the robot at those angles

def pose_moving(fragment: MechanismFragment,
                angles: dict[str, float]) -> dict[str, PlanarPose]:
    # model/mechanism.py: poses of every mechanism part at those crank
    # angles, by the same four_bar call place() uses. Tier 1 uses this, not
    # place_at, so a sample does no geometry-table lookups.
```

```python
class LegInstance(BaseModel):
    id: str                          # "left_front"
    template: LegTemplate
    reflected: bool                  # back legs
    plane: Pose                      # leg frame in the module frame
    crankshaft: str
    arm_offset_deg: Literal[0, 90, 180, 270]
    parts: dict[str, str]            # role -> placed part id

class Crankshaft(BaseModel):
    id: str
    axle_part: str
    motor_port_role: str             # "left_drive"
    ratio: float                     # signed, from gear_ratio()

class MechanismFragment(BaseModel):
    module: str
    legs: list[LegInstance]
    crankshafts: list[Crankshaft]
    side_phase_deg: float
    param_of: dict[str, str]         # template field or quantity -> ParamSpec name
```

`param_of` lets tier 1 name the parameter in a finding without importing
`modules/`. `mechanism.json` writes the fragments with the spec hash and
the geometry fingerprint; no stable schema is promised until step 4.

The walker's parameters (all `ParamSpec`, ranges from `links.py`):
`crank_span_studs` (2), `rocker_pivot_dx_studs` (4),
`rocker_pivot_dy_studs` (8), `rocker_span_studs` (10),
`coupler_span_studs` (4), `foot_along_studs` (5), `foot_across_studs` (3),
`branch`, `crank_arm_offset_deg` (0), `side_phase_deg` (180, not searched),
`build_angle_deg` (0).

### Tier 1 (`sim/kinematic.py`)

Input: the resolved spec, the placed assembly and the fragments. Output:
findings, one `CheckRun` with a sub-check per step, and a `Tier1Result`.

1.  **Classify** each distinct template. Fail fast with `SIM_LINKAGE_LOCK`.
2.  **Sample** θ every `SAMPLE_DEG = 5` over 360°, for each side phase in
    nominal ± `SIDE_PHASE_BAND_DEG = 30` in 15° steps.
3.  **Solve** each leg with `four_bar`; check branch, lengths, transmission.
4.  **Pose** the mechanism parts with `pose_moving`.
5.  **Collide**: every pair where at least one part moves, with
    `obb.overlap` and step 1's exemptions, including pairs inside one leg
    and pairs against the frame, drive and body.
6.  **Rest** (`sim/rest.py`): contact points of all feet plus the body's
    lowest box corners; find the lower-hull facet the gravity line through
    the centre of mass meets, for each x in the centre-of-mass band. Tilt
    the body by that facet, recompute where the centre of mass at
    `COM_HEIGHT_STUDS` falls, and check it is still over the facet; if not,
    or if no facet is met, `SIM_TIPS`. Report rock, which feet are on the
    facet, and body clearance.
7.  **Metrics** per leg: stride, lift, planar and robot duty, foot speed
    while down. Per robot: worst rock, worst clearance, slip (spread of
    foot speeds on the facet; no finding), torque estimate.
8.  **Refine**: the final candidate is re-run at `REFINE_SAMPLE_DEG = 1`,
    so a short lock or collision between 5° samples is caught. `botspawn
    sim` always refines; the search refines only its winner.

Constants live in `sim/kinematic.py` with units in the name:
`SAMPLE_DEG = 5`, `REFINE_SAMPLE_DEG = 1`, `SIDE_PHASE_BAND_DEG = 30`,
`CONTACT_TOL_STUDS = 0.1`, `FOOT_DROP_STUDS = 0.5`,
`MIN_TRANSMISSION_DEG = 20`, `MIN_STRIDE_STUDS = 4`, `MIN_LIFT_STUDS = 1`,
`MAX_ROCK_DEG = 8`, `MIN_BELLY_CLEARANCE_STUDS = 0.5`,
`LENGTH_TOL_STUDS = 0.01`, `SINGULAR_TOL_STUDS = 0.05`,
`COM_X_BAND_STUDS = 1`, `COM_HEIGHT_STUDS = 8`,
`TORQUE_SAFETY_FACTOR = 2`.

Torque estimate: total mass (the modules' existing `mass_g`) times the
largest rate of body height change per radian of crank, times
`TORQUE_SAFETY_FACTOR`, against `MOTOR_SPECS` rated torque times the
ratio. It ignores friction, so it is a warning only.

Cable stretch, in simulator.md's tier-1 list, is out of step 2: both motors
are fixed to the body, so no cable moves.

### Findings

New codes, stage `simulator`, `tier = 1`:

| Code | Severity | When | Param named |
|---|---|---|---|
| `SIM_LINKAGE_LOCK` | error | not a crank-rocker, no closure, or singular | the span whose ±1 or ±2 change passes `classify` |
| `SIM_BRANCH_FLIP` | error | C changes branch | the span nearest its bound |
| `SIM_LOW_TRANSMISSION` | error | transmission below 20° | the span with the largest effect |
| `SIM_SELF_COLLISION` | error | two parts overlap at some sample | the span or offset that separates them; names both parts and the phase |
| `SIM_RANGE_SHORT` | error | stride or lift below the minimum | the span with the largest effect |
| `SIM_ROCK` | error | rock above 8° | `crank_arm_offset_deg`, then spans |
| `SIM_TIPS` | error | centre of mass not over the rest facet | `crank_arm_offset_deg`, then spans |
| `SIM_BELLY_CONTACT` | error | body below 0.5 stud | the span with the largest effect |
| `SIM_LOW_TORQUE_MARGIN` | warning | estimated torque above half the rated torque | none (module author) |

"Largest effect" re-runs the planar leg metrics with each span ±1, so the
hint states a direction that was tried. Draft 1's `SIM_UNSTABLE_PHASE` is
split into `SIM_ROCK` and `SIM_TIPS`; `SIM_GAIT_MISMATCH` and
`SIM_FOOT_SLIP` are dropped.

Routing: every tier-1 finding routes to `designer`, except
`SIM_LOW_TORQUE_MARGIN` (`module_author`). Routing by reproducing a finding
on the module's defaults moves to step 3, when a designer exists to route
to.

Schema additions, all optional with defaults so step-1 lines load:
`ValidationError.tier: int | None`, `param: str | None`,
`direction: Literal["increase", "decrease"] | None`;
`Location.phase_deg: float | None`, `side_phase_deg: float | None`.

### `CheckRun` and applicable checks

`CheckRun` gains `reason: str | None` and `sub: list[SubCheck]` (`name`,
`status` in `ran`, `failed`, `skipped`, `reason`), so `check_assembly`
reports each geometry sub-check and tier 1 each of its steps.
`_check_stance` (`GEOM_STANCE`) reports `skipped: no wheels` for a walker
instead of returning nothing; tier 1's rest check replaces it.

### Byte identity

For the step-1 reference (`examples/reference.json`), a regression test
pins:

*   `model.mpd`: byte-identical except the geometry fingerprint in its
    header, which changes because `table.json` gains parts. The test
    builds the expected header from the current fingerprint and pins every
    other byte.
*   `bom.json`: byte-identical.
*   `findings.json`: byte-identical. The writer keeps `schema_version: 1`
    and leaves out the new fields when no finding uses them; it writes
    `schema_version: 2` only when one does.

### The search (`design/tune.py`)

```python
def tune(module: str, base_params: dict, checks: Sequence[Check],
         budget_s: float = 120) -> TuneResult
```

`checks` is an ordered list injected by `cli`; `tune` never imports `sim/`
or `geometry/`, and its tests use fake checks.

*   **Space** (bounded by `links.py`): crank 1 or 2; rocker pivot dx 2 to
    6, dy 4 to 10; rocker 4 to 14; coupler 2 to 8; foot along −1 to
    coupler + 2, across 1 to 4; branch ±1; crank-arm offset in four values.
    Side phase is not searched. About 120,000 leg templates before pruning.
*   **Order**: the planar leg gates (closure, transmission, stride, lift,
    planar duty at least 0.4, coupler holes above the foot) per distinct
    template; walker rest over the side-phase band for the survivors (the
    spike: under twenty); placement and geometry on the best `K = 20`
    only.
*   **Objective**: lowest worst-case rock among candidates that pass every
    gate; ties by longer stride, then larger transmission angle. No
    weights. (Draft 1 used longest stride; the review showed rock is the
    binding constraint.)
*   **Mode**: collect-all. Each candidate's line in `search.jsonl` records
    its parameters, the last gate it passed, its metrics and codes.
*   **Budget**: the numpy spike runs the planar stage on a 6,000-template
    lattice in about 23 s. Pure Python is slower, so the planar stage
    prunes by Grashof's inequality before solving, and the result says
    whether the space was exhausted within `budget_s`.
*   **Gear ratio** is not searched; the module fixes it.

### Outputs

Next to step 1's files in the run directory:

*   `mechanism.json`: the fragments, the spec hash, the geometry
    fingerprint.
*   `tier1.json`: per sample and side phase, each foot's position, which
    feet are on the facet, rock, clearance, transmission angles, and every
    finding with its phase.
*   `foot_path.svg`: the front leg's foot path in its leg frame at 1:1
    (1 stud = 8 mm, SVG units in mm), with the crankshaft, rocker pivot and
    the frame's holes marked, the stance segment highlighted, the parts
    list for one leg, and a 10-stud (80 mm) scale bar.
*   `search.jsonl` (tune only).

### CLI

*   `botspawn sim SPEC.json [--out DIR]`: geometry at the build angle, then
    tier 1; writes the outputs; exits non-zero on any error.
*   `botspawn tune SPEC.json --module ID [--budget S] [--out DIR]`: searches
    that instance's parameters and writes `SPEC.tuned.json`.

### Catalog and library

New parts go into `data/parts.json` and need collected LDraw files:
`6632`, `60483`, `32524`, `32525`, `32140`, `32526`, `60484`, `40490`,
`44294`, `3707`, `32073`, `4519`, `3713`, `3749`, `6558`, `3649` (40T),
`3648b` (24T), and any straight beam not yet collected. `check_gears` and
table lookups raise an error naming the missing part instead of `KeyError`.

Tests that need a part's geometry use a new marker, `needs_parts("6632",
...)`, which skips with a warning naming the missing parts. The existing
`ldraw_library` skip (which only looks for pyldraw3's manifest) stays for
tests that need the library itself.

### Departures from architecture.md, simulator.md and designer.md

1.  No `sim` extra in step 2: tier 1 is pure Python. pylinkage is a
    dev-only test oracle; leggedsnake is not used.
2.  The loop engine, check registry, stagnation and repetition stops, and
    the `ResolvedSpec` move (promised by 01-geometry.md) go to step 3, with
    routing by defaults, search records in the main trace, the prompt
    change and `RULES_VERSION = 2`.
3.  `MechanismFragment` lives in `model/`, answering architecture.md's
    open question 3.
4.  New tier-1 codes join simulator.md's table; `SIM_UNSTABLE_PHASE`
    becomes `SIM_ROCK` and `SIM_TIPS`; cable stretch leaves tier 1 for this
    robot.
5.  Stability in tier 1 is a quasi-static rest, not "centre of mass inside
    the support polygon"; simulator.md and designer.md's walker example
    are rewritten to match, with this module's parameters.

## Alternatives Considered

### Alternative A: pylinkage at run time

*   **Pros**: a tested library; no solver to write.
*   **Cons**: keeps the branch by hysteresis, returns a wrong point at a
    singular position without raising (spike, finding 3), and would be a
    second solver next to the one `place()` needs.
*   **Reason for Rejection**: rejected by author; kept as a test oracle.

### Alternative B: leave moving parts out of geometry checks

*   **Pros**: no `PlanarPose`, no oriented boxes.
*   **Cons**: the LDraw file would show beams no check ever saw, and draft
    1's layer collision was exactly the kind of fault this would miss.
*   **Reason for Rejection**: rejected by author.

### Alternative C: the textbook lambda on its straight segment (draft 1)

*   **Pros**: classic, well documented, long flat stride.
*   **Cons**: with the body above the legs it stands on its arc (duty
    0.05); no straight-coupler crank-rocker stands on a flat far side.
*   **Reason for Rejection**: disproved by the draft review and the spike.

### Alternative D: Klann leg now

*   **Pros**: designed to stand on its flat segment; well-known LEGO builds.
*   **Cons**: six links per leg, more joints to place and check, more parts.
*   **Reason for Rejection**: rejected by owner ("Lambda ajustada"):
    Klann only if the adjusted lambda fails with margin, and it passes.

### Alternative E: two crankshafts per side, coupled by gears

*   **Pros**: front and back legs could sit on the same face; the drive has
    more room.
*   **Cons**: uses all four 40T gears, fixes the leg spacing, and the
    review's spike rocked 19° or more at that spacing.
*   **Reason for Rejection**: rejected by author; legs on opposite faces of
    one crankshaft need no gears between legs. Kept as the fallback if
    Open Question 1 fails.

### Alternative F: always three feet down

*   **Pros**: statically stable at every sample.
*   **Cons**: needs a duty factor of at least 0.75; the default leg reaches
    0.51. It would mean more legs.
*   **Reason for Rejection**: rejected by owner (controlled rock).

### Alternative G: a weighted score against a target

*   **Pros**: one number to rank by.
*   **Cons**: no stage supplies a target yet; weights tuned on hand-picked
    defaults prove nothing.
*   **Reason for Rejection**: rejected by author until the description
    stage (step 5) supplies targets.

### Alternative H: extract the loop engine now

*   **Pros**: one engine for step 2's search and step 3's designer.
*   **Cons**: nothing in step 2 needs stagnation or repetition stops.
*   **Reason for Rejection**: rejected by owner (deferred to step 3).

### Alternative I: a mass table and computed centre of mass (draft 1)

*   **Pros**: more faithful rock and tipping numbers.
*   **Cons**: needs weighed or sourced masses; the spike's rock moves by
    under 0.1° across the ±1 stud band.
*   **Reason for Rejection**: rejected by author after the zoom-out review;
    a fixed point with a band is checked instead.

## Risks and Mitigations

| Risk | Mitigation |
|---|---|
| The quasi-static rest is optimistic: no momentum, play or compliance | Margin between 5.7° and 8°; the owner's hand-built leg; MuJoCo in step 4 |
| The program cannot hold the side phase | The ±30° band shows the default tolerates it; side phase 0 tips, so step 4's code must synchronise the motors |
| The transfer axle's 0.35-stud clearance is lost to real part outlines | Stage 1 checks it before the module is written; fallback Alternative E |
| The 1.25-stud lift is too little on a real floor | Open Question 3; the printed path; the search can trade rock for lift |
| Friction at the three-layer joint C | Open Question 4; the hand-cranked side in stage 3 |
| Float matrices change step-1 bytes | Plain poses keep the old path; "Byte identity" test |
| New parts need a collect run the cloud cannot do | Stage 2 is the owner's; `needs_parts` skips; tier 1 and the search do not need it |
| Pure-Python search too slow | Planar stage shared by the four legs; Grashof pruning; budget reported |
| Sign conventions between the spike's frame and the leg frame | Stage 0 reproduces the spike's numbers from the template in the leg frame and asserts the walking direction |

## Non-Functional Requirements

*   Tier 1 for one walker at 5° and 5 side phases: under 2 s in pure
    Python on a laptop.
*   The search over the default space: within its 120 s budget, or it says
    it stopped early.
*   No new runtime dependency in the core install.
*   Every constant has its unit in its name and lives in one module.

### Additional Resources

*   The spike README, sections "Correction" and "Adjusted lambda on a stud
    lattice": [../../../spikes/02-legs-pylinkage/README.md](../../../spikes/02-legs-pylinkage/README.md).
*   Draft 1 and its review: commit 880ac62 and
    [draft_review_report.md](draft_review_report.md).

### Future Improvements

*   Klann and Jansen legs, six legs, turning.
*   Contact patches instead of points; a mass model.
*   A cached atlas of feasible legs for the kit, as priors for step 3.
*   Targets from the description stage replace "lowest rock".

## Detailed Implementation Plan

### Stages

0.  **Template and leg frame.** `model/linkage.py` (`four_bar`,
    `classify`, planar metrics) reproduces the default leg's numbers in the
    leg frame, with the walking direction; tests against the spike's
    numbers and pylinkage (dev). Pure Python, no geometry.
1.  **One side, digitally.** `PlanarPose`, `obb.py`, the call-site changes,
    and a test-only placement of one side frame with two legs, the gears
    and a motor outline, swept at 1°. Decides Open Question 1. Uses the
    step-1 geometry already collected plus hand-entered boxes for the new
    parts, replaced in stage 4.
2.  **Owner: collect the new parts** on the Mac mini (list in "Catalog and
    library"). Blocks stage 4's geometry tests only.
3.  **Owner, optional: hand-crank one side** (two legs on one shaft, no
    motor) to catch friction or play early (Open Question 4). If the owner
    prefers, this waits for stage 10.
4.  **Walker module.** `links.py`, `frame.py`, `walker4.py` (`place()`,
    `place_at()`, `mechanism()`), `gear_ratio()`, catalog entries,
    `needs_parts`, the IR socket test, the byte-identity test.
5.  **Findings and `CheckRun`.** Schema additions, the `findings.json`
    version rule, sub-check statuses, the `GEOM_STANCE` skip.
6.  **Tier 1.** `sim/kinematic.py`, `sim/rest.py`.
7.  **Search.** `design/tune.py`, `search.jsonl`.
8.  **CLI and outputs.** `botspawn sim`, `botspawn tune`, `tier1.json`,
    `foot_path.svg`.
9.  **Docs.** simulator.md, designer.md, architecture.md, prior-art.md,
    README.
10. **Owner: build one leg** and compare it with the print; open
    `model.mpd` once.

### Blocks on owner

*   Stage 2: the collect run.
*   Stage 3 (optional) and stage 10: the hand-cranked side or leg.
*   Stage 10: the one-time look at `model.mpd`.

### Target Files to Create/Modify

Docs:

*   `docs/design/02-legs.md` (Create, on approval): the approved version.
*   `docs/design/README.md` (Modify, on approval): step 2's row.
*   `docs/simulator.md`, `docs/designer.md`, `docs/architecture.md`,
    `docs/prior-art.md` (Modify, 9): departures 1 to 5.
*   `README.md` (Modify, 9): `botspawn sim` and `botspawn tune`.

Code:

*   `src/botspawn/model/__init__.py`, `linkage.py` (Create, 0);
    `mechanism.py` (Create, 4).
*   `src/botspawn/geometry/pose.py` (Modify, 1): `PlanarPose`.
*   `src/botspawn/geometry/obb.py` (Create, 1).
*   `src/botspawn/geometry/types.py` (Modify, 1): pose union,
    `mechanism_parts`.
*   `src/botspawn/geometry/seat.py`, `checks.py`, `mpd.py` (Modify, 1).
*   `src/botspawn/geometry/gears.py` (Modify, 4): `gear_ratio()`.
*   `src/botspawn/validators/geometry.py` (Modify, 1).
*   `src/botspawn/modules/placed.py` (Modify, 1): `place_planar`.
*   `src/botspawn/modules/base.py` (Modify, 4): `Module.mechanism`,
    `place_at`.
*   `src/botspawn/modules/locomotion/__init__.py`, `walker4.py`,
    `frame.py`, `links.py` (Create, 4).
*   `src/botspawn/modules/library.py` (Modify, 4): register the module.
*   `src/botspawn/core/findings.py` (Modify, 5): new fields, `SubCheck`,
    `CheckRun.reason`.
*   `src/botspawn/cli.py` (Modify, 5 and 8): `findings.json` version rule;
    `sim`, `tune`.
*   `src/botspawn/sim/__init__.py`, `kinematic.py`, `rest.py`,
    `report.py` (Create, 6 and 8).
*   `src/botspawn/design/__init__.py`, `tune.py` (Create, 7).
*   `data/parts.json`, `data/ldraw/`, `data/geometry/table.json` (Modify,
    2 and 4).
*   `examples/walker4.json`, `examples/walker4-lock.json` (Create, 4).
*   `tests/conftest.py` (Modify, 4): `needs_parts`.
*   `tests/` (Create, each stage): one test file per new module.
*   `pyproject.toml` (Modify, 0): pylinkage as a dev dependency.

### Verification Plan

1.  **Solver against stated numbers** (stage 0): the default leg at 1°:
    stride 4.27 ± 0.05, lift 1.25 ± 0.02, planar duty 0.51 ± 0.01,
    minimum transmission 32.1° ± 0.2, the front foot moving backward while
    down as θ decreases. Agreement with pylinkage at every sample.
2.  **Classify**: rocker 4 locks; a singular template is rejected; a
    template whose rocker turns fully is rejected.
3.  **Step 1 unchanged**: the "Byte identity" test.
4.  **Placement equals solver**: at θ = 0, 90, 180, 270 the placed parts'
    hole-to-hole distances equal the template's spans, and the placed C
    and foot equal `four_bar`'s within `POSE_TOLERANCE_LDU`.
5.  **Default walker passes** geometry and tier 1 with the success
    criterion's numbers; rock within 0.5° of the spike's value for the
    placed track.
6.  **Broken copies**: rocker 4 (`SIM_LINKAGE_LOCK`, `rocker_span_studs`,
    increase, phase); crank-arm offset 90 (`SIM_ROCK`,
    `crank_arm_offset_deg`); both legs of a side placed on the outer face
    (`SIM_SELF_COLLISION` naming the crank pin and the other coupler);
    side phase 0 (`SIM_TIPS`); a body lowered by 4 studs
    (`SIM_BELLY_CONTACT`).
7.  **Search**: from `walker4-lock.json`, returns a candidate that passes
    every gate and geometry; `search.jsonl` has one line per candidate.
8.  **Outputs**: `tier1.json` loads; the SVG's scale bar is 80 mm; the IR
    sensor mounts on the walker.

*   **Build**: `uv sync` and `uv sync --extra geometry` both succeed.
*   **Tests**: `pytest` passes with the geometry extra and the collected
    parts, and passes with `needs_parts` and `ldraw_library` tests skipped
    without them.
*   **Owner**: `botspawn sim examples/walker4.json --out out/walker4` exits
    zero; the owner opens `model.mpd` once and builds one leg over the
    printed path.
*   **Done when**: G1 to G6 hold, items 1 to 8 pass, and the owner's
    sign-off is recorded in this doc's Status line.

--------------------------------------------------------------------------------

*Drafted with EGM*
