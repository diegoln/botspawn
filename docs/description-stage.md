# Description stage (spec)

> Status: proposal. Nothing here is implemented yet. It sits **upstream** of the
> design loop described in [architecture.md](architecture.md) and does not change
> any existing contract.

## Purpose

Today `botspawn design` starts from a one-line task ("follow a black line"). That
works for task robots, but not for the other thing people want to build: a
robot that **imitates something they have seen**, such as a walking machine
from a film, an animal or a real vehicle.

The description stage turns a *reference* (photos, video clips, a few words)
into a **RobotDescription**: a structured, LEGO-free account of what the thing
looks like, how it moves, what it sounds like, how it reacts, and what matters
most about it. A second, specialised system (the existing design loop) then
turns that description into an EV3 robot.

```
images ─┐
clips ──┼─► preprocess ──► Describer (LLM, vision) ──► RobotDescription ──► user review
notes ──┘   (keyframes)          ▲                          │                    │
                                 └── description errors ────┘                    ▼
                                                                         design loop
                                                                  (Proposer → RobotSpec → validators)
```

Why two stages instead of one prompt:

- **Different jobs.** Describing a reference is perception. Fitting it into
  three motors and a fixed parts bin is engineering. Mixing them makes the model
  drop features silently ("it can't walk, so I'll put it on wheels") before
  anyone has decided that.
- **The description is an artifact.** It is JSON the user can read and edit,
  it is cheap to regenerate, and it can be reused when the kit or the module
  library changes.
- **It gives the designer something to be checked against.** Every feature in
  the description has to be either built or explicitly dropped, which replaces
  the keyword heuristic in `check_task_coverage` with a real coverage check.

## Non-goals

- The describer never mentions LEGO, parts, motors, gears, ports or sensors.
  It describes the reference, not a solution.
- It does not choose what to drop. It ranks; the designer decides.
- It does not reproduce exact geometry. Proportions and silhouette are enough;
  the module library cannot place arbitrary shapes anyway.

## Inputs

| Input | Required | Notes |
|---|---|---|
| Images | at least one image **or** one clip | Any angle. Side profile and front three-quarter views help most. |
| Video clips | optional | Short (≤ 30 s each). Each clip should show one behaviour: walking, turning, firing. |
| Text notes | optional | Intent and constraints in the user's words: "the head turning is the fun part", "ignore the side guns", "for a 10-year-old". |
| Reference name | optional | "AT-AT walker". Lets the model use what it already knows, but evidence from the inputs wins when they disagree. |

Every input gets a stable id (`img_01`, `clip_01`, `note_01`) that the output
uses as evidence. Inputs stay local (`.botspawn/refs/`); they are never committed.

## Video processing

The model reads images, not video, so clips are reduced to frames first. This
step is deterministic and has no LLM in it.

1. **Keyframes.** For each clip, extract frames with `ffmpeg`: scene-change
   detection plus uniform sampling (default 2 fps, cap 24 frames per clip).
   Each frame keeps its timestamp.
2. **Contact sheets.** Tile consecutive frames into a grid with the timestamp
   burned into each tile. One sheet shows the order of events in a single
   image, which is what the model needs to read a gait or a sequence.
3. **Pass 1, inventory of motion.** Per clip, the describer sees the contact
   sheet and lists *what moves*: which body part, roughly how, and in which
   time window.
4. **Pass 2, focused timing.** For each motion found in pass 1, re-extract
   that window at a higher rate (e.g. 8 fps) and ask for the details that need
   it: period, phase order of legs, range of motion, whether two parts move
   together.
5. **Audio.** The model cannot hear the clip. In v1 sounds come from the
   user's notes and from visual cues (muzzle flash, a stomp landing), always
   marked with lower confidence. A proper audio path is an open question.

Budget knobs: frames per clip, frames per request, and whether pass 2 runs at
all (it is skipped for still-image-only references).

## Output: `RobotDescription`

One JSON object. Field-level evidence and confidence are the point: the
designer and the user should be able to see what was *seen*, what was *told*
and what was *guessed*.

### Shared shapes

```jsonc
// Attached to every feature below.
"confidence": "high" | "medium" | "low",
"evidence": [
  {"source": "clip_01", "t": "00:03.0-00:07.5"},       // a time window in a clip
  {"source": "img_01", "region": "front legs"},         // a region of an image
  {"source": "note_01"},                                // the user said so
  {"source": "inferred", "reason": "muzzle flash implies a firing sound"}
]
```

`inferred` is allowed but must carry a reason. A feature whose only evidence
is `inferred` cannot be `high` confidence.

