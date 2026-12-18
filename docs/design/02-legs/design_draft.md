# Step 2, legs and kinematic simulation: design draft

* **Author:** Elephant (Claude), for Diego
* **Date:** 2026-12-18
* **EGM phase:** Draft, waiting for the Goldfish draft review.
* **Inputs:** [brainstorm_intake.md](brainstorm_intake.md),
  [concepts_brief.md](concepts_brief.md), the owner's answers (below), and
  the closed-form spike
  ([../../../spikes/02-legs-pylinkage/closed_form.py](../../../spikes/02-legs-pylinkage/closed_form.py)).
* **Approved previous step:** [../01-geometry.md](../01-geometry.md). Its
  contracts stay in force unless this doc lists a departure.

## Overview

Step 2 teaches Botspawn to build a robot that walks. It adds one root
module, `locomotion.walker4_crank`: four Chebyshev lambda legs, two per
side, each side driven by one large motor through one crankshaft. It adds
the first simulator tier, a kinematic check that turns the cranks through a
full cycle and answers four questions without physics: does every linkage
close, do parts hit each other, how far and how high do the feet move, and
how much does the body rock as it rests on its lowest feet. It adds a
parameter search that tunes the legs' whole-stud lengths against hard gates.

Everything stays inside the owner's kit (45544 + 45560 + extras), and the
result is still an LDraw file the owner can open.

The owner's decisions that shape this draft:

* **Success** is one generated four-leg walker that passes geometry at
  rest, completes its cycle in tier 1, has a stride and lift, and stays
  balanced; broken copies are rejected with a finding that names the
  parameter; the search improves an infeasible leg (intake, answer 1).
* **Chebyshev lambda first** (answer 2).
* **The owner builds one leg by hand at the end** and compares it with the
  simulated foot path (answer 3).
* **Balance is a controlled rock** (2026-12-18, "Sim, as duas"): the body
  may tilt as it rests on its lowest feet, up to a limit (the owner's
  example was about 8°), and the body never touches the ground.
* **The loop-engine extraction and the stagnation and repetition stops move
  to step 3** (same answer).

## The Problem

Step 1 can only build robots whose parts sit at right angles and never
move. A walker breaks both assumptions. A lambda leg always has a beam at
an odd angle, and the whole point of the robot is that its parts move.
Today Botspawn has no way to place an angled beam, no way to move a
mechanism through its cycle, and no way to say why a leg fails in terms a
designer can act on.

The review of the brainstorm hypothesis (concepts brief) found that the
naive plan also gets the physics wrong: four point feet with front and back
legs 180° apart spend part of every cycle on two feet, which is a line, not
a polygon, so "always statically stable" cannot pass. The closed-form spike
for this draft then found a layout that makes the controlled rock small
(section "The walker").

## Goals

1. **G1. Angled parts.** A part inside a mechanism can sit at any angle
   about its leg plane's normal, and geometry checks handle it correctly.
   Step 1's reference outputs stay byte-identical.
2. **G2. One linkage solver.** A closed-form four-bar solver with an
   explicit branch, used by both placement and tier 1, so they cannot
   disagree.
3. **G3. The walker module.** `locomotion.walker4_crank` places a
   four-leg walker from kit parts at any crank angle, with its drive train,
   and describes its mechanism.
4. **G4. Tier 1.** A kinematic check over a full crank cycle that reports
   lock, branch flip, poor transmission, self-collision, stride, lift, duty
   factor, rock, belly contact and slip, as findings with a phase angle and
   the parameter to change.
5. **G5. The search.** Tunes the leg's spans, branch and crank-arm offset
   over the whole-stud space the kit can build, with hard gates and one
   objective, cheapest checks first.
6. **G6. Outputs for people.** `mechanism.json`, `tier1.json` and a 1:1
   foot-path SVG the owner can print and hold against a built leg.

### Success criterion (restated with numbers)

The generated walker, with default parameters:

* Opens in a viewer and looks right to the owner (once, as in step 1).
* Passes every applicable step-1 geometry check at its build angle and at
  every tier-1 sample.
* In tier 1: closes at every sample with no branch flip; minimum
  transmission angle at least `MIN_TRANSMISSION_DEG`; stride at least
  `MIN_STRIDE_STUDS`; lift at least 1 stud; body rock at most
  `MAX_ROCK_DEG` everywhere in the side-phase band; body clearance at
  least `MIN_BELLY_CLEARANCE_STUDS`.
