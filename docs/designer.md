# Designer stage (spec)

> Status: proposal. Nothing here is implemented yet. It takes the output of the
> [description stage](description-stage.md) and hands its own output to the
> [simulator](simulator.md). It extends the design loop in
> [architecture.md](architecture.md) rather than replacing it.

## Purpose

The description stage says *what* the robot should be: a LEGO-free
`RobotDescription` with form, motions, sounds, behaviours and priorities. The
designer says *how* to build it out of a real MINDSTORMS EV3 kit. It returns a
first real project:

- a **design** the user can read: which features were kept, faked or dropped
  and why;
- a **model** of the robot: a 3D assembly (LDraw `.mpd`) plus the mechanical
  structure the simulator needs (bodies, joints, motors, sensors);
- a **bill of materials** checked against the kit;
- a **program** (Pybricks) that drives the motions and behaviours.

It has two jobs that pull against each other, and it must do both:

- **Functional:** the motions have to actually happen (the walker walks, the
  head turns) within three motors, four motor ports and four sensor ports.
- **Aesthetic:** the result has to look like the reference. An AT-AT that
  walks but looks like a table on legs has failed half the brief.

```
RobotDescription ─┐
kit inventory ────┤
parts catalog ────┼─► Designer ──► DesignProposal ──► static validators ──► simulator ──► user
module library ───┤      ▲         (spec + model +          │                   │
lessons ──────────┘      │          program + report)       │                   │
                         └──── errors / sim findings ───────┴───────────────────┘
```

## How it relates to what exists

Today (commit `0192fb7`) the design loop already has most of the skeleton:

| Exists today | What the designer keeps | Where it must go further |
|---|---|---|
| `RobotSpec`: modules + params + port map, the only thing the LLM writes | Same rule: the LLM picks modules and parameters, never individual parts | Adds `coverage` (from the description spec), module **poses**, aesthetic **shells**, and a behaviour plan |
| `data/parts.json` (~50 parts): LDraw id, kind, a few numbers (length, teeth, holes) | LDraw ids stay the key | Each part also needs real geometry, connection points, mass and what it is for (see *Parts knowledge*) |
| `31313.json` inventory, seeded from memory (since replaced by the imported `45544-45560.json`) | Inventory check stays | Verified against Rebrickable in step 1 |
| 8 modules, wheeled only, that resolve to **part counts** | Parametric, pre-validated modules stay the unit of design | Modules must resolve to **placed parts** (an LDraw sub-model) and to a **mechanism** (bodies, joints). New module families: legs, turrets, linkages, shells |
| Validators: ports, attachments, inventory, gear mesh, torque, speed, keyword task coverage | All kept; same `ValidationError{code, message, module, hint, severity}` contract | New checks: coverage, motor budget, geometry, static stability, cable reach, proportions |
| Inner loop (validator errors back to the proposer) and outer loop (`.botspawn/trace.jsonl` → `Lessons`) | Kept as is | A third, slower loop: simulator findings come back in the same error shape |
| Pybricks codegen from ports and geometry | Kept | Extended from "drive base + sensors" to motions and behaviours (a small state machine) |

The important gap: **there is no 3D model today.** Modules know which parts
they use but not where those parts go, so nothing can be rendered, checked for
collisions or simulated. Closing that gap is most of the designer's work.

## Design principles

1. **The LLM composes, code places.** LLMs are weak at free-form Technic
   spatial reasoning (where does pin 37 go?) and good at choosing between
   known options under constraints. So the LLM chooses architecture, modules,
   parameters and attachment points; each module turns its parameters into
   placed parts deterministically. This is the existing principle, now applied
   to geometry too.
2. **Function first, then form.** Allocate motors and sensors to the
   essential motions and behaviours first; dress the result to look like the
   reference second, with the parts that are left. A shell never takes a part
   a mechanism needs.
3. **Every feature is accounted for.** Each motion, sound, signal and
   behaviour in the description is either built, faked (with the
   simplification named) or dropped (with a reason). Essentials are never
   dropped silently.