### Top level

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | string | `"0.1"` |
| `name` | string | Short name for the robot. |
| `summary` | string | One paragraph, functional: what it is and what it does. |
| `inputs` | list | Ids and one-line captions of every input used. |
| `form` | object | Silhouette and proportions (below). |
| `motions` | list | Everything that moves (below). |
| `sounds` | list | Everything it sounds like (below). |
| `signals` | list | Visible non-motion output: lights, glowing eyes, a screen. |
| `behaviours` | list | Reactions: trigger → response sequence (below). |
| `priorities` | object | What makes it recognisable and what may go (below). |
| `uncertainties` | list | What the describer could not settle, and which input would settle it. |

### `form`

- `silhouette`: one sentence a person could sketch from.
- `parts`: the body parts that matter, each with `id`, `name`, `shape`
  (plain words: "box, longer than tall"), `size` relative to the main body
  (`{"length": 1.0, "height": 0.45}`), `attached_to` (another part id), and
  `count` when there are several (legs).
- `proportions`: the ratios that define the look, as sentences with numbers
  ("legs are about 1.3× the body height").
- `symmetry`: e.g. `"left-right"`.

Sizes are relative on purpose. Absolute scale is a design decision.

### `motions`

Each motion:

| Field | Meaning |
|---|---|
| `id`, `name` | `"walk"`, `"head_pan"` |
| `kind` | `locomotion`, `joint`, `effector` (fires, grabs, launches) or `expressive` (bobs, wags) |
| `parts` | Part ids that move. |
| `description` | Plain words. |
| `dof` | Degrees of freedom as words: `"yaw"`, `"pitch"`, `"linear"`. |
| `range` | Approximate, e.g. `"±40° yaw"`. |
| `tempo` | Period or speed: `"one stride ≈ 2.5 s"`. |
| `gait` | Locomotion only: `legs`, `sequence` (order in which feet lift), `feet_on_ground` (how many at once), `style`. |
| `coupled_with` | Motion ids that always happen together (useful: coupled motions can share a drive). |
| `when` | `"continuous while moving"`, `"in behaviour fire_at_target"`, `"idle"`. |
| `confidence`, `evidence` | As above. |

### `sounds` and `signals`

Each sound: `id`, `description` (what it sounds like, in words), `when`
(attached to a motion or behaviour id), `character` (`"deep, mechanical,
slow"`), `confidence`, `evidence`. Signals have the same shape with
`description` of the light or display.

### `behaviours`

Each behaviour is a small script the designer can turn into a program:

```jsonc
{
  "id": "fire_at_target",
  "trigger": "something appears in front of the head",
  "response": ["stop walking", "head_pan toward it", "fire (×2)", "sound blast", "resume walking"],
  "confidence": "medium",
  "evidence": [...]
}
```

