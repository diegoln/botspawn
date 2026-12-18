# Architecture

> Status: proposal for everything that is not marked as existing. This is the
> zoom-out view: the learning loop at the centre, the components that plug
> into it, the shared pieces under them, the artifacts they pass to each
> other, and the package layout the code grows into. Each component's detail
> lives in its own spec; each build step gets its own design doc under
> `docs/design/`, which refers back here.

## Contents

1. [The system at a glance](#the-system-at-a-glance)
2. [Principles](#principles)
3. [The learning loop](#the-learning-loop)
4. [Layers and dependency rules](#layers-and-dependency-rules)
5. [The module contract](#the-module-contract)
6. [Artifacts and contracts between components](#artifacts-and-contracts-between-components)
7. [The shared finding format](#the-shared-finding-format)
8. [Nested loops](#nested-loops)
9. [One design session, end to end](#one-design-session-end-to-end)
10. [Run directory](#run-directory)
11. [Package layout](#package-layout)
12. [What exists today](#what-exists-today)
13. [How the step design docs hang off this one](#how-the-step-design-docs-hang-off-this-one)
14. [Open questions](#open-questions)

## The system at a glance

Botspawn is built around a **self-learning loop**: try a design, check
it (validate, plan the build, simulate it with its program), see where it
fails, write the feedback down, and try again with that feedback. Across
runs, the feedback is distilled into lessons that the next design starts
from. A robot that imitates a film machine is too complex to get right in
one shot, by a person or by a model; the loop is how the system gets there,
and how it gets better at getting there.

Everything else is either a **proposer** inside the loop (the describer, the
designer, the program planner), a **check** inside the loop (validators,
geometry, buildability, program checks, simulator tiers, vision reviews), or
the **knowledge** the loop draws on and improves (kit and parts, geometry,
modules, lessons).

```mermaid
flowchart TB
    IN["Reference media or plain task"]
    OUT(["Accepted design<br/>model, instructions, program, report"])

    subgraph LOOP["Learning loop"]
        direction LR
        PROPOSE["1. Propose<br/>a candidate"]
        CHECK["2. Check<br/>cheapest first"]
        FIND["3. Findings<br/>what failed, where, what to try"]
        RECORD["4. Record<br/>attempt + feedback in the trace"]
        DECIDE{"5. Decide<br/>accept, iterate, escalate, stop"}
        PROPOSE --> CHECK --> FIND --> RECORD --> DECIDE
        DECIDE -- "iterate with feedback" --> PROPOSE
    end

    subgraph PROPOSERS["Proposers"]
        DESC["1. Description"]
        DES["2. Designer"]
        PROG["5. Program"]
    end

    subgraph CHECKS["Checks"]
        VAL["Design validators"]
        GEO["Geometry checks"]
        BLD["4. Build planner"]
        PCH["Program checks"]
        SIM["3. Simulator tiers 1-3"]
        VIS["Vision reviews"]
    end

    subgraph MEMORY["Knowledge"]
        LESS["Lessons and priors"]
        KNOW["Kit, parts, geometry, modules"]
    end

    IN --> PROPOSE
    PROPOSERS -. "plug in" .-> PROPOSE
    CHECKS -. "plug in" .-> CHECK
    RECORD --> LESS
    LESS -- "start every run from what was learned" --> PROPOSE
    KNOW --> PROPOSE
    KNOW --> CHECK
    DECIDE -- "accept" --> OUT
```

The five components and what they hand each other:

| # | Component | Spec | Turns | Into |
|---|---|---|---|---|
| 1 | Description | [description-stage.md](description-stage.md) | Photos, video, notes | A LEGO-free `RobotDescription` |
| 2 | Designer | [designer.md](designer.md) | Description (or task) + kit | `DesignProposal`: modules, coverage, allocation, tuned parameters, report |
| 3 | Simulator | [simulator.md](simulator.md) | Resolved design + program | `SimReport`: findings in the shared format |
| 4 | Build model and instructions | [build-instructions.md](build-instructions.md) | Resolved design | Renders, buildability findings, `BuildPlan`, instructions |
| 5 | Program | [program.md](program.md) | Resolved design + build invariants + description | `ProgramSpec` and the Pybricks `main.py` |

```mermaid
flowchart TB
    REF["Reference media<br/>photos, clips, notes"]
    TASK["Plain task<br/>e.g. follow a line"]
    USER(["User review"])

    subgraph stages["Components"]
        DESC["1. Description"]
        DES["2. Designer"]
        RD[("Resolved design<br/>placed model, mechanism,<br/>bindings, BOM")]
        BUILD["4. Build model<br/>and instructions"]
        PROG["5. Program"]
        SIM["3. Simulator"]
    end

    subgraph base["Shared base"]
        KNOW["Kit inventory and parts catalog"]
        GEOM["Geometry layer<br/>LDraw, connectors, poses"]
        MODS["Module library"]
        LOOP["Findings, trace, lessons"]
    end

    REF --> DESC
    DESC -- "RobotDescription" --> USER
    USER -- "edited description" --> DES
    TASK --> DES
    DES -- "DesignProposal" --> RD
    RD --> BUILD
    RD --> PROG
    RD --> SIM
    BUILD -- "start pose, invariants" --> PROG
    BUILD -- "start pose" --> SIM
    PROG -- "main.py, tests" --> SIM

    BUILD -. "BUILD_* findings" .-> DES
    SIM -. "body findings" .-> DES
    SIM -. "behaviour findings" .-> PROG

    SIM -- "SimReport, clip" --> USER
    BUILD -- "renders, instructions" --> USER

    stages --- base
```

The solid arrows are artifacts; the dotted ones are findings flowing back.
The resolved design in the middle is the hinge of the whole system: the
designer is the only component that produces it, and the build plan, the
program and the simulation all read it, so they cannot disagree about ports,
ratios, joint limits or where a part sits.

## Principles

These hold across every component and every step design doc.

0. **The loop is the core.** No component is expected to be right the first
   time. Each one either proposes inside the learning loop or checks inside
   it, and every attempt, its findings and the feedback drawn from them are
   recorded, so the next iteration and the next run start better informed.
   A component that cannot report its failures as findings does not fit the
   architecture.
1. **The LLM composes, code places.** The LLM chooses modules, parameters,
   sockets, behaviours and tunable ranges. Code turns those choices into
   placed parts, mechanisms, build orders and programs, deterministically.
   No component asks an LLM for coordinates or for Python.
2. **One source of truth.** Everything downstream of the designer is derived
   from one `ResolvedDesign`. A change goes in at the designer (or at the
   program spec, for behaviour) and is re-derived, never patched downstream.
3. **Every check speaks the same language.** Validators, buildability checks,
   program checks and the simulator all return the same finding shape, and
   every attempt is logged to the same trace. That is what lets one loop and
   one `Lessons` serve the whole pipeline.
4. **Artifacts are files.** Components hand each other JSON (and LDraw) files
   with a `schema_version` and references to their inputs. A run can be
   stopped, inspected, edited by hand and resumed from any artifact.
5. **Cheap before expensive.** Static checks before kinematics, kinematics
   before physics, physics before instructions. A design only pays for the
   next tier once it passes the one before.
6. **Heavy dependencies are optional.** The core (models, validators, loop)
   needs only pydantic. The LLM SDK, pyldraw3, the leg toolkits, MuJoCo and
   renderers sit behind extras, so tests and the inner loop stay fast.
7. **Modules carry the knowledge.** Hand-designed, tested modules are the unit
   of design, simulation, instructions and program. Each new capability
   (a leg, a turret) is mostly a new module, not new pipeline code.

## The learning loop

The loop is one engine (`loop/`), used three times: by the describer, the
designer and the program planner. Each use supplies a proposer, a list of
checks and a stopping rule; the engine does the rest. Today's
`run_design_loop`, `Trace` and `Lessons` are the first, smallest version of
it.

### The cycle

1. **Propose.** The proposer gets the goal (description, task, coverage),
   the knowledge it may use (kit, module library, actions), the lessons and
   priors that apply, and the feedback from the previous iteration. It
   returns a candidate: a `RobotDescription`, a `RobotSpec` or a
   `ProgramSpec`.
2. **Check, cheapest first.** The engine runs the registered checks in order
   of cost (static, geometry, kinematic, buildability, program, physics,
   vision). A check that returns a hard finding stops the more expensive
   ones for this iteration: there is no point simulating a robot that does
   not fit the kit.
3. **Findings.** Every check returns findings in the shared format (what
   failed, where, how bad, a hint) plus metrics (distance walked, cycle
   time, proportion score). Findings carry a route that says which proposer
   should act on them.
4. **Record.** The attempt goes into the trace with its inputs, its
   candidate, what changed since the last attempt, the findings, the metrics
   and the **feedback note**: the findings grouped by cause, plus the
   proposer's own one-line reason for its next change ("legs shortened
   because `SIM_TIPS` at 2 feet down"). The note is what makes the
   loop's reasoning readable by the next iteration, the next run and a
   person.
5. **Decide.** Accept, iterate, escalate or stop (see
   [Stopping and convergence](#stopping-and-convergence)). On iterate, the
   feedback note and the open findings become the next proposal's input.

### What is recorded per iteration

One line per attempt in `.botspawn/trace.jsonl` (today's `Attempt`, extended):

| Field | Why |
|---|---|
| `run_id`, `iteration`, `stage`, `ts` | Which run, which step of it, which proposer (exists, except `stage`) |
| `goal_ref` | Hash of the description or task the attempt answers, so lessons can be matched to similar goals |
| `candidate` | The spec the proposer returned (today: `spec`) |
| `diff` | What changed from the previous candidate: modules added or removed, params changed, behaviours edited |
| `checks_run` | Which checks ran, at which tier, and how long each took |
| `findings` | All findings, hard and warning (today: `errors`) |
| `metrics`, `score` | Numbers the checks measured, and the single score the loop uses to compare candidates |
| `feedback` | The feedback note: grouped findings and the proposer's reason for its next change |
| `lessons_in_effect` | Ids of the lessons the proposer was given, so a lesson's effect can be measured |
| `versions` | Prompt version, model id, module library and validator versions, so old attempts are read in context |
| `decision` | accepted, iterate, escalated, stopped, and why |
| `artifacts` | Refs to the run directory files for this attempt (model, clip, plots) |

The trace is append-only and never edited. Everything the loop learns is
derived from it, so a better distillation can be rerun over old runs.

### From feedback to lessons

Today `Lessons` counts the most frequent `(code, hint)` pairs and prepends
them to the next prompt. That stays as the floor; the loop grows it into a
lesson store (`.botspawn/lessons.json`, readable and editable by hand):

```jsonc
{
  "id": "L-0042",
  "stage": "designer",
  "when": "walker with legs over 2x body height",           // the condition it applies to
  "rule": "start legs at about 1.5x body height; taller legs tip at 2 feet down",
  "source": {"codes": ["SIM_TIPS", "SIM_FALLS"], "runs": 7, "attempts": 19},
  "effect": {"seen_in": 5, "finding_rate_before": 0.8, "finding_rate_after": 0.2},
  "status": "confirmed"                                     // candidate | confirmed | retired
}
```

- **Distil.** After a run, the engine groups the run's findings by cause and
  writes or updates candidate lessons: frequent `(code, hint)` pairs as today,
  plus the fixes that resolved them, read from the `diff` and the feedback
  notes of the iterations where a finding disappeared.
- **Validate.** A lesson is confirmed only when runs that were given it hit
  its finding less often than runs that were not. A lesson that stops
  helping, or that a module change makes obsolete, is retired, not deleted.
- **Apply.** Confirmed lessons that match the goal and stage go into the
  proposer's prompt. Some lessons are numeric and become **priors** for the
  parameter search (good starting values and ranges for a leg's crank radius)
  instead of text.

### How the system itself evolves

The loop improves three things at three speeds:

| What improves | How | Who signs off |
|---|---|---|
| The candidate, within a run | Iterations of the cycle | The loop, by its stopping rule |
| The proposers' starting point, across runs | Lessons and priors | The loop, by lesson validation; the user can edit or retire lessons |
| The knowledge itself: modules, validators, simulator calibration | Repeated findings on one module become a module fix; a finding that real builds keep contradicting becomes a recalibration; a failure no check caught becomes a new check | A person: the loop writes the case (trace evidence, proposed change), a person reviews and merges it |

The third row is where most of the long-term quality comes from, and it is
deliberately not automatic: modules and checks are code that every later run
trusts.

### Stopping and convergence

Every loop needs a reason to stop. The engine checks, after each iteration:

- **Accept** when the candidate has no hard findings at the tiers this loop
  requires, and its score meets the goal's targets (essential features
  covered, tempo and range within tolerance). Warnings go into the report.
- **Budget** stops it: iterations, tier 2 runs, wall time and model cost,
  each set on the CLI.
- **Stagnation** stops it: the score has not improved for N iterations.
- **Repetition** escalates it: the same finding comes back K times, or the
  candidate oscillates between two states (A, B, A). The engine routes the
  finding to the other proposer (program to designer, or the reverse) or,
  when only the user can unblock it, stops and asks for a relaxed priority
  ("legs shorter than the reference" or "drop the head turn").

When the loop stops without accepting, it returns the best candidate so far
(by score) with its open findings and the feedback notes, never nothing.

### How each component plugs in

A check is anything that implements one small contract: a name, a stage, a
tier and a cost estimate, and `run(candidate, context) -> findings + metrics`.
Registering a check is all a component needs to do to join the loop.

| Check | Tier | From | Findings | Step |
|---|---|---|---|---|
| Design validators (ports, attachments, inventory, gears, torque, coverage, budget) | 0 | designer | today's codes, `DESIGN_`, `BUDGET_` | exists, extended in 3 |
| Geometry (collisions, off-grid sockets, cable reach, statics at rest) | 0 | geometry, designer | `GEOM_`, `STATIC_` | 1 |
| Kinematic simulation (range, linkage lock, self-collision, gait, stability along the cycle) | 1 | simulator | `SIM_` tier 1 | 2 |
| Buildability (blocked, floating, cables) | 1 | build planner | `BUILD_` | after 1, full in 5 |
| Program checks (unknown actions, limits, unreachable states, MicroPython) | 0 | program | `PROG_` | 4 |
| Physics simulation with the program running | 2 | simulator | `SIM_` tier 2 | 4 |
| Proportions and silhouette review | 0 and visual | designer | `FORM_` | 3 |
| Motion review against the reference clip | visual | simulator | `SIM_LOOKS_OFF` | 4 |
| Description checks | 0 | description | `DESC_` | 5 |

The proposers plug in the same way: a `Proposer` with a stage name. The
designer and the program planner can also hand a candidate to each other
through the routing in [Nested loops](#nested-loops).

## Layers and dependency rules

The code is layered. A layer may import from layers below it, never from
above, and components never import each other's internals.

```mermaid
flowchart BT
    CORE["core<br/>findings, proposer protocol,<br/>artifacts and run directory, units"]
    LOOPL["loop<br/>engine, check registry, trace,<br/>feedback, lessons, stopping"]
    KNOW["inventory<br/>parts catalog, kit inventories, overrides"]
    GEOM["geometry<br/>poses, placed parts, connectors,<br/>LDraw I/O, collisions, gear rules"]
    MODS["modules<br/>module contract and library"]
    MODEL["model<br/>ResolvedDesign: resolve, assemble,<br/>mechanism, bindings, BOM"]
    STAGES["describe · design · build · program · sim"]
    LLM["llm<br/>Claude proposers and prompts"]
    APP["pipeline and cli"]

    KNOW --> CORE
    GEOM --> KNOW
    MODS --> GEOM
    MODEL --> MODS
    LOOPL --> CORE
    STAGES --> MODEL
    STAGES --> LOOPL
    LLM --> CORE
    APP --> STAGES
    APP --> LLM
```

Rules:

- **Components talk only through artifact schemas.** Each component exposes
  its output models in its own `schema.py` (`RobotDescription`,
  `DesignProposal`, `BuildPlan`, `ProgramSpec`, `SimReport`). Other components
  may import those schemas and nothing else from it. The program stage reads
  `BuildPlan.invariants`; it does not call the build planner.
- **Only `llm/` imports an LLM SDK.** Components that need a model take a
  `Proposer` (the protocol that exists today in `loop.py`), so tests use
  scripted proposers and no test needs a key. This is the rule the current
  code already follows.
- **Only `geometry/` imports pyldraw3.** Everything else uses our own `Pose`,
  `PlacedPart` and sub-model types, so the GPL toolkit is swappable and its
  API changes stay in one place.
- **Only `sim/` imports MuJoCo**, behind the `sim` extra (step 4). Step 2's
  tier 1 is pure Python on our own linkage solver (`model/linkage.py`);
  pylinkage is a dev-only test oracle and leggedsnake is not used.
- **Every component reaches the loop the same way.** Proposers implement
  `Proposer`, checks implement the check contract, and both register with
  `loop/`. The loop engine knows nothing about LEGO; it runs cycles, records
  them and learns from them.
- **`pipeline/` is the only place that knows the order of the components** and
  where findings are routed. Components are functions from artifacts to
  artifacts plus findings; they do not call each other.

These rules can be enforced later with an import-linter contract in CI.

## The module contract

Modules are where most of the domain knowledge lives, and every component
consumes some part of them. A module grows from one output today to five,
each added by the build step that needs it.

```mermaid
flowchart LR
    P["params<br/>chosen by the LLM"] --> M{{"Module"}}
    M -- "resolve, exists" --> R["ResolvedModule<br/>parts, sockets, devices,<br/>gear pairs, geometry numbers"]
    M -- "place, step 1" --> L["LDraw sub-model<br/>placed parts + posed sockets"]
    M -- "mechanism, step 2" --> K["MechanismFragment<br/>bodies, joints, motor-to-joint ratios"]
    M -- "driver, step 4" --> A["Actions and queries<br/>walk, aim_at, distance"]
    M -- "build_steps, step 5" --> B["Build order<br/>sub-builds, align steps"]

    R --> DES2["designer validators"]
    L --> DES2
    L --> BLD["build planner"]
    K --> SIM2["simulator"]
    A --> PRG["program stage"]
    B --> BLD
```

| Output | Consumed by | Added in step | Spec |
|---|---|---|---|
| `resolve(params) -> ResolvedModule` | designer validators, codegen | exists | [What exists today](#what-exists-today) |
| `place(params) -> SubModel` with posed sockets | designer geometry checks, assembly, renders, build planner | 1 | step 1 design doc; [designer.md](designer.md#modules-extended) |
| `mechanism(params) -> MechanismFragment` | simulator tiers 1 and 2, statics | 2 | [designer.md](designer.md#modules-extended), [simulator.md](simulator.md), [design/02-legs.md](design/02-legs.md#the-mechanism-contract) |
| `driver` (actions, queries, limits, Pybricks implementation) | program stage, codegen | 4 | [program.md](program.md#2-actions-and-queries-code-shipped-with-modules) |
| `build_steps(params) -> BuildSteps` | build planner | 5 | [build-instructions.md](build-instructions.md#modules-ship-a-build-order) |

Step 2 built `mechanism` for legs, plus three companions on `Module`:
`planar(params) -> PlanarMechanism` (the legs, side phase and centre of mass
from the parameters alone, so tier 1 runs without placed parts),
`search_space(params)` for the L2 search and `leg_sheet(params)` for the
printed foot path. The fragment carries a leg as a planar linkage (dyad
chains) plus the crankshaft that drives it; links map to bodies, joints to
revolute joints and dyads to loop closures, so step 4 reads it through an
adapter rather than changing it.

Two contract rules follow from "one source of truth":

- **Part counts are derived from placement** once `place` exists, so
  `ResolvedModule.parts` and the sub-model cannot disagree.
- **Every output names things by the module's local ids** (`legs/beam_upper`,
  `legs.left_crank`), which survive parameter changes. Instance ids from the
  `RobotSpec` prefix them at assembly time.

A module is "pre-validated" when its tests show, for its default and boundary
parameters: it resolves, it fits the kit on its own, its placed parts do not
collide, its mechanism moves through its range, its build order is buildable,
and its driver runs against the simulator's `pybricks` shim. Each step adds
the test for the output it introduces.

## Artifacts and contracts between components

Every artifact carries `schema_version` and references (`*_ref`) to the
artifacts it was made from. A reference is a path plus a content hash, so a
stage can tell when an input changed under it and its own output is stale.

| Artifact | Producer | Consumers | Format | Key contents |
|---|---|---|---|---|
| `refs/` (images, keyframes, contact sheets) | description (preprocess) | description, simulator visual review | PNG, JSON index | Input ids (`img_01`, `clip_01`), timestamps |
| `RobotDescription` | description | user, designer, program, simulator | `description.json` | form, motions, sounds, signals, behaviours, priorities, uncertainties; evidence and confidence per feature |
| `RobotSpec` | designer (LLM) | everything, via `ResolvedDesign` | inside `design.json` | modules, params, `attach_to`, ports, coverage. The only thing the designer's LLM writes |
| `DesignProposal` | designer | user, pipeline | `design.json` | spec, allocation, tuned params, scores, report, artifact refs |
| `ResolvedDesign` | `model/` (code) from a `RobotSpec` | build, program, simulator, designer checks | in memory; written out as the next four files | resolved modules, placed model, mechanism, bindings, BOM |
| Placed model | `model/` | renders, build planner, vision review | `model.mpd` (LDraw) | One sub-model per module instance at its socket pose |
| Mechanism | `model/` | simulator | `mechanism.json` | bodies (mass, collision boxes), joints, loop constraints, motors with joint and ratio, sensor poses. Step 2 writes each module's fragment with the spec hash and the geometry fingerprint, schema 0 (no stable schema until step 4) |
| Tier 1 result | simulator | user, designer search | `tier1.json`, `foot_path.svg` | rest samples, foot paths, findings with phases; one leg's foot path at 1:1 for checking a real leg |
| Bindings | `model/` | program, simulator shim | inside `mechanism.json` and `ProgramSpec` | device, port, kind, direction, ratio, joint, limits |
| BOM | `model/` | user, inventory check | `bom.json` | part id → quantity, against the kit |
| `BuildPlan` | build | user, program, simulator | `buildplan.json` + `model_steps.mpd` | steps, sub-builds, cables, **invariants** (crank phase, start pose) |
| `ProgramSpec` | program | codegen, simulator | `program.json` | bindings, actions, behaviours, tunables, assumptions, safety, tests |
| Program | program (codegen) | simulator, the brick | `main.py` | Pybricks, runs unchanged in both |
| Scenarios | simulator, from `ProgramSpec.tests` | simulator | inside `program.json` | scene, duration, expectations |
| `SimReport` | simulator | user, pipeline | `sim/report.json` + clips, plots | tiers run, metrics per scenario, findings, verdict |
| Design report | designer, at the end | user | `report.md` | kept, faked, dropped and why; sim verdict; open uncertainties |
| Trace | every loop | `Lessons`, debugging | `.botspawn/trace.jsonl` | one line per attempt: stage, input refs, output, findings |

Three contracts carry most of the coupling, so they are worth stating
plainly:

- **Coverage** (designer → program, report): every feature id in the
  description is `built`, `faked` (with the simplification) or `dropped`
  (with a reason). The program implements exactly the kept and faked
  behaviours; `PROG_COVERAGE` checks it.
- **Bindings** (model → program, simulator): the program commands joints in
  joint units (`neck.aim_at(30)` is 30° of head yaw), and the bindings turn
  that into motor degrees with the design's ratios and limits. The shim uses
  the same bindings to map a port to a simulated joint.
- **Invariants and start pose** (build → program, simulator): the build plan
  is the only place they are defined; the program lists them as assumptions
  and the simulator starts every scenario from them.

## The shared finding format

Today every validator returns
`ValidationError{code, message, module, hint, severity}` and `Lessons` counts
`(code, hint)` pairs. That shape stays. Proposed additions, all optional, so
existing validators and traces keep working:

```jsonc
{
  "code": "SIM_STALL",
  "message": "walk_straight: left leg motor at its torque limit for 1.8 s",
  "module": "legs",                  // offending module instance, as today
  "hint": "Use a higher reduction or shorten the legs.",
  "severity": "error",               // error | warning, as today

  // proposed additions
  "stage": "simulator",              // description | designer | build | program | simulator
  "tier": 2,                         // simulator only: 0 static, 1 kinematic, 2 dynamic, 3 structural
  "scenario": "walk_straight",       // simulator and program tests
  "route": "designer",               // who should act; defaults from the code prefix
  "evidence": ["sim/walk_straight.mp4"],
  "location": {                      // where in the placed model (step 1, geometry)
    "instances": ["legs"],
    "parts": ["legs/beam_left"],
    "holes": [{"part": "legs/beam_left", "number": 3}],
    "at_ldu": [40.0, -12.0, 0.0]
  }
}
```

Routes are `designer`, `description`, `program`, `module_author` and
`report`. `module_author` means the finding is a bug in a module's own code
(its `place()` or its gear pairs): the proposer never sees it, `Lessons`
never counts it, and the loop stops instead of retrying. Step 1 added it and
`location`, and moved the type to `core/findings.py`; see
[design/01-geometry.md](design/01-geometry.md#the-finding-shape).

Codes keep their prefixes, and the prefix gives the default route:

| Prefix | Raised by | Default route |
|---|---|---|
| `DESC_` | description checks | description |
| Today's codes (`PORT_`, `ATTACH_`, `ROOT_`, `SOCKET_`, `GEAR_`, `TORQUE_`, `DRIVE_`, `INVENTORY_`, `TASK_`, `SPEC_`, `UNKNOWN_MODULE`, `BAD_PARAMS`, `DUPLICATE_INSTANCE_ID`) | designer validators | designer |
| `DESIGN_`, `BUDGET_`, `GEOM_`, `STATIC_`, `FORM_` | designer validators (new) | designer |
| `BUILD_` | build planner | designer (`BUILD_HIDDEN`, `BUILD_STEP_TOO_BIG`: layout or module author) |
| `PROG_` | program checks | program |
| `SIM_` body codes (`FALLS`, `STALL`, `NO_PROGRESS`, `LINKAGE_LOCK`, `BRANCH_FLIP`, `LOW_TRANSMISSION`, `SELF_COLLISION`, `RANGE_SHORT`, `ROCK`, `TIPS`, `BELLY_CONTACT`, `SOCKET_OVERLOAD`) | simulator | designer |
| `SIM_` behaviour codes (`BEHAVIOUR_MISMATCH`, `TEMPO`) | simulator | program first, then designer |
| `SIM_LOOKS_OFF`, `FORM_SILHOUETTE` | vision reviews | report only (warnings) |

Exceptions to the prefix default, which route to `module_author`:
`DESIGN_CHECK_FAILED` (a check or a module's `place()` crashed),
`GEAR_MESH_DISTANCE` (a module's gear pair is at the wrong distance, which no
parameter controls any more) and every `GEOM_` code except `GEOM_COLLISION`,
which sets its route per finding (`module_author` inside one instance,
`designer` between instances).

Today's unprefixed codes stay as they are: renaming them would split the
lesson counts in existing traces. New codes always take a stage prefix.

`Lessons` keeps counting `(code, hint)`, now scoped by `stage`, so the
program planner sees program lessons and the designer sees design lessons.
The richer lesson store is described in
[From feedback to lessons](#from-feedback-to-lessons).

## Nested loops

The learning loop runs at several speeds at once. Each row below is one use
of the same engine (or of its search mode, for numeric parameters), with its
own proposer, checks and budget; all of them write to the same trace and
feed the same lesson store.

```mermaid
flowchart LR
    subgraph L1["L1 inner, seconds"]
        PR["proposer"] --> SV["static validators"]
        SV -- "findings" --> PR
    end
    subgraph L2["L2 parameter search, seconds to minutes"]
        SR["search over numeric params"] --> T1["sim tier 1, kinematic"]
        T1 -- "score" --> SR
    end
    subgraph L5["L5 buildability, seconds"]
        RDS["resolved design"] --> BP["build planner"]
        BP -- "BUILD_* findings" --> RDS
    end
    subgraph L4["L4 program, seconds to minutes"]
        PS["ProgramSpec"] --> RUN["dry run, tuning, scenarios"]
        RUN -- "behaviour findings" --> PS
    end
    subgraph L3["L3 design and physics, minutes"]
        DP["design proposal"] --> T2["sim tier 2 and visual review"]
        T2 -- "body findings" --> DP
    end
    L1 --> L2 --> L5 --> L4 --> L3
```

| Loop | Between | Speed | Runs | Exists |
|---|---|---|---|---|
| L1 inner | designer proposer ↔ static validators (also describer ↔ `DESC_*`, program planner ↔ `PROG_*`) | seconds | every attempt | yes, for the designer |
| L2 parameter search | numeric module params ↔ simulator tier 1 | seconds to minutes | after L1 passes | yes, for the walker (`botspawn tune`, step 2); priors in step 3 |
| L5 buildability | resolved design ↔ build planner | seconds | after L2, before any physics | no (checks after step 1, full planner in step 5) |
| L4 program | `ProgramSpec` ↔ static checks, dry run, tunables search, tier 2 scenarios | seconds to minutes | after a design passes L5 | no (step 4) |
| L3 design and physics | design proposal ↔ simulator tier 2 and visual review | minutes | on the best candidate only, with a run budget | no (step 4) |
| L6 human | user ↔ description, report, renders, clip | minutes to days | at the description and at the end | no |
| L7 outer | trace → lessons and priors → next run's proposers | across runs | always | yes, as frequency counts |

Routing rules, owned by `pipeline/` and applied by the engine's escalation
step:

- A finding goes to its `route`. A program-first finding that the program
  stage cannot fix in a few attempts (a budget on the CLI) is re-routed to the
  designer with the program's attempts attached, because the cause is likely
  the body (a sensor in the wrong place).
- A change made by the program stage never re-runs the designer, the build
  planner or the instructions. A change made by the designer re-runs
  everything downstream of the resolved design.
- Warnings never block. They go into the report.
- Every loop has a budget and a stopping rule, as in
  [Stopping and convergence](#stopping-and-convergence). It never loops
  silently and never ends with nothing.

## One design session, end to end

What `botspawn` will do for "make an AT-AT", in order. Each line names the
component, the loop it runs in and what it writes.

1. **Describe** (description, L1 against `DESC_*`): keyframes and contact
   sheets from the clips, then `description.json`.
2. **Review** (user, L6): the user edits priorities and must-nots.
3. **Allocate and compose** (designer, L1): budget allocation, then a
   `RobotSpec` that passes the static validators.
4. **Tune** (designer, L2): numeric parameters searched against tier 1
   metrics derived from the description (tempo, range, gait, proportions).
5. **Resolve and assemble** (model): `model.mpd`, `mechanism.json`, `bom.json`.
6. **Check buildability** (build, L5): plan the build order; `BUILD_*` errors
   go back to step 3. The plan's invariants and start pose are written now,
   because steps 7 and 8 need them; the instruction pages are not.
7. **Program** (program, L4): `program.json` and `main.py`, static checks, dry
   run, tunables search.
8. **Simulate** (simulator, L3): tier 2 scenarios and the visual review on the
   best candidate. Body findings to step 3, behaviour findings to step 7.
9. **Dress** (designer): shells added for the look, then steps 5 to 8 again,
   because shells add mass and can block cables.
10. **Produce the deliverables** (build), once, for the accepted design:
    step renders, instructions as HTML (PDF if LPub3D batch mode works),
    the 3D viewer.
11. **Report** (designer): `report.md`: kept, faked, dropped, sim verdict,
    open uncertainties, with the clip and the renders.

For a plain task ("follow a black line") steps 1, 2 and 9 are skipped and
the task string goes straight into step 3, as `botspawn design` works today.

## Run directory

One session writes one directory, so a run can be inspected, diffed, edited
by hand and resumed.

```
.botspawn/
  trace.jsonl              # all attempts, all stages, all runs (exists)
  cache/ldraw/             # LDraw and LDCad shadow libraries, downloaded at setup
out/<run-id>/
  refs/                    # inputs and keyframes (never committed)
  description.json
  design.json              # DesignProposal, including the RobotSpec
  model.mpd  mechanism.json  bom.json
  findings.json  tier1.json  foot_path.svg   # botspawn validate / sim (steps 1 and 2)
  renders/                 # review viewpoints
  buildplan.json  model_steps.mpd
  program.json  main.py
  sim/report.json  sim/*.mp4  sim/*.png
  instructions/            # HTML steps, PDF, viewer
  report.md
```

Each stage can be run on its own from the files (`botspawn describe`,
`botspawn design`, `botspawn build`, `botspawn program`, `botspawn simulate`), and `botspawn run`
chains them. Resuming means re-running from the first stage whose inputs'
hashes changed.

## Package layout

Proposed target layout, mapped to the components. It is reached step by
step, not in one move: each package is created by the step that first needs
it, and existing files move only when the step that touches them starts. The
loop engine is the core, and every step plugs a check into it; steps 1 and 2
each deferred its extraction (step 2 made `loop.py` a package, with the old
loop in `loop/design.py` and a generic `loop/search.py`), so it moves in
step 3, which reuses `search.py`.

```
src/botspawn/
  core/                    # shared types, no domain knowledge
    findings.py            #   ValidationError (finding) + default routes (built in step 1)
    proposer.py            #   Proposer protocol, ScriptedProposer, base context
    artifacts.py           #   schema_version, refs with hashes, run directory
    units.py               #   studs, LDU, mm, degrees
  loop/                    # the learning loop: the core of the system
    engine.py              #   propose -> check -> findings -> record -> decide (from loop.py)
    checks.py              #   check contract and registry, ordered by tier and cost
    trace.py               #   Attempt record, append-only trace (from loop.py)
    feedback.py            #   feedback notes: findings grouped by cause, the proposer's reason
    lessons.py             #   lesson store: distil, validate, apply, retire (from loop.py)
    search.py              #   discrete search with staged gates (built in step 2); priors in step 3
    design.py              #   step 1's design loop, until the engine is extracted (step 2)
    stopping.py            #   accept, budget, stagnation, repetition, escalation
  inventory/               # parts knowledge (exists)
    parts.py  catalog.py   #   Part, Inventory, Catalog (exist)
                           #   (the real kit inventory is imported once by scripts/import_inventory.py)
  geometry/                # built in step 1, see design/01-geometry.md
    units.py  pose.py      #   LDU, half-LDU, gear centre distance; 24-rotation poses
    types.py  table.py     #   connectors, placed parts, joints, sub-models; table.json
    seat.py  checks.py     #   place a part by a connector; joints, collisions, gear meshes
    mpd.py                 #   write model.mpd (pyldraw3 runs only in scripts/extract_geometry.py)
  modules/                 # the module library (exists)
    base.py                #   Module contract: resolve, place, mechanism, driver, build_steps
    drivebase.py  sensors.py  arms.py      # today's library.py, split by family
    locomotion/  joints/  shells/  transmission/   # new families, one per step that needs them
                           #   (locomotion/ built in step 2: walker4.py, links.py, frame.py)
  model/                   # the one source of truth, used by every component
    resolve.py             #   RobotSpec -> resolved modules (from validators/base.py)
    assemble.py            #   sub-models at socket poses -> model.mpd
    linkage.py             #   planar linkages, solver, leg templates (built in step 2)
    mechanism.py           #   MechanismFragment, PlanarMechanism (step 2); joined -> mechanism.json later
    bindings.py            #   devices, ports, ratios, joints, limits
    bom.py
  describe/                # component 1 (step 5)
    schema.py  preprocess.py  describer.py  checks.py  render_task.py
  design/                  # component 2
    schema.py              #   RobotSpec (from spec.py), DesignProposal, coverage
    checks/                #   today's validators/base.py, split: ports, attachments,
                           #   inventory, gears, torque, coverage; then budget, geometry, statics, form
    loop.py                #   run_design_loop (from loop.py)
    allocate.py  aesthetics.py  report.py   # tune lives in sim/tune.py since step 2
  sim/                     # component 3 (tier 1 in step 2, tier 2 in step 4)
    kinematic.py  rest.py  tune.py  report.py   #   tier 1, the walker's search gates, outputs (step 2)
    schema.py  mjcf.py  dynamic.py  scenarios.py  review.py  findings.py
    pybricks_shim/
  build/                   # component 4 (checks once step 1 geometry exists, pages in step 5)
    schema.py  blocking.py  plan.py  layout.py  render.py  checks.py
  program/                 # component 5 (step 4)
    schema.py  planner.py  drivers.py  checks.py  tune.py
    codegen/pybricks.py    #   from codegen/pybricks.py
  media/                   # keyframes, contact sheets, renders for vision review;
                           #   shared by describe, design (silhouette) and sim (visual review)
  llm/                     # the only package that imports an LLM SDK
    claude.py              #   ClaudeProposer (from proposers.py)
    prompts/               #   one prompt per stage
  pipeline/                # order of stages, routing of findings, budgets, resume
  cli.py                   # `botspawn describe | design | build | program | simulate | run | lessons | library`
data/
  parts.json               # catalog, extended with geometry, connections, mass, role
  inventories/45544-45560.json   # the owner's kit, imported in step 1 (31313.json: old seed)
  overrides/               # our connector overrides for EV3 parts the shadow library misses
tests/                     # mirrors src/; tests/golden/ holds hand-written descriptions (AT-AT, ...)
```

What moves where, and when:

| Today | Target | When |
|---|---|---|
| `spec.py` (`RobotSpec`, `ModuleInstance`, `Port`) | `design/schema.py`, with `Port` in `model/bindings.py` | step 3 (the LLM designer extends the spec) |
| `loop.py`: `Trace`, `Attempt`, `Lessons` | `loop/trace.py`, `loop/lessons.py` | first new check (step 1's geometry, unless its design doc defers it) |
| `loop.py`: the cycle inside `run_design_loop` | `loop/engine.py`, with checks registered instead of one `validate` call | first new check (step 1's geometry, unless its design doc defers it) |
| `loop.py`: `ProposalContext`, `Proposer` | `core/proposer.py` (base) + `design/loop.py` (design context) | first new check (step 1's geometry, unless its design doc defers it) |
| `loop.py`: `run_design_loop` | `design/loop.py`, a thin wrapper that sets up the engine for the designer | first new check (step 1's geometry, unless its design doc defers it) |
| `proposers.py`: `ScriptedProposer` | `core/proposer.py` (tests use it everywhere) | same as `Proposer` |
| `proposers.py`: `ClaudeProposer`, `extract_json` | `llm/claude.py` | step 3 |
| `validators/base.py`: `ValidationError` | `core/findings.py` | when the first non-designer check is written |
| `validators/base.py`: `ResolvedSpec`, `resolve_spec` | `model/resolve.py` (as part of `ResolvedDesign`) | step 1, if its design doc puts placement in the resolved design; otherwise step 2 |
| `validators/base.py`: checks | `design/checks/*.py` | step 3 |
| `modules/library.py` | `modules/<family>.py` | the step that adds a family (step 2 adds `locomotion/`) |
| `codegen/pybricks.py` | `program/codegen/pybricks.py` | step 4 |
| `inventory/` | stays | |

Each move leaves a one-line re-export at the old path until nothing imports
it, so tests and the CLI keep working through the transition.

Optional extras in `pyproject.toml`, one per heavy dependency group:
`llm` (exists: anthropic), `geometry` (pyldraw3, and trimesh/python-fcl if
needed), `sim` (mujoco, from step 4; pylinkage is a dev dependency only), `render` (LDView and Blender
wrappers), `media` (ffmpeg is a system tool; the extra holds its Python
helpers).

## What exists today

The design loop for plain tasks:

```
task ──► Proposer ──► RobotSpec ──► resolve + validate ──► clean? ──► spec.json + main.py + bom.json
             ▲                           │
             └──── findings (+ lessons) ─┘
```

- `RobotSpec` is the only thing the LLM produces: modules by id, parameters,
  `attach_to`, ports. It never emits part placements.
- `Module.resolve(params) -> ResolvedModule` returns part counts, sockets
  (name, kind, load capacity), `mounts_on`, devices, gear pairs and the
  geometry numbers codegen reads. Parameter specs carry choices and ranges, so
  bad parameters fail in `resolve_with_defaults`, before any validator.
- Validators are pure functions `ResolvedSpec -> list[ValidationError]`:
  ports, attachments, inventory, gear mesh distance and buildability,
  torque, drive speed, keyword task coverage.
- The `hint` is written for the proposer ("Attach sensor.ir_front to
  another socket than top."). `Lessons` surfaces the most frequent
  `(code, hint)` pairs from `.botspawn/trace.jsonl` in the next run's prompt.
  This is the first version of the learning loop: propose, validate, feed
  the findings back, record every attempt, learn across runs.
- Pybricks codegen reads ports and geometry from the same `ResolvedSpec`, so
  the program cannot drift from the design.

Since then, step 1 ([design/01-geometry.md](design/01-geometry.md)) added
placed parts, `model.mpd` and the `GEOM_*` checks, and step 2
([design/02-legs.md](design/02-legs.md)) added the four-legged walker
(`locomotion.walker4_crank`), the mechanism model in `model/`, tier 1 of the
simulator, the L2 search, and two commands: `botspawn sim` (geometry and
tier 1, with `tier1.json`, `mechanism.json` and `foot_path.svg`) and
`botspawn tune` (search one instance's leg parameters).

Decided by the component specs (formerly open here): attachment points are
named sockets that carry grid poses ([designer.md](designer.md#modules-extended));
the simulator is MuJoCo with module-level mechanisms
([simulator.md](simulator.md)); instructions use our own step ordering
written as LDraw steps ([build-instructions.md](build-instructions.md));
programs come from a `ProgramSpec` ([program.md](program.md)); the geometry
layer is pyldraw3 under GPL-3.0 ([prior-art.md](prior-art.md#licences)).

## How the step design docs hang off this one

Each step of the build order gets one design doc under `docs/design/`,
written with the Elephant-Goldfish workflow. A step doc refers to the
sections here for the shared contracts and only specifies what its step adds.
If a step needs to change a shared contract (the finding format, the module
contract, an artifact), the change is made here first and the step doc links
to it, so the next step starts from the current version.

| Step | Packages it creates or changes | Shared contracts it defines or extends |
|---|---|---|
| 1. Geometry | `geometry/`, `inventory/` (real kit, 45544 + 45560), `modules/base.py` (`place`), possibly `model/` | Pose and placed-part types, socket poses, the placed sub-model, the `place` output, `GEOM_*` findings |
| 2. Leg module + kinematic sim | `modules/locomotion/`, `model/linkage.py`, `model/mechanism.py`, `sim/kinematic.py`, `sim/rest.py`, `sim/tune.py`, `sim/report.py`, `loop/search.py` | `MechanismFragment`, `PlanarMechanism`, `mechanism.json`, `tier1.json`, tier 1 metrics and their `SIM_*` codes, the L2 search |
| 3. LLM designer with shells | `design/`, `llm/`, `modules/shells/` | `DesignProposal`, coverage, allocation, `BUDGET_*`, `FORM_*`, the design report |
| 4. Codegen + MuJoCo | `program/`, `sim/dynamic.py`, `sim/pybricks_shim/`, `pipeline/` | `ProgramSpec`, bindings, module drivers, `SimReport`, finding routing |
| 5. Description + instructions | `describe/`, `media/`, `build/` pages | `RobotDescription`, `BuildPlan` with invariants, `build_steps` |

Each step also grows the learning loop, because each step adds a check:

| Step | The loop gains |
|---|---|
| 1. Geometry | `rules_version` and `checks_run` in the trace; routes; `GEOM_*` checks; the engine and check registry move to step 2 ([design/01-geometry.md](design/01-geometry.md#the-loop)) |
| 2. Leg module + kinematic sim | A generic L2 search with staged gates; tier 1 checks with sub-steps; findings that name the parameter and direction. Priors, the score, stagnation and repetition stopping move to step 3 |
| 3. LLM designer | The lesson store with distillation and validation; feedback notes written by the proposer; budget and coverage checks |
| 4. Codegen + MuJoCo | A second user of the engine (the program planner); routing and escalation between designer and program; tier 2 and visual checks |
| 5. Description + instructions | A third user (the describer); buildability checks in full; the human loop (L6) wired to the trace, so user edits are recorded as feedback too |

Buildability checks (`BUILD_BLOCKED`, `BUILD_FLOATING`, `BUILD_CABLE`) need
only placed parts and their insertion axes, so they can start as soon as
step 1's geometry exists, well before step 5 makes pages.

## Open questions

1. **Geometry contracts.** Closed by
   [design/01-geometry.md](design/01-geometry.md#units-frame-and-poses):
   half-LDU integer poses with 24 rotations, socket and mount frames on the
   10 LDU grid, `place(params) -> SubModel`. `ResolvedSpec` stays in
   `validators/base.py` with an `.assembly` field until step 2.
2. **Name of the finding type.** `ValidationError` clashes with pydantic's own
   `ValidationError` (`loop.py` already imports pydantic's as
   `PydanticError`). Renaming it to `Finding` when it moves to `core/` would
   remove the clash; the JSON shape and the trace stay the same.
3. **Where the mechanism model lives.** Closed by
   [design/02-legs.md](design/02-legs.md#the-mechanism-contract): in
   `model/` (`model/linkage.py`, `model/mechanism.py`);
   [simulator.md](simulator.md#implementation-sketch) now says so.
4. **Pipeline engine.** A plain Python function per stage plus a resume rule
   based on input hashes, or a small task graph with caching. Plain functions
   first; revisit if runs get slow.
5. **Lessons scope.** Per stage only, or also cross-stage rules ("IR in a
   turret: scan then aim" is a program lesson the designer could also use
   when it places the sensor).
6. **Behaviour plan.** [program.md](program.md) moved behaviours from the
   designer's `spec.behaviours` into `ProgramSpec`; the designer keeps
   coverage. [designer.md](designer.md#output-designproposal) still shows
   `behaviours` inside the spec and should be aligned in step 3.
7. **Extra parts.** Deferred. Both options (declared extras, or minimised
   extras the user accepts) only change which `Inventory` the designer and the
   inventory check are bound to: an inventory that layers extras over the kit
   fits the current contract.
8. **Pybricks firmware.** v4 (native on the EV3, async multitasking) or the
   ev3dev-based 2.0. Decided in step 4; only `program/codegen` and the shim
   depend on it.
9. **Lesson validation.** How many runs a lesson needs before it counts as
   confirmed, and whether to test lessons on purpose (run the same goal with
   and without a lesson) or only measure them on ordinary runs.
10. **Bad lessons.** A wrong lesson repeats its mistake in every later run.
    Retiring on measured effect is the main guard; whether the user should
    also review new lessons before they are confirmed is open.
11. **Feedback note authorship.** Whether the proposer writes the reason for
    its next change (cheap, but self-reported) or the engine infers it from
    the diff and the findings that disappeared (objective, but shallower).
    Both are proposed; which one lessons trust more is to be measured.
12. **Single package.** One Python distribution with extras (proposed), or
   separate packages per component. One package until a component needs to
   be released or run on its own.