4. **Numbers are tuned by search, not by the LLM.** The LLM picks "crank-driven
   leg, one motor per side". The crank radius and leg length that give the
   right stride and foot clearance are found by a parameter search against
   the validators and the simulator.
5. **One source of truth.** The build, the simulation model and the program
   all come from the same resolved design, so they cannot drift (today's
   codegen already works this way).

## Inputs

| Input | Source | Notes |
|---|---|---|
| `RobotDescription` | [description stage](description-stage.md) | Form, motions, sounds, signals, behaviours, priorities, uncertainties. The user may have edited it. |
| Kit inventory | `data/inventories/<kit>.json` | Default `45544-45560` (EV3 Education 45544 + 45560, plus an extra medium motor, IR sensor and beacon): 2 large motors, 2 medium motors, IR, ultrasonic, gyro, colour and 2 touch sensors, brick with 4 motor ports and 4 sensor ports. |
| Parts catalog | `data/parts.json`, extended (below) | What each part is and how it connects. |
| Module library | `src/botspawn/modules/` | What the designer can compose. |
| Lessons | `.botspawn/trace.jsonl` | Most frequent past errors and fixes, as today. |
| User constraints | CLI flags / a small config | Target scale ("about 30 cm long"), whether shells are wanted, time budget. |

Extra parts beyond the kit are an open question (see the end); in v1 the
designer is bound to the kit.

## Parts knowledge

Diego's framing: the designer needs the inventory, a description of each part,
and how parts combine. Today's catalog has only the first and a sliver of the
second. Proposed catalog entry:

```jsonc
{
  "ldraw_id": "32524",
  "name": "Technic Beam 7",
  "kind": "beam",
  "role": ["structure"],                 // structure | transmission | joint | decoration | electronics
  "geometry": {
    "ldraw_file": "parts/32524.dat",     // the official LDraw part, for rendering and bounding boxes
    "bbox_ldu": [140, 20, 20],            // derived from the .dat, LDraw units (1 stud = 20 LDU = 8 mm)
    "mass_g": 1.9                          // measured or estimated; needed by the simulator
  },
  "connections": [                       // derived from LDCad snap info where present, curated otherwise
    {"type": "pin_hole", "count": 7, "axis": "y", "pitch_studs": 1}
  ],
  "notes": "Workhorse straight beam. Good for leg segments and frames."
}
```