`trigger` is described as a perception in plain words ("something comes
close", "it is touched", "it reaches an edge"). The designer maps it to a
sensor.

### `priorities`

This is the most important part for the designer, because an EV3 kit cannot
do everything a film prop does.

- `identity`: ordered list of feature ids, most recognisable first. If a
  build keeps only the first two, would people still recognise it?
- `features`: for every motion, sound, signal and behaviour, a `tier`
  (`essential`, `important`, `nice_to_have`) and a one-line `why`.
- `acceptable_simplifications`: things that may be faked or merged, in plain
  words ("firing can be a sound and a light instead of a projectile").
- `must_not`: anything the user ruled out ("must not be on wheels").

The user's notes outrank the describer's own ranking.

### Description validators

The same `ValidationError{code, message, module, hint, severity}` shape the
design loop uses, so the describer can run in the same propose → validate →
fix loop. Pure checks, no LLM:

- `DESC_SCHEMA`: parses as `RobotDescription`.
- `DESC_DANGLING_REF`: every `parts`, `coupled_with`, `when` and `identity`
  reference points to an existing id.
- `DESC_NO_PRIORITY`: every feature has a tier in `priorities.features`.
- `DESC_NO_ESSENTIAL`: at least one feature is `essential`.
- `DESC_NO_EVIDENCE`: every feature has evidence; `inferred` has a reason.
- `DESC_OVERCONFIDENT`: `high` confidence with only `inferred` evidence.
- `DESC_IMPLEMENTATION_TALK` (warning): the text mentions LEGO, motors,
  gears, axles, ports, sensors or part numbers. The hint says to describe the
  reference instead.

### User review

`botspawn describe` writes `description.json` and prints a short readable version
(summary, identity order, essentials, open uncertainties). The user can edit
the file, especially `priorities`, before design. This is the cheapest place
in the whole pipeline to fix a misunderstanding.

## Handoff to the design stage

### Step 1: works with today's loop

`run_design_loop` takes `task: str`. A deterministic `render_task(description)`
turns the description into that string: summary, identity order, essential
and important features with their `tempo`/`gait`/`range`, behaviours, and the
`must_not` list. No change to `loop.py` is needed to try this, which makes it
a good first experiment.

### Step 2: structured handoff

- `ProposalContext` gains `description: RobotDescription | None`, and
  `render_prompt` includes it as JSON next to the module library.
- `RobotSpec` gains a coverage section the designer must fill in:

  ```jsonc
  "coverage": {
    "walk":      {"by": ["legs_left", "legs_right"], "note": "one motor per side, front and back leg 180° apart"},
    "head_pan":  {"by": ["head"]},
    "fire":      {"by": ["sound", "status_light"], "note": "faked: sound + red light, no projectile"},
    "side_guns": {"dropped": "no motor left; nice_to_have"}
  }
  ```

- New design validators, replacing the keyword heuristic for described
  robots:
  - `DESIGN_FEATURE_UNACCOUNTED` (error): a feature in the description is
    neither covered nor dropped.
  - `DESIGN_ESSENTIAL_DROPPED` (error): an `essential` feature was dropped.
  - `DESIGN_MUST_NOT` (error): the spec does something in `must_not`.
  - `DESIGN_DROP_NO_REASON` (warning): a drop without a reason.
- The final output includes a short **design report** for the user: what was
  kept, what was faked, what was dropped and why.

### What the designer knows that the describer doesn't

The designer maps description concepts onto the EV3 platform:

| Description concept | EV3 resource |
|---|---|
| A motion | A motor (large or medium), possibly shared with coupled motions through gears or a linkage |
| A trigger | A sensor: IR (distance / beacon), touch, colour |
| A sound | The brick speaker (Pybricks `ev3.speaker`: built-in sound files, beeps, tones) |
| A light | The brick status light (red / green / orange) or the screen |

The budget it trades against: the default kit (45544 + 45560, plus an extra
medium motor) has **two large motors and two medium motors**; the brick has **four motor ports** and **four sensor ports**.
So a reference with five independent motions cannot keep all of them; the
`priorities` and `coupled_with` fields are how it decides which to merge and
which to drop.

### Gap in the module library

The current library is wheeled only (`drivebase.2wd` as the only root). A
walker like the example below needs modules that do not exist yet, for
example `locomotion.walker4` (a leg linkage driven by one motor per side),
`head.pan` (a turntable on the medium motor) and `effector.launcher`. Adding
them is design-stage work and out of scope here; this spec only makes the
need visible.

## Worked example: AT-AT walker

The classic four-legged walker from Star Wars. The values below show the
shape and level of detail the describer should produce; they are written by
hand for illustration, not produced from real footage.

### Inputs

- `img_01`: side profile of the walker standing.
- `img_02`: front three-quarter view, head and chin guns visible.
- `clip_01` (12 s): walking left to right across the frame.
- `clip_02` (8 s): stops, head turns toward the camera, fires twice.
- `note_01`: "Classic Star Wars quadruped walker. Walks, turns its head,
  fires. The walking is what matters."

### Output

```json
{
  "schema_version": "0.1",
  "name": "AT-AT walker",
  "summary": "A tall four-legged walking machine with a large boxy body and a smaller head on a short neck at the front. It walks slowly and heavily, can turn its head to look around, and fires guns mounted under and beside the head. When it spots a target it stops, turns its head toward it and fires.",
  "inputs": [
    {"id": "img_01", "caption": "side profile, standing"},
    {"id": "img_02", "caption": "front three-quarter, head detail"},
    {"id": "clip_01", "caption": "walking, 12 s"},
    {"id": "clip_02", "caption": "stops, turns head, fires, 8 s"},
    {"id": "note_01", "caption": "user note"}
  ],
  "form": {
    "silhouette": "A long box held high on four tall, straight legs, with a smaller wedge-shaped head jutting forward from the front on a short neck.",
    "parts": [
      {"id": "body", "name": "body", "shape": "box, about twice as long as tall, slightly tapered at the front", "size": {"length": 1.0, "height": 0.45, "width": 0.4}, "attached_to": null,
       "confidence": "high", "evidence": [{"source": "img_01", "region": "whole"}]},
      {"id": "neck", "name": "neck", "shape": "short ribbed tube", "size": {"length": 0.15}, "attached_to": "body",
       "confidence": "high", "evidence": [{"source": "img_01", "region": "front"}]},
      {"id": "head", "name": "head", "shape": "wedge, narrower at the front, flat top", "size": {"length": 0.35, "height": 0.25, "width": 0.2}, "attached_to": "neck",
       "confidence": "high", "evidence": [{"source": "img_02", "region": "head"}]},
      {"id": "leg", "name": "leg", "shape": "long straight upper and lower segment with a knee and a wide round foot", "size": {"length": 1.1}, "attached_to": "body", "count": 4,
       "confidence": "high", "evidence": [{"source": "img_01", "region": "legs"}]},
      {"id": "chin_guns", "name": "chin guns", "shape": "two short barrels under the front of the head", "size": {"length": 0.1}, "attached_to": "head", "count": 2,
       "confidence": "high", "evidence": [{"source": "img_02", "region": "under head"}]},
      {"id": "side_guns", "name": "side guns", "shape": "one small barrel on each side of the head", "size": {"length": 0.08}, "attached_to": "head", "count": 2,
       "confidence": "medium", "evidence": [{"source": "img_02", "region": "head sides"}]}
    ],
    "proportions": [
      "Legs are about 2.5× the body height, so the body sits high above the ground.",
      "The head is about a third of the body length and sits slightly below the body's top line.",
      "Front and back legs are near the corners of the body; the stance is about as wide as the body."
    ],
    "symmetry": "left-right"
  },
  "motions": [
    {
      "id": "walk",
      "name": "walk",
      "kind": "locomotion",
      "parts": ["leg", "body"],
      "description": "Slow, deliberate walk. Each leg lifts, swings forward and plants while the other three carry the body. The body bobs slightly and rocks side to side with each step.",
      "dof": "forward travel; turning not seen",
      "tempo": "one full cycle of all four legs ≈ 3 s",
      "gait": {
        "legs": 4,
        "sequence": ["back left", "front left", "back right", "front right"],
        "feet_on_ground": 3,
        "style": "slow, heavy, one foot in the air at a time"
      },
      "coupled_with": [],
      "when": "continuous while moving",
      "confidence": "medium",
      "evidence": [{"source": "clip_01", "t": "00:01.0-00:10.0"}, {"source": "note_01"}]
    },
    {
      "id": "head_pan",
      "name": "head turn",
      "kind": "joint",
      "parts": ["head", "neck"],
      "description": "The head turns left and right on the neck, independently of the body.",
      "dof": "yaw",
      "range": "about ±40°",
      "tempo": "slow, about 1.5 s from centre to one side",
      "coupled_with": [],
      "when": "idle look-around, and in behaviour fire_at_target",
      "confidence": "high",
      "evidence": [{"source": "clip_02", "t": "00:01.5-00:04.0"}, {"source": "note_01"}]
    },
    {
      "id": "head_tilt",
      "name": "head tilt",
      "kind": "joint",
      "parts": ["head"],
      "description": "The head dips slightly while aiming.",
      "dof": "pitch",
      "range": "small, about 10°",
      "coupled_with": ["head_pan"],
      "when": "in behaviour fire_at_target",
      "confidence": "low",
      "evidence": [{"source": "clip_02", "t": "00:03.5-00:04.5"}]
    },
    {
      "id": "fire",
      "name": "fire chin guns",
      "kind": "effector",
      "parts": ["chin_guns"],
      "description": "Two bright bolts leave the chin guns in quick succession.",
      "tempo": "two shots about 0.5 s apart",
      "coupled_with": [],
      "when": "in behaviour fire_at_target",
      "confidence": "high",
      "evidence": [{"source": "clip_02", "t": "00:05.0-00:06.5"}, {"source": "note_01"}]
    }
  ],
  "sounds": [
    {"id": "footfall", "description": "a heavy mechanical thud as each foot lands, with a hiss of hydraulics", "character": "deep, metallic, slow", "when": "walk, once per foot landing",
     "confidence": "low", "evidence": [{"source": "inferred", "reason": "feet visibly land hard in clip_01; no audio read"}]},
    {"id": "blast", "description": "a sharp, loud laser blast per shot", "character": "short, punchy", "when": "fire",
     "confidence": "low", "evidence": [{"source": "inferred", "reason": "muzzle flash in clip_02; no audio read"}]}
  ],
  "signals": [
    {"id": "muzzle_flash", "description": "a bright red-orange flash at the chin guns on each shot", "when": "fire",
     "confidence": "high", "evidence": [{"source": "clip_02", "t": "00:05.0-00:06.5"}]}
  ],
  "behaviours": [
    {
      "id": "patrol",
      "trigger": "nothing in front",
      "response": ["walk forward", "occasionally head_pan to look around"],
      "confidence": "medium",
      "evidence": [{"source": "clip_01"}, {"source": "inferred", "reason": "look-around between clips is assumed"}]
    },
    {
      "id": "fire_at_target",
      "trigger": "something appears in front of the head",
      "response": ["stop walking", "head_pan toward it", "head_tilt down", "fire twice with blast and muzzle_flash", "head back to centre", "resume walking"],
      "confidence": "medium",
      "evidence": [{"source": "clip_02", "t": "00:00.0-00:08.0"}]
    }
  ],
  "priorities": {
    "identity": ["form", "walk", "head_pan", "fire", "footfall"],
    "features": {
      "walk":           {"tier": "essential",    "why": "the user said the walking is what matters; a wheeled version would not read as this machine"},
      "head_pan":       {"tier": "important",    "why": "the second most recognisable motion and the user named it"},
      "fire":           {"tier": "important",    "why": "named by the user, but can be faked without a projectile"},
      "muzzle_flash":   {"tier": "nice_to_have", "why": "sells the firing if there is a light to spare"},
      "blast":          {"tier": "important",    "why": "cheap way to make firing feel real"},
      "footfall":       {"tier": "nice_to_have", "why": "adds weight to the walk"},
      "head_tilt":      {"tier": "nice_to_have", "why": "barely visible and low confidence"},
      "patrol":         {"tier": "important",    "why": "the default behaviour"},
      "fire_at_target": {"tier": "important",    "why": "the reaction that makes it feel alive"}
    },
    "acceptable_simplifications": [
      "Firing can be a sound and a light instead of anything leaving the guns.",
      "The side guns can be static or left out.",
      "The legs can move in diagonal pairs instead of one at a time, as long as it clearly walks."
    ],
    "must_not": ["move on wheels or tracks"]
  },
  "uncertainties": [
    {"question": "Does it turn while walking, and how?", "would_resolve": "a clip of it changing direction"},
    {"question": "Exact leg order in the gait.", "would_resolve": "a slow clip of the legs from the side, or the user's word"},
    {"question": "What the footfall and blast sounds are actually like.", "would_resolve": "an audio description in the notes, or an audio path"}
  ]
}
```

### What the design stage might do with it (illustrative)

Not part of the describer's output; shown to make the handoff concrete.

- `walk` is essential and `must_not` rules out wheels, so locomotion gets the
  two large motors: one per side, front and back leg on each side linked
  180° apart. That keeps the walk recognisable and, as a bonus, lets it turn
  by running the sides at different speeds (which also answers the first
  uncertainty by design).
- `head_pan` gets the medium motor on a turntable in the head.
- No motor is left for `fire` or `head_tilt`. `fire` is kept through the
  listed simplification: the blast sound on the speaker plus a red status
  light. `head_tilt` and `side_guns` are dropped as `nice_to_have`.
- `fire_at_target` needs "something appears in front of the head": the IR
  sensor goes in the head, facing forward, so it turns with the head.
- The design report would say: walking and head kept; firing faked with
  sound and light; head tilt and side guns dropped for lack of a motor.

## Open questions

1. **Extra parts.** Two options, not decided:
   (a) the user declares extra parts they own on top of the base kit (a
   fourth motor, more beams), as an inventory file layered over `31313.json`;
   or (b) the designer is allowed to go beyond the kit while minimising the
   extras, and returns a short "you would also need" list that the user
   accepts or rejects. They can coexist (declare what you have, then let the
   designer suggest the minimum on top). This changes the designer's budget,
   not the description, which is a reason to keep the description LEGO-free.
2. **Audio.** How sounds get into the description beyond the user's notes:
   an audio classifier, a transcription model, or a human-written line.
3. **Scale.** Who picks the absolute size: the user ("about 30 cm long") or
   the designer (from the brick, which fixes a minimum body size).
4. **Motion timing.** Whether keyframes and contact sheets are good enough to
   read a gait, or whether a point-tracking / pose-estimation step is worth
   adding for legged references.
5. **Conflicting references.** A film clip and a toy photo will disagree on
   proportions. Prefer the user's note, then video, then images, or ask?
6. **Review UX.** How much the user should be asked to edit the description
   before design, versus only when uncertainties are high.
7. **Evaluation.** A few hand-written "golden" descriptions (AT-AT, a dog, a
   forklift) and a round-trip check: does the designer's coverage report keep
   every essential feature?
