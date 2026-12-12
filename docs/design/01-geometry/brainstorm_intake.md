# Step 1, geometry: brainstorm intake

* **Author:** Elephant (Claude), for Diego
* **Date:** 2026-12-03
* **EGM phase:** Brainstorm, step 4 (hand-off gate). The lenses ran on this
  file; their synthesis is [concepts_brief.md](concepts_brief.md).

This file is our addition to EGM (see [../README.md](../README.md#where-we-adapt-egm-and-why)):
it holds the context, the spike results, the anchored working hypothesis and
the open questions, so the owner can answer them by voice or in writing.
Once the owner confirms "Review with Goldfishes", the seven brainstorm lenses
read this file and the files it links, and EGM writes `concepts_brief.md` next
to it.

## Context the hypothesis rests on

- [architecture.md](../../architecture.md) sets the shared contracts: the LLM
  composes modules and parameters, code places parts; one `ResolvedDesign` is
  the source of truth; every check reports in one finding shape; artifacts are
  versioned files; only `geometry/` imports pyldraw3. It leaves the geometry
  contracts (poses, units, sockets, placed parts) to this step.
- The owner's core principle (Dec 3): the system is a self-learning loop. It
  tries a design, checks or simulates it, sees where it fails, records the
  feedback and tries again. Today's loop is `run_design_loop`: proposer →
  resolve + validate → findings back to the proposer, every attempt logged to
  `.botspawn/trace.jsonl`, and the most frequent `(code, hint)` pairs fed to the
  next run as `Lessons`. Step 1's checks must be part of that loop, not a side
  tool.
- [prior-art.md](../../prior-art.md): pyldraw3 (GPL-3.0) is the placement and
  connection layer, chosen by the owner for technical robustness. Step 1 wraps
  it, adds EV3 connector overrides and gear rules, and loads the real 31313
  inventory from Rebrickable's public data.
- [designer.md](../../designer.md#modules-extended): sockets are named and carry
  grid poses; a module gains `place(params)`; `GEOM_COLLISION`,
  `GEOM_SOCKET_OFF_GRID` and `GEOM_CABLE_REACH` are already named.

## What the spike showed

Details and scripts: [spikes/01-geometry-pyldraw3/](../../../spikes/01-geometry-pyldraw3/).

1. pyldraw3 1.7.0 has what step 1 needs: typed connectors per part, connector
   overrides, contact and connection graphs, gaps between near connectors,
   snap candidates with the transform that seats a part, a bill of materials
   and an instruction builder for later.
2. Snapping a pin onto a 7-hole beam worked: pyldraw3 found the pin-to-hole
   candidate and the transform that seats it.
3. pyldraw3's coverage flag said "complete" for a beam that showed one of its
   seven holes (only the shadow data was loaded). So tests must assert the
   expected connector count per part, and the official LDraw part files are a
   hard requirement.
4. 29 of our 49 catalog parts have LDCad shadow data. None of the EV3
   electronics (brick, motors, sensors, cables) do, nor wheels 56145c02 and
   56908c01; our override table has to cover them.
5. Not shown, because the cloud session cannot download the official LDraw
   library (its host is blocked there): a placed two-wheel drive base, and
   whether connector inference finds every hole on our beams.
6. Found while reading the code, not by the spike: `check_gears` requires
   gears to sit `(t1 + t2) / 32` studs apart. LEGO Technic gears mesh at
   `(t1 + t2) / 16` studs (two 24-tooth gears sit 3 studs apart; an 8-tooth and
   a 24-tooth sit 2 studs apart), so the check accepts distances that are half
   the real ones. Placement would show this at once; the fix belongs in step 1.

## Anchored working hypothesis

Step 1 makes one module, `drivebase.2wd`, produce a placed LDraw sub-model
built from real part geometry, and adds geometry checks that run inside the
existing design loop, so their findings reach the trace and `Lessons` in the
shared finding format. Success is measured on a single generation, as the
owner set it (see Answers): the code writes the drive base as a `model.mpd`
that opens in an LDraw viewer and looks right, every part is in the real
31313 inventory, the validator approves it, and when the model is broken on
purpose (a missing pin, two overlapping parts, a gear at the wrong distance)
the validator rejects it and names the part and place. Iterating on designs
(propose, check, fix) comes with the designer in step 3; step 1 only makes
sure its findings are already in the shape that loop learns from.

### Geometry contracts proposed

These are proposals for the Goldfish to attack, not decisions. The owner
approves them in the draft.

- **Units.** Inside `geometry/` and in every placed artifact, LDraw units
  (LDU): 1 stud = 20 LDU = 8 mm, 1 plate = 8 LDU. Module parameters the LLM
  sees stay in studs and millimetres, as today. `core/units.py` converts. The
  Technic half-stud grid is then whole multiples of 10 LDU.
- **Frame.** LDraw's own axes, unchanged (−Y is up), so pyldraw3, LDraw files
  and our types agree. The simulator converts to its own frame when it is
  written (step 4).
- **Pose.** A position (x, y, z in LDU) and a 3×3 rotation matrix, composable
  and invertible. A part may have any rotation; a socket or mount must use one
  of the 24 axis-aligned rotations and a position on the 10 LDU grid,
  otherwise `GEOM_SOCKET_OFF_GRID`.
- **PlacedPart.** A module-local id (`beam_left`), LDraw part id, colour and
  pose. Instance prefixes (`drive/beam_left`) are added at assembly.
- **Socket.** Today's name, kind and load class, plus a pose in the module
  frame and the connector it offers (a row of pin holes, an axle, a beam face).
- **Mount.** Each attachable module declares the pose of its mount frame.
  Attaching module B to socket S of module A places B at
  `A.pose ∘ S.pose ∘ inverse(B.mount)`.
- **SubModel**, the output of `place(params)`: placed parts, posed sockets,
  the mount, devices and gear pairs that name the placed parts they use, so
  checks read positions instead of declared numbers.
- **One source of truth.** For a module that has `place`, `resolve` derives
  its part counts from the placed parts. Modules without `place` keep their
  hand-written counts until they are ported.
- **Only `geometry/` imports pyldraw3**, behind the `geometry` extra. The core
  install and today's tests keep working without it; geometry tests are
  skipped when the LDraw library is absent.

### Checks and how they feed the loop

New checks are pure functions that return today's `ValidationError` with
`stage="geometry"` and `route="designer"` (architecture.md's shared format).
They are called from `validate()`, so `run_design_loop` already sends their
findings to the proposer, writes them to `.botspawn/trace.jsonl` and counts them in
`Lessons`. Proposed codes:

| Code | Fires when | Hint, written at the level the proposer can change |
|---|---|---|
| `GEOM_COLLISION` | Two parts that are not connected to each other overlap (oriented boxes from part geometry, with a small tolerance) | Names the two module instances and a spec-level fix: another socket, or a parameter range that clears |
| `GEOM_SOCKET_OFF_GRID` | A socket or mount pose is off the half-stud grid or not axis-aligned | A module bug: the hint says so, and the finding is not counted as a lesson for the proposer |
| `GEOM_UNCONNECTED` | A part, or a whole module, has no confirmed connection path to the root | Same as above when it is inside a module; between modules, names the socket |
| `GEOM_GEAR_MESH` | Placed gear axes are not `(t1 + t2) / 16` studs apart, or not parallel | Names the gear pair and the parameter to change |
| `GEOM_CABLE_REACH` | Port-to-device distance is longer than the longest free kit cable (25, 35, 50 cm) | Names the device and suggests a socket nearer the brick |

The hint is the part that matters for learning: the LLM never moves parts,
so a hint that says "move the pin" teaches it nothing. Each geometry hint
names a socket, a module or a parameter.

### What the adversarial contract review changed

The owner asked (answer 4) for an adversarial reviewer to attack the contracts
and checks above instead of reading them himself. It ran as a fresh Goldfish
with EGM's design critic persona, scoped to the two sections above. It found 3
blockers, 13 majors and 7 nits; the full list is in
[concepts_brief.md](concepts_brief.md#reviewer-reports). It confirmed the
gear arithmetic, the 24 axis-aligned rotations and the attach algebra. The
contracts above stay as written, as the record of what was reviewed; these are
the changes the draft starts from:

- **Allowed contacts.** `GEOM_COLLISION` as written fires on every correct
  gear mesh, on the caster ball in its socket and on an axle turning in a
  round hole. Collision skips declared contact classes (gear pairs, ball and
  socket, axle in round hole), and parts whose box is mostly empty (L-beams,
  motors, the brick) get a finer shape.
- **Intended connections.** Removing one pin rarely disconnects anything,
  because most joints have two. `place()` declares each intended connection
  (part, hole) to (part, hole), and a new `GEOM_CONNECTION_MISSING` reports
  any that pyldraw3 does not confirm, naming both parts and the hole.
  `GEOM_UNCONNECTED` stays as the backstop for whole parts.
- **Who can fix it.** `stage="geometry"` is not a stage in architecture.md.
  Findings use `stage="designer"`, and every finding from inside one module
  gets a new route for the module author: the proposer never sees it,
  `Lessons` never counts it, and the loop stops instead of burning attempts.
- **Facing convention.** The attach formula needs a stated convention: a
  socket's +Z points out of its module, a mount's +Z points out of its module
  toward the parent, and attach is `A ∘ S ∘ Rx(180°) ∘ inverse(M)`. A test
  checks that a mounted sensor ends up outside the drive base.
- **One user per socket** unless the socket lists several slots, checked
  before geometry runs.
- **Geometry numbers come from placement.** Axle track, wheel diameter and
  ratios that codegen reads are measured from the placed parts; continuous
  millimetre parameters become grid choices.
- **Gear rule by class.** Parallel spur gears at `(t1 + t2) / 16` studs and
  in the same plane; the kit's double-bevel gears may also mesh at 90°; the
  worm gear has its own rule. `gear_center_distance_studs` leaves the LLM's
  parameters, because code places the gears.
- **No silent skips.** When geometry cannot run, a `GEOM_SKIPPED` warning and
  `checks_run` say so; `place()` and the pose types never import pyldraw3.
- **Stable hints.** Hints are fixed templates per code, module and socket, so
  `Lessons` can count them; part ids and positions go in the message.
- **Ids that survive the file.** Each part line in `model.mpd` carries a
  `0 !BOTSPAWN ID` comment; socket rotations are exact integer matrices; poses are
  compared with one named tolerance.
- **Smaller items** for the draft: retention (an axle needs a stop at both
  ends), cables matched against the kit's pool of cables, an LDraw to
  Rebrickable id table, handedness stated (determinant +1), a per-part anchor
  connector, a pose on each device for where it points.

### Scope

- In: `geometry/` (units, poses, placed parts, pyldraw3 wrapper, collision,
  connectivity, gear and cable checks); EV3 connector overrides in
  `data/overrides/`; `place` on the module contract; `drivebase.2wd` placed; the real 31313 inventory from Rebrickable data; the
  gear-distance fix; `model.mpd` and `bom.json` written by `botspawn design`.
- Open for the Goldfish: whether to also place one sensor module on a
  drive-base socket. It is the only way to test socket poses and collisions
  between modules in step 1, but the success criterion does not need it.
- Not in: a physical build; iterating on designs (step 3); building instructions and rendering (step 5), mechanisms and
  simulation (steps 2 and 4), legs and shells (steps 2 and 3), LLM prompt
  changes beyond what the new findings need, moving packages the step does
  not touch.

### Test plan, first cut

1. Per part: connector counts match a hand-checked table for every catalog
   part (guards against finding 3 above).
2. `drivebase.2wd.place()` with default and extreme parameters: no collision,
   one connected component, sockets on grid, part counts equal to `resolve`'s.
3. Broken on purpose, each rejected with the part and place named: a pin
   removed (`GEOM_UNCONNECTED`), two parts overlapping (`GEOM_COLLISION`), a
   gear moved off its mesh distance (`GEOM_GEAR_MESH`).
4. Gear pairs: 12/36 at 3 studs passes, at 1.5 studs fails.
5. Loop wiring only: a `ScriptedProposer` run whose spec triggers a `GEOM_`
   finding writes it to `.botspawn/trace.jsonl`, and `Lessons` counts it. No
   multi-attempt design iteration is tested in step 1.
6. `model.mpd` parses back with pyldraw3 into the same parts and poses.

## Questions for the owner

EGM asks these open-ended, in chat, before any Goldfish runs. Answer in any
form; the answers go into this section.

1. What would convince you that step 1 worked? (answered)
2. Is there a reference build we should match for the drive base? (answered)
3. Where should the geometry tests run? (answered)
4. Anything in the contracts above that already looks wrong to you? (answered)

### Answers

1. **Success criterion** (Dec 3, by voice, confirmed with "Sim"). Step 1 is
   geometry only; legs stay in step 2. Success is one generation, no
   iteration: the code produces the two-wheel drive base as an LDraw file
   that opens in a viewer and looks right; all parts match the real 31313
   inventory; the validator approves it; when broken on purpose (a missing
   pin, two overlapping parts, a gear at the wrong distance) it rejects it and
   says exactly where. No physical build is needed. The geometry checks still
   feed the trace and lessons; real iteration comes with the designer in
   step 3.

2. **Reference model** (Dec 3, by voice): "vamos usar o padrão", use the
   standard driving base as the reference for `drivebase.2wd`. Open point for
   the Elephant to check before the draft: as far as we know, the five main
   models in the 31313 manuals (EV3RSTORM, GRIPP3R, R3PTAR, SPIK3R, TRACK3R)
   do not include a plain two-wheel driving base; the widely used "driving
   base" is from the EV3 Education core set 45544, which has different parts.
   If no driving base exists for 31313, the reference is a two-wheel base
   built only from 31313 parts, laid out like the Education one.

3. **Where geometry tests run** (Dec 3, by voice): locally on the owner's
   machine for now, to keep development and iterations fast; CI can come
   later. The coordinator also told the owner that the 31313 manuals have no
   plain two-wheel driving base, so the reference is a base in that shape
   built only from 31313 parts; the owner may still correct this.

   What a local run needs, proposed for the draft:
   - `pip install -e ".[geometry,dev]"`, where the new `geometry` extra pulls
     pyldraw3 (architecture.md keeps it out of the core install).
   - The official LDraw parts library: `ldraw download --yes` fetches the
     complete release from library.ldraw.org and unpacks it into pyldraw3's
     cache; `ldraw config` prints the path. Pin the release (for example
     `ldraw download --version <YYYY-MM>`) so part files do not change under
     the tests.
   - The LDCad shadow library (CC BY-SA 4.0, a git repository), cloned at a
     pinned commit.
   - Both paths are read from `BOTSPAWN_LDRAW_DIR` and `BOTSPAWN_SHADOW_DIR`, falling
     back to pyldraw3's configured path. A small setup script (or a
     `botspawn setup-geometry` command) does the download and clone once.
   - Geometry tests are marked and skipped with a clear message when either
     library is missing, so `pytest` still passes on a core install.
   - The cloud sessions that write code cannot reach library.ldraw.org, so
     they cannot run these tests; their changes are checked by a local run.

4. **Concerns about the contracts** (Dec 3, by voice): the owner has not
   read them, since the whole iteration is by voice, and asked for an
   adversarial subagent to check the contracts and try to find problems.
   That review runs as a dedicated Goldfish (design-critic persona, scoped to
   the contracts) alongside the seven brainstorm lenses; its findings go into
   `concepts_brief.md`.

**Readiness gate.** The owner's answer 4 asks for an adversarial review of
the hypothesis, so it is taken as "Review with Goldfishes" for the
brainstorm lenses. The later EGM gates (hand-off to drafting, the draft's
sections, the review stages, approval) still wait for the owner.

## Readiness gate

When the questions above are answered, the Elephant restates the hypothesis
and asks the single EGM question: "Review with Goldfishes" or "Clarify
additional constraints". Only then do the brainstorm lenses run.
