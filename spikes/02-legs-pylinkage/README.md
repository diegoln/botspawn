# Spike: a lambda leg in pylinkage

Throwaway, for the step 2 brainstorm ([intake](../../docs/design/02-legs/brainstorm_intake.md)).
It imports nothing from `src/`, and nothing imports it. Run on 2026-12-18 in a
cloud session, in a virtual environment with `pylinkage==1.3.0` and
`leggedsnake==0.6.1` (Python 3, numpy 2.5.5, scipy 1.18.1, pymunk 7.4.0).

```
pip install pylinkage==1.3.0
python lambda_leg.py
```

## What it showed

1. **A whole-stud lambda works.** Crank 2, ground 4, rocker 5, coupler 5 with
   the foot 5 studs further along the coupler solves at every 5° step. The
   foot's flat segment is about 8.6 studs long and flat to within 0.02 stud;
   the foot lifts 1.8 studs (about 14 mm) on the return; it spends about 70%
   of the cycle on the flat segment.
2. **A real lock raises.** When the knee cannot close (for example crank 2,
   ground 4, rocker 2, coupler 2), `RRRDyad.reload` raises `UnbuildableError`
   naming the joint. That maps directly to `SIM_LINKAGE_LOCK`.
3. **A singular position does not raise.** With crank 4 and ground 4, at one
   angle the crank pin lands on the rocker pivot; the knee's two circles
   coincide and the solver returns a point that breaks both link lengths by
   5 studs, silently. Tier 1 must re-check every link length at every sample
   and report a violation, not trust the solver.
4. **Branch choice is by hysteresis.** The solver starts each sample from the
   previous knee position, so a leg stays on one assembly branch. The first
   sample's branch comes from the initial guess, so `mechanism()` must give
   the starting knee position from `place()`.
5. **It is fast enough for the search.** One full cycle (72 samples) takes
   about 0.5 ms; an 81-candidate grid around the default ran in 33 ms
   (71 complete, 10 lock). A search over thousands of whole-stud candidates
   takes seconds, so a plain grid is enough before any optimiser.
6. **leggedsnake is not needed for tier 1.** Its gait and stability helpers
   (`analyze_gait`, `compute_tip_over_margin`) take planar foot loci and a
   planar support polygon. Our walker has legs on two sides, so the support
   polygon and the centre of mass are 3D; that is a few lines of our own code
   on top of pylinkage's solved positions. leggedsnake's walkers and its
   pymunk physics overlap with MuJoCo (step 4).

## What it did not show

- The leg as real beams: hole positions, beam thickness offsets, and the
  planes the links sit in. That is `place()`'s job in the design.
- A score worth searching. The grid's "best" (longest stride with lift of at
  least one stud) has the foot down only 17% of the cycle, so stride alone
  is the wrong target; duty factor and the flatness of the ground segment
  have to be in the score.

## Closed form, for the draft design (2026-12-18)

`closed_form.py` solves the same leg in closed form (numpy only, run with
`python closed_form.py`) and adds a quasi-static walker: the body rests on
the lower convex hull of the four contact points, and the tilt of that
facet is the rock.

1. **Default leg** (crank 2, ground 4, rocker 5, coupler 5, foot 5): stride
   9.33 studs, lift 1.80, duty 0.65 within a 0.1-stud band, minimum
   transmission angle 23.1°. (The earlier "about 70 % and 8.6 studs" used a
   wider band.)
2. **Crank sweep** (ground 4, rocker 5, coupler 5): cranks 1 to 3 are
   crank-rockers (transmission 34.9°, 23.1°, 11.5°); 4 is singular; 5 and 6
   close but as drag links; 7 and up lock.
3. **Same-facing legs** two per side rock 12 to 20° whatever the spacing or
   side phase, and tip at some spacings with side phase 0.
4. **A mirrored back leg on the same crankshaft** walks the same way as the
   front leg (both −0.045 stud per degree while down), so no gears are
   needed between front and back. With the second crank arm turned 270° and
   the sides 180° apart, the rock is at most 2.1°; it stays at or below 8.0°
   for side phases within ±45°. With the arms in line (0°) it is 16.1°.
5. The 5-stud rocker is buildable: two holes 5 apart on a 7-hole beam,
   with the spare hole overhanging.