* Deliberately broken copies (listed in the verification plan) are rejected
  with the expected code, the parameter name and the phase angle.
* The search, started from a leg that locks, returns a candidate that
  passes every check above.
* The owner's hand-built leg traces the printed foot path within about one
  stud (manual, last stage).

## Non-Goals

* **No forces, motors or ground contact physics.** Torque is an estimate
  (a warning), slip is a metric, and real balance waits for MuJoCo in step
  4.
* **No program.** The side phase is a parameter the program must hold; step
  2 only records it and checks a band around it.
* **No LLM designer changes.** The LLM does not compose walkers until step
  3. Step 2 only makes the prompt and hints root-neutral.
* **No loop-engine extraction, no stagnation or repetition stops** (owner,
  2026-12-18). Moved to step 3.
* **Only the lambda.** Klann, Jansen and six-leg walkers are future work.
  The contracts keep a `leg_type` field so they need no schema change.
* **No turning.** Turning by speed difference sweeps through every side
  phase; step 2 checks walking straight only.

## Open Questions

1. **The layer stack per side** (stage 0). Two legs share one crankshaft,
   so the axle passes through several layers, and the default coupler passes
   directly over the crank axle. The draft gives a candidate stack; stage 0
   confirms it with the swept-collision check before any module code. If no
   stack works with the kit's pins, the fallback is two crankshafts per side
   coupled by gears (Alternative C).
2. **`MAX_ROCK_DEG`.** The owner said "about 8°". The spike's default walker
   rocks at most 2.1° at the nominal side phase and 8.0° at ±45°, so 8° with
   a ±30° band leaves margin. The value is a named constant the owner can
   change after the hand-built leg.
3. **Masses.** Brick and motor masses come from published figures or the
   owner's kitchen scale; the draft does not invent them.

## Critical User Journeys (CUJs)

### CUJ 1: The owner looks at the walker once

`botspawn sim examples/walker4.json` writes `model.mpd`, `mechanism.json`,
`tier1.json` and `foot_path.svg` to the run directory and prints a one-line
verdict. The owner opens `model.mpd` in LeoCAD and sees four legs, two
crankshafts, two motors and the brick.

### CUJ 2: A broken walker is rejected with the parameter to change

A spec sets `rocker_span_studs` so the leg cannot close. Tier 1 returns
`SIM_LINKAGE_LOCK` with `param: "rocker_span_studs"`, `direction`, the
exact bound in the hint, and the first phase angle where it fails. The
finding routes to `designer`, because the module's defaults do not
reproduce it.

### CUJ 3: The search fixes a leg

`botspawn tune examples/walker4-broken.json` reports how many candidates it
tried, how many passed each gate, the winner's spans and metrics, and the
time taken. The winner passes `botspawn sim`.

### CUJ 4: The owner checks a real leg

The owner prints `foot_path.svg` at 100 % (1 stud = 8 mm), builds one leg
with the listed parts, turns the crank by hand and compares the foot's path
with the print.

### CUJ 5: A cloud session works on tier 1 without the LDraw library

Tier 1, the solver and the search run in a core install (no extras). Tests
that need placed geometry are marked `ldraw_library` and skip with a
warning, as in step 1.

## Technical Plan (Architecture)

### Terms

| Term | Meaning |
|---|---|
| Span | Hole-to-hole distance in studs. A straight beam with n holes offers spans up to n − 1 by using any two of its holes. |
| Leg plane | The vertical plane a leg moves in, parallel to the walking direction. |
| Leg frame | Planar coordinates in studs: crank pivot at (0, 0), rocker pivot at (ground, 0), y up. |
| Branch | Which of the two knee positions the four-bar takes: +1 above the line from crank pin to rocker pivot, −1 below. Fixed per leg. |
| Handedness | `forward` or `mirrored`: a mirrored leg is the forward leg reflected about the crank axle (x → −x in the leg frame). |
| Crank-arm offset | The angle between two crank arms keyed on one axle. Axle holes are 4-fold, so it is 0°, 90°, 180° or 270°. |
| Side phase | How far the right crankshaft lags the left, in degrees. Held by the program, not the build. |
| Contact point | Where a foot touches the ground: `FOOT_DROP_STUDS` below the foot hole, on the beam's underside. |
| Rest facet | The plane through three contact points (or body low points) that the body rests on at a given sample. |
| Rock | The rest facet's tilt from horizontal. |
| Duty factor | Share of the cycle a foot is within `CONTACT_TOL_STUDS` of the rest facet. |
| Transmission angle | The acute angle between coupler and rocker at the knee. Small values jam real LEGO. |

