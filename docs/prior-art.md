# Prior art

What already exists that Botspawn can use, so we build only what creates
value. Surveyed on 2026-12-03. Each finding says what it does, its licence and
activity, whether it covers Technic, EV3 and moving mechanisms, and a verdict:

- **Use**: take it as it is.
- **Adapt**: take it, but it needs work or a wrapper.
- **Learn**: no code to take; read it for the idea.

The component specs already have their own "Where we looked" tables (LDraw,
LDCad snapping, BrickLink Studio, BrickGPT, StableLego, LTRON, GearsBot,
ev3dev simulators, `nxt_lxf2urdf`, MuJoCo, LPub3D, LEGO's disassembly patent,
Agrawala 2003, assembly-sequencing papers, MEPNet). This page goes beyond
them and does not repeat them.

Where a line says "package inspected", we downloaded the published package and
read its code and licence. Where it says "summary only", we read an abstract or
a summary page, not the paper or the code.

## Bottom line

1. **Nothing does the whole pipeline.** No tool or paper takes a reference
   machine and returns a motorised EV3 Technic robot with model, instructions
   and program. Nothing does the designer stage for Technic mechanisms either.
   The closest work (Make it Walk, BrickAgent, ldraw-nova) either needs
   hardware we do not have, works on studded bricks, or does badly on Technic.
2. **The geometry layer mostly exists.** Two Python libraries already place
   LDraw parts by their connectors and check them: BrickAgent (MIT) and
   pyldraw3 (GPL-3.0). Step 1 of the build order becomes integration plus an
   EV3 override table, not a geometry engine.
