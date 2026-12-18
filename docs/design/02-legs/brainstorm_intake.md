# Step 2, legs: brainstorm intake

* **Author:** Elephant (Claude), for Diego
* **Date:** 2026-12-18
* **EGM phase:** Brainstorm, steps 1 to 3 done. The owner chose "Review
  with Goldfishes" on 2026-12-18; the review is synthesised in
  [concepts_brief.md](concepts_brief.md), which supersedes parts of the
  hypothesis below (stability, poses, drive train, search).

This file is our addition to EGM (see [../README.md](../README.md#where-we-adapt-egm-and-why)):
it holds the context, the anchored working hypothesis and the open questions,
so the owner can answer them by voice or in writing. Answers go into the
Answers section below. When the owner confirms "Review with Goldfishes", the
brainstorm lenses read this file and the files it links, and their synthesis
goes to `concepts_brief.md` next to it.

## Context the hypothesis rests on

- **Build order.** [architecture.md](../../architecture.md#how-the-step-design-docs-hang-off-this-one)
  gives step 2 four things: a leg module family (`modules/locomotion/`), the
  kinematic simulation (`sim/kinematic.py`, tier 1), the mechanism model
  (`model/mechanism.py`, `MechanismFragment`, `mechanism.json`) and the L2
  parameter search (`design/tune.py`). The loop gains search mode with priors,
  tier 1 checks, a score, and stopping on stagnation and repetition.
- **Deferred from step 1.** Extracting the loop engine and a check registry
  was deferred "until a second check family arrives (step 2's kinematic
  checks)" ([01-geometry.md, Alternative F](../01-geometry.md#alternative-f-extract-the-loop-engine-and-check-registry-now)).
  Step 1's future improvements also list angled sockets, socket turns and
  float poses "for turrets, triangle liftarms and legs".
- **Tier 1, as specified** ([simulator.md](../../simulator.md#tier-1-kinematic-seconds)):
  turn the motors with no forces; every joint follows its motor through the
  gear ratio and the linkage constraints. It measures range of motion
  (does the crank complete a turn without locking), self-collision over the
  cycle, gait pattern (which feet are lowest at each phase), foot path
  (stride and clearance), static stability at every phase (centre of mass
  inside the polygon of the feet that are down) and cable stretch. Its codes:
  `SIM_LINKAGE_LOCK`, `SIM_SELF_COLLISION`, `SIM_RANGE_SHORT`,
  `SIM_UNSTABLE_PHASE`, `SIM_GAIT_MISMATCH` (warning).
- **The module contract** ([architecture.md](../../architecture.md#the-module-contract),
  [designer.md](../../designer.md#modules-extended)): a module gains
  `mechanism(params) -> MechanismFragment`: rigid bodies with mass and a
  simple collision shape, joints (revolute, prismatic, loop closure) and which
  motor drives which joint through which ratio. Written by the module author,
  not derived from raw parts. Outputs name things by module-local ids.
- **The walker the designer expects** ([designer.md](../../designer.md#worked-example-at-at-walker)):
  `locomotion.walker4_crank`, one large motor per side, so it can also turn by
  speed difference; front and back legs on a side 180° apart (diagonal pairs);
  parameters such as `leg_length_studs`, `crank_radius_studs`, `gear_ratio`.
  Numbers are tuned by search, not by the LLM.
- **Prior art** ([prior-art.md](../../prior-art.md)): pylinkage (MIT, v1.3.0)
  solves planar linkages and gives the foot path; leggedsnake (MIT, v0.6.1)
  adds ready-made Jansen, Klann and Chebyshev walkers, phase-offset legs and
  gait and stability analysis. Prior art says step 2 should use leggedsnake
  for the kinematics, and that the new work is fitting its linkages to whole
  Technic lengths and our gears. "Make it Walk" (Oct 2026, no code) is the
  best reference for the checks: foot-path error and a stability margin as
  the first gate. Both packages are on PyPI; the spike below installed them
  in a throwaway environment.
- **The kit** (`data/inventories/45544-45560.json`): 2 large and 2 medium
  motors; straight beams 15 ×19, 13 ×6, 11 ×10, 9 ×13, 7 ×20, 5 ×9, 3 ×31;
  L-beams 3×5 ×12 and 2×4 ×18; gears 8 ×6, 12 double bevel ×4, 20 double
  bevel ×3, 36 double bevel ×2, 40 ×4, worm ×3, two turntables. Enough
  beams for four legs of four to six links each, and enough gears for a
  reduction per side.
- **Step 1's machinery** that step 2 builds on: integer poses on the half-LDU
  grid with the 24 axis-aligned rotations, `place(params) -> SubModel`,
  declared intended connections, `GEOM_*` checks in `validate()`, the
  finding shape with routes (`designer` vs `module_author`), and
  `rules_version` and `checks_run` in the trace.

## Anchored working hypothesis

Step 2 adds one walking root module, `locomotion.walker4_crank`, that places
four planar crank-driven legs from the owner's kit parts and describes them
as a mechanism; a tier 1 kinematic simulation that turns both cranks through
a full cycle and reports the foot paths and whether the walker stays
balanced; and a parameter search that picks whole-stud link lengths and a
gear ratio against a stated target. Success is a walker that passes geometry
at rest, completes its cycle in tier 1 with no lock and no self-collision,
keeps its centre of mass inside the feet that are down at every sampled
phase, and that the search improves on its own defaults. Broken copies (a
crank too long for its coupler, legs that hit each other, legs so tall the
walker tips) are rejected with a `SIM_` finding that names the parameter to
change.

### Contracts proposed

These are proposals for the Goldfish to attack, not decisions.

- **One leg is a planar linkage.** Each leg lives in a plane parallel to the
  walker's side, offset by whole studs from the body. The leg's links are
  beams; its joints are pin holes, so every link length is a whole number of
  studs (hole to hole) and the crank radius is a whole number of studs on a
  beam or a liftarm. A leg type is a template: named joints, named links
  with integer lengths, one crank, one foot point.
- **`MechanismFragment`** (in `model/mechanism.py`, answering
  architecture.md's open question 3 in favour of `model/`): bodies (a module
  local id, the placed parts that form it, mass, a box per body), joints
  (revolute about a pin or axle axis, with their pose in the module frame at
  crank angle 0), loop closures, and drives (motor port role → crank joint,
  with the gear ratio). Joint positions are read from the placed parts' hole
  positions, not written twice, so `place` and `mechanism` cannot disagree.
- **`mechanism.json`** is written next to `model.mpd` and `bom.json`, with
  `schema_version` and a reference to the spec it came from.
- **Tier 1 kinematics.** For each sampled crank angle (for example every 5°),
  solve each leg's planar loop with pylinkage, place the solved links back
  in 3D with the leg's pose, and measure: lock (no solution at some angle),
  foot path per leg, stride and lift, which feet are lowest, self-collision
  between links of different legs and between legs and the body (boxes per
  link, checked at every sample), and the stability margin (distance from the
  centre of mass to the edge of the support polygon). Masses come from a
  small per-part table; the brick and motors dominate.
- **Both sides from one crank angle.** One motor per side drives one
  crankshaft; front and back legs on a side are 180° apart. Tier 1 runs both
  sides in phase (straight walking); turning is a later scenario.
- **Findings** use step 1's shape with `stage="simulator"` and `tier=1`, and
  the same routing rule: a fault inside a module's own defaults goes to the
  module author; a fault that a parameter can fix goes to the designer with
  a hint that names the parameter.
- **L2 search.** The search space is small and discrete (link lengths in
  whole studs within each parameter's range, gear ratios from the kit's
  gears), so the first version is an exhaustive or pruned grid, not CMA-ES.
  Each candidate runs geometry at rest, then tier 1. The score is a weighted
  distance to a target (stride, lift, duty factor, flatness of the ground
  segment, stability margin, cycle time from the gear ratio and the motor's
  speed). Every candidate is a trace line, so the
  search feeds the same lessons as the inner loop.
- **The loop engine and check registry** are extracted from `loop.py` now,
  because tier 1 is the second check family. The inner loop and the search
  both call the registry, which runs checks in tier order and stops at the
  first tier that fails.
- **Only `sim/` imports pylinkage**, behind the `sim` extra, as
  architecture.md says; leggedsnake is not used in step 2 (spike finding 6).
  Core tests keep passing without it. Tier 1 re-checks every link length at
  every sample, because the solver does not flag singular positions (spike
  finding 3).

### Scope

- In: `modules/locomotion/` with one leg type and `walker4_crank` (`place`
  and `mechanism`); `model/mechanism.py` and `mechanism.json`;
  `sim/kinematic.py` with the tier 1 checks above; `design/tune.py` (L2
  grid search with a target); the loop engine and check registry; stopping on
  stagnation and repetition; a per-part mass table; tests with broken
  walkers.
- Not in: MuJoCo and dynamics (step 4), walking on a floor with friction,
  turning, the LLM designer composing a walker (step 3), Pybricks code for
  walking (step 4), shells, building instructions, CI.

### Test plan, first cut

1. The leg template solves for its default lengths at every sampled angle,
   and its foot path matches a hand-checked shape (stride and lift within a
   tolerance).
2. `walker4_crank.place()` passes every step 1 geometry check at crank angle
   0; its part counts fit the kit.
3. `mechanism()` joint positions equal the hole positions in `place()`.
4. Tier 1 on the defaults: no lock, no self-collision, two feet down at
   every sample, positive stability margin.
5. Broken on purpose, each rejected with the parameter named: a crank longer
   than the linkage allows (`SIM_LINKAGE_LOCK`), legs too close together
   (`SIM_SELF_COLLISION`), legs too tall for the stance (`SIM_UNSTABLE_PHASE`).
6. The search, from the defaults, finds a candidate with a better score, and
   every candidate it tried is in the trace.

## What the spike showed

Details and script: [spikes/02-legs-pylinkage/](../../../spikes/02-legs-pylinkage/).

1. A whole-stud lambda (crank 2, ground 4, rocker 5, coupler 5 + 5) solves
   over a full turn: a flat foot segment of about 8.6 studs, flat to within
   0.02 stud, a lift of 1.8 studs, and the foot on the flat segment for about
   70% of the cycle.
2. A real lock raises `UnbuildableError` naming the joint, which maps to
   `SIM_LINKAGE_LOCK`.
3. A singular position (crank pin landing on the rocker pivot) does not
   raise: the solver returns a point that breaks two link lengths by 5 studs.
   Tier 1 must re-check every link length at every sample.
4. The solver keeps the knee on one assembly branch by starting from the
   previous position, so the first sample's knee must come from `place()`.
5. One cycle of 72 samples takes about 0.5 ms; an 81-candidate grid ran in
   33 ms. A plain grid over thousands of whole-stud candidates takes seconds.
6. leggedsnake's gait and stability helpers are planar. A four-leg walker
   with legs on both sides needs a 3D support polygon, a few lines on top of
   pylinkage. So the hypothesis now uses pylinkage only; leggedsnake stays
   out of step 2 (its physics overlaps with MuJoCo in step 4).
7. Stride alone is the wrong score: the longest-stride candidate in the grid
   had the foot down only 17% of the cycle. The score needs duty factor and
   the flatness of the ground segment.

## Questions for the owner

EGM asks these before any Goldfish runs. Each has the Elephant's suggestion,
so a short "yes" is enough.

1. **What would convince you that step 2 worked?** Suggestion: the
   hypothesis above. One four-leg walker built only from your kit, passing
   step 1's geometry checks; a full crank cycle in tier 1 with no lock and no
   collisions; the centre of mass inside the feet that are down at every
   phase; foot lift of at least one stud (8 mm, enough to clear a rug edge);
   and the search finding better lengths than the defaults. No floor, no
   physics, no code on the robot yet.
2. **Which leg linkage first?** Three options:
   - Chebyshev lambda: four links per leg, lengths that fit whole studs
     (for example crank 2, ground 4, rocker 5, coupler 10), few parts, a
     nearly straight foot path with a modest lift.
   - Klann: six links per leg, higher lift and a longer flat stride, more
     parts, and its proportions are harder to fit to whole studs.
   - Jansen (Strandbeest): eight links per leg, the smoothest foot path, but
     its ratios fit whole studs poorly and four legs would use most of the
     long beams in the kit.

   Suggestion: the lambda first. The hard part of step 2 is the machinery
   (mechanism model, tier 1, search, mapping a linkage to beams), and the
   lambda exercises all of it with the fewest parts; Klann then becomes a
   second leg type with no new machinery.
3. **Do you want to build one leg with your kit?** Suggestion: yes, one leg
   only, at the end, turning the crank by hand to compare its foot path with
   the simulated one. Tier 1 assumes rigid parts with no play, and that is
   the first place the simulation can be wrong.
4. **May I install pylinkage and leggedsnake in the cloud session for the
   spike?** Both are MIT, on PyPI, and named in prior-art.md. Suggestion:
   yes; the spike stays in `spikes/`, imports nothing from `src/`, and nothing
   imports it.

### Answers

Diego answered "Sim, todas" on 2026-12-18 to the four suggestions above:

1. **Success criterion:** as suggested. One four-leg walker from the kit,
   passing step 1's geometry; a full cycle in tier 1 with no lock and no
   collision; the centre of mass inside the feet that are down at every
   phase; foot lift of at least one stud; the search beats the defaults. No
   floor, no physics, no robot code.
2. **Leg type first:** the Chebyshev lambda. Klann comes later as a second
   leg type on the same machinery.
3. **Physical check:** yes, at the end the owner builds one leg and turns the
   crank by hand to compare the foot path with tier 1's.
4. **Spike:** yes; done, see "What the spike showed".

## Readiness gate

When the questions above are answered, the Elephant restates the hypothesis
and asks the single EGM question: "Review with Goldfishes" or "Clarify
additional constraints". As in step 1, an adversarial design critic scoped to
the contracts runs with the seven brainstorm lenses, and the synthesis goes
to `concepts_brief.md`.
