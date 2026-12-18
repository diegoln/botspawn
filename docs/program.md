# Program stage (spec)

> Status: proposal. Nothing here is implemented yet. It writes the
> specification of the robot's program (`ProgramSpec`) and generates the
> Pybricks code from it. The code runs in the [simulator](simulator.md), and
> the simulator's findings come back here, so the program has its own loop,
> faster than the [designer](designer.md)'s. The start pose and other build
> invariants come from the [build plan](build-instructions.md).

## Purpose

The designer decides what the robot's body can do: which motors drive which
joints, through which ratios, with which sensors where. This stage decides
**what the robot does with that body** and writes the program that does it:

1. a **program specification** (`ProgramSpec`): a declarative description of
   the hardware bindings, the actions each module offers, the behaviours as a
   state machine, the numbers that can be tuned, the safety rules, and the
   tests the program must pass;
2. the **program** itself: a Pybricks `main.py` generated from that
   specification;
3. a **loop** with the simulator: the program runs against the simulated
   robot, and findings about behaviour come back to change the specification
   or the numbers, without touching the build.

Why a specification between the description and the code, instead of asking
an LLM for code directly:

- **Checkable before running.** Every action names a module and a device that
  exist; every angle can be compared with the joint's range; every trigger
  maps to a sensor that is wired. A free-form program can only be checked by
  running it.
- **Program and build cannot drift.** Ports, directions, gear ratios and
  limits come from the resolved design, as today's codegen already does.
- **Fixes land in the right place.** "Aim at the nearest object" is a change
  to a behaviour; "wait 0.4 s less" is a tunable; neither needs new code
  written by hand.
- **The simulator can test it.** The spec's tests are the simulator's
  scenarios, so "done" means the same thing to both.

```
RobotDescription ──┐                        ┌──── PROG_* (static) ────┐
DesignProposal ────┼─► program planner ──► ProgramSpec ──► codegen ──► main.py ──► simulator
BuildPlan ─────────┘   (LLM + code)           ▲      ▲                                │
(invariants)                                  │      └── tuning (search on tunables) ─┤
                                              └──── SIM_* findings (program-level) ───┘
                                                       design-level findings ──► designer
```

## How it relates to what exists

| Exists today or in other specs | What this stage keeps | Where it goes further |
|---|---|---|
| `codegen/pybricks.py`: one `Motor`/sensor per device with its port, geometry constants, a `DriveBase` when there is a drive base, and an empty `main()` with a TODO | Ports and geometry read from the `ResolvedSpec`, so code matches the build | Generates the whole program from a `ProgramSpec`, not just the set-up lines |
| [designer.md](designer.md): `spec.behaviours` (a state machine over module roles such as `legs.walk`, `neck.aim_at`), "module roles are small functions each module ships with" | Module roles become the module's **actions**, shipped with the module | Behaviours move from the designer's output into the `ProgramSpec`. The designer still decides **coverage** (which behaviours are kept, faked or dropped); this stage decides how they are carried out |
| [simulator.md](simulator.md): `main.py` runs unchanged against a fake `pybricks` package; scenarios with expectations; `SIM_BEHAVIOUR_MISMATCH`, whose usual fix is a program change | Same shim and the same scenarios | Program-level findings are routed here, not to the designer, and the scenarios are generated from the `ProgramSpec`'s tests |
| Validators and `ValidationError{code, message, module, hint, severity}` | Same shape | New `PROG_*` codes, logged to `.botspawn/trace.jsonl`, so `Lessons` learns program mistakes too |

## Where we looked