### Where the pieces sit

```
src/botspawn/
  geometry/
    pose.py         # + HingePose (float angle about one axis), see below
    obb.py          # NEW: oriented-box overlap (separating axis), shared
    checks.py       # GEOM_COLLISION uses obb.py when a hinge part is involved
    mpd.py          # writes float matrices for hinge parts
  model/            # NEW package
    linkage.py      # four_bar(), Grashof, LegTemplate, leg metrics
    mechanism.py    # MechanismFragment
    masses.py       # loads data/masses.json, centre of mass from placement
  modules/
    locomotion/
      walker4.py    # locomotion.walker4_crank: params, place(), mechanism()
      links.py      # span -> part table for each link role, from the kit
  sim/              # NEW package, pure Python
    kinematic.py    # tier 1
    rest.py         # quasi-static rest on the lower convex hull
    report.py       # tier1.json and foot_path.svg
  design/           # NEW package
    tune.py         # the search; receives checks, never imports sim/
  core/findings.py  # schema additions
  loop.py           # Attempt.origin, Lessons filter, RULES_VERSION = 2
  cli.py            # botspawn sim, botspawn tune
data/
  masses.json       # NEW
  geometry/table.json, data/ldraw/  # + the new parts (owner-run collect)
```

Tier 1 is pure Python (`math` only), like the rest of the core. There is no
`sim` extra in step 2. pylinkage is a dev dependency used only as a test
oracle for the solver.

### Angled parts: `HingePose`

Step 1's `Pose` stays as it is: integer half-LDU position and one of 24
rotations. A new frozen model sits beside it:

```python
class HingePose(BaseModel):
    base: Pose            # on the step-1 grid, as today
    axis: Literal["x", "y", "z"]   # in the base frame
    angle_deg: float      # rotation about axis, applied after base
    pivot: Vec = (0, 0, 0)  # half-LDU, in the base frame: the point the hinge turns about
```

* `PlacedPart.pose` becomes `Pose | HingePose`. A `HingePose` is allowed
  only on parts listed in a `SubModel`'s `mechanism_parts`; the validator
  rejects it elsewhere. Every step-1 module keeps plain `Pose`, so step 1's
  `model.mpd`, `bom.json` and `findings.json` stay byte-identical, and a
  regression test pins that.
* The pivot is a hole on the grid (the crank axle or a pin), so the part's
  pivot hole sits exactly on the grid and only its other holes move off it.
  `_on_grid` checks the pivot, not the origin, for hinge parts.
* Joint coincidence for a hinge part uses `POSE_TOLERANCE_LDU` (step 1's
  constant). Exact equality stays for plain poses.
* `mpd.py` writes the hinge part's matrix with 6 decimals. Viewers accept
  float matrices.

### Collision: one oriented-box primitive

`geometry/obb.py` gives `overlap(box_a, pose_a, box_b, pose_b) -> float`
(penetration depth, 0 when apart) by the separating-axis test on the parts'
existing boxes. `GEOM_COLLISION` calls it only when at least one part has a
`HingePose`; pairs of plain parts keep the axis-aligned path, so step 1 is
unchanged. Tier 1 uses the same function at every sample, with the same
joint exemptions (parts joined by a joint or listed in `contacts` do not
collide). Beams with spare holes beyond the span are boxed whole.

### The linkage solver (`model/linkage.py`)

```python
def four_bar(theta_deg, crank, ground, rocker, coupler, branch) -> FourBarPose | None
```

Circle intersection in closed form, studs, float. Returns the crank pin, the
knee and the transmission angle, or `None` when the loop cannot close. It
also returns `singular=True` when the crank pin is within `SINGULAR_TOL` of
the rocker pivot.

Before any sampling, `classify(crank, ground, rocker, coupler)` applies
Grashof: the leg must be a crank-rocker (crank shortest, s + l < p + q).
Anything else is rejected with exact bounds in the hint. The spike's table
for ground 4, rocker 5, coupler 5: crank 1 to 3 pass; crank 4 is singular;
crank 5 and 6 close as a drag link (the knee spins round) and are rejected;
crank 7 and up lock.

At every sample tier 1 also checks:

