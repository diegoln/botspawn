# Botspawn

AI-assisted designer for LEGO MINDSTORMS EV3 robots. Describe a task, get back a
buildable robot (LDraw model + instructions + bill of materials checked against
your kit) **and** the matching Pybricks program — generated from the same spec.

> Status: early. Step 1 (geometry: placed LDraw models and their checks) and
> step 2 (a four-legged walker and the kinematic simulator) are built; the
> LLM designer, the program generator, physics and instructions are not.

## Idea

LLMs are weak at free-form Technic spatial reasoning but good at composing
well-defined pieces under constraints. So Botspawn works like a compiler:

1. **Constrained inventory** — only parts in your actual EV3 kit (by default
   EV3 Education 45544 + expansion 45560),
   by LDraw part ID.
2. **Module library** — pre-validated, parametric sub-assemblies (drive bases,
   grippers, arms, sensor mounts, gear trains). The LLM composes modules and
   sets parameters instead of placing individual bricks.
3. **Deterministic validators** — inventory counts, collisions, legal pin/axle
   connections, gear mesh distances, motor torque vs. load. The LLM proposes,
   validators reject with specific errors, the LLM fixes.
4. **Render-and-look** — render the LDraw model and let a vision model review it.
5. **Simulation** — run the generated Pybricks code against a physics sim.
6. **Outputs** — LDraw `.mpd`, step-by-step instructions (LPub3D/Studio), BOM,
   and a Pybricks program with ports and geometry already wired in.

See [docs/architecture.md](docs/architecture.md) for the design loop as it is
today and how the planned components fit together. The planned pipeline for
robots that imitate something you have seen has five components, each with
its own spec:

1. [Description](docs/description-stage.md): photos, video and notes of a
   reference machine become a LEGO-free description of its form, motions,
   sounds, behaviours and priorities.
2. [Designer](docs/designer.md): the description becomes an EV3 design (modules,
   3D model, bill of materials, program), balancing function and looks.
3. [Simulator](docs/simulator.md): the design is checked in kinematic and
   physics simulation, with the program in the loop, before anyone builds it;
   findings about the body go back to the designer, findings about behaviour
   go to the program stage.
4. [Build model and instructions](docs/build-instructions.md): the placed
   model becomes renders, a checked build order and step-by-step instructions
   (PDF and HTML), plus the cable map and the start pose.
5. [Program](docs/program.md): a program specification (bindings, module
   actions, behaviours as state machines, tunables, safety, tests) is compiled
   to the Pybricks program, which is iterated against the simulator.

Before building any of these, see [docs/prior-art.md](docs/prior-art.md): what
already exists (libraries, data, papers) for each component, what we reuse,
and what is left to build.

Each step of the build order is designed and reviewed with the
Elephant-Goldfish workflow before it is implemented; the step docs, their
review files and how the workflow runs here are in
[docs/design/](docs/design/README.md). Step 1 (geometry) is in
[docs/design/01-geometry.md](docs/design/01-geometry.md), step 2 (legs and
kinematic simulation) in [docs/design/02-legs.md](docs/design/02-legs.md).

## MVP scope

"Describe a task (line following, pick up a cube, sumo) → a robot assembled from
5–10 validated EV3 modules + working Pybricks code."

## Layout

```
src/botspawn/
  spec.py          # RobotSpec: the single source of truth for design + code
  loop/            # the design loop, trace and lessons; the parameter search
  proposers.py     # ScriptedProposer (tests) and ClaudeProposer (API)
  cli.py           # `botspawn` command
  core/            # the shared finding format
  inventory/       # parts catalog + kit inventories (LDraw IDs, geometry, counts)
  geometry/        # poses, placed parts, model.mpd, collision and joint checks
  model/           # planar linkages and the mechanism contract
  modules/         # parametric, pre-validated sub-assemblies (locomotion/: walkers)
  sim/             # tier 1 kinematic simulation, the walker's search, outputs
  validators/      # deterministic checks returning actionable errors
  codegen/         # Pybricks program generation from a ResolvedSpec
data/parts.json    # parts catalog (geometry per part)
data/inventories/  # kit inventories (counts per part); 45544-45560 is imported
                   # from Rebrickable by scripts/import_inventory.py, 31313 is an old seed
tests/
```

