# Step 2: review of design draft 2

*   **Draft reviewed:** commit 8959f3d.
*   **Reviewers:** four Goldfish, fresh and read-only: design critic,
    codebase details, implementation readiness with structure, zoom-out.
*   **Result:** the leg is confirmed; one blocker in balance and several
    contract and code mismatches. All fixed in draft 3, except two choices
    left to the owner (draft 3, Open Questions 5 and 6).

## Verified correct (design critic, independent calculation)

*   The default leg in the leg frame: stride 4.27 (4.31 at 0.25°), lift
    1.25, planar duty 0.51, minimum transmission angle 32.1°, foot path
    from 5.02 to 3.76 below the crank axle, stance 1.75 to 6.02 ahead.
*   Forward walking is decreasing θ; the mirrored back leg has the same
    sign.
*   The foot formula and the `32140` placement for a = 5, b = 3; the other
    coupler holes stay 0.88 stud above the foot.
*   Clearances: transfer axle at (0, 4) 0.59 (0.35 after its radius);
    pivot to coupler holes ≥ 6.35; crank sweep 2.5; nothing above y = 8.5;
    24T/40T centre distance 4.
*   Every kit count in the draft matches the inventory (codebase details).

## Findings and resolutions

| # | Severity | Finding | Resolution in draft 3 |
|---|---|---|---|
| 1 | Blocker | The walker tips when the centre of mass sits 0.75 to 1 stud forward at height 8; the rock table's centre-of-mass column came from a ground-level projection | Re-run by normal projection: safe from 0.5 forward to 1.25 behind (W 18). Target 0.4 behind, band ±0.75, checked at both edges; coarse estimate from brick and motors |
| 2 | Serious | Vertical-projection rest gives false tips | Rest on the least-tilted stable facet (normal projection); tip only when no feet-only facet is stable |
| 3 | Serious | Frame not buildable: both T-beams claim the same holes; cross beams cannot pin into lateral holes | Through 7L axles with bushes for the T-beams; frame-to-frame members, motor mounts and W designed in stage 1 (Open Question 2) |
| 4 | Serious | CUJ 2's hint cannot come out of the ±1, ±2 rule (rocker 4's nearest pass is 7) | `nearest_passing` over the field's whole range; CUJ 2 uses rocker 6 |
| 5 | Serious | Track table rows not buildable (outer − inner is always 16) | Table by W with buildable tracks: 4.5°, 3.7°, 3.2° |
| 6 | Serious | Search space understated (388,080, not 120,000) and too slow for pure Python; order unspecified | Offset and branch fixed: 97,020 templates over 2,695 four-bars solved once; ring order from the start; stage 0 timing |
| 7 | Serious | Owner's "search beats the defaults" reworded silently | Put to the owner (Open Question 5) |
| 8 | Serious | Physical risks checked last | Hand-cranked side proposed as a required gate before stage 4 (Open Question 6) |
| 9 | Serious | Four-bar-only machinery breaks the promise that Klann needs no new machinery | Dyad-chain linkage model; four-bar is one dyad |
| 10 | Serious | Fragment shape departs from architecture.md silently | Departure 6, with a step-4 adapter |
| 11 | Serious | Search in the wrong package with a module-bound signature | Generic `loop/search.py`; the module supplies `search_space()` |
| 12 | Blocker | Module frame contradicts step 1 (LDraw axes, −Y up, −Z front) | Module frame stays step 1's; the leg plane maps into it |
| 13 | Blocker | `geometry/gears.py` does not exist; `gear_ratio` needs teeth and axle joints | Create the file; ratio from meshes, `GearInfo.teeth` and axle joints |
| 14 | Blocker | Crank plane at 45 LDU breaks the stated grid rule | No grid rule on part planes, as in step 1 |
| 15 | Serious | `findings.json` bytes and exact-dict tests break with new fields; `CheckRun` is built in `validators/base.py` | New fields left out at defaults; `sub` only on tier 1's `CheckRun`; tests and file listed |
| 16 | Serious | `PlanarPose @ Pose` (connector on a planar part) undefined | `FloatFrame`, both compose directions |
| 17 | Serious | Call-site table missed box, gears, stance, builder and mpd sites | Table extended with line numbers |
| 18 | Serious | Catalog list wrong; 24T named `3648` vs `3648b` | Corrected list; stage 2 settles the name |
| 19 | Serious | Back-leg reflection is not a proper rotation; θ mapping undefined | Plane rotated 180° about vertical; θ_plane = 180° − θ |
| 20 | Serious | Metrics, branch sign and thresholds undefined | Defined in Terms; branch default −1; thresholds named |
| 21 | Serious | (k, a, b) to parts unspecified | `links.py` rules, unbuildable combinations rejected |
| 22 | Serious | `tune` interface incomplete | `SearchSpace`, `Gate`, objective, keep, budget, records defined |
| 23 | Serious | Codes without trigger or test | `SIM_BRANCH_FLIP` trigger defined; a fixture per code |
| 24 | Serious | Cloud-run claim contradicts tier 1 | Collision and clearance report `skipped` without parts |
| 25 | Minor | 60483 unfit as crank | Dropped; crank span fixed at 2 |
| 26 | Minor | Torque and slip have no consumer | Deferred to step 4 |
| 27 | Minor | Collision per side phase is wasted work | Collision per crankshaft over θ; side phase only in rest |
| 28 | Minor | Three ways to place moving parts | `place_at` dropped |
| 29 | Minor | Constants in the wrong module; collision threshold, retention parts, marker registration, spec hash, header test | Fixed |
| 30 | Minor | Template structure; package contract READMEs; verification gaps | Headings fixed; READMEs in stage 9; items 9 and 10 added |