* the sign of the triangle (crank pin, knee, rocker pivot) equals the
  template's branch; a change is `SIM_BRANCH_FLIP`;
* every link length is within `LENGTH_TOL_STUDS` of the template (a guard
  against a solver bug, not a physics check);
* the transmission angle is at least `MIN_TRANSMISSION_DEG` (default 20°;
  the default leg's minimum is 23.1°).

`place()` and tier 1 both call `four_bar`, so the knee in the LDraw file at
the build angle is the knee tier 1 starts from.

### The leg template

```python
class LegTemplate(BaseModel):
    leg_type: Literal["lambda"] = "lambda"
    crank_span: int      # studs
    ground_span: int
    rocker_span: int
    coupler_span: int
    foot_span: int       # beyond the knee, on the coupler beam
    branch: Literal[1, -1]
    handedness: Literal["forward", "mirrored"]
    layers: dict[str, int]   # link role -> layer index outward from the frame
```

Each link maps to a real part through `modules/locomotion/links.py`:

| Role | Needs | Kit parts (count) | Spans offered |
|---|---|---|---|
| Crank | axle hole at the pivot, pin hole at the pin | thin 1×3 `6632` (10), 1×2 `60483` (10), thin 1×4 `32449` (2) | 2, 1, 3 |
| Coupler + foot | three round holes on one line | straight beams 3 to 15 holes (`32523`, `32316`, `32524`, `40490`, `32525`, `41239`, `32278`) | any span up to 14 |
| Rocker | two round holes | the same straight beams, plus L-beam arms | any span up to 14 |
| Ground | two holes on the frame | frame beams | any span the frame offers |

A span shorter than the beam leaves spare holes, which overhang and are
boxed. So the default rocker of 5 is a 7-hole beam (`32524`) using two holes 5 apart
(this corrects the concepts brief, which said no beam offers it). The search
only proposes spans this table offers, and the inventory check counts the
parts as usual.

### The walker (`locomotion.walker4_crank`)

One crankshaft per side, through the body, driven by its side's large motor
through an 8-tooth gear on the motor and a 40-tooth gear on the crankshaft
(5:1). On each crankshaft sit two legs: a `forward` leg whose rocker pivot
is `ground_span` ahead of the axle, and a `mirrored` leg whose rocker pivot
is `ground_span` behind it. Their crank arms are keyed on the same axle at
`crank_arm_offset_deg`.

The spike checked that this works. A mirrored leg on the same axle, turning
the same way, traverses its mirrored path in reverse, so its foot moves
backwards in stance like the forward leg's (both −0.045 stud per degree).
No gear train between front and back is needed, and the kit's four
40-tooth gears are only half used. Results for the default leg (crank 2,
ground 4, rocker 5, coupler 5, foot 5, branch +1), feet 10 studs apart
across the body, contact 0.5 stud below the hole:

| Crank-arm offset | Side phase 180° | Worst within ±15° | Worst within ±45° |
|---|---|---|---|
| 270° | 2.1° | 3.4° | 8.0° |
| 0° | 16.1° | 18.1° | |

(Rock is the maximum tilt over the cycle. The offset's sign follows the
spike's angle convention; stage 0 confirms it on the placed model.)

Parameters (all `ParamSpec`, with ranges from the link table):

| Param | Default | Meaning |
|---|---|---|
| `crank_span_studs` | 2 | |
| `ground_span_studs` | 4 | |
| `rocker_span_studs` | 5 | |
| `coupler_span_studs` | 5 | |
| `foot_span_studs` | 5 | |
| `branch` | 1 | |
| `crank_arm_offset_deg` | 270 | 0, 90, 180 or 270 |
| `side_phase_deg` | 180 | gait parameter for the program; tier 1 checks a band around it |
| `build_angle_deg` | 0 | crank angle the LDraw file is written at |

The body is built around the EV3 brick; the distance between the left and
right leg planes follows from it and is reported, not searched.

Sockets: the walker provides the drive base's `front` socket kind, so the
step-1 IR sensor module mounts on it unchanged, and a test proves it.

Layer stack per side, outward from the frame (candidate, Open Question 1):
mirrored crank, forward crank, mirrored coupler, mirrored rocker, forward
coupler, forward rocker. The crankshaft ends in the forward crank, so no
coupler layer contains the axle. Crank pins are 3L pins (`6558`) where they
cross an empty crank layer. Tier 1's swept collision is the judge.

### `MechanismFragment` (`model/mechanism.py`)

What a module tells the simulator about its moving parts. Kept in memory;
written to `mechanism.json` as a run output with provenance, no stable
schema promised until step 4.

```python
class LegInstance(BaseModel):
    id: str                       # "left_front"
    template: LegTemplate
    plane: Pose                   # leg frame origin and orientation in the module frame
    crankshaft: str
    arm_angle_deg: float          # this leg's crank arm relative to the shaft's zero
    parts: dict[str, str]         # link role -> placed part id
    foot_part: str

class Crankshaft(BaseModel):
    id: str
    axle_part: str
    driven_by: str                # motor port role, e.g. "left_drive"
    ratio: float                  # signed, derived from the declared GearMesh list

class MechanismFragment(BaseModel):
    module: str
    legs: list[LegInstance]
    crankshafts: list[Crankshaft]
    side_phase_deg: float
    param_of: dict[str, str]      # link role or quantity -> ParamSpec name
    defaults: dict[str, Any]      # the module's defaults, for routing
```

`ratio` is computed from the module's `GearMesh` entries by the same code
that backs `GEOM_GEAR_MESH`, never typed by hand. `param_of` lets tier 1
name the parameter in a finding without importing `modules/`.

### Tier 1 (`sim/kinematic.py`)

Input: the resolved spec, the placed assembly, the mechanism fragments.
Output: findings, `CheckRun` entries and a `Tier1Result` with per-sample
data.

1. **Classify** each leg template (Grashof). Fail fast.
2. **Sample** crank angles every `SAMPLE_DEG` (5°) over 360°, for every
   side phase in the band `side_phase_deg ± SIDE_PHASE_BAND_DEG` (±30°, in
   15° steps). Each crankshaft's angle is its motor angle times its ratio;
   the right side lags by the side phase.
3. **Solve** each leg with `four_bar`; check branch sign, lengths,
   transmission angle.
4. **Pose** each moving part (crank, coupler, rocker) as a `HingePose`
   about its pivot, using the same function `place()` uses.
5. **Collide**: every pair of parts that are not joined, with `obb.overlap`,
   including pairs inside one leg. Only pairs where at least one part moves
   are re-checked per sample.
6. **Rest**: `sim/rest.py` takes the contact points of all feet and the
   body's lowest box corners, finds the facet of their lower convex hull
   that the vertical through the centre of mass meets, and returns the
   tilt, which feet are within `CONTACT_TOL_STUDS` of it, and the clearance
   of the lowest body point. If the vertical misses every facet the robot
   tips: `SIM_UNSTABLE_PHASE`.
7. **Metrics** per leg: stride (x range of the foot while down), lift
   (height range of the foot), duty factor, flatness of the down segment,
   foot velocity while down. Per robot: worst rock, worst clearance, slip
   (spread of foot velocities among feet down at the same sample), a crank
   torque estimate (weight times the largest rate of body height change per
   radian of crank, times a safety factor of 2) against the large motor's
   rated torque through the gear ratio.
8. **Refine**: the final candidate (not every search candidate) is re-run
   at 1° steps, so a short lock or collision between 5° samples is caught.

Constants live in `sim/kinematic.py` with their units in the name:
`SAMPLE_DEG = 5`, `SIDE_PHASE_BAND_DEG = 30`, `CONTACT_TOL_STUDS = 0.1`,
`FOOT_DROP_STUDS = 0.5`, `MIN_TRANSMISSION_DEG = 20`,
`MIN_STRIDE_STUDS = 4`, `MAX_ROCK_DEG = 8`,
`MIN_BELLY_CLEARANCE_STUDS = 0.5`, `LENGTH_TOL_STUDS = 0.01`.

Cable stretch, in simulator.md's tier-1 list, is out of step 2: both motors
are fixed to the body, so no cable moves.

### Findings

New codes (all stage `simulator`, tier 1):

| Code | When | Param named | Hint shape |
|---|---|---|---|
| `SIM_LINKAGE_LOCK` | not a crank-rocker, or no closure at some angle, or singular | the span that moves it back inside the Grashof bound | "Set rocker_span_studs between 3 and 6" |
| `SIM_BRANCH_FLIP` | knee changes side | `branch` or the span nearest its bound | |
| `SIM_LOW_TRANSMISSION` | transmission angle below the minimum | the span with the largest effect (finite difference) | |
| `SIM_SELF_COLLISION` | two parts overlap at some sample | the span or layer that separates them | names both parts and the phase |
| `SIM_RANGE_SHORT` | stride or lift below the minimum | the span with the largest effect | |
| `SIM_UNSTABLE_PHASE` | rock above the maximum, or tip | `crank_arm_offset_deg` or `side_phase_deg` first, then spans | gives the worst phase and side phase |
| `SIM_BELLY_CONTACT` | body below the minimum clearance | the span with the largest effect | |
| `SIM_GAIT_MISMATCH` (warning) | measured feet-down pattern differs from the declared one | `side_phase_deg` | |
| `SIM_FOOT_SLIP` (warning) | slip above `MAX_SLIP_STUDS_PER_DEG` | | |
| `SIM_LOW_TORQUE_MARGIN` (warning) | estimated crank torque above half the motor's rated torque | gear train (module author) | |

"Largest effect" is computed by re-running the cheap leg metrics with each
span ±1, so the hint states a direction that was actually tried.

Schema additions, all optional with defaults so step-1 lines load:

* `ValidationError.tier: int | None`, `param: str | None`,
  `direction: Literal["increase", "decrease"] | None`.
* `Location.phase_deg: float | None`, `side_phase_deg: float | None`,
  `joints: list[str]`.
* `findings.json` goes to `schema_version: 2`. A test loads a step-2 line
  and checks its step-1 fields; another checks that step-1 lines still load.
  Older code rejects step-2 lines (`extra="forbid"`) and `Trace` counts
  them as skipped; this is documented, not fixed.

Routing for findings on an instance whose module has a mechanism: tier 1
runs once on the module's defaults (cached per module and
`RULES_VERSION`). A finding whose code reproduces on the defaults routes to
`module_author`; otherwise `designer`. This also replaces step 1's rule
"`GEOM_COLLISION` inside one instance goes to the module author" for these
instances only. Step-1 modules keep step-1 routing.

### Applicable checks

Each geometry sub-check reports `ran`, `failed` or `skipped` with a reason.
`GEOM_STANCE` (wheels and caster) reports `skipped: no wheels` for a
walker; tier 1's rest check is its replacement. `check_torque` covers
`drivebase*`, `arm.lift` and now `locomotion.*` through tier 1's estimate.
The `ROOT_COUNT` hint and `render_prompt` say "exactly one root module
(drivebase.* or locomotion.*)".

### The search (`design/tune.py`)

```python
def tune(module: str, base_params: dict, checks: Sequence[Check],
         budget_s: float = 120) -> TuneResult
```

`checks` is an ordered list injected by `cli`/`pipeline`; `tune` never
imports `sim/` or `geometry/`, and its tests use fake checks.

* **Space:** every span the link table offers for each role (crank 1 to 3,
  ground 2 to 8, rocker 1 to 10, coupler 2 to 8, foot 0 to 8 with
  coupler + foot ≤ 14), branch ±1, crank-arm offset in four values. Side
  phase is not searched; it stays at its default and the band check covers
  it.
* **Order:** Grashof; leg solve and leg metrics (stride, lift, transmission)
  on the planar leg once per span set, shared by all four legs; walker rest
  over the side-phase band; then placement and geometry checks on the best
  `K = 20` survivors only.
* **Gates:** every tier-1 error code above is a gate, plus geometry.
* **Objective:** longest stride among candidates that pass every gate;
  ties broken by lower worst rock, then by flatter down segment. No
  weights.
* **Mode:** collect-all. Each candidate records which gate it reached and
  its metrics, so near misses are visible.
* **Gear ratio** is not searched. It is fixed by the module (5:1), and the
  torque estimate warns when it is too fast.
* **Budget:** the spike ran 7,152 leg candidates with walker rest in 7 s in
  numpy; pure Python is slower, so the default budget is 120 s and the
  result says whether the space was exhausted.

Records: each candidate is a line in `.botspawn/search.jsonl` (params,
metrics, gate reached, codes, time). The main trace gets one `Attempt`
with `origin="search"` summarising the run. `Attempt.origin` defaults to
`"inner"`, so old lines load; `Lessons` ignores `origin="search"`.
`RULES_VERSION` becomes 2 in the same commit as the prompt change.

### Outputs

The run directory gets, next to step 1's files:

* `mechanism.json`: the fragments, plus the spec hash, the geometry table
  fingerprint and `RULES_VERSION`.
* `tier1.json`: per sample and side phase, each foot's position, which
  feet are down, the rock, clearance, transmission angles, and every
  finding with its phase.
* `foot_path.svg`: one leg's foot path in its leg frame at 1:1 (1 stud =
  8 mm, SVG units in mm), with the crank and rocker pivots marked, the down
  segment highlighted, and a 10-stud scale bar to check the print.

