# Simulator stage (spec)

> Status: tier 1 (kinematic) is implemented for the four-legged walker in
> step 2, see [Tier 1 as built](#tier-1-as-built-step-2) and
> [design/02-legs.md](design/02-legs.md). Tiers 2 and 3 and the visual
> review are a proposal. The simulator takes a
> `DesignProposal` from the [designer](designer.md) and returns findings in the
> same `ValidationError` shape the design loop already uses, so its criticism
> goes straight back to the designer. Upstream of both is the
> [description stage](description-stage.md).

## Purpose

Find out whether a design works **before anyone spends an afternoon building
it**. For the AT-AT that means: does it stand up, does it actually walk
forward, does it walk like the reference (slow, heavy, the right feet down),
does the head turn its full range without hitting the body, do the motors keep
up without stalling, and does the program do the right thing when something
appears in front of it.

The simulator is a **critic**, not a second designer. It runs the design,
measures it against the description, and says what is wrong and what to try.
The designer decides what to change.

```
DesignProposal ──► build sim model ──► scenarios ──► run (program in the loop) ──► metrics ──► findings
  (mechanism,         (bodies, joints,    (from the        tiers 0-3                 vs the       │
   program, model)     motors, sensors)    description)                              description  │
        ▲                                                                                         │
        └───────────────────────── SIM_* errors with hints ───────────────────────────────────────┘
```

## How it relates to what exists

| Exists today | Kept | Where it must go further |
|---|---|---|
| Deterministic validators on a `ResolvedSpec`, returning `ValidationError{code, message, module, hint, severity}` | The contract. Every simulator finding is a `ValidationError`; the proposer and `Lessons` need no change to consume it | Checks over **time and motion**, not just the resting design |
| `check_torque`: payload × arm vs rated torque, and drive speed from free rpm and wheel size | The motor numbers (`MOTOR_SPECS`: large 20 N·cm rated / 170 rpm, medium 8 N·cm / 250 rpm) seed the motor model | Real loads come from the simulation, including dynamic ones (a leg lifting the body), not one hand-written formula per module |
| Pybricks codegen | The generated `main.py` is what gets simulated, unchanged | A fake `pybricks` package so the same file runs against the simulation |
| `.botspawn/trace.jsonl` and `Lessons` | Simulator attempts are logged the same way | Findings carry the tier that produced them and a link to the run's artifacts |
| README items 4 and 5 ("render-and-look", "simulation") and the open question "GearsBot-style JS sim, MuJoCo, or Webots" in `architecture.md` | | This spec answers that question (MuJoCo, below) |

## Where we looked

Before choosing an approach we looked at what exists for modelling and
simulating LEGO builds:

| What | What it does | What it means for us |
|---|---|---|
| [LDraw](https://library.ldraw.org/) parts library | Open, community-maintained geometry for nearly every LEGO part, including EV3 motors, sensors and the brick; the `.mpd` format is the common exchange format | Our model format. Gives meshes and bounding boxes, but no mass, joints or physics. |
| [LDCad snapping metas](https://wiki.ldraw.org/wiki/Part_Snapping_Language_Extension) | `SNAP_CYL` / `SNAP_CLP` / `SNAP_FGR` / `SNAP_GEN` lines describing where parts connect (pin holes, axles, clips) with gender and grid. Unofficial extension written for LDCad, revision 1 (2019) | Source of truth for "how parts combine" in the parts catalog. Coverage of our kit must be checked. |
| [BrickLink Studio](https://studiohelp.bricklink.com/hc/en-us/articles/6501498505111-Stability-check) | Free LEGO CAD with a stability check (marks under-connected parts and unsupported groups; the help page calls it conservative), a connectivity check and an instruction maker | Good for people designing modules by hand and for instructions. Its help page mentions no API, so it cannot be in an automated loop. It checks static connection, not motion. |
| [BrickGPT](https://arxiv.org/abs/2505.05469) (CMU, ICCV 2025) | A fine-tuned LLM generates studded-brick structures brick by brick from text; each brick is checked for collisions and inventory, and the whole structure for static stability (force and torque balance per brick); unstable parts are rolled back and regenerated | Strong precedent for "LLM proposes, physics checks, roll back". Studded bricks on a grid, not Technic, and nothing moves. Useful later for shells; its loop design matches ours. |
| [StableLego](https://arxiv.org/abs/2402.10711) | Stability analysis of stacked brick assemblies as a force-balance optimisation; validated on 225 real builds (one wrong) | Same family as BrickGPT's check. Only cubic studded bricks, so not directly usable for Technic pin joints. |
| [LTRON](https://github.com/aaronwalsman/ltron) | A learning environment for building and reverse-engineering LEGO models, built on LDraw with connection points | Shows LDraw + snap points is workable as a machine-readable model. Not a physics simulator. |
| [GearsBot](https://github.com/QuirkyCort/gears) | Browser EV3 simulator (Babylon.js 3D, Bullet via Ammo.js), runs ev3dev Python with early Pybricks support. GPL-3.0 | Closest to "run EV3 code against a robot", but its robots are configured from its own component set, not arbitrary mechanisms like leg linkages, and it lives in the browser. Its sensor and motor behaviour is a useful reference. |
| ev3dev simulators (ev3devsim, nbev3devsim) | 2D top-down simulators for teaching ev3dev Python | Too simple: no legs, no 3D. |
| [`nxt_lxf2urdf`](https://mirror.umd.edu/roswiki/nxt_lxf2urdf.html) (ROS, end of life) | Converted LEGO Digital Designer NXT models to URDF robot descriptions | Prior art for exactly "LEGO model → robot description for a simulator", at the level of named components rather than individual parts. Same idea as our module-level mechanism. |
| [MuJoCo](https://github.com/google-deepmind/mujoco) | Open-source (Apache 2.0) rigid-body physics engine with a Python API; joints, contacts, actuators with force limits, and equality constraints that close kinematic loops | Our pick for dynamics, see below. |
| PyBullet, Webots, Gazebo | General robot simulators | Workable, but heavier (Webots, Gazebo) or less actively developed (PyBullet) for a pure-Python, headless, many-runs loop. |

Two conclusions:

1. **Nobody simulates arbitrary Technic mechanisms from raw parts.** Physics
   at the level of individual pins and beams would be slow and fragile (LEGO
   joints have slop and friction no engine models well). So, like
   `nxt_lxf2urdf`, we simulate at the **module level**: each module ships its
   own small mechanism model (bodies, joints, motors), written by the module
   author. This is the same "pre-validated module" bet the design loop
   already makes.
2. **The useful precedent is the loop, not the engine.** BrickGPT's
   propose → physics check → roll back → regenerate is our design loop with a
   physics validator in it. That is what this spec builds.

## Inputs

| Input | From | Notes |
|---|---|---|
| `mechanism.json` | designer | Bodies with mass and collision boxes, joints, closed-loop constraints, motors and the joint each drives through a ratio, sensor poses. Joined from each module's `MechanismFragment` at its socket pose. In step 2 the fragment holds legs as planar linkages (dyad chains) plus crankshafts, and the file has no stable schema; step 4 adds an adapter to bodies and joints. |
| `main.py` | [program stage](program.md) | The Pybricks program, unchanged. Its tests are where the behaviour scenarios come from. |
| `model.mpd` | designer | Only for rendering; physics does not read it. |
| Start pose | [build plan](build-instructions.md#build-invariants-and-the-start-pose) | Joint angles every scenario starts from, the same ones the builder sets and the program assumes. |
| `RobotDescription` | description stage | Where the targets come from (tempo, range, gait, behaviours, priorities). |
| Scenarios | generated from the description, editable | See below. |

## Fidelity tiers

Run cheap checks first, and only spend time on expensive ones when the cheap
ones pass. A design that fails tier 1 never reaches tier 2.

### Tier 0: static (milliseconds)

The designer's validators: ports, budget, inventory, gears, geometry at rest,
static tipping, socket load. Already in the inner loop; listed here because
the simulator reports them alongside the rest.

### Tier 1: kinematic (seconds)

Turn the motors through their program-driven motions with **no forces**:
gravity and contact are off, every joint follows its motor through the
gear ratio and the linkage constraints. Measures:

- **Range of motion:** does `head_pan` reach ±40°? Does the leg crank complete
  a full turn without a linkage locking up?
- **Self-collision over the cycle:** do the legs hit each other or the body
  at some phase? Does the head hit the body at full pan?
- **Gait pattern:** which feet are lowest at each phase, compared with
  `gait.sequence` and `gait.feet_on_ground` (or the accepted simplification,
  diagonal pairs).
- **Foot path:** stride length and foot clearance from the foot's trajectory.
- **Stability along the gait:** at each phase the robot rests
  quasi-statically on the stable facet of its contact points (feet, and the
  body's lowest corners) with the least tilt. It tips when no facet of feet
  alone is stable, rocks by the tilt of that facet, and touches its belly
  when the facet holds a body point. This replaces "centre of mass inside
  the polygon of the feet that are down", which says nothing about which
  feet are down for a walker with rigid legs. (Tier 0 checks the rest pose;
  this checks every pose.)
- **Cable stretch:** distance between each device and its brick port over the
  motion, against the cable length. Not in step 2: the walker's motors are
  fixed to the body.

Tier 1 is fast and deterministic, so it is what the designer's parameter
search runs inside (crank radius, leg length, gear ratio).

### Tier 1 as built (step 2)

Step 2 implements tier 1 in pure Python (`sim/kinematic.py`, `sim/rest.py`),
with no `sim` extra: the linkage solver is our own (`model/linkage.py`), and
pylinkage is only a test oracle. For each module with legs it runs seven
steps, each reported as a sub-check of one `CheckRun`:

1. **classify** each distinct leg: a crank-rocker that closes all the way
   round, with no singular position;
2. **solve** every leg over a full turn: branch, link lengths, transmission
   angle;
3. **collide** every moving part against the rest over the turn, with both
   sides at the nominal side phase;
4. **rest** on the stable facet with the least tilt, over a band of side
   phases (nominal ± 30°) and of centre-of-mass positions (estimate ±
   0.75 stud);
5. **clearance** of the body above that facet;
6. **metrics**: stride, lift, planar duty, how often each foot carries the
   robot, worst rock, worst clearance;
7. **refine**: solve and collide again at 1° (only in `botspawn sim` and on
   the search's winner).

Without the collected LDraw parts, collide and clearance are skipped with
`missing parts <ids>` and rest uses the feet only, so a cloud session still
runs the rest. A finding that a parameter can fix names it (`param`) and the
direction (`increase` or `decrease`), and its hint gives the nearest value
the side frame can build.

`botspawn sim SPEC.json --out DIR` runs geometry and tier 1 and writes, next
to `model.mpd`, `bom.json` and `findings.json`: `tier1.json` (every rest
sample, each foot's path, the findings with their phases),
`mechanism.json` and `foot_path.svg` (one leg's foot path at 1:1, to print
at 100 % and hold a real leg against). `botspawn tune SPEC.json --instance
ID` searches that instance's leg parameters against tier 1 and writes the
tuned spec and `search.jsonl`.

### Tier 2: dynamic (tens of seconds)

Full rigid-body simulation in MuJoCo with gravity, ground contact and
friction, the program running in the loop. Measures:

- **Does it move as intended:** distance walked in N seconds, heading drift,
  turning radius when the sides run at different speeds.
- **Does it fall:** body tilt over time; any tilt past a threshold or a body
  part touching the floor is a fall.
- **Motor load:** torque demanded vs the motor's limit; time at stall;
  whether the commanded speed is reached. The motor model starts from
  `MOTOR_SPECS` and is calibrated later (see *Calibration*).
- **Tempo:** measured cycle time vs `tempo` in the description.
- **Behaviour:** sensors produce readings from the scene (IR distance by ray
  cast, touch by contact, colour from the floor texture); the program's
  reactions are logged and checked against the behaviour's `response` list.
- **Socket loads:** peak forces at module joints, as a proxy for "this will
  come apart" (see tier 3).

### Tier 3: structural (later)

Whether the build holds together under load: friction pins pulling out, a long
leg beam bending, an axle twisting. Engines do not model LEGO joints well and
the published stability work (StableLego, BrickGPT) covers studded bricks, not
Technic pins. v1 uses a proxy: the tier 2 peak force at each socket against a
per-socket-kind limit, reported as a warning. A real model is an open
question.

### Visual review

Render the tier 2 run into a short clip from the reference's viewpoint
(MuJoCo renders offscreen) and give a vision model contact sheets of the sim
next to contact sheets of the reference clip, using the same keyframe and
contact-sheet tooling as the description stage. Question: does the motion read
as the reference? The answer is a warning, not an error, and it goes in the
report next to the clip so the user can judge for themselves.

## Program in the loop

The generated `main.py` runs unchanged in CPython against a fake `pybricks`
package (`botspawn.sim.pybricks_shim`) that maps the API to the
simulation:

| Pybricks | Simulation |
|---|---|
| `Motor(Port.B).run(speed)`, `run_angle`, `run_target`, `stop`, `angle()` | Velocity/position actuator on the joint the mechanism maps to port B, with the motor's torque limit and gear ratio |
| `InfraredSensor.distance()`, `beacon()` | Ray cast from the sensor's pose; beacon from a scenario object |
| `TouchSensor.pressed()` | Contact on the sensor's body |
| `ColorSensor.color()`, `reflection()` | Floor texture under the sensor |
| `ev3.speaker.play_file`, `beep` | Logged event with timestamp (no audio needed) |
| `ev3.light.on(Color.RED)` | Logged event |
| `wait(ms)`, `StopWatch` | Simulated time |

The program runs in simulated time, stepped with the physics, so a 20-second
scenario does not take 20 seconds of wall time. The real EV3 runs MicroPython,
so the shim must reject anything Pybricks would not accept (CPython-only
features), or the simulation would pass code the brick cannot run.

## Scenarios

A scenario is a small, editable test: a scene, a duration and what is expected.
They are generated from the description (each essential or important motion
and behaviour gets one) and the user can add more.

```jsonc
{
  "id": "fire_at_target_front",
  "from": "behaviours.fire_at_target",
  "scene": {"floor": "flat_wood", "objects": [{"kind": "box", "at_cm": [40, 0], "appears_at_s": 6}]},
  "duration_s": 20,
  "expect": [
    {"event": "legs stopped", "within_s_of": ["object appears", 2.0]},
    {"event": "head yaw toward object", "tolerance_deg": 15},
    {"event": "sound.blast", "count": 2},
    {"event": "light red", "count": 2},
    {"event": "walking resumed"}
  ]
}
```

Default scenarios for any walker: walk straight on a flat floor for 20 s; walk
on a slightly rough floor; turn in place. For the AT-AT, one per behaviour
(`patrol`, `fire_at_target`).

## Output: `SimReport`

```jsonc
{
  "schema_version": "0.1",
  "design_ref": "out/design.json",
  "tiers_run": [0, 1, 2],
  "scenarios": [
    {"id": "walk_straight", "passed": true,
     "metrics": {"distance_cm": 31.5, "cycle_s": 3.2, "max_tilt_deg": 7.5, "peak_torque_frac": {"B": 0.71, "C": 0.69}}},
    {"id": "fire_at_target_front", "passed": false,
     "metrics": {"stop_delay_s": 0.4, "head_error_deg": 22}}
  ],
  "findings": [
    {"code": "SIM_BEHAVIOUR_MISMATCH", "module": "neck", "severity": "error",
     "message": "fire_at_target: head stopped 22° short of the object",
     "hint": "IR distance alone cannot give a bearing; sweep the head and aim at the minimum distance, or use the beacon."}
  ],
  "artifacts": {"clip": "out/sim/fire_at_target_front.mp4", "plots": ["out/sim/torque.png"]},
  "verdict": "builds and walks; one behaviour needs a program change"
}
```

## Findings the simulator can return

All are `ValidationError`s; hints are written for the proposer, as today.

| Code | Tier | Meaning | Typical hint |
|---|---|---|---|
| `SIM_RANGE_SHORT` | 1 | A joint does not reach the described range, or a foot's stride (4 studs) or lift (1 stud) is short | Increase the turntable's range param, or move the stop; for a leg, the field to change |
| `SIM_LINKAGE_LOCK` | 1 | A linkage cannot complete its cycle: not a crank-rocker, no closure, or singular | Names the field to change and its nearest passing value ("set rocker_span_studs to 10") |
| `SIM_BRANCH_FLIP` | 1 | A dyad changes side during the turn | As above |
| `SIM_LOW_TRANSMISSION` | 1 | Transmission angle below 20° | As above |
| `SIM_SELF_COLLISION` | 1 | Two parts intersect at some phase | Names both parts and the phase |
| `SIM_ROCK` | 1 | The body rocks more than 8° on its feet over the turn | Names the field to change and its nearest passing value |
| `SIM_TIPS` | 1 | At some phase no facet of feet alone is stable | Lower the body, move the brick back; names the side phase and centre-of-mass x |
| `SIM_BELLY_CONTACT` | 1 | The body touches, or comes within 0.5 stud of, the ground facet | Longer legs or a higher body |
| `SIM_GAIT_MISMATCH` (warning) | 1 | Feet-down pattern differs from the description or its accepted simplification (not in step 2) | Change the leg phase param |
| `SIM_FALLS` | 2 | Falls over in a scenario | As above, or slow the gait |
| `SIM_STALL` | 2 | A motor is at its torque limit for too long | Higher reduction, lighter shell, shorter legs |
| `SIM_NO_PROGRESS` | 2 | Moves its legs but does not travel | More foot clearance or friction; check the phase between sides |
| `SIM_TEMPO` (warning) | 2 | Measured cycle time far from `tempo` | Change gear ratio or commanded speed |
| `SIM_BEHAVIOUR_MISMATCH` | 2 | The program's reactions differ from the behaviour's `response` | Usually a program change, sometimes a sensor placement |
| `SIM_SOCKET_OVERLOAD` (warning) | 3 | Peak force at a socket above its kind's limit | Brace the socket or reduce the load |
| `SIM_LOOKS_OFF` (warning) | visual | The vision review says the motion does not read as the reference | Free text from the review |

## Loop with the designer

1. The designer proposes; tier 0 runs in its inner loop (exists today).
2. Tier 1 runs inside the designer's parameter search: the search optimises
   numbers against tier 1 metrics and only hands over candidates that pass.
3. Tier 2 and the visual review run on the best candidate. Errors go back to
   the proposer as `previous_errors`, with the tier and scenario in the
   message, like any validator error. Findings about behaviour
   (`SIM_BEHAVIOUR_MISMATCH`, `SIM_TEMPO`) go first to the
   [program stage](program.md#the-loop-with-the-simulator), which can fix them
   without changing the build.
4. Every run is appended to `.botspawn/trace.jsonl`; `Lessons` counts simulator
   codes too, so "walkers with legs over 2× body height fall" becomes a rule
   the proposer sees before its first attempt.
5. Budget: a maximum number of tier 2 runs per design session (they are the
   expensive part), set on the CLI.

## Calibration and the sim-to-real gap

LEGO is sloppy: pins have play, axles flex, friction pins add drag, tyres and
rubber feet grip differently on wood and carpet. The simulator will be wrong
in the details. Two things keep it useful:

- **Use it for ranking and for big failures.** "Falls over" and "stalls" are
  robust; "walks 31.5 cm" is not. Findings use thresholds with margins, and the
  report says how confident each one is.
- **Calibrate from real builds.** After the first real build, a short
  measurement session (walk 20 s, measure distance and cycle time; hold the
  head at full pan and read the motor) tunes friction, motor and joint damping
  parameters per module. Those numbers live with the module, so every future
  design using it benefits.

## Implementation sketch

```
src/botspawn/model/
  linkage.py        # planar linkages, the solver, leg templates (step 2)
  mechanism.py      # MechanismFragment (step 2); joining at socket poses later
src/botspawn/sim/
  kinematic.py      # tier 1 (step 2)
  rest.py           # quasi-static rest on a stable facet (step 2)
  tune.py           # the walker's gates for loop/search.py (step 2)
  report.py         # tier1.json, mechanism.json, foot_path.svg (step 2)
  mjcf.py           # mechanism.json -> MuJoCo MJCF, through an adapter
  dynamic.py        # tier 2 runner
  pybricks_shim/    # fake pybricks package for program-in-the-loop
  scenarios.py      # generation from RobotDescription, scene building
  review.py         # render + vision review
  findings.py       # metrics -> ValidationError
```

The mechanism model lives in `model/`, not here: the module emits it and
the simulator reads it. `mujoco` becomes an optional dependency
(`pip install -e .[sim]`) in step 4, like `llm` today, so the core stays
light; tier 1 needs no extra.

## Worked example: AT-AT walker

Following the AT-AT proposal in [designer.md](designer.md#worked-example-at-at-walker)
(legs in diagonal pairs, medium motor on the head, IR sensor in the head).
Illustrative values.

1. **Tier 1, first proposal:** the crank completes its cycle and the head
   reaches ±40°. But with 15-stud legs and the brick high up, the body rocks
   about 11° on its feet as the diagonal pairs trade places, and for a fifth
   of the cycle no facet of feet is stable: `SIM_ROCK` naming the leg field
   to shorten, and `SIM_TIPS` with "lower the body, move the brick back".
   The parameter search shortens the legs to 11 studs and widens the stance
   by 2 studs; the rock drops to about 5° and tier 1 passes. The designer records a `FORM_PROPORTION` warning
   (legs now about 1.6× body height instead of 2.5×).
2. **Tier 2, `walk_straight`:** walks about 30 cm in 20 s, cycle 3.2 s
   (described: about 3 s), body rocks about 7° side to side, which matches
   "rocks side to side with each step". Motors peak around 70% of their limit.
   Passes.
3. **Tier 2, `fire_at_target_front`:** stops in 0.4 s and fires twice with
   sound and light, but the head stops 22° off: the IR sensor gives distance,
   not direction. `SIM_BEHAVIOUR_MISMATCH`; the hint suggests sweeping the head
   and aiming at the shortest distance. The program stage changes the
   behaviour (a program change, no rebuild); the rerun passes.
4. **Visual review:** "reads as a walking quadruped with a turning head; legs
   look short for an AT-AT". Reported as a warning with the clip.
5. **Report to the user:** builds and walks, behaviours work, legs shorter
   than the reference to keep it from tipping. Clip attached.

## Open questions

1. **Structural model.** How to predict a Technic build coming apart (tier 3)
   beyond a per-socket force limit.
2. **Calibration cost.** How many real measurements per module are enough, and
   whether the user should be asked for them or only module authors.
3. **Rough terrain.** Whether carpet and rugs need their own scenarios (walkers
   behave very differently on them).
4. **Visual review.** Whether contact-sheet comparison is good enough to judge
   gait likeness, or a pose-tracking step is needed (same question as the
   description stage's motion timing).
5. **Sound.** The shim only logs sound events; whether to check that the
   chosen sound files exist on the brick and fit the described character.
6. **Extra parts.** Open for later, as in [designer.md](designer.md#open-questions):
   if the inventory grows, the simulator needs mass and mechanism data for the
   new parts and modules, nothing else.