| What | What it does | What it means for us |
|---|---|---|
| Pybricks for EV3 (the API today's codegen targets) | MicroPython on the EV3 brick: motors with speed and position control and non-blocking moves (`wait=False`), sensors, speaker, light, buttons, `StopWatch` | The target language. On the EV3 it runs MicroPython, so generated code must stay inside what MicroPython accepts. |
| [GearsBot Pybricks support](https://github.com/QuirkyCort/gears/wiki/Pybricks-API-Support) (GPL-3.0, browser) | Runs most of the Pybricks API against a simulated EV3 robot. Its own page lists the gaps: no `InfraredSensor`, simulated motors never stall, no light or screen, some `DriveBase` differences | The closest existing "run EV3 Python against a simulated robot". The gaps matter: our AT-AT uses the IR sensor and its main risk is stalling motors, so we need our own shim (already planned in the simulator spec). Its list of what differs from the real brick is a good checklist for our shim. |
| [pybricks-micropython](https://github.com/pybricks/pybricks-micropython) | The firmware source. Its file listing includes a `test-virtualhub.sh` script, which suggests a build of the firmware that runs on a PC; we could not read what it does | Worth checking: running the real Pybricks MicroPython against our simulation would catch every MicroPython incompatibility that a CPython shim misses (open question). |
| ev3devsim, nbev3devsim; Virtual Robotics Toolkit | 2D teaching simulators for ev3dev Python; a commercial desktop EV3 simulator (seen in search results, not tried) | Not usable in an automated loop with arbitrary mechanisms. |
| Stub modules for MicroPython boards (e.g. [microbit_stub](https://www.python.org/pipermail/microbit/2016-June/001190.html)) | A fake hardware module so a board's program runs and is tested on a PC | The same pattern as our `pybricks_shim`: software-in-the-loop testing with the real program file. |

Conclusions:

1. **Run the generated file, not a model of it.** The program that is tested
   in simulation is the same `main.py` that goes on the brick. This is
   standard software-in-the-loop testing, and it is what the simulator spec
   already plans.
2. **No existing EV3 simulator covers our needs** (IR sensor, stalls, legged
   mechanisms), so the shim is ours, with GearsBot's list of differences as a
   reference.
3. **MicroPython is the trap.** A shim running under CPython will accept code
   the brick refuses. The code generator and a static check must keep the
   program inside a known-good subset.

## The `ProgramSpec`

Seven parts. The program planner fills `behaviours` and `tunables` (with the
LLM); everything else is derived by code from the design and the build plan.

### 1. Bindings (code)

Every device the design wires: port, kind, direction, gear ratio between the
motor and the joint it drives, joint limits, and which module it belongs to.
From the `ResolvedSpec` and the mechanism model.

### 2. Actions and queries (code, shipped with modules)

Each module ships a small **driver**: the actions it offers (`walk`, `stop`,
`turn`, `aim_at`, `center`) and the queries it answers (`distance`,
`touched`, `phase`), each with parameters, units, limits and its Pybricks
implementation. The driver uses the module's own ratios and limits, so
`neck.aim_at(30)` means 30° of head yaw, not 30° of motor. Drivers are part
of what "pre-validated module" means, and they have unit tests against the
shim.

Built-in actions cover the brick itself: `sound.play`, `light.set`,
`screen.show`, `wait`.

### 3. Behaviours (LLM, from the description)

A behaviour is a small state machine over actions and queries:

- **states** with an entry action and actions that run while in the state;
- **transitions** with a trigger: a query compared with a threshold
  (`eye.distance < trigger_cm`), a timer, a button, or a state finishing;
- **priority** between behaviours (in the AT-AT, `fire_at_target` interrupts
  `patrol`, never the other way round).

The planner takes the description's `behaviours` (trigger in plain words,
response list) and the designer's coverage (kept, faked, dropped) and writes
the states. Plain-word triggers map to queries: "something appears in front"
becomes `eye.distance < trigger_cm`. Faked features become actions: "fire" is
`light.set(red)` and `sound.play(blast)`.

The planner writes **only** behaviours in this structured form. It does not
write Python. If a behaviour needs logic the structure cannot express, that
is a signal to add an action to a module driver (by hand, tested), not to
emit free code (see open questions).

### 4. Tunables (LLM proposes ranges, search picks values)

Every number a behaviour uses and the simulator can judge: walk speed, sweep
period, trigger distance, how long to pause after firing. Each has a range
and a starting value. The designer's parameter search tunes the build; this
search tunes the program, on the simulator's fast tiers.

### 5. Assumptions (from the build plan)

The start pose and the other build invariants from
[build-instructions.md](build-instructions.md#build-invariants-and-the-start-pose).
The program either relies on the start pose (the instructions end by setting
it) or runs a homing routine first, if the design has a way to find it.

### 6. Safety (code, defaults always on)

- The centre button stops everything and exits.
- A motor at its torque limit for more than a set time stops, the brick beeps
  and the screen says which one. A real stall in a leg mechanism can strip
  gears or push pins out.
- Every position command is clamped to the joint's limits from the bindings.
- The program ends in a safe state (motors stopped, light off).

### 7. Tests (from the description and coverage)

Each kept behaviour and each essential motion gets a test with expectations,
in the same form as the simulator's scenarios. The simulator generates its
scenarios from these, so the test that defines "the program works" and the
scenario that checks it are one thing.

## From spec to code

Code generation is deterministic (no LLM), extending today's
`codegen/pybricks.py`:

```
main.py
  imports                    # only the Pybricks modules the spec uses
  constants                  # ports, ratios, limits, tunables (one place to edit by hand)
  device set-up              # one Motor / sensor per binding, as today
  module drivers             # each module's shipped functions, with its constants
  safety                     # stall watch, button stop, clamps
  behaviours                 # one state machine, ticking every ~20 ms
  main()                     # start pose check or homing, then the loop
```

Design rules for the generated program:

- **One loop, no blocking calls inside it.** Moves use non-blocking commands
  (`run`, `run_target(..., wait=False)`), and the loop checks sensors, timers
  and the stall watch every tick. A blocking `run_angle` inside a behaviour
  would make the robot deaf to its sensors for its whole duration.
- **Readable.** Constants at the top, one function per action, comments that
  name the behaviour and state they come from. People will open this file and
  change a number; that is fine and expected.
- **Logging.** In simulation every action, state change and sensor event is
  logged with a timestamp, which is what the simulator's expectations are
  checked against. On the brick the same log can be written to a file so a
  real run can be compared with the simulated one (the simulator spec's
  calibration step).

### Static checks (before any simulation)

Milliseconds, same error shape:

| Code | Meaning | Typical hint |
|---|---|---|
| `PROG_UNKNOWN_ACTION` | A behaviour uses an action or query no module offers | Use one of the actions listed for module X |
| `PROG_UNBOUND_DEVICE` | An action needs a device that is not wired, or is wired to another port | Bind the device, or drop the action |
| `PROG_LIMIT` | A target angle or speed is outside the joint's or motor's range | Clamp to the range, or ask the designer for more range |
| `PROG_UNREACHABLE_STATE` | A state no transition leads to | Add a transition or remove the state |
| `PROG_NO_EXIT` (warning) | A state with no way out except the stop button | Add a timeout |
| `PROG_COVERAGE` | A kept behaviour from the designer's coverage has no implementation, or a dropped one does | Match the coverage |
| `PROG_MICROPYTHON` | The generated file uses syntax or modules MicroPython or Pybricks would reject | Codegen bug: fix the template |

`PROG_MICROPYTHON` is checked by compiling the file with MicroPython's own
cross-compiler and by an allow-list of imports, so the CPython shim cannot
hide an incompatibility.

## The loop with the simulator

Diego's framing: the code generator feeds the simulator, gets feedback and
iterates. The question is which findings are the program's to fix and which
are the design's.

| Finding | Goes to | Why |
|---|---|---|
| `PROG_*` | This stage | Static, the spec is wrong |
| `SIM_BEHAVIOUR_MISMATCH` | This stage first | The reaction to a sensor is wrong; usually a different sequence of actions fixes it. If the program cannot fix it in a few tries, the finding goes to the designer (e.g. the sensor is in the wrong place) |
| `SIM_TEMPO` | This stage (tunables) first | Speed is a program number; the gear ratio is the designer's fallback |
| `SIM_RANGE_SHORT` caused by a command | This stage | The program asked for less than the joint can do |
| `SIM_FALLS`, `SIM_STALL`, `SIM_NO_PROGRESS`, `SIM_ROCK`, `SIM_TIPS`, `SIM_LINKAGE_LOCK`, `SIM_SELF_COLLISION` | Designer | The body is wrong; a slower program may hide it, but the designer decides. A program-side mitigation (slower gait) can be proposed in the hint |

Order of runs, cheapest first:

1. **Static checks** on the spec and the generated file.
2. **Dry run**: the program against the kinematic tier (tier 1) of the
   simulator. No physics, seconds. Catches commands outside the joints'
   ranges, states that never end, behaviours that never trigger with a
   scripted sensor reading, and the program's timing.
3. **Tuning**: search over the tunables, scored on tier 1 and, for the best
   few, tier 2.
4. **Scenarios**: the full tier 2 runs with physics, one per test.

A change that only touches the program never sends the design back through
the designer or the instructions. That keeps the program loop in seconds to
minutes while the design loop takes longer. Every attempt is written to
`.botspawn/trace.jsonl` with `stage: "program"`, so `Lessons` learns, for example,
that "IR distance gives no bearing; sweep and aim at the minimum" before the
next robot with an IR sensor in its head.

## Output: `ProgramSpec`

```jsonc
{
  "schema_version": "0.1",
  "design_ref": "out/design.json",
  "build_ref": "out/buildplan.json",
  "bindings": [
    {"device": "legs.left_motor",  "port": "B", "kind": "motor_large",  "ratio": 3.0, "joint": "legs.left_crank"},
    {"device": "legs.right_motor", "port": "C", "kind": "motor_large",  "ratio": 3.0, "joint": "legs.right_crank"},
    {"device": "neck.motor",       "port": "A", "kind": "motor_medium", "ratio": 1.0, "joint": "neck.yaw", "limits_deg": [-40, 40]},
    {"device": "eye.sensor",       "port": "S4", "kind": "sensor_ir"}
  ],
  "actions": ["legs.walk(speed)", "legs.stop()", "legs.turn(rate)", "neck.aim_at(deg)", "neck.sweep(range_deg, period_s)", "neck.center()", "eye.distance()", "sound.play(name)", "light.set(color)"],
  "behaviours": [ /* see the worked example */ ],
  "tunables": {"walk_speed": {"value": 0.6, "range": [0.3, 1.0]}, "trigger_cm": {"value": 40, "range": [20, 70]}},
  "assumptions": ["start_pose"],
  "safety": {"stop_button": "center", "stall_stop_s": 1.0, "clamp_to_limits": true},
  "tests": [ /* same shape as simulator scenarios */ ],
  "artifacts": {"program": "out/main.py"}
}
```

## Implementation sketch

```
src/botspawn/program/
  spec.py          # ProgramSpec model
  planner.py       # behaviours + tunables from description and coverage (LLM, structured output)
  drivers.py       # driver contract; each module's driver lives next to the module
  checks.py        # PROG_* static checks, MicroPython compile check
  tune.py          # search over tunables against the simulator
src/botspawn/codegen/
  pybricks.py      # extended: whole program from a ProgramSpec
```

The program planner uses the same `Proposer` protocol and trace as the design
loop, with its own prompt and its own error codes.

## Worked example: AT-AT walker

Following the AT-AT through [designer.md](designer.md#worked-example-at-at-walker)
and [simulator.md](simulator.md#worked-example-at-at-walker). Illustrative.

### First version

The planner turns the description's two behaviours into states:

```jsonc
"behaviours": [
  {"id": "patrol", "priority": 1, "states": [
    {"id": "walking", "do": ["legs.walk(walk_speed)", "neck.sweep(30, sweep_period_s)"]}
  ]},
  {"id": "fire_at_target", "priority": 2,
   "trigger": "eye.distance() < trigger_cm",
   "states": [
     {"id": "halt",   "do": ["legs.stop()"], "next": "aim"},
     {"id": "aim",    "do": ["neck.aim_at(0)"], "next": "fire"},
     {"id": "fire",   "repeat": 2, "do": ["light.set(red)", "sound.play(blast)", "wait(0.5)", "light.set(off)"], "next": "recover"},
     {"id": "recover", "do": ["neck.center()"], "next": "resume:patrol"}
   ]}
]
```

Static checks pass. The dry run shows `neck.sweep` and `neck.aim_at` both
command the head motor in `patrol` and `aim`; that is fine because
`fire_at_target` takes over the neck when it starts.

### Feedback from the simulator

1. Scenario `fire_at_target_front` (object placed 25° to the right of the
   head): the head stops at 0°, 25° off. `SIM_BEHAVIOUR_MISMATCH`, routed
   here. Hint: "IR distance gives no bearing; sweep the head and aim at the
   minimum distance, or use the beacon."
2. The planner replaces the `aim` state with two states: `scan` (sweep
   ±40° while recording the distance at each angle) and `aim` (go to the
   angle of the minimum). The design is untouched; the build plan and
   instructions are not regenerated.
3. Rerun: head error 6°, fires twice, resumes walking. Passes.
4. Tuning: `walk_speed` 0.6 gives a 3.2 s cycle against about 3 s described;
   the search settles on 0.65, inside the motors' margin. `trigger_cm` stays
   at 40.
5. A note goes to the trace: "IR sensor on a turret: scan then aim".

### What the user gets

`main.py` with the constants at the top (`WALK_SPEED = 0.65`,
`TRIGGER_CM = 40`), one function per action, the state machine, and a header
comment saying: "Start with the front-left foot down and the head straight
(the last step of the instructions). Press the centre button to stop."

## Open questions

1. **Free code.** Whether the planner may ever write Python for things the
   structured behaviours cannot express, and if so how it is contained (a
   function body in a sandboxed slot, checked by the static checks and the
   simulator). v1: no, add module actions instead.
2. **Real MicroPython in the loop.** Whether to run the program under the
   Pybricks firmware built for a PC (if `test-virtualhub.sh` in the Pybricks
   repository is what it seems), talking to our simulation, instead of a
   CPython shim. More faithful, more work.
3. **Homing.** Whether to standardise a homing routine for walkers (with a
   spare sensor or a hard stop) so the program does not depend on the builder
   setting the start pose.
4. **Sounds.** Which sounds exist on the brick by default and whether custom
   sound files are worth supporting (same question as the simulator spec).
5. **Concurrency.** Whether one ticking loop is enough for richer behaviours,
   or the EV3's threads are worth the risk.
6. **Hand edits.** If the user changes a number in `main.py`, whether to read
   it back into the `ProgramSpec` so the next generation keeps it.