### CLI

* `botspawn sim SPEC.json [--out DIR]`: tier 0, geometry, tier 1; writes
  the outputs; exits non-zero on any error.
* `botspawn tune SPEC.json --module ID [--budget S]`: runs the search on
  that instance's params and writes the winner as `SPEC.tuned.json`.

### Masses

`data/masses.json` has a `schema_version`, a `source` per entry, and masses
for the brick, the large and medium motors, and a per-stud mass for beams;
other parts use a per-part default. `model/masses.py` computes the centre
of mass from the placed parts. A module's `mass_g` becomes derived from its
placement, as part counts already are. Values come from published figures
or the owner's scale (Open Question 3).

### Departures from architecture.md, simulator.md and designer.md

1. No `sim` extra in step 2: tier 1 is pure Python. pylinkage is a dev-only
   test oracle; leggedsnake is not used (its stability helpers are
   planar). prior-art.md and architecture.md are updated.
2. The loop engine, the check registry class, the stagnation and
   repetition stops, and the `ResolvedSpec` move out of
   `validators/base.py` (promised by 01-geometry.md) move to step 3
   (owner, 2026-12-18).
3. `MechanismFragment` lives in `model/`, answering architecture.md's open
   question 3; simulator.md's `sim/mechanism.py` sketch changes.