3. **Leg mechanisms have a toolkit.** pylinkage and leggedsnake (both MIT)
   solve, optimise and simulate planar walking linkages (Jansen, Klann and
   others), with gait and stability analysis. Step 2 looked at them and
   wrote its own small solver instead (see
   [Leg mechanisms](#leg-mechanisms-step-2)); pylinkage stays as a test
   oracle.
4. **Pybricks itself gives the motor model and the API.** The firmware repo has
   the EV3 motor model coefficients and a PC build of the real firmware
   (`virtualhub`); the `pybricks` package on PyPI is the official API surface
   for our shim.
5. **What is truly ours** is the part nobody has done: an EV3 31313 module
   library with Technic and gear rules, the LLM designer that composes it to
   imitate a reference, the bridge between our program and a physics
   simulation of those modules, Technic build-order planning, and the
   description stage.

## Whole pipeline and the designer stage

| What | What it does | Technic / moving | Licence, activity | Verdict |
|---|---|---|---|---|
| [Make it Walk: Computational Design of LEGO Walkers](https://arxiv.org/abs/2610.29505) (Li, Gao, Fu, Song, Oct 2026) | From a body mesh, a target foot path and a footfall pattern, designs Technic legs (a geared five-bar linkage), their layout, building instructions and servo trajectories; optimises path match and static stability; built as real hexapod and quadruped | Yes: beams, pins, axles, gears, walking legs | No code released. Needs 3D-printed non-circular gears and one servo per leg, which kit 31313 (3 motors) does not have | **Learn.** Best reference for a parametric leg module and its checks: foot-path error and a stability margin as the first gate |
| [BrickAgent](https://github.com/kulits/BrickAgent) and [BrickBench](https://arxiv.org/abs/2610.12452) (Stanford and Inria, Oct 2026) | A Python API for agents to design LEGO: find parts, attach by connector, sub-assemblies, measure, render, export LDraw. `check()` reports collisions, inexact connections, inventory overruns and instability (PyBullet settling), naming the parts at fault. The benchmark (300 text prompts) found that without these tools the best model's valid builds fell from 100% to 40% | Connectors include pins, holes, axles (with slide along the axle) and hinges; no gear meshing; no motors. Prompts are mostly studded | MIT, on PyPI as `brickagent` 0.1.0 (Oct 2026) with its data package `bricknet` (MIT). Research code: one release, about 1 GB of meshes. Package inspected | **Adapt.** Strongest candidate for the layer under our modules: place parts by connector, check, export. Its benchmark result backs our validator-and-retry loop |
| [ldraw-nova](https://github.com/anteloc/ldraw-nova) (2026) | One LLM agent writes a plan, then a Python script that generates an LDraw model; renders it, inspects it, fixes collisions and gaps; ships "Technic atlas" and "mechanism atlas" guides for the model | Its author says Technic results are poor except in narrow cases. No physics, motors or program | AGPL-3.0 | **Learn.** The plan-then-generator pattern is close to ours. Do not copy code: AGPL would bind the whole project |
| [BrickNet](https://kulits.github.io/BrickNet/) (CVPR 2026) | 320k LDraw models as connector graphs; fine-tuned small models that build brick by brick from text | Connectors include axles and balls; Technic coverage not stated | Code on GitHub; dataset behind a form; licence not stated | **Learn.** Its connector definitions come to us through BrickAgent |
| [Computational LEGO Technic Design](https://xuhaocuhk.github.io/projects/compute_technic) (Xu et al., SIGGRAPH Asia 2019) | Turns a sketch into a Technic frame of beams, pins and connectors, with hinge joints; checks balance, stress and buildability; outputs LPub3D instructions | Technic frames; gears only if the user supplies them | Code published with no licence file, so it cannot be reused | **Learn.** Technic connection modelling and buildability rules |
| Computational design of [walking automata](https://eth-cdl.github.io/publications/2015/WalkingAutomata) (Bharaj et al., 2015) and linkage-based characters (Thomaszewski et al., 2014) | Compose characters from a library of template mechanisms, then refine by simulation and optimisation | Mechanisms, not LEGO | No code. The linkage work is covered by US patent [10437940](https://patents.google.com/patent/US10437940) (Disney/ETH), listed as active | **Learn.** The same "compose pre-made mechanisms" bet as our module library. Not a legal opinion on the patent |
| [Text2Robot](https://arxiv.org/abs/2406.19963) (Duke, ICRA 2025) | Text to a 3D-printed quadruped, co-optimising body and control in simulation | Not LEGO | Apache-2.0 | **Learn.** Simulation-in-the-loop evaluation |
| [RobotDesignGPT](https://arxiv.org/abs/2601.11801) (Jan 2026) | A vision-language model turns a label and a reference image ("rhinoceros") into an articulated MuJoCo robot; motions checked by trajectory optimisation | Not LEGO | No code | **Learn.** Closest to our description stage feeding a designer |
| LLM mechanism-synthesis agents ([2505.17607](https://arxiv.org/abs/2505.17607), [INGRID 2509.03842](https://arxiv.org/abs/2509.03842)) | LLM agents design mechanisms in a loop with a deterministic checker or simulator | Generic mechanisms | No code | **Learn.** More evidence that LLM-plus-checker loops work for mechanisms |
| DailyBrick ([2611.22132](https://arxiv.org/abs/2611.22132), Nov 2026), BrickWright ([2610.31651](https://arxiv.org/abs/2610.31651), Oct 2026) | Multi-stage agents for physically feasible brick builds; DailyBrick traces each failure back to the stage that caused it | Studded; Technic not mentioned | Summary only | **Learn.** DailyBrick's failure routing matches our designer/program split |
| [mindstorms-robot-creator](https://github.com/eoinjordan/mindstorms-robot-creator) | Generates Pybricks or ev3dev code from preset actions; connects to the brick over BLE or USB; has an MCP server | No design, model or instructions | MIT | **Learn.** Possibly its connection code later |
| Image2Lego, Legolization, scan-to-brick apps | Images or 3D models to studded brick sculptures with instructions | Studded, static | Mostly no code | Not relevant |

No commercial or hobby product was found that designs Mindstorms or SPIKE
robots from a description, and nothing turns a film creature into a walking
mechanism automatically.

## Geometry and parts knowledge (step 1)

| What | What it does | Technic / EV3 | Licence, activity | Verdict |
|---|---|---|---|---|
| [pyldraw3](https://github.com/hbmartin/pyldraw3) | Reads, writes and validates LDraw; downloads the official library; part geometry and bounds; **infers connectors** (stud, pin, pin hole, axle, axle hole, clip, hinge) from the LDraw primitives, then layers LDCad shadow data, Studio data and our own overrides; snap candidates and connection graphs; per-step model snapshots for instructions; renders via LDView or LeoCAD; compares a model's parts list with an inventory | Technic holes, pins and axles get connectors from primitives even without the shadow library. No mesh collision check (bounding boxes only) | **GPL-3.0-or-later**. v1.7.0, Aug 2026, active. Package inspected | **Use if we accept GPL**, otherwise call its command line as a separate program. Most complete LDraw toolkit in Python |
| [LDCad Shadow Library](https://github.com/RolandMelkert/LDCadShadowLibrary) | Per-part `!LDCAD SNAP_*` connection data. The official LDraw library carries none | Beams, pins, axles, liftarms and gear primitives covered. EV3: large motor hub covered, housing partly; medium motor partly; brick shell partly; **touch, colour and ultrasonic sensors mostly missing** | CC BY-SA 4.0 | **Use** at runtime (download, don't vendor). Write our own overrides for the EV3 gaps; publishing a table derived from it would be share-alike |
| Official [LDraw parts library](https://www.ldraw.org/docs-main/licenses/legal-info.html) | Geometry for every part we need; EV3 large motor 95658, medium motor 99455, brick 95646c01, sensors 95648, 95650, 95652 are all present | Yes | CC BY (attribution) | **Use**, downloaded at setup as the specs already say |
| [trimesh](https://trimesh.org/trimesh.collision.html) + [python-fcl](https://pypi.org/project/python-fcl/) | Mesh collision with contact depth per pair, and minimum distances | Generic | MIT and BSD, both active | **Use** for interference checks if the chosen substrate lacks them. We must skip pairs that are legitimately connected (a pin in a hole touches) |
| BrickLink Studio connectivity files | Binary, undocumented; no working parser found as of Feb 2026 | | BrickLink's data, no open licence | **Avoid** |
| LeoCAD | Grid snapping only, no connection data | | | Skip |
| LTRON | Superseded by pyldraw3 and BrickAgent for connection extraction; heavy ML environment | | MIT, last release 2022 | Learn only |
| [Sariel's gear calculator](https://gears.sariel.pl) | Technic gear ratios, web only | Gears | No data export | **Learn.** We keep our own small gear table |

**BrickAgent or pyldraw3?** Both place and connect LDraw parts. BrickAgent is
MIT, has an agent-shaped API, collision and stability checks, but is a
one-release research package aimed at studded builds. pyldraw3 is GPL, actively
maintained and richer for LDraw, connectors and instructions, but has no real
collision check. Neither knows gear meshing. The licence decision below mostly
settles the choice; a one-day spike on the existing `drivebase.2wd` module
would settle the rest.

## Kit inventory

| What | What it does | Licence | Verdict |
|---|---|---|---|
| [rb.db](https://ojuuji.github.io/rb.db/) | Daily SQLite build of Rebrickable's catalogue, including a table that maps Rebrickable part numbers to LDraw, BrickLink and LEGO ids; no API key | Not stated | **Use** to replace the hand-written 31313 seed with the real inventory (about 600 pieces) in LDraw ids. Credit Rebrickable |
| [Rebrickable API v3](https://rebrickable.com/api/v3/docs/) | Set inventories and part details; needs a key, about one request per second; asks users to prefer its CSV downloads | Rebrickable terms | Use once if rb.db lacks something |
| [`rebrickable`](https://pypi.org/project/rebrickable/) (Python) | Offline catalogue and an LDraw bridge built on pyldraw3 | GPL-3.0 | Same licence question as pyldraw3 |

## Leg mechanisms (step 2)

| What | What it does | Licence, activity | Verdict |
|---|---|---|---|
| [pylinkage](https://pypi.org/project/pylinkage/) | Planar linkage solver, coupler-curve synthesis and optimisation | MIT, v1.3.0, Oct 2026 | **Test oracle** (step 2): it keeps the branch by hysteresis and returns a wrong point at a singular position without raising, and `place()` needs a solver of its own anyway, so `model/linkage.py` solves the legs and the tests compare it with pylinkage |
| [leggedsnake](https://pypi.org/project/leggedsnake/) | On top of pylinkage: ready-made Jansen, Klann, Chebyshev and other walkers, 2D physics (pymunk), phase-offset legs, gait and stability analysis, genetic and swarm optimisation | MIT, v0.6.1, Sep 2026 | **Skip** (step 2): its gait and stability helpers are planar, while a walker with legs on both sides needs to rest in 3D on four feet, and its physics overlaps with MuJoCo in step 4; tier 1 is our own (`sim/kinematic.py`, `sim/rest.py`). Its walkers stay a reference for a later Klann leg |
| Make it Walk (above) | Foot-path and stability objectives for Technic legs | No code | **Learn** the objectives |
| pyslvs | Planar mechanism synthesis | AGPL-3.0, last release 2022 | Skip |

## Simulator and motor data (steps 2 and 4)

| What | What it does | Licence, activity | Verdict |
|---|---|---|---|
| [`pybricks` on PyPI](https://pypi.org/project/pybricks/) | The official, empty Python blueprint of the Pybricks API | MIT, v4.1.1, Nov 2026 | **Use** as the exact surface our fake `pybricks` must implement, and as the API the LLM is given |
| [pybricks-micropython](https://github.com/pybricks/pybricks-micropython) `virtualhub` | Builds the real Pybricks firmware as a PC program, running the real control loops, stall detection and a discrete motor model; the project tests itself on it | MIT, very active (v4.2.0b1, 26 Nov 2026) | **Adapt, later.** EV3 device modules are switched off in that build and there is no hook for an outside physics engine; patching the motor driver to exchange angle and torque with MuJoCo each millisecond would run our programs under the real firmware. Our Python shim stays the first version |
| Pybricks motor models (`servo_settings.c`, `motor_model.py`) | The firmware's own state-space models for the EV3 large and medium motors, including friction | MIT | **Use** to set MuJoCo actuator gains, damping and friction |
| [Philo's motor comparison](https://www.philohome.com/motors/motorcomp.htm) | Measured EV3 large and medium motor curves: large about 175 rpm free and 43 N·cm stall (flagged imprecise), medium about 260 rpm and 15 N·cm | Measurements | **Use** to check the torque-speed line |
| ev3dev2simulator | Installs a fake `ev3dev2` library that forwards calls to a simulator: the same pattern as our shim, for ev3dev | MIT, 2024 | **Learn** the fake-library design |
| Open Roberta Lab, MakeCode EV3, ev3sim, Virtual Robotics Toolkit | Block-based or 2D wheeled simulators; one is closed Windows software | Various | Skip |
| Webots, Gazebo or MuJoCo EV3 models | None maintained found | | Nothing to reuse; confirms module-level models |

No measurement of EV3 gear backlash was found. A small test on the real brick
(a pendulum logged from Pybricks) will be needed for calibration.

## Program (step 4)

- No work was found on LLMs that write Pybricks or EV3 code and fix it from
  simulator feedback. The general pattern ("LLM writes the controller, the
  simulator scores it, the LLM revises") is well known from Code as Policies,
  Eureka and ModuLoop ([2606.03047](https://arxiv.org/abs/2606.03047)), none
  of which targets LEGO.
- **Pybricks v4 runs natively on the EV3.** The firmware changelog adds a new
  embedded EV3 firmware in v4.0.0b1 and ships it in the stable v4.0.0 (June
  2026; latest stable 4.1.3, Nov 2026). It replaces the older ev3dev-based
  Pybricks 2.0. v4 has `multitask` and `run_task` with async functions, a
  natural runtime for our behaviour state machines, and it is what `virtualhub`
  builds. Today's codegen imports look compatible with both; which firmware we
  target is a decision below.
- State-machine libraries for MicroPython exist (for example `upysm`), but
  generating plain async functions keeps the program free of dependencies.

## Description stage (step 5)

| What | What it does | Licence | Verdict |
|---|---|---|---|
| [Articulate-Anything](https://articulate-anything.github.io) | Vision-language agents turn text, images or video into code for an articulated model, checked by a critic in simulation | MIT | **Learn**, maybe adapt its prompts. Household objects, not creatures or gaits |
| [SLoMo](https://arxiv.org/abs/2304.14389) (CMU) | Casual video of an animal to keypoints, then a feasible trajectory with contact sequence, then a quadruped controller | Code not confirmed | **Learn.** Heavier than we need: we want gait order and phase, not full trajectories |
| DeepLabCut SuperAnimal-Quadruped | Pretrained quadruped keypoints from side-view video | Academic, non-commercial only | Optional, for real animals only; not trained on machines like the AT-AT |
| RobotDesignGPT (above) | Reference image to an articulated simulated robot | No code | **Learn** |

A general vision-language model describing the reference, as the spec already
proposes, remains the right first version.

## Build instructions (step 5)

| What | What it does | Licence | Verdict |
|---|---|---|---|
| pyldraw3 step snapshots | Writes each step's cumulative model plus a manifest; no page layout by design | GPL-3.0 | **Use** as the hand-off between our step ordering and rendering |
| [LDView](https://forums.ldraw.org/printthread.php?tid=27857) command line | Headless snapshots per step (offscreen build on Linux) | GPL | **Use** for quick step images |
| [ldraw-mcp](https://pypi.org/project/ldraw-mcp/) | Headless Blender rendering of LDraw models to images, plus a bill of materials | MIT, Nov 2026 | **Adapt** for good-looking renders |
| LPub3D headless mode | PDF instruction booklets from a stepped model | GPL-3.0 | Optional, as the spec says |

Ordering Technic build steps is still unsolved in published work (see the
build-instructions spec); that stays ours.

## Licences

The project has no licence yet, and the choice decides what we can import:

| If Botspawn is | We can import | We must not import |
|---|---|---|
| MIT (permissive) | BrickAgent, bricknet, pylinkage, leggedsnake, trimesh, python-fcl, pybricks, ldraw-mcp, MuJoCo | pyldraw3 and `rebrickable` (GPL), ldraw-nova (AGPL). pyldraw3 can still run as a separate command-line tool |
| GPL-3.0 | Everything above, plus pyldraw3 and `rebrickable` | ldraw-nova code unless we go AGPL |

Either way, the LDraw library (CC BY) and the LDCad shadow library
(CC BY-SA) are downloaded at setup, not committed.

**Decision (2026-12-03):** Diego chose GPL-3.0, putting technical robustness
first; commercial use is fine with him (the GPL allows it). The project is
licensed GPL-3.0-or-later, and pyldraw3 is the default placement and
connection layer. BrickAgent stays a reference for its agent-shaped API and
its stability check.

## Recommendation

**Reuse:**

- Geometry: pyldraw3 as the placement and connection layer (chosen with
  the GPL licence), the LDraw and LDCad shadow
  libraries for data, trimesh and python-fcl for collisions if needed.
- Inventory: rb.db to replace the 31313 seed with the real inventory.
- Legs: pylinkage as a test oracle for our own linkage solver (step 2
  decided against using pylinkage or leggedsnake at run time).
- Simulator: MuJoCo (already chosen), Pybricks motor models and Philo's curves
  for calibration, the `pybricks` package as the shim's API, `virtualhub` later.
- Instructions: step snapshots and LDView or Blender rendering; LPub3D optional.

**Truly left to build:**

1. The EV3 31313 module library: parametric modules that emit placed parts,
   with Technic gear-mesh rules and an override table for the EV3 parts the
   shadow library misses (sensors, brick shell, motor housings).
2. Mapping leg linkages onto real beams: whole stud lengths, pin positions and
   the gear train that drives the crank from one motor.
3. The LLM designer that composes modules to imitate a reference within three
   motors, and its report.
4. The bridge from our fake `pybricks` to MuJoCo, the module-level mechanism
   models, and EV3 sensor emulation.
5. The program generator (spec to async Pybricks) and its loop with the
   simulator.
6. Technic build-order planning.
7. The description stage's schema and prompts.

**Order:** keep the proposed order (geometry, then a leg module with the
kinematic simulation, then the LLM designer, then code and MuJoCo, then
description and instructions); prior art does not change which part is
hardest or most valuable. Two changes in scope:

- **Step 1 shrinks** from "build a geometry engine" to "wrap a placement
  library (pyldraw3, after the licence decision below), add EV3 overrides and
  gear rules, and load the real inventory". Check pyldraw3's connectors on our
  parts first, before the design doc is written, because the design doc
  depends on what it covers.
- **Step 2 was to use leggedsnake for the kinematic simulation.** Its
  spike changed that: a small solver of our own is shared by `place()` and
  tier 1, and pylinkage checks it in the tests (see
  [design/02-legs.md](design/02-legs.md#alternative-a-pylinkage-at-run-time)).

**Decisions:**

1. **Licence: decided, GPL-3.0-or-later** (see [Licences](#licences)). Step 1
   therefore builds on pyldraw3; the spike becomes a short check of pyldraw3's
   connectors on the `drivebase.2wd` parts and the 31313 EV3 parts, rather
   than a comparison of two libraries.
2. **Which Pybricks firmware the robot runs:** v4 (native on the EV3, async
   multitasking, matches `virtualhub`; stable since June 2026)
   or the ev3dev-based Pybricks 2.0. This can wait until step 4.
