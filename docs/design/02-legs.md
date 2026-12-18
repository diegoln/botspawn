# Step 2, legs and kinematic simulation

*   **Author:** Elephant (Claude), for Diego
*   **Status:** Approved by Diego on 2026-12-18 ("Só a busca"): draft 3
    with the search criterion of Open Question 5, and the hand-cranked side
    (Open Question 6) kept optional. Draft 1 (commit 880ac62) had two
    blockers in the leg ([02-legs/draft_review_report.md](02-legs/draft_review_report.md));
    the owner chose the adjusted lambda ("Lambda ajustada"). Draft 2
    (commit 8959f3d) was reviewed by four Goldfish
    ([02-legs/draft2_review_report.md](02-legs/draft2_review_report.md)), and
    draft 3 (commit f870a7e) applied every fix. Implementation: stages 0
    to 2 and 4 to 9 are done (stage 2: see "Stage 2 as done"); stage 10
    (build one leg over the printed path) is the owner's. The search repairs
    `walker4-lock.json` back to the default leg (rocker 10), the only leg
    the side frame can hold (see "The search as built (stage 7)"). Tier 1 passes the default walker
    (worst rock 3.73°, no tipping, body 1.67 studs clear with the
    collected parts, no collisions) and rejects `examples/walker4-lock.json` with
    `SIM_LINKAGE_LOCK` on `rocker_span_studs`, nearest passing 7.