4. New tier-1 codes (`SIM_BRANCH_FLIP`, `SIM_LOW_TRANSMISSION`,
   `SIM_BELLY_CONTACT`, `SIM_FOOT_SLIP`, `SIM_LOW_TORQUE_MARGIN`) join
   simulator.md's table; cable stretch leaves tier 1 for this robot.
5. Stability in tier 1 is a quasi-static rest, not "centre of mass inside
   the support polygon"; simulator.md and designer.md's AT-AT example are
   rewritten to match.
6. designer.md's walker example (`crank_radius_studs: 1.5`,
   `leg_length_studs`, `phase: diagonal_pairs`) is replaced by the params
   above.

## Alternatives Considered

### Alternative A: pylinkage at run time

It works (spike) but keeps the branch by hysteresis, does not raise at a
singular position, and would be a second solver next to the one `place()`
needs anyway. Kept as a test oracle only.

### Alternative B: leave moving links out of geometry checks

Smaller, but the LDraw file would then show beams no check ever saw, and
the owner's "opens and looks right" relies on that file.

### Alternative C: two crankshafts per side, coupled by 40-8-40 gears

The review's first proposal: an 8-tooth idler between two 40-tooth gears
turns both cranks the same way. It uses all four 40-tooth gears, fixes the
leg spacing at 6 studs, and the spike's rock at that spacing is 19° or
more. The shared crankshaft with a mirrored back leg needs no gears between
legs and rocks 2.1°. Kept as the fallback if no layer stack works.

