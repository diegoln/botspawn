# Build model and instructions stage (spec)

> Status: proposal. Nothing here is implemented yet. It takes the placed
> model from the [designer](designer.md) and turns it into pictures people can
> look at and a step-by-step guide people can build from. Its buildability
> checks run inside the design loop; the finished instructions are produced
> once, for the design the [simulator](simulator.md) accepted. The program
> that runs on the robot is specified separately in [program.md](program.md).

## Purpose

A design that only exists as a `.mpd` file is not something a person can
build. This stage produces the **graphical representation** of the robot and
the **building instructions**:

- **Views of the model:** renders from fixed viewpoints (used by the
  designer's silhouette review and in the design report) and an interactive 3D
  viewer the user can turn around.
- **A build plan:** an ordered list of steps, grouped into sub-builds, each
  step adding a few parts in an order that can physically be done.
- **Instructions:** pages in the familiar LEGO style (a picture per step, the
  parts for that step, sub-builds in call-outs, "2x" for repeated
  sub-builds), as PDF and as an HTML step viewer.
- **The bits that are not bricks:** which cable goes to which port, the start
  pose the program expects, and how to load the program.

Generating the instructions is the hard part. Getting an order in which every
part can still be inserted is a search problem, and a good order is also a
communication problem: each step has to show clearly what was added and where.
The two cannot be solved separately (Agrawala et al. 2003, below).

```
DesignProposal ──► assemble model ──► views (renders, 3D viewer) ──► designer / user
 (module sub-models,       │
  socket poses, BOM)       ▼
                    plan build order ──► buildability checks ──► BUILD_* errors ──► designer
                           │ ok
                           ▼            (only for the accepted design)
                    lay out steps ──► render steps ──► instructions (PDF, HTML) + BuildPlan
```

## How it relates to what exists

| Exists today or in other specs | What this stage keeps | Where it goes further |
|---|---|---|
| README promises "LDraw `.mpd`, step-by-step instructions (LPub3D/Studio), BOM" | The same outputs | Says how the steps are ordered and checked, which nothing does yet |
| `architecture.md` open question "Instruction generation: LPub3D CLI vs. our own step ordering" | | Answer: our own step ordering, written as standard LDraw `0 STEP` lines, with LPub3D (or our own HTML) only laying out and rendering pages |
| [designer.md](designer.md): modules gain `build(params) -> LDrawSubmodel` and posed sockets; "instructions: later; build order per module is a reasonable first cut" | Placed module sub-models are the input | Modules also ship a **build order** for their own parts, so the first cut becomes a contract |
| Designer's silhouette review renders the model | Renders come from this stage | One renderer and one set of viewpoints for review, report and instructions |
| Validators and the `ValidationError{code, message, module, hint, severity}` shape | Same shape for buildability findings | New `BUILD_*` codes, so `Lessons` learns from them too |
| [simulator.md](simulator.md): scenarios run the program from some initial pose, which no spec defines yet | | The start pose is defined here, in the build plan; the instructions end by setting it, and the program and the simulator use the same one |

## Where we looked

| What | What it does | What it means for us |
|---|---|---|
| [LDraw file format](https://ldraw.org/article/218) (official spec 1.0.2) | `0 STEP` marks the end of a building step; programs may interpret it in their own way. Sub-models live in one `.mpd` file ([MPD extension](https://www.ldraw.org/article/47)). New official meta commands start with `!`; program-specific ones are named after the program | Our step format. Steps and sub-models are plain LDraw, so any LDraw tool can open the result. |
| `0 ROTSTEP` ([LPub3D community manual](https://sites.google.com/view/workingwithlpub3d/advanced-lessons/rotation-steps)) | Shows one or more steps from a different angle, e.g. `0 ROTSTEP 180 0 0 REL` ... `0 ROTSTEP END`. Not part of the official spec; a widely used tool extension (MLCad, LDCad, LPub3D) | How we ask for "turn the model over" when the next parts go underneath. |
| [LeoCAD meta commands](https://www.leocad.org/docs/meta.html) | `0 !LEOCAD PIECE STEP_HIDE`, camera metas, groups | Example of tool-specific metas; we do not depend on them. |
| [LPub3D](https://www.linuxlinks.com/lpub3d-ldraw-editor-lego-style-digital-building-instructions/) (GPL-3.0) | Builds LEGO-style instruction pages from an LDraw file with steps: parts lists per step, call-outs, rotation icons. Renders with LDView, LeoCAD's renderer or POV-Ray. Has console commands for a batch mode and a headless mode | Can lay out the PDF from our stepped `.mpd` without a person, if its batch mode is good enough (to be tried). It does not decide the order; it uses the steps it is given. |
| [BrickLink Studio, "Divide into steps"](https://studiohelp.bricklink.com/hc/en-us/articles/7123910550039-Automatic-instructions-Divide-into-steps) | Creates steps automatically from a selection of parts. Its help page says it works best on simple builds with studs on top and suggests sub-models when it does not work well. No command line or API is mentioned | Good for a person polishing a module's instructions by hand. Not usable in an automated loop, and its heuristic is for studded builds, not Technic. |
| [LEGO patent US7979251](https://patents.google.com/patent/US7979251), "Automatic generation of building instructions" (2011) | Finds a sequence of **removals** on the finished model (single parts or sub-assemblies), chosen on a connectivity graph with scores for how easy a part is to detach and a veto for blocked removals, then reverses it into building steps, grouped into a tree with sub-steps for sub-assemblies | The core idea we use: plan by disassembly, which naturally respects "this part can no longer go in once that one is there". Mainly described for studded bricks; it mentions pegs and axles only in passing. |
| [Agrawala et al., SIGGRAPH 2003](https://graphics.stanford.edu/papers/assembly_instructions), "Designing effective step-by-step assembly instructions" | Design principles from cognitive psychology experiments: group parts the way people think of sub-assemblies; one significant part per step with its fasteners; show new parts and some old ones for context (visibility is the strongest principle); change the view only when visibility needs it; skip repeated operations after showing them once. A planner searches feasible orders under hard constraints (interference, attachment, ordering) with visibility as the score | Our step rules and our visibility check come from here. Also the key claim: planning the order and presenting it are one problem. |
| [Planning Assembly Sequence with Graph Transformer](https://ar5iv.labs.arxiv.org/html/2210.05236) (Ma et al., 2022) | Learns assembly order on a graph of connections and "blocked motion" edges; tested on 100 small studded models | The graph shape (connection edges plus blocking edges) is the right representation; a learned model is not needed for our sizes. |
| [MEPNet](https://www.ecva.net/papers/eccv_2022/papers_ECCV/papers/136970663.pdf), "Translating a Visual LEGO Manual to a Machine-Executable Plan" (ECCV 2022) | Reads existing manual pages and recovers the 3D pose of each part added per step | The reverse of what we do. Suggests a check: if a reader (a vision model) cannot tell from our step picture what was added and where, the step is unclear. Studded bricks only. |
| [Neural Assembler](https://arxiv.org/html/2404.16423v1) (2024), [BrickPal](https://arxiv.org/html/2307.03162v1) (2023), [Prompt-to-Parts](https://arxiv.org/pdf/2512.15743) (2025) | Predict assembly orders from images, propose next bricks for AR guidance, or generate LDraw models with an LLM and order them; all for studded bricks; Prompt-to-Parts says it optimises for valid files rather than physical buildability | Confirms the gap: nobody published automatic instructions for Technic mechanisms. |

Conclusions:

1. **No tool decides a Technic build order for us.** LPub3D and Studio lay out
   steps that already exist; the research covers studded bricks. So we plan
   the order ourselves and hand standard LDraw steps to existing tools for
   the pages.
2. **Disassembly planning is the right core**, with Technic-specific blocking
   rules (an axle needs a free path along its axis; a pin goes in along its
   hole's axis; a gear on an axle between two beams must be placed before the
   second beam).
3. **Most of the order should come from the modules**, not from a search over
   the whole robot. Modules are hand-designed and pre-validated, so their
   authors can also write how to build them, the same bet the design loop
   already makes. The search is for joining modules and for generated shells.

## Inputs

| Input | From | Notes |
|---|---|---|
| Module sub-models | designer (`Module.build(params)`) | Placed parts in each module's own frame, plus the module's **build order** (new, below). |
| Assembly tree | designer (`spec.modules`, `attach_to`) | Which module mounts on which socket, and the socket poses. |
| Parts catalog | `data/parts.json`, extended in [designer.md](designer.md#parts-knowledge) | Connection points (pin holes, axle holes) with their axes, from LDCad snap metas and the override file; bounding boxes. |
| Device and port map | `spec.modules[].ports` | For the cable step. |
| Start pose | program stage ([program.md](program.md)) and mechanism model | The joint angles the program assumes when it starts. |
| Reference viewpoints | description stage | Side profile, front three-quarter, for renders that match the reference images. |

## Modules ship a build order

Each module gains a third output next to its sub-model and mechanism:

```jsonc
// returned by Module.build_steps(params)
{
  "module": "locomotion.walker4_crank",
  "sub_builds": [
    {"id": "leg_left", "repeat": 2, "mirror_of": null,
     "steps": [["beam_upper", "pin_knee_1", "pin_knee_2"], ["beam_lower", "foot"]]},
    {"id": "leg_right", "repeat": 2, "mirror_of": "leg_left"}
  ],
  "steps": [
    ["frame_beam_l", "frame_beam_r", "motor_left", "motor_right"],
    ["axle_crank_l", "gear12_l", "bush_l"],
    ["gear36_l", "crank_l_front", "crank_l_rear"],
    {"align": "cranks_left", "text": "Front and rear cranks point opposite ways"},
    ["sub:leg_left", "sub:leg_left"]
  ],
  "rotate_before": {"axle_crank_l": [0, 90, 0]}
}
```

- Steps name parts by their **local ids** in the module's sub-model, so the
  order survives parameter changes (a longer leg is still `beam_upper`).
- `repeat` and `mirror_of` give the "2x" call-outs real LEGO instructions use
  for legs and other symmetric sub-builds.
- `align` steps are not parts: they are things the builder must do so the
  mechanism works, such as setting crank phase. They become build invariants
  (below).
- Module tests check that the module's own order is buildable (next
  section), so a module that ships a broken order fails before any design
  uses it.

Generated parts (shells, the parts that join modules) have no hand-written
order; the planner orders them.

## Planning the build order

Code, no LLM.

1. **Sub-builds first.** Each module's sub-builds become call-outs. A module
   whose parts all hang on one socket of its parent can be built separately
   and attached in one step (a head, a gripper); a module whose parts are
   interleaved with its parent's (gears passing through the root's frame) is
   built in place.
2. **Module order** follows the assembly tree from the root outward, but by
   disassembly: starting from the finished robot, repeatedly remove a module
   (or a group of loose generated parts) that can come off without removing
   anything else, choosing removals in this preference order: shells and
   decorations, then leaves of the tree, then modules that depend on a
   socket nobody else uses. The reversed removal list is the build order.
   This is the LEGO patent's approach at the level of modules.
3. **Within a module**, use its shipped order. Inside generated shells, run
   the same disassembly search at the level of parts.
4. **Blocking rules** decide whether something can be removed (equivalently,
   inserted at that point):
   - a pin or axle moves only along its own axis, and needs a free path out
     on at least one side;
   - a beam or panel held by pins comes off along the pins' axis;
   - an axle cannot be removed while a part keyed onto it is held in place by
     beams on both sides of that part along the axle;
   - a part inside a closed frame must go in before the frame closes;
   - cables are not in the model; they are a separate step at the end.
   Paths are checked with bounding boxes swept along the insertion axis, which
   is coarse but cheap, with the snap data giving the axes.
5. **Brick and motors early.** Heavy, central parts (the EV3 brick, the large
   motors) usually anchor a build; when the order lets them, they go in early
   so later steps have something to hold. A soft preference, not a rule.

## Laying out the steps

From the plan to pages, following Agrawala et al.:

- **Step size:** at most one significant part (beam, motor, gear, sensor) per
  step plus the pins and bushes that fix it; split larger groups. Fasteners
  that go in a row (eight pins along a beam) stay in one step.
- **Visibility:** every new part must be visible in the step's picture, plus
  enough old parts to show where it goes. The camera stays the same from
  step to step and only turns (`0 ROTSTEP`) when visibility drops below a
  threshold; the turn gets a rotation icon.
- **Repetition:** a sub-build used more than once is shown once with "2x" or
  "4x"; mirrored sub-builds are shown once each.
- **Parts list per step:** derived from the plan, with lengths drawn next to
  beams and axles (the "1:1" length marks people use to tell a 7 from a 9).
- **Highlighting:** new parts at full colour, earlier parts slightly faded, as
  in recent LEGO instructions.

The result is one `.mpd` with `0 STEP` and `0 ROTSTEP` lines and sub-models
for the call-outs, which any LDraw tool can open, plus a `BuildPlan` JSON with
the same structure and the extra information LDraw has no place for.

## Rendering

One renderer setup serves three uses:

| Use | When | Output |
|---|---|---|
| Design review views | Every design iteration (designer's silhouette review) | PNG from the reference viewpoints |
| Report and 3D viewer | Each proposal shown to the user | PNGs and an HTML page with an interactive model |
| Instruction steps | Once, for the accepted design | One image per step, parts-list images |

Candidates, to be tried in this order:

1. **LDView** for fast headless still images (it is also what LPub3D uses for
   native rendering).
2. **LPub3D** batch/headless mode to lay out the PDF pages from the stepped
   `.mpd`. If its batch mode turns out to need too much manual setup, our own
   HTML step viewer is the fallback for v1 and the PDF waits.
3. **A web viewer** for the interactive 3D model and per-step navigation.
   three.js has an LDraw loader; whether it handles our stepped `.mpd` and
   EV3 parts well is to be checked.
4. **Blender** (an LDraw importer) for nicer images later, if needed.

The LDraw parts library is downloaded at setup, as in the designer spec, and
not committed.

## Buildability checks (inside the design loop)

These run on every design that reaches the simulator, not only on the final
one, because an unbuildable design is a design error. Same contract and error
shape as every other validator.

| Code | Meaning | Typical hint |
|---|---|---|
| `BUILD_BLOCKED` | No order exists in which some part can be inserted (e.g. an axle trapped between two modules) | Attach module X to a socket on the other side, or move it before Y in the tree |
| `BUILD_FLOATING` | At some step a part or sub-build touches nothing already placed | Change the module order, or add a connecting beam |
| `BUILD_HIDDEN` (warning) | New parts are less than the visibility threshold in every allowed view | Usually a layout issue; reported, not sent to the designer |
| `BUILD_STEP_TOO_BIG` (warning) | A module's shipped order has a step that cannot be split under the rules | Fix the module's build order |
| `BUILD_PARTIAL_UNSTABLE` (warning) | A sub-build cannot rest on the table in its build orientation (rolls, falls) | Reorder or rotate the sub-build |
| `BUILD_CABLE` | A device cannot be connected to its port once the robot is built (port hidden under a shell) | Leave the brick's port side open, or connect cables before shell X |

`BUILD_BLOCKED`, `BUILD_FLOATING` and `BUILD_CABLE` go back to the designer as
errors. The others are warnings in the report.

## Build invariants and the start pose

Some things only the builder can get right, and the program depends on them:

- **Mechanical alignments** the program cannot change. In a crank walker with
  one motor per side, the front and rear cranks on the same side are geared
  together, so their 180° offset is set by hand, once, during the build.
- **The start pose** the program assumes. EV3 motors count angle from where
  they were when the program started, so the program needs the robot to start
  in a known pose, or to find it (a homing routine against a stop or a
  sensor).

The build plan lists these as `invariants`, each with a check the builder can
see ("the marker on the left crank points down"). The program stage reads the
same list as its `assumptions`, and the simulator starts every scenario from
the same pose, so the instructions, the program and the simulation agree.

## Output: `BuildPlan`

```jsonc
{
  "schema_version": "0.1",
  "design_ref": "out/design.json",
  "model": "out/model_steps.mpd",            // the model with 0 STEP / 0 ROTSTEP and call-out sub-models
  "sub_builds": [{"id": "leg_left", "repeat": 2, "steps": [1, 2]}],
  "steps": [
    {"n": 1, "sub_build": "leg_left", "add": [{"part": "32524", "local": "legs/beam_upper", "qty": 1}, {"part": "2780", "qty": 2}],
     "view": "side", "image": "out/steps/001.png"},
    {"n": 14, "align": "cranks_left", "text": "Front and rear cranks point opposite ways", "image": "out/steps/014.png"}
  ],
  "cables": [{"port": "B", "device": "legs.left_motor", "cable_cm": 35}],
  "invariants": [
    {"id": "crank_phase_left", "text": "Left front and rear cranks 180° apart", "set_at_step": 14},
    {"id": "start_pose", "text": "All cranks with the front-left foot down; head facing forward", "joints": {"legs.left_crank": 0, "legs.right_crank": 180, "neck.yaw": 0}}
  ],
  "bom": "out/bom.json",
  "artifacts": {"pdf": "out/instructions.pdf", "html": "out/instructions/index.html", "viewer": "out/viewer.html"},
  "warnings": []
}
```

## Checking the instructions themselves

Beyond the buildability checks, later and optional:

- **Round-trip check:** give a vision model each step's picture and parts
  list and ask where the new parts go; compare with the plan. A step it
  cannot read is probably unclear to a person too (the MEPNet idea, used as a
  test).
- **First real build:** the first time a module is built from generated
  instructions, the builder notes steps that were confusing; the fix goes
  into the module's shipped order, so every later design benefits. This
  mirrors the simulator's calibration from real builds.

## Implementation sketch

```
src/botspawn/build/
  assemble.py      # module sub-models at socket poses -> one .mpd (also used by the designer)
  blocking.py      # insertion axes and swept-box blocking tests from snap data
  plan.py          # disassembly planning: module order, shell parts, sub-builds
  layout.py        # step splitting, visibility, ROTSTEP, parts lists
  render.py        # LDView / LPub3D / web viewer wrappers
  checks.py        # BUILD_* findings
  buildplan.py     # BuildPlan model
```

Renderers are optional dependencies (`pip install -e .[render]`); the
planning and checks are pure Python and run without them.

## Worked example: AT-AT walker

Following the AT-AT design in [designer.md](designer.md#worked-example-at-at-walker)
after the simulator's changes (11-stud legs, wider stance). Illustrative.

1. **Call-out, "2x": left leg.** Upper beam, knee pins, lower beam, round foot.
   **Call-out, "2x": right leg**, mirrored.
2. **Frame:** two large motors side by side with frame beams; motors go in
   early as the heaviest parts and give the frame its shape.
3. **Left drive:** axle through the frame, 12-tooth gear, bush; then the
   36-tooth gear and the two cranks. **Align:** front and rear cranks point
   opposite ways. Same for the right side.
4. **Legs onto cranks**, rotated view from below (`ROTSTEP`) so the pins into
   the cranks are visible.
5. **Brick on the frame.** The planner first proposed the body shell before
   the brick; the disassembly order put the brick earlier because the shell's
   beams lock onto the brick's side holes.
6. **Neck:** turntable with the medium motor on the front socket.
   **Call-out:** head with the IR sensor inside, wedge shell and the two chin
   barrels (`ROTSTEP` to show the underside).
7. **Body shell** panels.
8. **Cables:** B to the left motor (35 cm), C to the right motor (35 cm), A to
   the head motor (50 cm, it turns with the neck), S4 to the IR sensor. In the
   first proposal the body shell covered the brick's sensor ports:
   `BUILD_CABLE`, hint "leave the port side open"; the designer moved one
   shell panel.
9. **Start pose:** front-left foot down, head straight. Then load the program.

## Open questions

1. **LPub3D in batch mode:** whether it can produce acceptable pages from our
   stepped file with no manual edits, or whether our own HTML pages are the
   real product and the PDF comes later.
2. **Blocking test precision:** whether swept bounding boxes are good enough,
   or whether we need part meshes for tight Technic spots.
3. **Cables in pictures:** whether to draw cables at all (LDraw flexible
   parts) or keep the port table, as many fan-made instructions do.
4. **Module build orders authored by hand:** how much an LLM can draft from a
   module's sub-model, versus a person ordering it in Studio first. Hand-made
   first, like the modules themselves.
5. **Homing vs start pose:** whether walkers should home themselves with a
   spare sensor (the touch sensor is unused in the AT-AT) instead of relying
   on the builder's start pose.
