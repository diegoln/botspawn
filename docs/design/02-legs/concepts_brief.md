# Step 2, legs and kinematic simulation: concepts brief

* **Author:** Elephant (Claude), for Diego
* **Date:** 2026-12-18
* **EGM phase:** Brainstorm, step 4 (hand-off gate). Waiting for the owner.
* **Input:** [brainstorm_intake.md](brainstorm_intake.md) (context, spike,
  anchored working hypothesis, the owner's four answers).

## Reviewer status

Every reviewer ran as a fresh general-purpose subagent with no conversation
history. Each read its persona file from EGM at commit `41e31c5`, was told to
be read-only, and was pointed at the intake and the files it links. This is
the same route as step 1 (see
[../README.md](../README.md#where-we-adapt-egm-and-why)).

| Reviewer | Persona | Mode | Status | Findings (B / M / N) |
|---|---|---|---|---|
| Adversarial contracts critic | design_critic, scoped to Contracts and Test plan | Review | completed | 3 / 7 / 4 |
| Design critic | design_critic | Brainstorm | completed | 2 / 8 / 4 |
| Structural | structural | Brainstorm | completed | 2 / 8 / 4 |
| Codebase details | codebase_details | Brainstorm | completed | 2 / 10 / 4 |
| Implementation readiness | implementation_readiness | Brainstorm | completed | 2 / 6 / 2 |
| Comprehension (UX) | comprehension | Brainstorm | completed | 2 / 7 / 4 |
| Zoom out | zoom_out | Brainstorm | completed | 2 / 5 / 5 |
| Inventive catalyst | inventive_catalyst | Brainstorm | completed | 2 / 3 / 2 |

Two blockers were found by all eight reviewers independently. Where several
reviewers found the same thing, the brief says how many.

## Overview

The goal held up: one root module that walks on four crank legs, built only
from the owner's kit, checked by a fast kinematic simulation, with a search
that tunes the leg's whole-stud lengths. What did not hold up is the physics
and plumbing under it. The review converged on seven changes:

1. **Leg links need angled poses.** (8 of 8.) A closed lambda always has a
   link that is not axis-aligned, and step 1's `Pose` only has the 24
   axis-aligned rotations. `place()` cannot write the leg at all today.
2. **The stability criterion cannot pass with point feet.** (8 of 8.) Two
   feet down form a line, not a polygon. This changes the owner's success
   criterion, so it is decision 1 below.
3. **The drive train between front and back legs must be designed now.**
   (6 of 8.) One motor per side cannot turn two cranks at different
   fore-aft positions without gears, and gear direction decides whether the
   back leg walks forward or backward.
4. **The default lengths are not buildable from the kit.** (codebase details,
   checked against the inventory.) The rocker of 5 studs needs a 6-hole
   beam, and the kit has none.
5. **One closed-form solver, shared by `place()` and tier 1.** (adversarial,
   structural, zoom out.) Two solvers can pick different branches; a branch
   flip keeps every link length and passes the planned check silently.
6. **The search gets hard gates and one objective, its own trace stream,
   and no gear ratio.** (7 of 8 on at least one part.)
7. **Cut scope that has no caller in step 2.** (zoom out, structural,
   codebase details, inventive catalyst.) Stopping on stagnation and
   repetition, and the full loop-engine extraction, wait for step 3.

## Analysis

### 1. Angled poses (blocker, all reviewers)

* `geometry/pose.py` allows integer half-LDU positions and 24 rotations, and
  `_axis_rotation` raises for any other angle. For crank 2, ground 4,
  rocker 5, coupler 5, the knee at crank angle 0 sits at (3, 4.899) studs.
  The friendliest crank angle still puts the coupler at 36.9°.
* `GEOM_COLLISION` uses world axis-aligned boxes (`checks.py`
  `_world_box`). A rotated 11-hole beam gets a box that covers most of the
  leg, so the check would flood with false collisions.
* 01-geometry.md already deferred "float poses for legs" to this step, but
  the intake's Scope left it out.

**Converged change.** Add a planar-hinge pose: an axis-aligned base pose
plus one float angle about the leg plane's normal. Only parts inside a
mechanism body may use it. Collision for those parts uses oriented boxes,
and one collision primitive in `geometry/` serves both `GEOM_COLLISION` and
tier 1. The integer pose stays the default, and step 1's reference outputs
(`model.mpd`, `bom.json`, `findings.json`) must stay byte-identical. Joint
equality uses `POSE_TOLERANCE_LDU`, not exact equality.

The alternative (zoom out, adversarial): keep moving links out of geometry
checks altogether and let tier 1 own them in 2D. It is smaller, but the
LDraw file then shows links that no geometry check ever saw, and the owner's
"opens and looks right" test relies on that file. **Default: the
planar-hinge pose.**

### 2. Stability with point feet (blocker, all reviewers; decision 1)

* Front and back legs on a side are 180° apart. With both sides in phase,
  the number of feet down is only ever 4 or 2, never 3.
* Two point feet form a line segment, so "centre of mass inside the feet
  that are down, with a positive margin" fails by construction. Test 4 asks
  for exactly that.
* Always having three feet down needs a duty factor of at least 0.75 and a
  quarter-cycle offset between sides. The adversarial critic measured the
  default lambda at 0.58 (0.02-stud "down" band) to 0.71 (0.25-stud band).
* "In phase" also contradicts designer.md and simulator.md, which expect
  diagonal pairs (front-left with back-right).
* The phase between sides is not mechanical. Two independent motors hold no
  relative phase; the program must hold it (a step-4 assumption).
* "Feet that are down" has no definition without a floor. A rigid body on
  four feet at different heights tilts until it rests on three.

**Converged change, whatever the owner picks.**

* The side phase is an explicit walker parameter with a stated default.
* At each sample the body rests quasi-statically on the lower convex hull
  of its low points (feet and body), the facet that gravity through the
  centre of mass selects. Tier 1 records which feet touch, the body's tilt,
  any belly contact, and tilt jumps between samples. This reuses
  `GEOM_STANCE`'s plane maths.
* Each foot has a contact point defined from the real part (the beam end's
  underside, not the hole centre), and optionally a contact patch.
* A slip metric (spread of velocities among feet that are down) joins the
  metrics, because a ground-free simulation never sees feet dragging.

Which criterion counts as "walks" is the owner's call; see decision 1.

### 3. Drive train (major, 6 of 8)

* The front and back cranks of a side sit at different fore-aft positions,
  so they need two axles. A connecting rod gives 0° phase, not 180°.
* Two meshed 40-tooth gears turn opposite ways, so the back leg would walk
  backwards. An 8-tooth gear on the motor between two 40-tooth crank gears
  turns both cranks the same way at 5:1. That uses all four 40-tooth gears
  in the kit (`3649` ×4; 8-tooth `10928` ×6), one train per side.
* The `drives` contract (one motor to one crank, with a ratio) cannot say
  any of this.

**Converged change.** A drive maps one motor to a list of (crank joint,
signed ratio, phase offset). The sign and ratio are derived from the
declared gear meshes, the way `GEOM_GEAR_MESH` already reads them, never
typed twice. `place()` builds the gear train. A test checks that front and
back foot paths run in the same direction. The leg spacing must clear the
stride (about 8.6 studs) and match the 40-tooth spacing.

### 4. Kit and geometry data (major)

* A straight beam with n holes spans n−1 studs, and the kit's straight
  beams all have odd hole counts (3 to 15), so they give only even spans.
  Odd spans come only from 1×2 beams (`43857` ×3, `60483` ×10,
  `41677` ×3), the thin 1×4 (`32449` ×2), the 2×4 L-beam's arms (`32140`
  ×18) and the 3×5 L-beam's arms (`32526` ×12). A 5-stud rocker has no
  single beam.
* The crank must grip an axle; the 3-hole beam `32523` has round holes
  only. `6632` (thin, 3 holes, axle ends, span 2, ×10) fits the default
  crank.
* `data/geometry/table.json` has 20 parts. Beams, L-beams, gears 40/24/8,
  most axles and the medium motor have no geometry yet. Adding them needs
  an owner-run collect on the Mac mini, which changes the table
  fingerprint and every `model.mpd` header.

**Converged change.** A link-to-part table (span, hole kinds, layer
thickness, kit count) limits the search to spans the kit can build, or to
declared composite links. The spike defaults are redone against it. The
collect run is a named rollout step that blocks the geometry tests
(heads-up below).

### 5. One solver, branch and layer safety (major)

* If `mechanism()` reads joints from `place()`'s holes, test 3 ("joints
  equal holes") is true by construction even when both are wrong.
* `place()` must solve the four-bar anyway to pose the beams, so pylinkage
  would be a second solver, and the two can pick different branches.
* Re-checking link lengths catches a singular position but not a branch
  flip, because both branches keep every length.
* Within one leg, the coupler passes exactly over the crank axle and comes
  within about 2 studs of the rocker pivot. Links can cross only in
  different layers, and the planned check skips pairs inside one leg.
* Right-side legs are mirror images; a proper rotation cannot mirror.
* The adversarial critic's table for ground 4, rocker 5, coupler 5: crank 3
  completes (minimum transmission angle 11.5°), crank 4 is singular,
  cranks 5 and 6 complete as a drag link (the knee spins round), crank 7
  and up locks. So test 5's "crank too long" case must use 7 or more.

**Converged change.**

* One closed-form `four_bar(θ, lengths, branch)` in `model/`, with the
  branch as an explicit template field. `place()` and tier 1 both use it.
  pylinkage becomes a test oracle in a dev extra, not a runtime
  dependency.
* Before sampling, a closed-form Grashof check classifies the linkage and
  rejects anything but a crank-rocker, with exact bounds in the hint.
* At every sample: the sign of the knee triangle (a flip is a finding), a
  minimum transmission angle (for example 30°, which also predicts real
  jamming), and named tolerances.
* The leg template declares a layer per link and a handedness. Collision
  covers non-adjacent links within a leg and pins that pass through
  layers.
* Test 3 becomes: hole-to-hole distances of the placed parts equal the
  template lengths at several crank angles, and tier 1 at θ₀ reproduces
  `place()`'s knee.
* Test 1's oracle is the closed form, with numbers stated up front, not a
  shape taken from the same solver.

### 6. Search, score and trace (major, 7 of 8 on at least one part)

* **Gear ratio.** Tier 1 has no forces, so the ratio only scales cycle
  time and the search would always pick the fastest, most likely to stall.
  It leaves the search and is fixed by a tier-0 torque estimate (extending
  `check_torque`, which today only covers drive bases and arms).
* **Score.** Six hand-picked weights against a target nobody supplies,
  judged against hand-picked defaults, improves by construction. Instead:
  hard gates (no lock, no collision, lift ≥ 1 stud, duty and stability per
  decision 1, transmission angle) and one objective among feasible
  candidates (stride, with flatness as tie-break). Test 6 plants a target
  whose optimum is known and asserts the winner passes every check.
* **Atlas** (inventive catalyst). The whole-stud space is small, so the
  feasible set can be computed once per kit and rules version and reused
  as step 3's priors.
* **Cost.** The spike timed only the planar solve. Order the checks
  cheapest first: closed-form planar checks, then tier 1, then geometry on
  the shortlist. The search runs its checks in collect-all mode, so
  near-miss metrics are kept. State a time budget.
* **Trace and lessons.** Thousands of deliberate `SIM_LINKAGE_LOCK`
  candidates would swamp `Lessons` and leak into the step-3 LLM prompt.
  Candidates go to a separate `search.jsonl`; the main trace gets one
  summary line per search; `Lessons` ignores search records.

### 7. Scope cuts and moves (major)

* **Engine extraction and stopping rules.** The grid ends when it runs out,
  so stagnation adds nothing, and repetition escalates between proposers
  that step 2 does not have. `tune.py` receives an ordered list of checks
  from `pipeline`/`cli` (it must not import `sim/`, per architecture.md's
  layering). The engine extraction, the stagnation and repetition rules,
  and the `ResolvedSpec` move promised in 01-geometry.md go to step 3 and
  are recorded as departures.
* **Masses.** Brick, motors, and one mass per stud of beam are enough for a
  centre of mass at this accuracy. Modules already carry `mass_g`; one
  source, derived from placement.
* **`mechanism.json`.** Written as a run output carrying the spec hash,
  geometry fingerprint and `RULES_VERSION`. No promise of a stable
  schema until MuJoCo consumes it in step 4.

### Smaller agreed changes

* **Findings shape.** Optional `tier`, `Location.phase_deg`, joint ids, and
  a `param` field naming the parameter to change (tests assert on it, not
  on hint text). `findings.json` goes to schema version 2; a test checks
  that a step-2 line still loads its step-1 fields.
* **Routing.** "A fault inside the module's own defaults" becomes code: run
  the defaults once; a finding that reproduces there goes to
  `module_author`, otherwise `designer`. This also fixes `GEOM_COLLISION`
  inside one walker, which step 1 would always send to the module author.
* **Root is no longer always a drive base.** The `ROOT_COUNT` hint and
  `render_prompt` say "drivebase.*"; `_check_stance` passes silently for a
  robot with no wheels. The walker declares which sockets it provides, a
  sensor test mounts on it, and each geometry sub-check can report "not
  applicable".
* **Output for the owner's hand-built leg.** Tier 1 writes `tier1.json`
  and a 1:1 foot-path SVG in studs, so the printed path can be laid next to
  the real leg.
* **CLI.** `botspawn sim` and `botspawn tune` entries.
* **Units.** One name per link (`*_span_studs`), the span-to-holes rule
  stated once, 1 stud = 40 half-LDU.
* **Spike honesty.** The script never computed flatness or re-checked
  lengths, and the intake mixed two "down" bands. The figures are redone
  with the closed form and one named band.
* **Docs to update in this step.** designer.md's worked example
  (`crank_radius_studs: 1.5`, `leg_length_studs`, `diagonal_pairs`),
  simulator.md's `sim/mechanism.py` sketch, and the leggedsnake mentions in
  prior-art.md and architecture.md. Cable stretch is out of tier 1 because
  the motors are fixed to the body; say so.

### Where reviewers disagreed

* **Pose route.** Six want the planar-hinge pose in geometry; zoom out and
  the adversarial critic also offered keeping links out of geometry. The
  brief takes the pose, for the reason in section 1.
* **How much engine to extract.** Structural wants the check registry now
  and the rest later; zoom out wants nothing extracted. The brief takes the
  middle: an ordered list of checks injected into `tune`, no registry
  class yet.
* **`mechanism.json` versioning.** Zoom out says no version yet;
  implementation readiness wants provenance. The brief keeps provenance and
  makes no stability promise.

## Decisions for the owner

1. **What counts as stable.** Recommended: **allow a controlled rock.** Diagonal
   pairs (side phase 180°), feet with a real contact point, and the body
   rests on its lowest feet at each sample. Success becomes: tilt never
   above a stated angle (for example 8°), the body never touches the
   ground, and the margin is reported. The alternatives:
   * **Always three feet down.** Needs duty ≥ 0.75, which the lambda does
     not reach; it means a different leg or six legs, and a bigger step.
   * **Only measure.** Tier 1 reports the margin and decides nothing; real
     balance waits for MuJoCo in step 4.
2. **Defer the loop-engine extraction and the stagnation and repetition
   stops to step 3.** Recommended: yes, because nothing in step 2 calls
   them.

**Heads-up, not a decision now.** The leg needs parts that have no geometry
yet (beams, L-beams, gears 40/24/8, axles, the medium motor). Before the
geometry tests can run, the collect has to run again on the Mac mini, as it
did for step 1. The design will list the exact parts.

Everything else in the Analysis is the Elephant's default for the draft
design, and the owner can change any of it at the design review.

## Addendum (2026-12-18, after the owner's answers)

* **Owner's decisions.** Balance is a controlled rock (rest on the lowest
  feet, tilt limited, about 8°, body off the ground). The loop-engine
  extraction and the stagnation and repetition stops move to step 3.
* **Correction: the 5-stud rocker is buildable.** A straight beam with more
  holes than the span uses two holes the span apart and lets the rest
  overhang, so a 7-hole beam gives a rocker of 5. The Analysis above was
  wrong on this.
* **Drive superseded.** The closed-form spike found that a mirrored back
  leg on the same crankshaft as the front leg walks the same way, so the
  40-8-40 gear train between front and back is not needed. With the arms
  270° apart and the sides 180° apart the default leg rocks at most 2.1°
  (spike README, item 4). The 40-8-40 train becomes the fallback. See
  [design_draft.md](design_draft.md).
* **Superseded again (draft 2).** The 2.1° rock above was measured on a
  lambda that stands on its arc, so it is void (spike README,
  "Correction"). The owner chose an adjusted lambda ("Lambda ajustada"):
  the leg is tilted, the foot sits on an L-shaped coupler, and the front
  and back legs of one crankshaft sit on opposite faces of the side frame
  with the crank arms at 0°. The default rocks 3.9° to 5.7° (spike README,
  "Adjusted lambda on a stud lattice"). See draft 2 in
  [design_draft.md](design_draft.md).
