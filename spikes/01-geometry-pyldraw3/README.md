# Spike: pyldraw3 for step 1 (geometry)

Throwaway code. Nothing in `src/` imports it, and it is not tested. It exists
so that the step-1 design ([docs/design/01-geometry/](../../docs/design/01-geometry/))
rests on something we ran, not only on pyldraw3's documentation.

## What was run

Environment: Python 3.11, `pip install pyldraw3==1.7.0` in a virtualenv, the
LDCad shadow library (CC BY-SA 4.0) cloned from its GitHub home.

The official LDraw part library could **not** be downloaded in the cloud
session that ran this spike: `ldraw download` fails because the network policy
there does not allow `library.ldraw.org`. So the scripts ran against a stub
library (a `parts.lst` and part files holding only a bounding line) plus the
shadow library. Results that depend on the real part files are marked below.

| Script | What it does |
|---|---|
| `coverage.py` | Lists which parts of `data/parts.json` have a shadow-library file. |
| `probe.py` | Prints the connectors pyldraw3 reports for a beam, a pin and an axle, and its coverage flag. |
| `model.py` | Places a 7-hole beam and a pin 10 studs apart, asks pyldraw3 for snap candidates and contact gaps. |

Run, from this folder:

```sh
python -I coverage.py ../../data/parts.json <shadow-library>
python -I probe.py <ldraw-library> <shadow-library>
python -I model.py <ldraw-library> <shadow-library>
```

## What it showed

1. **The API covers step 1.** `Parts.connections(code)` gives typed connectors
   (pin, pin hole, axle, axle hole) with position, axis and role.
   `inspect_model` gives contacts, connection graphs (confirmed and
   optimistic), gaps between nearby connectors and `snap_candidates`, which
   returns the transform that seats a part on another and the residual error.
   `set_connection_overrides(code, features)` lets us add connectors that the
   data lacks. `bill_of_materials` and the instruction builder are there for
   later steps.
2. **Snapping works on the beam-and-pin case.** With the pin placed 200 LDU
   away, pyldraw3 found the pin-to-hole candidate (residual 140 LDU) and its
   transform moved the pin onto the hole. Contact gaps reported the two
   near misses.
3. **The coverage flag is not enough.** With only shadow data, the 7-hole beam
   32524 reports one pin hole (the shadow file defines one; the other six
   come from primitives in the official part file), yet the coverage flag
   still says "complete". Tests must assert the expected connector count per
   part, and the official part files are required.
4. **29 of our 49 catalog parts have shadow data.** Missing: every EV3
   assembly (brick 95646c01, motors 95658 and 99455c01, sensors 95648c01,
   95650c01, 95652c01, 95654, 99380c01), the cables, wheels 56145c02 and
   56908c01, and 32039, 32123b, 32270, 3647, 3648, 3713, 4716. Some EV3
   sub-parts (motor hubs and backs, sensor backs, brick shell) do have shadow
   files, so part of the EV3 data can be assembled from them; the rest is our
   override table.

## What it did not show

- A placed two-wheel drive base. That needs the official part files, for the
  hole connectors and for the bounding boxes the collision check uses.
- Whether pyldraw3's name-based connector inference (from primitive file
  names) finds every hole on our beams. Same reason.

Both are the first thing to run where `ldraw download` works, for example on
a laptop: `ldraw download --yes`, then the three scripts above against the
downloaded library, then a hand-placed `drivebase.2wd` model.
