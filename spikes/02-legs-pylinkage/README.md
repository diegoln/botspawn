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

## Correction: the closed-form leg stood on its arc (2026-12-18)

The draft review found that the "Closed form" numbers above are for a leg
upside down. With the body above the leg, the lowest part of the foot path
is the arc, not the flat segment: duty 0.047, stride 2.67. The 2.1° rock,
the 9.33 stride and the 0.65 duty in that section are void. The scripts in
`review/` show that no straight-coupler crank-rocker stands on its flat
segment at any frame tilt.

## Adjusted lambda on a stud lattice (2026-12-18)

`lattice/` replaces the closed-form leg. Run each script with numpy only,
in this order: `lattice.py`, `lattice2.py` (writes the candidate pickles),
then `rock2.py`, `pick.py`, `coupler.py`.

- Crank pivot at (0, 0); the rocker pivot at an integer lattice point
  (dx, dy) in the leg plane, world y up, so both pivots are frame holes.
- The foot is a point off the coupler line, B + a·u + b·n, at the corner of
  an L-shaped coupler. Every hole of that coupler must stay at or above the
  foot's stance height at every angle (`lattice2.py`).
- Gates: duty ≥ 0.4 within a 0.1-stud band, stride ≥ 4, lift ≥ 1,
  transmission angle ≥ 20°, the lowest pivot or knee ≥ 3 studs above the
  contact.
- Walker: the front leg on the outer face of the side frame, a mirrored
  back leg on the same crankshaft on the inner face, the two sides 180°
  apart. Rest is the lower-facet tilt with the centre of mass inside.

Results:

1. 9 legs pass `lattice2.py`. All have the rocker pivot above and behind the
   crank (dx −3 to −5, dy 6 to 8).
2. **Crank-arm offset 0** (the back leg's crank arm in line with the
   front's) gives the least rock, about 5.5°, and it barely moves with side
   phase (±30°) or the centre of mass (±1 stud fore and aft). Offsets 90,
   180 and 270 rock 9 to 30°.
3. **Default leg**: crank 2, rocker pivot (−4, 8), rocker 10, coupler B to
   C 4, foot at a = 5, b = 3. Stride 4.27, duty 0.51, lift 1.25, minimum
   transmission angle 32°, rock 5.5° (4.8° at track 18/10, 6.5° at 14/6).
   The front and the mirrored back leg both move backwards while down
   (+0.029 stud per degree), so they walk the same way.
4. **Default parts**, all from the kit: crank 6632 (3-hole thin, axle holes),
   rocker 32525 (11 holes, span 10, no spare hole), coupler a 32524 (7
   holes, holes −1 to 5 along B to C) with a 32140 L 2×4 stacked on its
   last two holes, its 4-hole arm carrying the foot. The lowest other hole
   of that compound stays 0.88 stud above the foot's stance height
   (`coupler.py`).
5. Alternatives: (2, −4, 8, 9, 4, a 4, b 4) has a 47° transmission angle and
   5.4° rock, but needs a rocker with a spare hole; (2, −4, 8, 10, 4, a 5,
   b 4) lifts 1.87 but rocks 8.5 to 8.9°, over the 8° limit.

Not shown: layers and connectors in LDU, collisions between the overhanging
holes and the crank, the drive gears, and the body. Those are for the
design and tier 1.