*   **Date:** 2026-12-18
*   **Inputs:** [brainstorm_intake.md](02-legs/brainstorm_intake.md),
    [concepts_brief.md](02-legs/concepts_brief.md), both review reports, and the
    lattice spike
    ([../../spikes/02-legs-pylinkage/lattice/](../../spikes/02-legs-pylinkage/lattice/),
    results in the spike's README).
*   **Approved previous step:** [../01-geometry.md](01-geometry.md). Its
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
move, and how much does the body rock as it rests on its feet. It adds a
search that repairs a leg's whole-stud dimensions against hard gates.

Everything stays inside the owner's kit (45544 + 45560 + extras), and the
result is still an LDraw file the owner can open.

The owner's decisions that shape this draft:

*   **Success** is one generated four-leg walker that passes geometry at
    rest, completes its cycle in tier 1, has a stride and a lift of at least
    one stud, and stays balanced; broken copies are rejected with a finding
    that names the parameter; the search improves a leg (intake, answer 1,
    "Sim, todas"; see Open Question 5 for how "improves" is measured).
*   **A lambda-family leg first**, Klann later (answer 2). The linkage
    model is a chain of dyads, so Klann adds dyads, not machinery.
*   **The owner builds one leg by hand at the end** and compares it with the
    printed foot path (answer 3).
*   **Balance is a controlled rock** ("Sim, as duas"): the body may tilt as
    it rests on its feet, up to about 8°, and never touches the ground.
*   **The loop-engine extraction and the stagnation and repetition stops
    move to step 3** (same answer).
*   **Adjusted lambda** ("Lambda ajustada"): a four-bar leg, tilted so the
    rocker pivot sits above and in front of the crank, with the foot at the
    corner of an L-shaped coupler. It passes with margin (section "The
    default leg"), so Klann stays future work.

## The Problem

Step 1 can only build robots whose parts sit at right angles and never
move. A walker breaks both assumptions: a leg has beams at odd angles, and
the point of the robot is that its parts move. Today Botspawn cannot place
an angled beam, cannot move a mechanism through its cycle, and cannot say
why a leg fails in terms a designer can act on.

Three traps were found on the way and shape the design:

1.  **Four point feet in diagonal pairs are not always statically stable**
    (concepts brief): part of every cycle stands on two feet and leans on a
    third. The owner accepted a controlled rock.
2.  **The textbook Chebyshev lambda stands on its arc, not its straight
    segment** (draft 1 review). The fix is a tilted frame and a foot off the
    coupler line, found by a search on a stud lattice (spike `lattice/`).
3.  **The walker tips if its weight sits forward** (draft 2 review). With
    the centre of mass 8 studs up, it rests safely only while the mass is
    between 0.5 stud in front of the crankshafts and 1.25 studs behind them
    (section "Body and centre of mass"). So the walker places its heavy
    parts behind the crankshafts and tier 1 checks a band around that.

## Goals

1.  **G1. Angled parts.** A part in a mechanism can sit at any angle about
    its leg plane's normal, and geometry checks handle it. Step 1's
    reference outputs keep the bytes listed in "Byte identity".
2.  **G2. One linkage solver.** A closed-form dyad-chain solver with an
    explicit branch per dyad, used by placement, tier 1 and the search, so
    they cannot disagree.
3.  **G3. The walker module.** `locomotion.walker4_crank` places a
    four-leg walker from kit parts at any crank angle, with its frame,
    drive train and body, and describes its mechanism.
4.  **G4. Tier 1.** A kinematic check over a full crank cycle that reports
    lock, branch flip, poor transmission, self-collision, short stride or
    lift, too much rock, tipping and belly contact, as findings with a
    phase angle and the parameter to change.
5.  **G5. The search.** Repairs a leg over the whole-stud space the kit can
    build, with hard gates and one objective, cheapest checks first.
6.  **G6. Outputs for people.** `mechanism.json`, `tier1.json` and a 1:1
    foot-path SVG the owner can print and hold against a built leg.

### Success criterion (with numbers)

The generated walker, with default parameters:

*   Opens in a viewer and looks right to the owner (once, as in step 1).
*   Passes every applicable step-1 geometry check at its build angle, and
    is collision-free at every tier-1 sample, refined to 1°.
*   In tier 1: closes at every sample with no branch flip; minimum
    transmission angle at least 20°; stride at least 4 studs; lift at least
    1 stud; rock at most 8° and no tipping at every side phase within ±30°
    of the nominal and every centre-of-mass position in its band; body
    clearance at least 0.5 stud.
*   Deliberately broken copies (Verification Plan, item 6) are rejected
    with the expected code, the parameter name and the phase angle.
*   The search meets Open Question 5's criterion.
*   The owner's hand-built leg traces the printed foot path within about
    one stud (manual, last stage).

## Non-Goals

*   **No forces, motors or contact physics.** No torque estimate and no
    slip metric in step 2: nothing consumes them until MuJoCo in step 4.
*   **No program.** The side phase is a parameter the program must hold;
    step 2 records it and checks a band around it.
*   **Nothing for the LLM designer.** These move to step 3 with it: routing
    tier-1 findings by reproducing them on the module defaults, search
    records in the main trace and `Attempt.origin`, the prompt and hint
    change to "drivebase.* or locomotion.*", `RULES_VERSION = 2`, and
    search priors.
*   **No loop-engine extraction, no stagnation or repetition stops**
    (owner). Moved to step 3.
*   **A coarse mass estimate only.** The centre of mass is estimated from
    the three heavy items (brick, two motors) and the rest lumped at the
    frame's centre, and checked over a band. A per-part mass table waits
    for step 4.
*   **Only the lambda family is built.** Klann, Jansen and six legs are
    future work; the dyad chain is ready for them.
*   **No turning.** Turning by speed difference sweeps through every side
    phase; step 2 checks walking straight.
*   **No full atlas of legs.** The search is a local repair (Open Question
    5).

## Open Questions

1.  **Resolved in stage 1 (hand outlines): the drive's clearance.** The
    transfer axle at (0, 4) passes the back leg with 0.49 stud from its
    centre line to the nearest link outline (the back coupler, at θ = 93°),
    about 0.19 stud after the axle's own radius, less than the 0.35 the
    capsule review estimated. The swept check passes. Stage 4 re-checks on
    the collected outlines; the fallback is still Alternative E.
2.  **Resolved in stage 1, W revised in stage 4: the frame-to-frame
    members, motor mounts and W = 22.** The two motors are the frame-to-frame member (section
    "Motor, mount and frame spacing"). Nothing sits above y = 8.5 yet; the
    brick's mount on top is stage 4's, and the perpendicular connectors
    (`32184`, `6536`, `48989`) stay available for it and the IR socket.
3.  **Partly resolved in stage 1: retention of the crankshaft and
    cranks.** A half bush `32123b` sits between each crank and its vertical
    beam (30 to 40 LDU), so the cranks have no free play toward the frame.
    Two points remain for the physical gate: the axle-pin's axle end at B
    is flush with the outer vertical beam's face (30 LDU) for θ about 65°
    to 115°, a sliding contact that may add friction; and the 40T gear is
    probably about 8 LDU thick, not 20, so it does not hold the
    crankshaft by filling the gap between the vertical beams (the
    collected outline settles this).
4.  **Friction at the coupler-rocker joint.** The joint passes three layers,
    and the kit's 3L pins (`6558`) have friction ridges. The fallback is a
    3L axle (`4519`) with bushes.
5.  **Resolved (owner, 2026-12-18): how the search's success is
    measured.** The intake said "the search beats the defaults", but the
    default leg came out of the lattice search with the lowest rock. The
    owner accepted the new criterion: started from a leg that locks, the
    search returns a passing leg whose worst rock is no higher than the
    defaults'.
6.  **Resolved (owner, 2026-12-18): the hand-cranked side stays
    optional.** Stage 3 is the owner's choice; without it, Open Questions
    1, 3 and 4 and the stacked L-coupler are checked digitally in stage 1
    and physically in stage 10.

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

*   **Given**: a spec that sets `rocker_span_studs` to 6, so the leg cannot
    close.
*   **When**: `botspawn sim` runs on it.
*   **Then**: it exits non-zero with one `SIM_LINKAGE_LOCK` finding whose
    `param` is `rocker_span_studs`, `direction` is `increase`, the hint
    gives 7 as the nearest passing value, and `location.phase_deg` is the
    first crank angle where the leg does not close. Tests assert on fields,
    not text.

### CUJ 3: The search repairs a leg

*   **Given**: `examples/walker4-lock.json`, the spec from CUJ 2.
*   **When**: the owner runs `botspawn tune examples/walker4-lock.json
    --instance walk --out out/tune`.
*   **Then**: it prints how many candidates it tried, how many passed each
    gate, the winner's parameters and metrics, the time taken and whether
    the space was exhausted; it writes `out/tune/walker4-lock.tuned.json`
    and `out/tune/search.jsonl`; `botspawn sim` on the tuned spec exits
    zero, and the result meets Open Question 5's criterion.

### CUJ 4: The owner checks a real leg

*   **Given**: `foot_path.svg` from CUJ 1 and the parts list for one leg on
    it.
*   **When**: the owner prints the SVG at 100 %, checks its 10-stud scale
    bar measures 80 mm, builds one leg on a side frame and turns the crank
    by hand over the print.
*   **Then**: the foot follows the printed path within about one stud, and
    the owner's result is recorded in this doc's Status line.

### CUJ 5: A cloud session works on tier 1 without the collected parts

*   **Given**: a cloud session with a core install and no collected files
    for the new parts.
*   **When**: it runs `pytest`.
*   **Then**: the solver, the planar leg metrics, the feet-only rest check
    and the search's tests run and pass; tests that need a new part's
    geometry skip with a warning naming the missing parts; `botspawn sim`
    in that state reports the collision and belly-clearance sub-checks as
    `skipped` with that reason.

## Technical Plan (Architecture)

### Terms

| Term | Meaning |
|---|---|
| Stud | 8 mm, 20 LDU. Spans and planar positions are in studs; layer offsets are in LDU. |
| Span | Hole-to-hole distance in studs. A straight beam with n holes offers spans up to n − 1 by using two of its holes; spare holes overhang. |
| Leg plane | The vertical plane a leg moves in, parallel to the walking direction. |
| Leg frame | Planar coordinates in studs: crank axle at (0, 0), x forward, y up. |
| Front leg, back leg | The front leg's rocker pivot and foot are ahead of the crank. The back leg is the same linkage in a plane rotated 180° about the vertical (section "Back legs"). |
| Knee B, joint C, pivot D | B: crank and coupler. C: coupler and rocker. D: the rocker's fixed pivot. |
| Dyad | A joint found as the meeting point of two circles about joints already solved. |
| Branch | Per dyad: +1 when the new joint lies to the left of the directed line from its first parent to its second, −1 when to the right. |
| Crank angle θ | Angle of the crank arm, from +x toward +y, in the leg frame. |
| Crank-arm offset | Angle between the two crank arms keyed on one axle. Fixed at 0 in step 2. |
| Side phase | θ_left − θ_right, in crank degrees. Held by the program. |
| Contact point | Where a foot touches the ground: `FOOT_DROP_STUDS` below the foot hole's centre. |
| Planar stance | Leg search only: samples where the foot's y is within `CONTACT_TOL_STUDS` of its path's lowest y. |
| Stride | The fore-and-aft extent (max x − min x) of the foot over the planar-stance samples. |
| Lift | The foot path's highest y minus its lowest y. |
| Planar duty | The share of samples in planar stance. |
| Rest facet | At a sample: a facet of the lower convex hull of the contact points and the body's low points whose normal-projected centre of mass falls inside it (a stable facet). The robot is taken to rest on the stable facet with the least tilt. |
| Rock | The rest facet's tilt from horizontal. |
| Transmission angle | The acute angle between the coupler line B–C and the rocker at C. |
| Coupler clearance | How far the lowest coupler hole other than the foot stays above the foot's stance height. |

### Conventions

*   **Module frame** is step 1's: LDraw axes, −Y up, −Z front
    (`modules/placed.py`, 01-geometry.md). In this doc "forward", "up" and
    "left" name the module's −Z, −Y and the robot's left. Each
    `LegInstance.plane` is a step-1 `Pose` that carries its leg frame into
    the module frame: leg x to module −Z, leg y to module −Y. Stage 0 fixes
    the matrix and a test checks that a front foot in stance moves toward
    +Z as θ decreases.
*   **θ on both sides** is measured about the robot's left-pointing axis,
    so walking straight both crankshafts turn the same way. Forward
    walking is decreasing θ: during stance the front foot moves 0.029 stud
    per degree toward −x as θ decreases.
*   **Motor degrees** are crank degrees times the signed drive ratio.

### Back legs

A back leg's plane is its front leg's plane rotated 180° about the module's
vertical axis, a proper rotation, so its parts are never mirrored in
LDraw. The rotation reverses the plane's x and its normal, so its layers
stack inward and a point (u, v) in the back plane lies at (−u, v) in the
front leg's frame. Angles measured in the back plane are θ_plane = 180° −
θ, where θ is the shared crank angle. With crank-arm offset 0, both crank
pins point the same way in the module.

### Where the pieces sit

```
src/botspawn/
  geometry/
    pose.py         # + PlanarPose, FloatFrame
    obb.py          # NEW: oriented-box overlap (separating axis)
    checks.py       # PlanarPose-aware joints, boxes, gears, collisions
    mpd.py          # float matrices for PlanarPose parts
    gears.py        # NEW: gear_ratio()
  model/            # NEW package, pure Python
    linkage.py      # dyad chain, solve(), classify(), lambda template, metrics,
                    # nearest_passing(), solver constants
    mechanism.py    # MechanismFragment, pose_moving()
  modules/
    locomotion/
      walker4.py    # locomotion.walker4_crank: params, place(), mechanism(),
                    # search_space()
      frame.py      # side frame, drive, body placement, centre-of-mass estimate
      links.py      # link role and span -> kit part, holes and joints
  sim/              # NEW package, pure Python
    kinematic.py    # tier 1
    rest.py         # rest facet, rock, tipping, clearance
    report.py       # tier1.json and foot_path.svg
  loop/             # NEW package (step 3 adds the engine here)
    search.py       # generic search over a discrete space with staged gates
  validators/base.py  # CheckRun with sub-checks for tier 1
  core/findings.py  # schema additions
  cli.py            # botspawn sim, botspawn tune
data/
  parts.json, ldraw/, geometry/table.json   # + the new parts
```

Tier 1 is pure Python (`math` only); no new runtime dependency. pylinkage
is a dev dependency used only as a test oracle. The search lives in
`loop/search.py`, where architecture.md puts it, so step 3 reuses it
unchanged.

### Angled parts: `PlanarPose`

```python
class PlanarPose(BaseModel):
    model_config = ConfigDict(frozen=True)
    plane: Pose          # step-1 Pose: the leg frame's origin and axes
    u_studs: float       # translation along the plane's x
    v_studs: float       # translation along the plane's y
    angle_deg: float     # rotation about the plane's z
    part_rot: int = 0    # step-1 rotation index: lays the part in the plane first

class FloatFrame(BaseModel):     # float 3x3 rotation + translation in half-LDU
    model_config = ConfigDict(frozen=True)
    rot: tuple[tuple[float, float, float], ...]
    pos: tuple[float, float, float]
```

For a point q in the part's own frame (half-LDU, like `Pose.pos`), its
position is

```
world(q) = plane.apply( T(40·u, 40·v, 0) · Rz(angle) · R(part_rot) · q )
```

`part_rot` was added in stage 1: a beam's own z is its length and its holes
run along its own y, so it needs a quarter turn to lie in the leg plane
with its holes along the plane's z before `angle` turns it about them.

Composition:

*   `Pose.compose(PlanarPose)` returns a `PlanarPose` with the composed
    plane, so a module or socket frame can carry a planar part.
*   `PlanarPose.compose(Pose)` (a connector frame on a planar part) returns
    a `FloatFrame`. Every call site that composes a part pose with a
    connector frame accepts it.
*   A `PlanarPose` is never composed into another `PlanarPose`.

Rules:

*   `PlacedPart.pose` becomes `Pose | PlanarPose`. A `PlanarPose` is allowed
    only on parts listed in `SubModel.mechanism_parts` (new field, default
    empty); the `SubModel` validator rejects it elsewhere.
*   No grid rule applies to a part's plane: as in step 1, the grid binds
    only socket and mount origins. The thin crank's plane sits at 45 LDU,
    which `Pose`'s half-LDU integers hold exactly.
*   Joint coincidence with a planar part: hole centres within
    `POSE_TOLERANCE_LDU` (as `_on_segment` already does) and axes parallel
    within `AXIS_TOLERANCE_COS = 1e-6` on |dot| − 1. `_parallel` gains this
    path; joints between plain parts keep the exact test.

Call sites that read a part pose today and must accept both types:

| Place | What changes |
|---|---|
| `geometry/types.py` | `PlacedPart.pose` union; `SubModel.mechanism_parts` and its validator |
| `geometry/pose.py` | `PlanarPose`, `FloatFrame`, both `compose` directions |
| `geometry/seat.py` `connector_world` (line 20) | returns `FloatFrame` for planar parts |
| `geometry/checks.py` `_parallel` (52), `_Ctx.connector` (79), via males (133) | tolerance path; `FloatFrame` |
| `geometry/checks.py` `_world_box` (206) | planar parts go to `obb.py`; plain parts keep the box from two corners |
| `geometry/checks.py` `_check_gears` (305 to 308) | float positions and axes for a gear on a planar part or a turning axle |
| `geometry/checks.py` `_contact`, `_check_stance` (353 to 406) | stance reports `skipped: no wheels` (section "CheckRun") |
| `geometry/mpd.py` `_num`, `_type1` (29 to 38), split write (74) | 6-decimal float matrices for planar parts |
| `modules/placed.py` `_Builder.add` (80), hole matching (92, 117), `pin`/`_hole_on_line` (113 to 118) | `place_planar(role, part, plane, u, v, angle)`; tolerance matching; pins along any axis, including lateral ones |
| `validators/geometry.py` | assembles module poses into world poses for both types |
| `validators/base.py` `validate()` (487 to 506) | builds tier 1's `CheckRun` with sub-checks |

### Collision: one oriented-box primitive

`geometry/obb.py`: `overlap(box_a, frame_a, box_b, frame_b) -> float`,
penetration depth in LDU by the separating-axis test on the parts' existing
boxes. A pair collides when the depth exceeds `OVERLAP_TOL_LDU = 0.5`, so
faces that touch (the T-beam and the coupler at 50 LDU) do not.
`GEOM_COLLISION` uses it when at least one part is planar; pairs of plain
parts keep the axis-aligned path. Exemptions are step 1's: parts joined by
a joint, a joint's `via` and each part it joins, gear meshes, and the
`SubModel.allowed_contacts` pairs (carried into `Assembly.contacts`).

### The linkage model (`model/linkage.py`)

A leg is a chain of joints in the leg frame, solved in order:

```python
class Ground(BaseModel):  id: str; x: float; y: float
class Crank(BaseModel):   id: str; centre: str; radius: float
class Dyad(BaseModel):    id: str; p1: str; r1: float; p2: str; r2: float
                          branch: Literal[1, -1]
class Link(BaseModel):    id: str; joints: tuple[str, str]   # rigid body
class Point(BaseModel):   id: str; link: str; along: float; across: float
class Linkage(BaseModel):
    joints: list[Ground | Crank | Dyad]
    links: list[Link]
    points: list[Point]            # rigid points such as the foot
    foot: str

def solve(l: Linkage, theta_deg: float) -> Solved | None
def classify(l: Linkage) -> Classification
```

`solve` places each joint in order: a crank joint at angle θ about its
centre, a dyad at the intersection of its two circles on its branch. A
point on a link with joints (P, Q) is P + along·û + across·n̂, where û is
the unit vector from P to Q and n̂ is û turned +90°. It returns every
joint and point, each dyad's transmission angle, and `singular=True` when
a dyad's parent distance is within `SINGULAR_TOL_STUDS = 0.05` of |r1 − r2|
or r1 + r2. It returns `None` when a dyad's circles do not meet.

`classify` solves at 1° steps and rejects a `None`, a singular sample, or a
grounded link that turns through 360° (for the lambda: the rocker). Klann
adds dyads and points to the same chain; tier 1, collision and rest work
on solved joints and links, never on template fields.

At every tier-1 sample, the solver also reports a branch flip when the sign
of the cross product (p2 − p1) × (joint − p1) differs from the dyad's
branch (a guard against solver bugs and near-singular samples), and checks
every link length within `LENGTH_TOL_STUDS = 0.01`.

`nearest_passing(template, field, gate)` tries one field's values across
its `links.py` range, nearest first (on a tie, the larger value first),
and returns the first that passes. Tier 1's hints and the search both use
it. Until `links.py` exists (stage 4) the ranges are the search space's,
`FIELD_RANGES` in `model/linkage.py`.

For the search, `planar_family` solves each four-bar once with the same
circle intersection as `solve` and measures every foot choice as a
transform of the solved joints; a test checks it against `planar_metrics`.

`place()`, tier 1 and the search call `solve`, so the LDraw file at the
build angle is the state tier 1 starts from.

The solver constants (`SINGULAR_TOL_STUDS`, `LENGTH_TOL_STUDS`,
`CONTACT_TOL_STUDS`) live here, because the search uses them too.

### The lambda template

```python
class LegTemplate(BaseModel):
    leg_type: Literal["lambda"] = "lambda"
    crank_span: int          # c
    pivot_dx: int            # D, front leg frame
    pivot_dy: int
    rocker_span: int         # r
    coupler_span: int        # k, B to C
    foot_along: int          # a, from B along B->C
    foot_across: int         # b, away from D
    branch: Literal[1, -1]   # of dyad C
```

`lambda_linkage(t)` compiles it: ground O = (0, 0) and D = (dx, dy); crank
B about O with radius c; dyad C with p1 = B, r1 = k, p2 = D, r2 = r; links
O–B, B–C, D–C; the foot is a point on B–C with along = a and across = ±b,
the sign chosen so the foot lies on the side of B–C away from D. The
default branch is −1 (C to the right of B→D). The rocker pivot is an
integer lattice point so both pivots are holes of the side frame.

### The default leg

From the lattice spike (`lattice2.py`, `pick.py`, `coupler.py`), converted
to the leg frame and re-derived by the draft-2 review:

| Quantity | Value |
|---|---|
| Crank c | 2 |
| Rocker pivot D | (4, 8): 4 ahead of the crank axle, 8 above |
| Rocker r | 10 |
| Coupler k | 4 |
| Foot (a, b) | 5 along from B (1 past C), 3 away from D |
| Branch | −1 |
| Stride | 4.27 studs at 1° sampling |
| Lift | 1.25 studs |
| Planar duty | 0.51 |
| Minimum transmission angle | 32.1° |
| Foot path height | 5.02 to 3.76 studs below the crank axle |
| Foot stance, fore and aft | 1.75 to 6.02 studs ahead of the crank axle |
| Lowest joint | B at 2.0 below the crank axle, 3.5 above the contact |
| Coupler clearance | 0.88 stud |

Alternatives the spike found: (r 9, a 4, b 4) has a 47° transmission
angle and 5.4° rock (ground-level centre of mass), its rocker overhanging a
spare hole; (r 10, a 5, b 4) lifts 1.87 but rocks 8.5° to 8.9°. The search
can reach both.

### Leg parts and joints

Per leg, all in the kit. "Need" is for four legs.

| Role | Part | Need / have | Joint |
|---|---|---|---|
| Crank | `6632` thin liftarm 1×3, axle holes at both ends | 4 / 10 | keyed on the crankshaft |
| Coupler, main | `32524` beam 7 holes, its holes −1 to 5 on the B–C line (B at hole 0, C at hole 4) | 4 / 20 | B: smooth axle-pin `3749`, axle end in the crank, pin end in the coupler |
| Coupler, foot arm | `32140` L-beam 2×4: corner at hole 5, short arm over holes 4 and 5, long arm the 3 holes on to the foot | 4 / 18 | pinned to the main beam at hole 5 (`2780`) and by the C pin |
| Rocker | `32525` beam 11 holes, span 10 | 4 / 10 | C: 3L pin `6558` through main beam, foot arm and rocker (Open Question 4) |
| Rocker pivot | 8L axle with stop `55013`, one bush `3713` | 4 / 8, 4 / 55 | see "Side frame" |
| Foot | the end hole of the foot arm's long arm | | contact 0.5 stud below the hole's centre |

`links.py` maps each role and span to a part, its holes and joints, and
rejects combinations it cannot build:

*   Crank: span 2 only (`6632`). `60483` is thick and has a pin hole, and
    `32449` (span 3) has two in the kit, so neither serves four legs.
*   Coupler main: the shortest straight beam with holes −1 to max(k, a),
    B at hole 0 and C at hole k (beams 3 to 15 holes).
*   Foot arm: for across 3, `32140` with its corner at hole a and its short
    arm along the coupler toward B; for across 2 or 4, `32526` L 3×5 the
    same way; across 1, the corner hole of `32140` turned so its long arm
    lies along the coupler. The foot arm must cover C or hole a − 1 so it
    is held by two pins; a template where it cannot is not buildable.
*   Rocker: the shortest straight beam with at least r + 1 holes.

### Side frame and layer stack

Each side has one side frame. Its centre plane is at lateral ±W/2 (W from
Open Question 2), and its holes, in the front leg's frame, are: crankshaft
(0, 0), transfer axle (0, 4), front rocker pivot (4, 8) used from the outer
face, back rocker pivot (−4, 8) used from the inner face.

Layers, as the lateral offset from the frame's centre plane, positive
outward (LDU; a beam is 20 thick, a thin liftarm 10):

| Offset (LDU) | Part | Where in the leg plane |
|---|---|---|
| 90 to 110 | front rocker `32525` | swings from (4, 8) |
| 70 to 90 | front foot arm | |
| 50 to 70 | front coupler main `32524` | |
| 40 to 50 | front crank `6632` | on the crankshaft |
| 30 to 50 | T-beam `60484`: bar over (−1, 8) to (1, 8), stem over (0, 7) and (0, 6) | above y = 5.5; the crank's sweep stays within 2.5 studs of (0, 0) |
| 10 to 30 | vertical beam `40490`, 9 holes, (0, 0) to (0, 8) | bearings for the crankshaft and the transfer axle |
| −10 to 10 | horizontal beam `40490`, 9 holes, (−4, 8) to (4, 8); 40T gear on the crankshaft; 24T gear on the transfer axle | beam above y = 7.5, gears below y = 5.7 |
| −30 to −10 | vertical beam `40490` | bearings |
| −50 to −30 | T-beam `60484` and back crank, mirrored | |
| −110 to −50 | back leg, mirrored | swings from (−4, 8) |
| −90 to −210 | motor and its mount | section "Motor, mount and frame spacing" |

How it holds together:

*   The two T-beams and the horizontal beam share three through-axles at
    (−1, 8), (0, 8) and (1, 8): 7L axles `44294` from −70 to 70 LDU with a
    bush `3713` at each end (50 to 70 and −70 to −50, where no leg part
    reaches above y = 2.92). Three axles stop the beams turning. Six of
    the kit's seven `44294`.
*   Each T-beam's stem holds its vertical beam with 2L pins (`2780`) at
    (0, 7) and (0, 6), from 10 to 50 LDU.
*   The crankshaft is a 5L axle (`32073`) from −50 to 50 LDU, ending inside
    the cranks.
*   Each rocker pivot is a `55013` through rocker, foot arm, coupler, crank
    layer, T layer and vertical-beam layer into the horizontal beam (120
    LDU of layers), its stop outside the rocker and a bush at the inner end.

Why the legs miss each other and the frame (spike numbers, re-checked on
capsule outlines by the review, re-checked on placed parts in stage 1):

*   The two legs of one side are on opposite faces and never share a layer.
*   No coupler hole comes within 6.35 studs of a rocker pivot; no leg part
    rises above y = 8.5.
*   The crank's axle-pin protrudes 10 LDU toward the frame (40 to 30 LDU);
    the only part in that layer is the T-beam, which stays above y = 5.5.

### Drive

One large motor per side turns its crankshaft through a 24T gear on a
transfer axle at (0, 4) and a 40T gear on the crankshaft, both in the
frame's middle layer: centre distance 1.5 + 2.5 = 4 studs, a 5/3
reduction, one external mesh, so the crankshaft turns opposite to the
transfer axle.

`geometry/gears.py` `gear_ratio(assembly, table, from_axle, to_axle)`
computes the signed ratio from the `GearMesh` list, each gear's
`GearInfo.teeth` in the table, and the axle joints that put gears on the
same axle. `GEOM_GEAR_MESH` checks the distance.

Why (0, 4): it is the only lattice point at a valid mesh distance from the
crankshaft that no leg sweeps. The transfer axle passes through the inner
leg's layers there with 0.59 stud to the nearest link edge, 0.35 after the
axle's own radius. The 24T's tips reach y = 5.61; the middle layer holds
nothing else below y = 7.5. The transfer axle runs inward to the motor's
output, beyond the inner leg's layers; stage 1 places the motor and its
mount (Open Questions 1 and 2).

### Body and centre of mass

*   **Brick on top (stage 4).** The EV3 brick `95646c01` lies flat across
    the robot's centre plane, front forward, its top side-hole row at
    y = 15 and its bottom 0.15 stud above the motors' tops (y 9.5), so no
    leg part touches it. Each side holds it with four beams beside the
    motor mount, all in the front leg's frame:
    *   a strut, 11L `32525` at −110 to −130, x = 3, y 5 to 15, with 2L
        pins into the riser's long arm at (3, 5), (3, 6) and (3, 7);
    *   a brace, 9L `40490` in the same layer, x = 1, y 7 to 15, with a 2L
        pin into the riser's short arm at (1, 8);
    *   a top tie, 9L `40490` at −90 to −110, y = 15, x −1 to 7, pinned to
        the strut's and the brace's top holes and to the rail at x = −1 and
        0; it runs on past the brick's front, and its holes at x = 7 and 5
        are the sensor socket;
    *   a rail, 7L `32524` at −110 to −130, y = 15, x −6 to 0, with a 2L
        pin into every brick side hole it crosses (a 3L pin where the top
        tie's pin shares the hole).

    The top tie, the strut and the brace pin to each other at (3, 15),
    (1, 15) and (1, 8), a triangle, so the rail and the brick cannot
    swing. The rail is the only part that reaches the brick's wall, and
    the brick is the only part that crosses the centre plane above the
    centre beam.
*   **Frame spacing W = 22** follows from the two inner leg stacks (110 LDU
    each), the motors side by side between them and one beam between the
    two inner mount beams (section "Motor, mount and frame spacing"). `place()` reports W in
    `measured`. The foot arm's centre is 80 LDU (4 studs) from the frame's
    centre plane, so the outer feet are at ±(W/2 + 4) and the inner feet at
    ±(W/2 − 4): the outer track is W + 8, the inner W − 8.
*   **Centre of mass.** `frame.py` estimates it from the brick
    (`BRICK_MASS_G = 420`, the brick with six AA cells), the two large
    motors (`MOTOR_L_MASS_G = 76` each), each at the volume-weighted
    centre of its boxes, and the rest of the walker (`REST_MASS_G = 300`
    in `walker4.py`) lumped at (0, 4). The walker's `mass_g` is the sum,
    872 g. `place()` slides the brick along the rail to the position in
    `BRICK_X_CHOICES = (−5, −4, −3)` whose estimate is nearest
    `COM_X_TARGET_STUDS = −0.4` (behind the crankshafts), and reports
    `brick_x_studs`, `com_x_studs` and `com_up_studs` (height above the
    crankshafts) in `measured`. With the default leg the brick's centre is
    at x = −3 and the estimate at x = −0.33, 8.6 studs above the
    crankshafts, about 13 above the ground: higher than the 8 the draft-2
    review assumed, because the brick must clear the motors. Tier 1 rests
    the body with `com_up_studs`, not a fixed height; a higher centre of
    mass narrows the safe range below, and tier 1's band check is what
    says whether it still holds.
*   **Why behind.** The draft-2 review rested the walker by normal
    projection at W = 18 and height 8 and moved the centre of mass fore and
    aft over side phases 150° to 210°:

    | Centre of mass, fore (+) or aft (−) of the crankshafts | Tipping samples (of 900) |
    |---|---|
    | +1.0 | 49 |
    | +0.75 | 22 |
    | +0.5 to −1.25 | 0 |
    | −1.5 | 6 |
    | −2.0 | 44 |

    At W = 22 the safe range is +0.75 to −1.25. Tier 1 checks the estimate
    ± `COM_X_BAND_STUDS = 0.75`, sampled at the estimate and both edges,
    which at the target spans +0.35 to −1.15.
*   **Sensor socket (stage 4).** The walker has no front frame-to-frame
    member, so its `front` socket (`beam_face`) is the right top tie's
    inner face at x = 7 and 5, y = 15, with x toward the rear and z
    inward, as drivebase.2wd's `top`. `sensor.ir_front` attaches
    unchanged: its beam lies against the tie, in front of the brick, and
    the sensor faces forward. A test validates a walker with the sensor on
    it.

### Motor, mount and frame spacing

Decided in stage 1 (Open Question 2) and checked by the 1° sweep in
`tests/test_leg_side.py`. Positions are in the front leg's frame; layers
are LDU from the side frame's centre plane, negative inward.

| Offset (LDU) | Part | Where in the leg plane |
|---|---|---|
| −90 to −110 | riser, L-beam `32526` 3x5 | long arm (3, 4) to (3, 8), short arm to (1, 8) |
| −90 to −110 | top tie `40490` 9L (stage 4) | (−1, 15) to (7, 15) |
| −110 to −130 | strut `32525` 11L, brace `40490` 9L, rail `32524` 7L (stage 4) | strut (3, 5) to (3, 15), brace (1, 7) to (1, 15), rail (−6, 15) to (0, 15) |
| −110 to −130 | outer mount beam `32525` 11L | (−1, 4) to (9, 4) |
| −130 to −210 | large motor `95658`, output on (0, 4), body forward | hub (−1.5 to 5, 2.5 to 6.5), body (5 to 12, 4.5 to 9.5) |
| −190 to −210 | inner mount beam `32525` 11L | (−1, 4) to (9, 4) |
| −210 to −230 | centre beam `40490` 9L, shared by both sides | (−1, 4) to (7, 4) |
| −220 | the robot's centre plane | |

*   **Motor.** Its output axle hole takes the 10L transfer axle, which
    reaches 40 LDU into it (to −170 LDU). The outer mount beam is a third
    bearing for the transfer axle at (0, 4).
*   **Mount.** Each mount beam takes four 2L pins into the motor: the
    hub's face holes at (−1, 4) and (1, 4) and the body rail's holes at
    (7, 4) and (9, 4). A 2L pin at (3, 4) joins the outer mount beam to the
    riser, and two 6L axles `3706` at (2, 8) and (3, 8) tie the riser to
    the horizontal beam, from 10 to −110 LDU.
*   **Frame-to-frame.** A 9L centre beam lies between the two inner mount
    beams, on the robot's centre plane, and 3L pins `6558` at (0, 4),
    (3, 4) and (5, 4) go through all three. Nothing else of either side
    crosses the centre beam's faces. The outer feet are at ±15 studs
    (track 30) and the inner at ±7 (track 14); worst rock is about 3.7°
    (the table below).
*   **Why W is even (stage 4).** Stage 1 chose W = 21, with the inner
    mount beams face to face at the centre plane. With W odd, every layer
    of a side is a half stud off the lattice centred on the robot, so a
    part centred on the robot, the EV3 brick, cannot be pinned to a part
    of a side. W = 20 puts both inner mount beams in one layer (a test
    shows it collides), so W = 22 is the narrowest even spacing; the gap
    it leaves between the inner mount beams takes the centre beam.
*   **Clearances.** The riser's nearest back-leg outline is 1.54 studs from
    its centre line at (3, 4); the motor and mount layers start at −110,
    beyond the back leg's innermost layer.
*   **Kit.** The walker uses all 10 of the kit's `32525`, 11 of its 13
    `40490`, 4 of its 5 `3706`, 2 of its 3 `3737`, 6 of its 7 `44294`, both
    large motors and the brick; every other count is well inside the kit.
*   **Physical gate.** The two sides hang on the motors' pins; whether that
    is stiff enough is for the owner's build (stage 10).

### The walker

A front leg and a back leg on each crankshaft, crank-arm offset 0, sides
180° apart. Worst rock over side phases 150° to 210°, by normal projection
with the centre of mass 8 studs up (draft-2 review):

| W | Outer / inner track | Worst rock |
|---|---|---|
| 18 | 26 / 10 | 4.5° |
| 22 | 30 / 14 | 3.7° |
| 26 | 34 / 18 | 3.2° |

Rock barely depends on the centre of mass inside its safe range; the
range is what tips. Side phase 0° tips, and crank-arm offsets 90°, 180°
and 270° rock 9° to 16°, so step 2 fixes the offset at 0 and the program
must hold the sides 180° apart.

### The mechanism contract

```python
class SubModel(BaseModel):            # geometry/types.py, addition
    mechanism_parts: list[str] = []

class Module:                         # modules/base.py, additions
    mechanism: Callable[[dict], MechanismFragment] | None = None
    search_space: Callable[[dict], SearchSpace] | None = None

def pose_moving(fragment: MechanismFragment,
                angles: dict[str, float]) -> dict[str, PlanarPose]:
    # model/mechanism.py: every mechanism part's pose at those crank
    # angles, by the same solve() place() uses; no geometry-table lookups
```

`place(params)` sets the left crankshaft to `build_angle_deg` and the right
to `build_angle_deg − side_phase_deg`; tier 1 moves parts with
`pose_moving`.

```python
class LegInstance(BaseModel):
    id: str                          # "left_front"
    template: LegTemplate
    linkage: Linkage                 # lambda_linkage(template)
    plane: Pose                      # leg frame in the module frame
    back: bool                       # plane rotated 180° about vertical
    crankshaft: str
    parts: dict[str, str]            # link or point id -> placed part id
    riders: list[Rider]              # every mechanism part of the leg

class Rider(BaseModel):              # stage 4: a part fixed to one link
    part: str
    link: str                        # "crank", "coupler", "rocker"
    along: float                     # studs from the link's first joint
    across: float                    # studs to the link's left
    angle_deg: float                 # added to the link's angle
    plane: Pose                      # the part's PlanarPose plane
    part_rot: int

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
    build_angles: dict[str, float]   # crankshaft id -> angle place() used
    param_of: dict[str, str]         # template field -> ParamSpec name
```

Riders keep each part's pose relative to its link, so `pose_moving`
needs no geometry table (stage 4).

Links map to bodies, joints to revolute joints and dyads to loop closures,
so step 4's MJCF writer can read a fragment through an adapter (departure
6). `param_of` lets tier 1 name a parameter without importing `modules/`.
`mechanism.json` writes the fragments with the spec hash (sha256 of the
spec's canonical JSON) and the geometry fingerprint; no stable schema is
promised until step 4.

The walker's parameters (all `ParamSpec`): `crank_span_studs` (2),
`rocker_pivot_dx_studs` (4), `rocker_pivot_dy_studs` (8),
`rocker_span_studs` (10), `coupler_span_studs` (4), `foot_along_studs` (5),
`foot_across_studs` (3), `branch` (−1), `side_phase_deg` (180),
`build_angle_deg` (0).

### Tier 1 (`sim/kinematic.py`)

Input: the resolved spec, the placed assembly and the fragments. Output:
findings, one `CheckRun` with a sub-check per step, and a `Tier1Result`.

1.  **Classify** each distinct linkage. Fail fast with `SIM_LINKAGE_LOCK`.
2.  **Solve** each leg at every `SAMPLE_DEG = 5` over 360°; check branch,
    lengths, transmission angle.
3.  **Collide**, per crankshaft over θ only (the two sides never meet):
    pose the crankshaft's legs with `pose_moving` and test every pair in
    which a part moves, with `obb.overlap` and the exemptions, against the
    other leg, the frame, the drive and the body.
4.  **Rest** (`sim/rest.py`), for each side phase in nominal ±
    `SIDE_PHASE_BAND_DEG = 30` in 15° steps and each centre-of-mass x in
    {estimate − 0.75, estimate, estimate + 0.75}: build the contact points
    and the body's lowest box corners, find the stable facets (Terms), rest
    on the stable facet with the least tilt. `SIM_TIPS` when no facet of
    feet only is stable; `SIM_BELLY_CONTACT` when the rest facet holds a
    body point or the body comes within 0.5 stud of it. Record rock and
    which feet carry the robot.
5.  **Metrics** per leg: stride, lift, planar duty, and the share of
    samples the foot is on the rest facet. Per robot: worst rock, worst
    clearance.
6.  **Refine**: `botspawn sim` re-runs steps 2 and 3 at
    `REFINE_SAMPLE_DEG = 1`; the search refines only its winner.

Without the collected parts, step 3 and the clearance part of step 4
report `skipped: missing parts <ids>` and step 4 rests on feet only.

Constants live in `sim/kinematic.py`, with units in the name:
`SAMPLE_DEG = 5`, `REFINE_SAMPLE_DEG = 1`, `SIDE_PHASE_BAND_DEG = 30`,
`SIDE_PHASE_STEP_DEG = 15`, `FOOT_DROP_STUDS = 0.5`,
`MIN_TRANSMISSION_DEG = 20`, `MIN_STRIDE_STUDS = 4`, `MIN_LIFT_STUDS = 1`,
`MAX_ROCK_DEG = 8`, `MIN_BELLY_CLEARANCE_STUDS = 0.5`,
`COM_X_BAND_STUDS = 0.75`. `COM_X_TARGET_STUDS` lives in `frame.py`, and
the height comes from the walker's `measured` `com_up_studs`; `CONTACT_TOL_STUDS = 0.1`, `SINGULAR_TOL_STUDS` and
`LENGTH_TOL_STUDS` in `model/linkage.py`.

Cable stretch, in simulator.md's tier-1 list, is out of step 2: both
motors are fixed to the body.

### Tier 1 as built (stage 6)

Where the code settles what the plan above leaves open:

*   **Planar view.** `Module.planar(params) -> PlanarMechanism` gives tier
    1 the legs (`LegSpot`: template, back or front, crankshaft, the foot's
    distance right of the centre plane), the side phase, `param_of` and the
    centre of mass, from the parameters alone. The walker takes the centre
    of mass from the placed parts (`com_source = "estimate"`) and falls back
    to `COM_X_TARGET_STUDS` and 8.6 studs up (`"target"`) when the parts are
    not collected. So classify, solve, rest and metrics run in a cloud
    session (CUJ 5).
*   **Not placed is not a bug.** `place()` raises `CannotPlace` when the
    parts are not collected or a leg does not close at the build angle; the
    module resolves without a placement (`not_placed`, `missing_parts`),
    geometry warns with `GEOM_NOT_PLACED` routed to `report`, and tier 1
    still runs. Before, both were `DESIGN_CHECK_FAILED`.
*   **Steps.** The sub-checks are `classify`, `solve`, `collide`, `rest`,
    `clearance`, `metrics`, `refine`: the body clearance is its own
    sub-check so it can be `skipped: missing parts <ids>` while the
    feet-only rest runs. A lock skips every later step with `an earlier
    step failed`.
*   **Step sizes.** Classify, solve and metrics run at the planar step
    (1°) once per distinct template, which costs little and matches the
    `nearest_passing` gates; `SAMPLE_DEG = 5` paces collide and rest.
    Refine re-runs solve and collide at 1°.
*   **Collide.** Both crankshafts turn together at the nominal side phase;
    `geometry.checks.MovingCollisions` tests every pair with a moving part
    (still pairs were checked at the build angle). A pair geometry already
    reported as `GEOM_COLLISION` is not reported again, and each pair is
    reported once, at its first angle.
*   **Rest.** Contacts are the four feet `FOOT_DROP_STUDS` below the foot
    hole. Body points are the still parts' box corners within
    `BODY_BAND_STUDS = 3` of the lowest. `SIM_TIPS` and `SIM_BELLY_CONTACT`
    are one finding each, at the first and the lowest sample; the evidence
    lists up to ten tipping samples.
*   **Hints.** `best_change` tries each field's `nearest_passing` value
    and keeps the smallest change, ties in the order rocker, coupler, crank,
    pivot dy, pivot dx. For `SIM_RANGE_SHORT` and `SIM_ROCK` the foot's
    two fields join the end of that list, since they move the foot. The
    rock gate re-runs the feet-only rest over both bands.
*   **Applicable.** `check_tier1` runs after `check_geometry` and raises
    `NotApplicable` for a robot without legs, which adds no `CheckRun`, so
    the step-1 reference keeps its `checks_run`. Results stay on
    `ResolvedSpec.tier1` for the outputs (stage 8).
*   **Time.** The default walker takes about 0.8 s with the collected parts,
    about 5 s with refine.

### Findings

New codes, stage `simulator`, `tier = 1`, all routed to `designer`:

| Code | When | Param named |
|---|---|---|
| `SIM_LINKAGE_LOCK` | not a crank-rocker, no closure, or singular | the field whose `nearest_passing` value is closest (ties: rocker, coupler, crank, pivot dy, pivot dx), with that value in the hint |
| `SIM_BRANCH_FLIP` | a dyad's side sign differs from its branch | the same rule |
| `SIM_LOW_TRANSMISSION` | transmission below 20° | the same rule, gate = transmission |
| `SIM_SELF_COLLISION` | two parts overlap at some sample | none; names both parts and the phase |
| `SIM_RANGE_SHORT` | stride or lift below the minimum | the same rule, gate = stride and lift |
| `SIM_ROCK` | rock above 8° | the same rule, gate = rock |
| `SIM_TIPS` | no stable facet of feet | none; names the side phase and centre-of-mass x |
| `SIM_BELLY_CONTACT` | body on or within 0.5 stud of the rest facet | none |

`direction` is `increase` or `decrease` from the sign of the change. Draft
1's `SIM_UNSTABLE_PHASE` is split into `SIM_ROCK` and `SIM_TIPS`;
`SIM_GAIT_MISMATCH`, `SIM_FOOT_SLIP` and the torque warning are dropped.

Schema additions, optional with defaults so step-1 lines load:
`ValidationError.tier: int | None`, `param: str | None`,
`direction: Literal["increase", "decrease"] | None`;
`Location.phase_deg: float | None`, `side_phase_deg: float | None`.

### `CheckRun` and applicable checks

`CheckRun` gains `reason: str | None` and `sub: list[SubCheck]` (`name`,
`status` in `ran`, `failed`, `skipped`, `reason`). A validator reports
steps by returning `Checked(findings, sub)` instead of a list;
`validators/base.py` copies `sub` into its `CheckRun`, and records a
`SkipCheck`'s message or a crash's exception as `reason`. Tier 1 lists its
six steps. Geometry's `CheckRun` is unchanged for a robot on wheels; for
one without wheels it lists one step, `stance`, skipped with `reason`
`no wheels`, and `GEOM_STANCE` does not run. Tier 1's rest step replaces
it. (Implemented in stage 5; the new fields share one rule, `_Lean` in
`core/findings.py`, that leaves them out of every dump, the trace
included, while they hold their defaults.)

### Byte identity

For the step-1 reference (`examples/reference.json`), a regression test
pins:

*   `model.mpd`: byte-identical except its header, which the test rebuilds
    with `cli._geometry_header` (the fingerprint and the lock values can
    change at a collect run).
*   `bom.json`: byte-identical.
*   `findings.json`: byte-identical. The writer leaves the new fields out
    of a finding or `CheckRun` when they hold their defaults and keeps
    `schema_version: 1`; it writes `schema_version: 2` when any is set.

The exact-dict asserts in `tests/test_assemble.py` (lines 120, 189) and
`tests/test_placed_modules.py` (line 71) now compare name and status
only, since a skipped check carries its reason.

### The search (`loop/search.py`)

```python
class SearchSpace(BaseModel):
    fields: dict[str, list[int]]     # field -> allowed values, from links.py
    start: dict[str, int]

class Gate(Protocol):
    name: str
    def __call__(self, candidate: dict[str, int]) -> GateResult: ...
    # GateResult: passed, metrics, codes

def search(space: SearchSpace, gates: Sequence[Gate],
           objective: Callable[[dict], tuple], keep: int,
           budget_s: float) -> SearchResult
```

`search` knows nothing of legs: the walker supplies `search_space()`,
`cli` builds the gates from `model/linkage.py` (planar), `sim/rest.py`
(walker rest) and the geometry and tier-1 checks (placed), and tests use
fake gates.

*   **Space** (walker): crank fixed at 2; pivot dx 2 to 6, dy 4 to 10;
    rocker 4 to 14; coupler 2 to 8; foot along −1 to coupler + 2, across 1
    to 4; branch fixed at the start's. That is 97,020 templates over 2,695
    distinct four-bars; each four-bar is solved once and its foot choices
    are cheap transforms of the solved joints.
*   **Order**: rings of growing L1 distance from `start`, so a repair finds
    near solutions first and the budget cuts the far ones.
*   **Gates**, cheapest first: planar (closure, transmission, stride, lift,
    planar duty ≥ `MIN_PLANAR_DUTY = 0.4`, coupler clearance ≥
    `MIN_COUPLER_CLEARANCE_STUDS = 0.5`, buildable in `links.py`); walker
    rest over the side-phase band and centre-of-mass band; placement,
    geometry and tier 1 at 1° on the best `SEARCH_KEEP = 20` only.
*   **Objective**: lowest worst rock, then longer stride, then larger
    transmission angle; the winner is the best candidate that passes every
    gate.
*   **Records**: `search.jsonl` has one line per candidate that reached a
    gate (pruned templates are counted, not listed): parameters, last gate
    passed, metrics, codes.
*   **Budget**: `budget_s = 120`. Stage 0 timed the planar gate in pure
    Python (`scripts/time_planar_gate.py`): the whole space takes about
    5.5 s on the cloud session; 1,310 of the 2,695 four-bars classify and
    21 templates pass the planar gate, so the later gates see few
    candidates and the space is exhausted well inside the budget.

### The search as built (stage 7)

Stage 7 follows "The search" with these departures:

*   **Where the code lives**: `loop.py` became the package `loop/`. The
    step-1 design loop moved unchanged to `loop/design.py`, and
    `loop/__init__.py` re-exports it lazily, because the walker imports
    `loop.search` and an eager re-export would import the module library
    in a cycle. The engine is `loop/search.py`; the walker's gates,
    objective and `tune()` are in `sim/tune.py`, not in `cli`, so tests and
    the CLI share them. `write_records()` writes `search.jsonl`.
*   **The frame fixes the rocker pivot.** The side frame's 9L horizontal
    beam is the only part that can hold the pivot. It lies on row y = 8 and
    has holes at x −4 to 4, and the frame already uses x −1, 0 and 1 for
    the axles and x 2 and 3 for the ties. So the pivot can only sit at
    dy = 8 and dx = ±4 (−4 for the back leg, which is mirrored). Draft 3's
    range (dx 2 to 6, dy 4 to 10) assumed holes the frame does not have:
    dy = 7 crashed the build with no pin hole, and dx 0 to 3 collides. The
    walker now rejects any other pivot with `UNBUILDABLE_LEG` ("the free
    holes are -4 or 4 studs from the crankshaft"), its `ParamSpec`s say
    so, and tier-1 hints (`best_change`) only name buildable values.
*   **The space shrinks** from 97,020 templates to 1,078 (rocker 4 to 14,
    coupler 2 to 8, foot along −1 to coupler + 2, across 1 to 4, pivot
    fixed). On this frame exactly one candidate passes every gate: the
    default leg. From the lock spec the search therefore returns rocker 10,
    worst rock 3.73°, equal to the reference, so Open Question 5's
    criterion holds with equality. A frame whose pivot row can move (a
    second beam, or a vertical beam holding the pivot) would widen the
    space; that is a frame change, left for a later step.
*   **Pruned means failed the first gate.** Pruned candidates are counted,
    with the codes that pruned them; a record is written for every
    candidate that passed the planar gate. In the lock run: 675
    `SIM_RANGE_SHORT`, 673 `PLANAR_DUTY`, 398 `SIM_LINKAGE_LOCK`, 195
    `PLANAR_COUPLER_CLEARANCE`, 90 `SIM_LOW_TRANSMISSION` and 1
    `UNBUILDABLE_LEG` (a candidate can carry several codes).
*   **The reference.** `tune()` also runs every gate on the module
    defaults, and reports whether the winner's worst rock is no larger
    (`meets_criterion`).
*   **Timing**: the whole space in about 0.3 s on the cloud session
    without the collected parts, and about 9 s with the hand outlines
    stage 1 used, where the placed gate builds and checks the walker in full.

### Outputs

Next to step 1's files in the run directory:

*   `mechanism.json`: the fragments, the spec hash, the geometry
    fingerprint.
*   `tier1.json`: per sample and side phase, each foot's position, which
    feet carry the robot, rock, clearance, transmission angles, and every
    finding with its phase.
*   `foot_path.svg`: the front leg's foot path in its leg frame at 1:1
    (1 stud = 8 mm, SVG units in mm), with the crankshaft, rocker pivot and
    frame holes marked, the stance segment highlighted, the parts list for
    one leg, and a 10-stud (80 mm) scale bar.
*   `search.jsonl` and `<spec name>.tuned.json` (tune only).

### CLI

*   `botspawn sim SPEC.json [--out DIR]`: geometry at the build angle, then
    tier 1; writes the outputs; exits non-zero on any error.
*   `botspawn tune SPEC.json --instance ID [--budget S] [--out DIR]`:
    searches that module instance's parameters and writes the tuned spec
    to `DIR/<spec name>.tuned.json`.

### Outputs and CLI as built (stage 8)

*   **Code.** `sim/report.py` writes `tier1.json`, `mechanism.json` and
    `foot_path.svg` from what the module and the validators produced, so it
    imports nothing from `modules/`. A module with legs adds `leg_sheet`
    (`model/mechanism.py`: `LegSheet` with the front template, the side
    frame's holes and one leg's parts); the walker's lists the four links,
    the axle-pin, the 3L pin, the corner pin, the pivot's stop axle and its
    bush (nine parts).
*   **`botspawn sim`** runs `validate` with the refine step on, prints a
    verdict line with each walker's worst rock, the findings and every
    check with its sub-checks and their reasons, and with `--out` writes
    step 1's three files and the three above.
*   **`tier1.json`** (schema 1, compact JSON): per instance the summary
    numbers, the sub-checks, the findings with their phases and every rest
    sample. The feet do not depend on the centre of mass, so each foot's
    position, contact height and its leg's transmission angle are listed
    once per side phase and crank angle (`feet_at`), not per sample; that
    keeps the default walker's file near 340 KB instead of 1.1 MB.
*   **`mechanism.json`** (schema 0, no stable schema until step 4): the
    spec hash, the geometry fingerprint and, per instance, the fragment, or
    `placed: false` with the reason when the module was not placed.
*   **`foot_path.svg`**: as planned, plus the leg drawn at crank angle 0,
    the crank pin's circle and a short legend; at least 170 mm wide so the
    scale bar's label and the parts list fit. A leg that does not close
    gets no sheet, and `sim` says so.
*   **`botspawn tune`** prints the search summary, writes
    `<spec file stem>.tuned.json` (only when there is a winner) and
    `search.jsonl`, exits 1 when nothing passes and 2 for an unknown
    instance. The default output directory is `out/tune`.
*   **Time.** `sim` on the default walker: about 0.15 s in a cloud session,
    about 5 s with the collected parts, where refine sweeps collisions at 1°.

### Catalog and library

#### Stage 2 as done

The collect ran on the Mac mini on 2026-12-18 from the pinned release
2026-11 and shadow commit 9b1131fb: lock.json gained the walker's 13 parts,
data/ldraw 31 official and 12 shadow files, and table.json holds 33 parts.
The real part frames differed from the hand outlines in three places the
walker uses, fixed in the code:

*   `60484` (T-beam): its origin is the stem's end hole and its bar is two
    studs along the stem, so the frame places it at (0, 6) with the bar
    along leg x (`T_DOWN`, `T_STEM`).
*   `32140` (L 2x4): hole 3 is the corner, hole 4 the short arm's and
    hole 5 the long arm's end, an axle hole (`FOOT_ARMS`).
*   `3749` (axle-pin): the shadow library draws it as one axle-shaped
    cylinder, so its pin end joins the coupler as a `turn` joint.

The hand outlines (`tests/hand_parts.py`) are gone; the
`uncollected_table` test fixture drops the walker's parts to keep CUJ 5
covered. `botspawn sim` no longer stops with a traceback when the walker
cannot be placed: validate already reports it as an error, and the
command exits 1.

*   Already collected and in the table: `32073`, `32524`, `32525`, `32526`,
    `40490`, `3713`, `6558`.
*   In `parts.json` but not collected: `32140`, `44294`, `4519`.
*   New to `parts.json` and to collect: `6632`, `60484`, `3749`, `55013`,
    `3649` (40T) and `3648b` (24T) with their teeth, `32523` and `32449`
    (the search's beam range), the other straight beams not yet collected,
    and the two parts stage 1 added: the 6L axle `3706` (mount ties) and
    the half bush `32123b` (crank spacers).
*   The inventory lists the 24T as `3648b` while `parts.json` and
    `modules/library.py` use `3648`. Stage 2 settles the LDraw name and
    both use it, so `check_inventory` counts it.
*   A new marker `needs_parts("6632", ...)`, registered in
    `pyproject.toml`, skips a test with a warning naming the missing parts.
    The existing `ldraw_library` skip (pyldraw3 importable and
    `data/ldraw/MANIFEST.json` present) stays for tests that need the
    library itself.

### Departures from architecture.md, simulator.md and designer.md

1.  No `sim` extra in step 2: tier 1 is pure Python. pylinkage is a
    dev-only test oracle; leggedsnake is not used.
2.  The loop engine, check registry, stagnation and repetition stops, the
    `ResolvedSpec` move, search priors, routing by defaults, search records
    in the main trace, the prompt change and `RULES_VERSION = 2` go to
    step 3. `loop/search.py` arrives now, generic, for step 3 to reuse.
3.  `MechanismFragment` lives in `model/`, answering architecture.md's
    open question 3.
4.  New tier-1 codes join simulator.md's table; `SIM_UNSTABLE_PHASE`
    becomes `SIM_ROCK` and `SIM_TIPS`; cable stretch, torque and slip leave
    tier 1 for this robot.
5.  Stability in tier 1 is a quasi-static rest on a stable facet, not
    "centre of mass inside the support polygon"; simulator.md and
    designer.md's walker example are rewritten to match.
6.  architecture.md describes a mechanism as bodies, joints, loop closures
    and motor ratios. The fragment carries the same information as legs of
    dyad chains plus crankshafts; step 4 adds an adapter to bodies and
    joints rather than changing the fragment.

## Alternatives Considered

### Alternative A: pylinkage at run time

*   **Pros**: a tested library; no solver to write.
*   **Cons**: keeps the branch by hysteresis, returns a wrong point at a
    singular position without raising (spike, finding 3), and would be a
    second solver next to the one `place()` needs.
*   **Reason for Rejection**: rejected by author; kept as a test oracle.

### Alternative B: leave moving parts out of geometry checks

*   **Pros**: no `PlanarPose`, no oriented boxes.
*   **Cons**: the LDraw file would show beams no check ever saw.
*   **Reason for Rejection**: rejected by author.

### Alternative C: the textbook lambda on its straight segment (draft 1)

*   **Pros**: classic, well documented, long flat stride.
*   **Cons**: with the body above the legs it stands on its arc (duty
    0.05).
*   **Reason for Rejection**: disproved by the draft review and the spike.

### Alternative D: Klann leg now

*   **Pros**: designed to stand on its flat segment.
*   **Cons**: six links per leg, more joints and parts.
*   **Reason for Rejection**: rejected by owner ("Lambda ajustada").

### Alternative E: two crankshafts per side, coupled by gears

*   **Pros**: both legs on the same face; more room for the drive.
*   **Cons**: uses all four 40T gears, fixes the leg spacing, and the
    review's spike rocked 19° or more at that spacing.
*   **Reason for Rejection**: rejected by author; kept as the fallback if
    Open Question 1 fails.

### Alternative F: always three feet down

*   **Pros**: statically stable at every sample.
*   **Cons**: needs a duty factor of at least 0.75; the default leg reaches
    0.51.
*   **Reason for Rejection**: rejected by owner (controlled rock).

### Alternative G: a weighted score against a target

*   **Pros**: one number to rank by.
*   **Cons**: no stage supplies a target yet.
*   **Reason for Rejection**: rejected by author until step 5.

### Alternative H: extract the loop engine now

*   **Pros**: one engine for step 2's search and step 3's designer.
*   **Cons**: nothing in step 2 needs stagnation or repetition stops.
*   **Reason for Rejection**: rejected by owner (deferred to step 3).

### Alternative I: a per-part mass table

*   **Pros**: a better centre of mass.
*   **Cons**: needs weighed or sourced masses for every part; the three
    heavy items dominate, and tier 1 checks a band.
*   **Reason for Rejection**: rejected by author until step 4.

### Alternative J: a four-bar-only solver (draft 2)

*   **Pros**: the simplest code for the lambda.
*   **Cons**: Klann would need new machinery in the solver, tier 1 and the
    fragment, against the intake's promise.
*   **Reason for Rejection**: rejected after the draft-2 review; the dyad
    chain costs little more.

### Alternative K: a full search over the kit's leg space

*   **Pros**: could find legs the lattice missed.
*   **Cons**: hundreds of thousands of templates in pure Python; the
    lattice spike already searched that space for the default.
*   **Reason for Rejection**: rejected by author for step 2; an atlas is
    future work.

## Risks and Mitigations

| Risk | Mitigation |
|---|---|
| The quasi-static rest is optimistic: no momentum, play or compliance | Rock 3.2° to 4.5° against 8°; the hand-cranked side; MuJoCo in step 4 |
| The real centre of mass is forward of the estimate | Target 0.4 stud behind; band ±0.75 checked; the owner sees the brick's position in the model |
| The program cannot hold the side phase | ±30° band checked; side phase 0 tips, so step 4's code synchronises the motors |
| The transfer axle's clearance is lost to real outlines | Stage 1 and the physical gate; fallback Alternative E |
| The 1.25-stud lift is too little on a real floor | The printed path; the search can trade rock for lift |
| Friction or play at joint C or the cranks | Open Questions 3 and 4; the physical gate |
| Float matrices change step-1 bytes | Plain poses keep the old path; "Byte identity" test |
| New parts need a collect run the cloud cannot do | Stage 2 is the owner's; `needs_parts` skips; tier 1's planar steps and the search run without them |
| Pure-Python search too slow | Four-bars solved once; ring order from the start; stage 0 timing; budget reported |

## Non-Functional Requirements

*   Tier 1 for one walker at 5° and 5 side phases: under 2 s in pure
    Python on a laptop.
*   The search: within its 120 s budget, or it says it stopped early.
*   No new runtime dependency in the core install.
*   Every constant has its unit in its name and lives in one module.

## Additional Resources

*   The spike README, sections "Correction" and "Adjusted lambda on a stud
    lattice": [../../spikes/02-legs-pylinkage/README.md](../../spikes/02-legs-pylinkage/README.md).
*   Draft 1 and its review: commit 880ac62 and
    [draft_review_report.md](02-legs/draft_review_report.md).
*   Draft 2 and its review: commit 8959f3d and
    [draft2_review_report.md](02-legs/draft2_review_report.md).

## Future Improvements

*   Klann and Jansen legs, six legs, turning.
*   Contact patches instead of points; a per-part mass model.
*   A cached atlas of feasible legs for the kit, as priors for step 3.
*   Targets from the description stage replace "lowest rock".

## Detailed Implementation Plan

### Stages

0.  **Linkage model.** `model/linkage.py` (dyad chain, `solve`,
    `classify`, lambda template, metrics, `nearest_passing`) reproduces the
    default leg's numbers in the leg frame, with the walking direction;
    tests against the spike's numbers and pylinkage (dev). Times the
    planar gate over the search space. Pure Python, no geometry.
1.  **One side, digitally.** `PlanarPose`, `FloatFrame`, `obb.py`, the
    call-site changes, and a test-only placement of one side frame with two
    legs, the gears, the frame-to-frame members and the motor with its
    mount, swept at 1° with `solve` directly. Decides Open Questions 1 to 3
    and W. Uses hand-entered boxes for parts not yet collected, replaced in
    stage 4. Done: `tests/leg_side.py` and `tests/test_leg_side.py`; W = 21
    (stage 4 replaced both with the walker module and W = 22).
    Two findings for tier 1: the moving pins are placed as planar parts at
    their link's angle, so an axis-aligned round pin's box does not stand
    in for it at 45°; and the default foot is still moving forward about
    one stud just after touchdown (θ 360° down to 320°), its lowest point at
    θ ≈ 320°, so the stance proper is θ 320° to 225°.
2.  **Owner: collect the new parts** on the Mac mini (list in "Catalog and
    library"). Blocks stage 4's geometry tests only. Done: see "Stage 2 as
    done".
3.  **Owner, optional: hand-crank one side** (Open Question 6): one side
    frame with both legs, the 40T and 24T gears and the transfer axle, no
    motor. Blocks nothing.
4.  **Walker module.** `links.py`, `frame.py`, `walker4.py`, `gears.py`,
    `model/mechanism.py`, catalog entries, `needs_parts`, the IR socket
    test, the byte-identity test.
5.  **Findings and `CheckRun`.** Schema additions, the `findings.json`
    rule, tier-1 sub-checks, the `GEOM_STANCE` skip.
6.  **Tier 1.** `sim/kinematic.py`, `sim/rest.py`.
7.  **Search.** `loop/search.py`, the walker's search space,
    `search.jsonl`.
8.  **CLI and outputs.** `botspawn sim`, `botspawn tune`, `tier1.json`,
    `foot_path.svg`.
9.  **Docs.** simulator.md, designer.md, architecture.md, prior-art.md,
    README, and a contract README in each new package (`model/`, `sim/`,
    `loop/`, `modules/locomotion/`) with Overview, Interface, Invariants,
    Side Effects and Verification. Done: the departures below are now in
    those docs, with the frame-pivot limit, `botspawn sim` and `tune` and
    their outputs.
10. **Owner: build one leg** over the printed path; open `model.mpd` once.

### Blocks on owner

*   Stage 3 (optional): the hand-cranked side.
*   Stage 10: the leg over the print and the one-time look at `model.mpd`.

### Target Files to Create/Modify

Docs:

*   `docs/design/02-legs.md` (Create, on approval): the approved version.
*   `docs/design/README.md` (Modify, on approval): step 2's row.
*   `docs/simulator.md`, `docs/designer.md`, `docs/architecture.md`,
    `docs/prior-art.md` (Modify, 9): departures 1 to 6.
*   `README.md` (Modify, 9): `botspawn sim` and `botspawn tune`.
*   `src/botspawn/{model,sim,loop,modules/locomotion}/README.md` (Create,
    9): package contracts.

Code:

*   `src/botspawn/model/__init__.py`, `linkage.py` (Create, 0);
    `mechanism.py` (Create, 4).
*   `src/botspawn/geometry/pose.py` (Modify, 1): `PlanarPose`,
    `FloatFrame`.
*   `src/botspawn/geometry/obb.py` (Create, 1).
*   `src/botspawn/geometry/types.py`, `seat.py`, `checks.py`, `mpd.py`
    (Modify, 1).
*   `src/botspawn/geometry/gears.py` (Create, 4): `gear_ratio()`.
*   `src/botspawn/validators/geometry.py` (Modify, 1).
*   `src/botspawn/validators/base.py` (Modify, 5): tier-1 `CheckRun`.
*   `src/botspawn/modules/placed.py` (Modify, 1): `place_planar`, tolerance
    matching, pins along any axis.
*   `src/botspawn/modules/base.py` (Modify, 4): `Module.mechanism`,
    `search_space`.
*   `src/botspawn/modules/locomotion/__init__.py`, `walker4.py`,
    `frame.py`, `links.py` (Create, 4).
*   `src/botspawn/modules/library.py` (Modify, 4): register the module;
    the 24T's name.
*   `src/botspawn/core/findings.py` (Modify, 5): new fields, `SubCheck`,
    `CheckRun.reason`.
*   `src/botspawn/cli.py` (Modify, 5 and 8): the `findings.json` rule;
    `sim`, `tune`.
*   `src/botspawn/sim/__init__.py`, `kinematic.py`, `rest.py`,
    `report.py` (Create, 6 and 8).
*   `src/botspawn/loop/__init__.py`, `search.py` (Create, 7).
*   `data/parts.json`, `data/ldraw/`, `data/geometry/table.json` (Modify,
    2 and 4).
*   `examples/walker4.json`, `examples/walker4-lock.json` (Create, 4).
*   `tests/conftest.py`, `pyproject.toml` (Modify, 0 and 4): pylinkage
    (dev), `needs_parts` marker.
*   `tests/test_assemble.py`, `tests/test_placed_modules.py` (Modify, 5).
*   `tests/` (Create, each stage): one test file per new module.

### Verification Plan

1.  **Solver against stated numbers** (stage 0): the default leg at 1°:
    stride 4.27 ± 0.05, lift 1.25 ± 0.02, planar duty 0.51 ± 0.01,
    minimum transmission 32.1° ± 0.2, coupler clearance 0.88 ± 0.02, the
    front foot moving toward −x in stance as θ decreases. Agreement with
    pylinkage at every sample. A two-dyad test chain solves.
2.  **Classify and hints**: rocker 6 locks with `nearest_passing` = 7; a
    singular template is rejected; a template whose rocker turns fully is
    rejected.
3.  **Step 1 unchanged**: the "Byte identity" test.
4.  **Placement equals solver**: at θ = 0, 90, 180, 270 the placed parts'
    hole-to-hole distances equal the template's spans; the placed C and
    foot equal `solve`'s within `POSE_TOLERANCE_LDU`; back legs are
    proper rotations (determinant +1).
5.  **Default walker passes** geometry and tier 1 with the success
    criterion's numbers; rock within 0.5° of the table for the placed W;
    no tipping with the centre of mass at both band edges.
6.  **Broken copies**, each a spec fixture in `tests/fixtures/`:
    *   rocker 6: `SIM_LINKAGE_LOCK`, `rocker_span_studs`, increase, phase;
    *   pivot dy 7 (transmission 7.9°, found in stage 0; draft 3's
        coupler 3, rocker 9 keeps 39°): `SIM_LOW_TRANSMISSION`, nearest
        passing pivot dy 8;
    *   foot along 4, across 1 (lift under 1): `SIM_RANGE_SHORT`;
    *   side phase 0: `SIM_TIPS`;
    *   centre-of-mass target +1.5 (a test-only override): `SIM_TIPS`;
    *   both legs of a side on the outer face (a test-only frame option):
        `SIM_SELF_COLLISION` naming the crank pin and the other coupler;
    *   frame lowered 5 studs (a test-only option): `SIM_BELLY_CONTACT`;
    *   a dyad with its branch sign forced wrong in the solver's output:
        `SIM_BRANCH_FLIP`.
    Stage 0 confirms each fixture's numbers and replaces any that do not
    trigger its code.
7.  **Search**: from `walker4-lock.json`, within the budget, returns a
    candidate that passes every gate and Open Question 5's criterion;
    `search.jsonl` has one line per candidate that reached a gate.
8.  **Outputs**: `tier1.json` and `mechanism.json` load; the SVG's scale
    bar is 80 mm and the stance segment is marked; the IR sensor mounts on
    the walker.
9.  **Performance**: tier 1 under 2 s and the search within 120 s, timed
    in CI-free local runs and recorded in the stage reports.
10. **Cloud run** (CUJ 5): with the new parts absent, `pytest` passes with
    the skips named, and `botspawn sim` reports the skipped sub-checks.

*   **Build**: `uv sync` and `uv sync --extra geometry` both succeed.
*   **Tests**: `pytest` passes with the geometry extra and the collected
    parts, and passes with `needs_parts` and `ldraw_library` tests skipped
    without them.
*   **Owner**: `botspawn sim examples/walker4.json --out out/walker4` exits
    zero; the owner opens `model.mpd` once and
    builds one leg over the printed path.
*   **Done when**: G1 to G6 hold, items 1 to 10 pass, and the owner's
    sign-off is recorded in this doc's Status line.

--------------------------------------------------------------------------------

*Drafted with EGM*