### Alternative D: always three feet down

Needs a duty factor of at least 0.75; the lambda reaches 0.65 at a 0.1-stud
band. It would mean another leg or six legs. The owner chose the
controlled rock.

### Alternative E: a weighted score against a target

No stage supplies a target yet, and weights tuned against hand-picked
defaults prove nothing. Gates plus one objective until the description
stage (step 5) supplies targets.

### Alternative F: extract the loop engine now

Deferred by the owner. Nothing in step 2 needs stagnation or repetition
stops: the grid ends when it runs out, and there is one proposer.

## Risks and Mitigations

| Risk | Mitigation |
|---|---|
| The quasi-static rest is optimistic: no momentum, no play in LEGO joints, no compliance | The owner's hand-built leg; MuJoCo in step 4; the margin between 2.1° and 8° |
| The program cannot hold the side phase | The band check (±30°) shows how tolerant the default is; step 4 codegen must synchronise the two motors |
| No layer stack fits the kit's pins | Stage 0 decides before module code; fallback Alternative C |
| Float matrices change step 1's bytes | Plain poses keep the old code path; byte-identical regression test |
| The new parts need a collect run the cloud cannot do | Named owner step that blocks only the geometry tests; tier 1 and the search run without it |
| Pure-Python search too slow | Planar results shared by the four legs; geometry only on the top K; budget reported |
| Mirrored-leg sign conventions | Stage 0 places the default walker and compares tier 1's foot directions with the spike before building more |