- **Geometry** comes from the official [LDraw parts library](https://library.ldraw.org/):
  every part we use has a `.dat` file, which gives the renderer a mesh and us a
  bounding box. Step 1 changed two things here (see
  [design/01-geometry.md](design/01-geometry.md#per-part-geometry-the-committed-table)):
  per-part geometry lives in its own file, `data/geometry/table.json`, not in a
  `geometry` block of each catalog entry; and the files the placed parts need
  are committed under `data/ldraw/` with their licence notice, so any session
  can rebuild the table.
- **Connections** come from LDCad's
  [Part Snapping Language Extension](https://wiki.ldraw.org/wiki/Part_Snapping_Language_Extension)
  (`!LDCAD SNAP_*` meta lines: `SNAP_CYL` describes pin holes, pins and axle
  holes with gender, round/axle profile and grid). It is an unofficial
  extension written for LDCad, not ratified by LDraw, and its coverage of our
  kit's parts has not been checked, so a small hand-curated override file
  fills whatever gaps we find.
- **Mass** is not in LDraw. Weigh the parts that matter (motors, brick,
  sensors, long beams) once; estimate the rest from volume. The simulator is
  much more sensitive to the brick and motors than to pins.
- **Role and notes** are short, LLM-facing text, the "description of each
  part" in Diego's words. The LLM rarely sees individual parts (it works with
  modules), but module authors and the shell generator do.

The inventory (`45544-45560.json`) is imported from Rebrickable's CSV
downloads for sets 45544-1, 45560-1, 45508-1 and 45509-1, plus one loose
99455, by `scripts/import_inventory.py`. The old `31313.json` seed, written
from memory, is kept but no longer the default.

## Modules, extended

A module stays a parametric, pre-validated sub-assembly. Today
`Module.resolve(params) -> ResolvedModule` returns part counts, sockets,
devices, gear pairs and a few geometry numbers. It gains three things:

1. **Placement.** `place(params) -> SubModel` (step 1, see
   [design/01-geometry.md](design/01-geometry.md#placement)): the module's
   parts with positions and rotations in the module's own frame, the joints
   it intends, its socket and mount frames and the geometry numbers it
   measures. The part counts are then *derived* from the placement, so they
   can't disagree.
2. **Posed sockets.** Each socket gets a pose (position + orientation) in the
   module frame, on the Technic grid, and a connection type. Attaching module B
   to socket S of module A means "put B's mount frame on S's pose". This
   answers the first open question in `architecture.md` (grid coordinates vs
   named sockets): **named sockets that carry grid poses**.
3. **Mechanism.** `mechanism(params) -> MechanismFragment`: the rigid bodies
   the module is made of (with mass and a simple collision shape, usually
   boxes), the joints between them (revolute, prismatic, or a closed-loop
   constraint for linkages), and which motor drives which joint through which
   ratio. This is what the simulator runs; it is written by the module author,
   not derived from raw parts, which keeps simulation tractable. Built in
   step 2 for legs: `model/mechanism.py` holds each leg as a planar linkage
   with the crankshaft that drives it and the parts riding on each link
   (see [design/02-legs.md](design/02-legs.md#the-mechanism-contract)).

Module families the designer needs beyond today's wheeled set (names
indicative):

| Family | Examples | Notes |
|---|---|---|
| Locomotion roots | `drivebase.2wd` (exists), `locomotion.walker4_crank` (exists, step 2), `locomotion.tracked`, `locomotion.walker6_klann` | A root carries the brick. Walkers are crank- or linkage-driven, one motor per side, so they can also turn. |
| Joints / turrets | `joint.turntable_yaw`, `joint.tilt`, `joint.nod` | For heads, turrets, tails. Usually the medium motor. |
| Effectors | `arm.gripper`, `arm.lift` (exist), `effector.launcher`, `effector.flap` | |
| Transmission | `trans.split_cam`, `trans.worm_reduction` | Lets one motor drive two coupled motions (`coupled_with` in the description). |
| Sensor mounts | existing `sensor.*`, plus `sensor.ir_in_head` (mounts on a turret so it turns with it) | |
| Shells | `shell.box`, `shell.wedge`, `shell.cylinder`, `shell.panel` | Non-structural, aesthetic. See below. |

New modules are hand-designed (ideally first in BrickLink Studio or LDCad by a
person, then turned into parametric code) and come with tests: they resolve,
they fit the kit alone, their mechanism moves through its range without
collision. That is what "pre-validated" means.

## The design process

The designer is a sequence of stages, each producing something checkable. The
LLM works in stages 1, 2 and 4; stages 3 and 5 are code.

### 1. Allocate the budget (functional architecture)

Map description features to EV3 resources before thinking about shape:

- each motion → a motor (shared with coupled motions through a transmission),
  or faked (a sound, a light, a passive part), or dropped;
- each behaviour trigger → a sensor (IR for "something in front", touch for
  "it is touched", colour for "it reaches an edge");
- each sound → the brick speaker; each signal → the status light or screen.

Inputs are `priorities.identity`, the tiers, `coupled_with`,
`acceptable_simplifications` and `must_not`. Output: an `allocation` table.
Checked by the budget validators below before anything else happens, because
a wrong allocation wastes every later stage.

### 2. Compose the mechanism

Pick a root module and attach mechanism modules to it, choosing parameters,
sockets and ports, exactly like today's `RobotSpec` but with posed sockets.
Static validators run here (ports, attachments, inventory, gears, torque,
geometry, stability).

### 3. Tune parameters

For parameters that are about numbers (stride length, crank radius, leg
length, gear ratio, turntable range), run a small search (grid or
Bayesian/CMA-ES) scored by validators and the fast tiers of the simulator,
against targets taken from the description (`tempo`, `range`,
`gait.feet_on_ground`, `form.proportions`). The LLM sets the starting point
and the ranges; the search picks the numbers.

### 4. Dress for the look (aesthetics)

With the mechanism fixed, add **shells** from the leftover inventory so the
silhouette matches `form`:

- Each `form.parts` entry (body, head, neck, legs) is matched to a mechanism
  module or a shell. The LLM chooses shell types and target sizes from the
  description's relative sizes and proportions, scaled to the brick (the brick
  is the hardest size constraint: it fixes the minimum body).
- Shell modules generate beams and panels in a given envelope (a box, a wedge)
  from whatever the inventory still has, and mount on beam-face sockets.
- Shells add mass. They go back through the stability and torque checks.

Aesthetics are scored two ways:

- **Proportion score (deterministic):** bounding boxes of the model's body
  parts against `form.parts[].size` and the numbers in `form.proportions`.
- **Silhouette review (vision model):** render the model from the viewpoints
  of the reference images (side profile, front three-quarter) and ask a vision
  model to compare it to the reference: what reads as the reference, what does
  not, one concrete fix. The answer comes back as warnings in the usual error
  shape, with a hint. This is the existing "render-and-look" idea from the
  README.

Aesthetic findings are warnings, never errors: they never override an
essential motion.

### 5. Assemble and emit

Code, no LLM:

- **LDraw model:** each module's sub-model placed at its socket pose, written
  as one `.mpd`. Rendered with LDView or Blender (ImportLDraw) for previews and
  for the vision review.
- **Mechanism model:** module fragments joined at their sockets into one
  model for the simulator (see [simulator.md](simulator.md)).
- **BOM:** derived from the placed parts, checked against the kit.
- **Program:** produced by the [program stage](program.md) from the
  design's bindings and module actions, the description's behaviours and this
  stage's coverage.
- **Instructions:** produced by the
  [build model and instructions stage](build-instructions.md), starting from
  a build order each module ships; its buildability checks (`BUILD_*`) come
  back to the designer like any other validator error.
- **Design report:** kept / faked / dropped, with reasons, the open
  uncertainties from the description, and the simulator's verdict.

## Output: `DesignProposal`

```jsonc
{
  "schema_version": "0.1",
  "description_ref": "description.json",
  "spec": {                                   // today's RobotSpec, extended
    "name": "AT-AT walker",
    "kit": "45544-45560",
    "modules": [ /* id, module, params, attach_to, ports (as today) */ ],
    "coverage": { /* feature id -> {by: [...]} | {faked: ..., by: [...]} | {dropped: reason} */ },
    "behaviours": [ /* behaviour id -> state machine steps over module roles */ ]
  },
  "allocation": { /* resource -> features it serves */ },
  "tuned_params": { /* which params the search set, from what to what, and the score */ },
  "artifacts": {
    "model": "out/model.mpd",
    "mechanism": "out/mechanism.json",
    "program": "out/main.py",
    "bom": "out/bom.json",
    "renders": ["out/side.png", "out/front34.png"]
  },
  "scores": {"proportion": 0.78, "silhouette_review": "warnings: 2"},
  "report": "Walking and head turn kept. Firing faked with sound and light. ..."
}
```

`spec` is the only part the LLM writes. Everything else is produced by code
from it, which keeps the trace small and makes runs reproducible.

## Validators added by the designer

Same pure-function contract and the same error shape, so the existing inner
loop and `Lessons` work unchanged.

**Coverage** (defined in [description-stage.md](description-stage.md)):
`DESIGN_FEATURE_UNACCOUNTED`, `DESIGN_ESSENTIAL_DROPPED`, `DESIGN_MUST_NOT`,
`DESIGN_DROP_NO_REASON`.

**Budget:**

- `BUDGET_MOTORS`: more motors used than the kit has (2 large + 2 medium in
  the default kit). Hint names the lowest-tier motion that has its own motor.
- `BUDGET_PORTS`: more than 4 motors or 4 sensors on the brick.
- `BUDGET_COUPLING` (warning): two motions share a motor but are not marked
  `coupled_with` in the description, so they cannot be driven independently.

**Geometry** (needs placed parts):

- `GEOM_COLLISION`: two placed parts' boxes (one to four per part) overlap
  at rest. Routed to the designer between instances, to the module author
  inside one.
- `GEOM_CONNECTION_MISSING`, `GEOM_GEAR_MESH`, `GEOM_NO_GEOMETRY_DATA`,
  `GEOM_NOT_PLACED`: module-author findings; see
  [design/01-geometry.md](design/01-geometry.md#checks).
- An off-grid socket is not a finding: socket frames refuse off-grid poses
  when they are built, so the module's own tests catch it.
- `GEOM_CABLE_REACH`: a motor or sensor is further from the brick than the
  longest free cable (the kit's cables are 25, 35 and 50 cm).

**Statics:**

- `STATIC_TIPPING`: the centre of mass is outside the support polygon in the
  rest pose. For a wheeled robot this is the step-1 `GEOM_STANCE` lean check.
  A walker is checked by the simulator's tier 1 instead, at every phase of
  the gait: it rests on the stable facet of its feet with the least tilt
  and reports `SIM_TIPS` when no facet of feet is stable and `SIM_ROCK`
  when the body rocks more than 8° (see
  [simulator.md](simulator.md#tier-1-as-built-step-2)).
- `STATIC_SOCKET_LOAD`: the existing load classes (light / medium / heavy)
  computed from actual module masses instead of declared ones.

**Form** (warnings):

- `FORM_PROPORTION`: a body-part ratio is more than ±30% off the description.
- `FORM_SILHOUETTE`: the vision review's findings.

## The loops

Three loops at different speeds:

1. **Inner (seconds):** proposer ↔ static validators. Exists today.
2. **Simulation (minutes):** proposal ↔ [simulator](simulator.md). The
   simulator's findings come back as `ValidationError`s with codes like
   `SIM_FALLS` or `SIM_STALL` and a hint, and go into the trace, so they also
   become lessons.
3. **Human:** the user reads the report, the renders and the simulation clip,
   and either builds it or edits the description (priorities, must-nots) and
   reruns.

Each iteration logs to `.botspawn/trace.jsonl` as today, with the stage that
produced the error.

## Worked example: AT-AT walker

Starting from the AT-AT `RobotDescription` in
[description-stage.md](description-stage.md). Values are illustrative; the
modules named do not exist yet, except `locomotion.walker4_crank`, which
step 2 built with other parameters (whole-stud link spans and a side
phase, see [design/02-legs.md](design/02-legs.md#the-mechanism-contract)).

### Allocation

| Resource | Serves | Why |
|---|---|---|
| Large motor A (port B) | `walk`, left side | `walk` is essential and `must_not` forbids wheels. |
| Large motor B (port C) | `walk`, right side | One motor per side also gives turning by speed difference, which answers the description's first uncertainty. |
| Medium motor (port A) | `head_pan` | Important, and the user named it. |
| IR sensor (S4), in the head | trigger of `fire_at_target` | "Something in front of the head": mounted on the turret so it turns with the head. |
| Speaker | `blast`, `footfall` | Faked sound. |
| Status light | `muzzle_flash` | Red flash per shot. |
| — | `head_tilt`, side guns | Dropped: no motor left, both `nice_to_have`. |
| — | `fire` | Faked per the listed simplification: sound + light, nothing leaves the guns. |

### Composition

```jsonc
"modules": [
  {"id": "legs",  "module": "locomotion.walker4_crank",
   "params": {"leg_length_studs": 15, "crank_radius_studs": 1.5, "phase": "diagonal_pairs", "gear_ratio": "12:36"},
   "ports": {"left_motor": "B", "right_motor": "C"}},
  {"id": "neck",  "module": "joint.turntable_yaw", "attach_to": "legs.front",
   "params": {"range_deg": 40}, "ports": {"motor": "A"}},
  {"id": "eye",   "module": "sensor.ir_in_head", "attach_to": "neck.top", "ports": {"sensor": "S4"}},
  {"id": "body",  "module": "shell.box",   "attach_to": "legs.top",  "params": {"length_studs": 21, "height_studs": 9}},
  {"id": "head",  "module": "shell.wedge", "attach_to": "neck.top",  "params": {"length_studs": 7}},
  {"id": "guns",  "module": "shell.barrels", "attach_to": "head.front", "params": {"count": 2}}
]
```

Points worth noticing:

- `phase: diagonal_pairs` uses the description's own simplification (legs in
  diagonal pairs instead of one at a time). With one motor per side, a crank
  walker naturally moves front and back legs 180° apart; the simulator checks
  at every phase which feet the body rests on and how far it rocks at this
  body height, and if it tips or rocks too far, the hint names the leg
  field to change, or says to lower the body or move the brick back.
- The 12:36 reduction gives roughly 3 s per cycle at full motor speed, close
  to the described tempo; the parameter search refines it.
- The brick sits inside the `body` shell, which makes the body at least as big
  as the brick. That fixes the scale; leg length then follows from
  "legs ≈ 2.5× body height", which is likely too tall to be stable, so expect
  `SIM_ROCK` or `SIM_TIPS` and a proportion compromise reported as a `FORM_PROPORTION`
  warning.

### Behaviour plan → program

```jsonc
"behaviours": [
  {"id": "patrol", "loop": [
    {"do": "legs.walk", "speed": 0.6},
    {"every_s": 8, "do": "neck.sweep", "range_deg": 30}
  ]},
  {"id": "fire_at_target", "when": "eye.distance < 40", "steps": [
    {"do": "legs.stop"},
    {"do": "neck.aim_at", "target": "eye.beacon_or_nearest"},
    {"repeat": 2, "steps": [{"do": "light.red"}, {"do": "sound.blast"}, {"wait_s": 0.5}, {"do": "light.off"}]},
    {"do": "neck.center"},
    {"do": "resume", "behaviour": "patrol"}
  ]}
]
```

Codegen turns this into a Pybricks state machine. Module roles
(`legs.walk`, `neck.aim_at`) are small functions each module ships with, so
the program uses the same ratios and limits as the build. Proposed in
[program.md](program.md): this behaviour plan moves into the program stage's
`ProgramSpec`, while the designer keeps deciding coverage (what is kept,
faked or dropped).

### Report (what the user reads)

> Walking and head turn are built: one large motor per side drives the legs in
> diagonal pairs, the medium motor turns the head ±40°, and the IR sensor in
> the head spots targets. Firing is faked with a blast sound and a red light.
> Head tilt and side guns were dropped for lack of a motor. Legs are shorter
> than the reference (about 1.6× body height instead of 2.5×) to keep it from
> tipping.

## Open questions

1. **Extra parts.** Undecided, for later: either the user declares extra parts
   they own on top of the kit, or the designer goes beyond the kit while
   minimising extras and the user accepts or rejects a "you would also need"
   list. Both only change the inventory the designer is bound to, so neither
   blocks this spec. Not designed here.
2. **Shell generation.** Hand-written shell templates per shape, or a small
   voxel-to-Technic search inside an envelope (like BrickGPT does for studded
   bricks, see [simulator.md](simulator.md#where-we-looked))? Templates first.
3. **Module authoring.** How much of a new module can be drafted by an LLM from
   a reference build in Studio, versus written by hand. Hand-written first.
4. **Vision review reliability.** Whether a vision model can judge "does this
   look like an AT-AT" consistently enough to steer search, or only enough to
   write the report.
5. **Scale.** Who fixes absolute size: the brick (default), the user, or the
   proportions.
6. **Instructions.** Proposed in [build-instructions.md](build-instructions.md).
