# Step 2 draft review: consolidated report

* **Date:** 2026-12-18
* **Reviewed:** [design_draft.md](design_draft.md) at commit 880ac62.
* **Reviewers (fresh, read-only):** design critic, structural, codebase
  details, implementation readiness, comprehension, zoom out, and an
  adversarial mechanism check that ran its own scripts.

## Verdict

Not ready. Two blockers in the mechanism itself, confirmed by the Elephant,
make the draft's central numbers invalid. Everything else is fixable in the
next draft.

## Blockers

1. **The default leg stands on its arc, not its straight segment.**
   (Design critic, adversarial; confirmed.) In the leg frame the foot path
   runs from y = 8.0 to 9.8. The straight segment (y = 8.0, 235° of the
   cycle) is the side nearer the pivots; the arc bulges away to 9.8. The
   ground touches the side farthest from the pivots, so a body above the
   feet stands on the arc: duty 0.05, stride 2.7. The spike only looked at
   feet and never placed the body, so it missed this. The 2.1° rock, stride
   9.33 and duty 0.65 do not describe a buildable walker.
   * Elephant's follow-up spike (`/tmp/s3`, to be folded into the repo):
     no crank-rocker with the foot on a straight coupler beam stands on a
     flat far side, whatever the spans or frame tilt. Allowing the frame
     to tilt and the foot to sit off the coupler line (an L-shaped
     coupler) finds 6 candidates with stride ≥ 4, lift ≥ 1, duty ≥ 0.4 and
     transmission ≥ 20°. The best for balance (crank 2, ground 4, rocker 3,
     coupler 4, foot 5 along and 4 across, frame tilted) rocks 3.6° to
     5.1° across ±45° of side phase with the mirrored shared-axle layout,
     but stride is 4.8 and duty 0.40, and the coupler shape is not yet
     shown to be buildable.
2. **Two legs on one crankshaft collide in the proposed layer stack.**
   (Adversarial, critic, readiness.) Each coupler sweeps across the circle
   the crank pins travel on, so the forward crank pin must cross the
   mirrored coupler's layer: overlap 0.74 stud over 49° of the cycle, for
   every arm offset and layer order on one side of the frame. The 3L pin is
   also too short for the run. Candidate fix: put the two legs on opposite
   faces of the side frame, both keyed on the axle through it.

## Major findings (to fix in the next draft)

* **HingePose cannot pose the coupler**: its pivot moves. Use a float
  planar pose (grid frame + in-plane translation + angle) with an exact
  composition formula, and list every call site that touches
  `PlacedPart.pose` (`checks.py`, `validators/geometry.py`, `mpd.py`,
  `seat.py`, `placed._Builder`). `_on_grid` only checks sockets today.
* **Crank parts**: `6632` and `32449` have axle holes at both ends, so the
  crank pin is an axle-pin (`43093`, or smooth `3749`) or an axle; only
  two `32449` exist. Moving joints should use smooth pins (`3673`). Layers
  need LDU thickness, not an index. Every joint needs a named connector.
* **Body, frame and drive are not designed**: brick, motor and 8T/40T
  positions, frame holes for each ground span, leg-plane spacing.
* **Rock depends on where the centre of mass sits fore and aft**: 0.5 stud
  ahead doubles it, 1 stud ahead reaches 8°. Make it a reported, gated
  quantity and project along gravity after tilting.
* **Two definitions of "down"** (planar leg vs rest facet), and undefined
  angle conventions (arm offset, side phase in crank or motor degrees,
  ratio sign, motor directions).
* **Byte-identical step 1 cannot hold as written**: `findings.json`
  schema_version, new null fields, and the geometry fingerprint in the mpd
  header. Say exactly which bytes stay pinned.
* **IR sensor socket**: `sensor.ir_front` mounts on `beam_face`, not the
  `front` socket.
* **Missing contracts**: `SubModel.mechanism_parts`, `Module.mechanism`
  and a `pose_moving()` entry point, a gear-ratio function, `CheckRun`
  reason and per-sub-check status, catalog entries in `data/parts.json`,
  a per-part skip for geometry tests until the collect runs.
* **Template**: no Target Files list; CUJs not Given/When/Then;
  Alternatives without Pros/Cons/Reason; Verification without
  Build/Tests/Done-when; CUJ 3 omits `--module`.
* **Scope (zoom out)**: move the collect and a hand-cranked side (two legs
  on one shaft) to the start; defer routing-by-defaults, main-trace search
  records, the prompt change and `RULES_VERSION = 2` to step 3; replace
  the masses subsystem with a fixed centre of mass and a ±1 stud band;
  drop `SIM_GAIT_MISMATCH` and keep slip as a metric.

## Nits

Missing constants (`SINGULAR_TOL_STUDS`, `MAX_SLIP_STUDS_PER_DEG`,
`MIN_LIFT_STUDS`), a ±30° column in the rock table, `contacts` should be
`allowed_contacts`, "tier 0" undefined, 1° vs 5° sampling for `sim`,
search-space bounds vs the link table, branch is not a free variable once
gravity is fixed, search size (~100k candidates) vs a 120 s pure-Python
budget, torque estimate ignores friction, header and heading style.