## Non-Functional Requirements

* Tier 1 for one walker at 5° and 5 side phases: under 2 s in pure Python
  on a laptop.
* The search over the default space: under the 120 s budget, or reports
  that it stopped early.
* Core install has no new runtime dependency.
* Every constant has its unit in its name and lives in one module.

## Future Improvements

* Klann and Jansen legs, six legs, turning.
* Contact patches instead of points.
* A cached atlas of feasible legs per kit, as priors for the step-3 LLM.
* Targets from the description stage replace "longest stride".

## Detailed Implementation Plan

### Stages

0. **Spike to contract.** Finish `closed_form.py` into the reference
   numbers: link table, layer stack check, mirrored-leg sign, the default
   walker's rock and clearance. Decide Open Question 1.
1. **Findings and trace schema.** `tier`, `param`, `direction`,
   `phase_deg`, `side_phase_deg`, `joints`; `Attempt.origin`; `Lessons`
   filter; `findings.json` v2. Tests for old and new lines.
2. **Solver.** `model/linkage.py` with Grashof, branch, transmission,
   metrics; tests against the closed form's stated numbers and against
   pylinkage (dev).
3. **`HingePose` and `obb.py`.** With the byte-identical step-1 test.
4. **Owner: collect the new parts** (blocks stage 5's geometry tests).
5. **Walker module.** `links.py`, `walker4.py` (`place()` at any crank
   angle, `mechanism()`), masses. IR sensor mounts on it.
6. **Tier 1.** `sim/kinematic.py`, `sim/rest.py`, routing by defaults,
   applicable-check statuses.
7. **Search.** `design/tune.py`, `search.jsonl`.
8. **CLI and outputs.** `botspawn sim`, `botspawn tune`, `tier1.json`,
   `foot_path.svg`. Prompt and hints root-neutral, `RULES_VERSION = 2`.
9. **Docs.** simulator.md, designer.md, architecture.md, prior-art.md.
10. **Owner: build one leg** and compare with the printed path.

### Blocks on owner

* Stage 4: the collect run on the Mac mini, for the parts stage 0 lists
  (beams 3 to 15 holes, thin liftarms `6632` and `32449`, `60483`, gears
  `3649` and `10928`, axles, 3L pins `6558`, bushes, the medium motor).
* Masses: a kitchen-scale weighing of the brick and a large motor if no
  trustworthy published figure is found.
* Stage 10: the hand-built leg.

### Verification Plan

1. **Solver, against stated numbers:** default leg (2, 4, 5, 5, 5, +1) at
   1° samples: lift 1.80 ± 0.02, stride 9.33 ± 0.05 and duty 0.65 ± 0.01
   at a 0.1-stud band, minimum transmission 23.1° ± 0.2. Grashof table for
   crank 1 to 8. Agreement with pylinkage at every sample where both close.
2. **Branch flip:** a leg near its singular position at a coarse step is
   caught by the sign check.
3. **Step 1 unchanged:** reference drive base outputs byte-identical.
4. **Placement equals solver:** at crank angles 0, 90, 180, 270 the placed
   parts' hole-to-hole distances equal the template spans, and the placed
   knee equals `four_bar`'s within `POSE_TOLERANCE_LDU`.
5. **Default walker passes** geometry and tier 1, with the success
   criterion's numbers.
6. **Broken copies:** rocker too long (lock, `rocker_span_studs`, phase);
   crank 4 (singular); crank 5 (drag link rejected); arm offset 0 (rock
   above 8°, `crank_arm_offset_deg`); a layer swap that makes a coupler hit
   the axle (`SIM_SELF_COLLISION` naming both parts); foot span 0 with a
   short body (belly contact).
7. **Routing:** a finding that reproduces on defaults goes to
   `module_author`, one that does not goes to `designer`.
8. **Search:** from the lock copy, returns a candidate that passes every
   gate and geometry; `search.jsonl` has one line per candidate; `Lessons`
   unchanged by a search run.
9. **Outputs:** `tier1.json` loads; the SVG's scale bar measures 80 mm.
10. **Manual:** the owner's leg follows the print within about a stud.