## The design loop

```
task ──► Proposer ──► RobotSpec ──► validate ──► clean? ──► spec + code + BOM
             ▲                         │
             └──── errors (+ lessons) ─┘
```

Two feedback loops at different speeds:

- **Inner (seconds):** the proposer gets the validator errors for its last
  attempt — each with a code, the offending module and a fix hint — and
  tries again, up to `max_iters`.
- **Outer (across runs):** every attempt is appended to `.botspawn/trace.jsonl`.
  `Lessons` counts which hints keep firing and prepends the top ones to the
  next run's prompt, so recurring mistakes get fixed before the first attempt.

Validators today: ports (missing / wrong kind / conflict), attachments
(single root, socket kind, load, crowding), inventory against the kit, gear
mesh distance `(t1+t2)/16` studs (12 and 36 teeth sit 3 studs apart) and
whether that distance is buildable on a beam grid, lift torque vs payload, drive speed sanity, and task coverage.

## Usage

```bash
uv sync
uv run pytest

uv run botspawn library                       # what the proposer can pick from
uv run botspawn validate spec.json            # run validators on a hand-written spec
ANTHROPIC_API_KEY=... uv run botspawn design "follow a black line" --out out/
uv run botspawn lessons                       # what the trace has taught so far
```

`botspawn design` writes `spec.json`, `main.py` (Pybricks, ports and geometry
wired from the design) and `bom.json`.

## Geometry (step 1, in progress)

Modules with a `place()` function put real LDraw parts at exact positions;
`check_geometry` then checks joints, collisions and gear meshes against a
per-part geometry table (`data/geometry/table.json`). See
[docs/design/01-geometry.md](docs/design/01-geometry.md).

```bash
uv run botspawn validate examples/reference.json --out out/reference
# writes model.mpd (open it in LeoCAD or LDCad), bom.json and findings.json
```

The table is derived from LDraw files committed in `data/ldraw/`:

- `python scripts/extract_geometry.py collect --library DIR --shadow DIR`
  (owner, with a full LDraw library and a clone of the LDCad shadow library)
  copies the files the parts in `data/geometry/lock.json` need.
- `uv sync --extra geometry` installs pyldraw3 (Python 3.12+);
  `python scripts/extract_geometry.py extract` then writes the table.
  Tests marked `ldraw_library` run only with both in place.

## Legs and kinematic simulation (step 2)

`locomotion.walker4_crank` is a four-legged walker built only from the kit:
a lambda leg on each corner, one large motor per side, legs in diagonal
pairs. The simulator's tier 1 turns its cranks with no forces and checks
that every leg closes, nothing collides, the body rests on its feet without
rocking more than 8°, and each foot steps at least 4 studs long and 1 stud
high. See [docs/simulator.md](docs/simulator.md#tier-1-as-built-step-2).

```bash
uv run botspawn sim examples/walker4.json --out out/walker4
# geometry + tier 1; writes model.mpd, bom.json, findings.json,
# tier1.json, mechanism.json and foot_path.svg (one leg at 1:1: print at 100 %)
uv run botspawn sim examples/walker4-lock.json        # a leg that jams: SIM_LINKAGE_LOCK
uv run botspawn tune examples/walker4-lock.json --instance walk
# searches the leg's parameters and writes out/tune/walker4-lock.tuned.json
```

Tier 1 runs in a cloud session without the collected LDraw parts; the
collision and body-clearance steps are then skipped and say so.

## License

Botspawn is free software, licensed under the GNU General Public License,
version 3 or later (GPL-3.0-or-later). See [LICENSE](LICENSE). GPL was chosen
so the project can build on pyldraw3, the most complete LDraw toolkit in
Python, which is itself GPL; see [docs/prior-art.md](docs/prior-art.md#licences).
Commercial use is allowed under the GPL's terms.

The LDraw parts library (CC BY) and the LDCad shadow library (CC BY-SA 4.0)
are downloaded at setup, not shipped with this repository.
