# Step 1, geometry: the drive base as real parts

*   **Author:** Elephant (Claude), for Diego
*   **Status:** Approved by Diego on 2026-12-03, after the Goldfish review
    (EGM stages 5 to 9, consolidated flow) and the fixes he approved.
    Implementation (2026-12-18): stages 1 to 5 are done. The kit is now the
    owner's own sets (45544 + 45560, see "Departures found during
    implementation"), imported from Rebrickable; `table.json` is generated
    from the owner's `collect` run; `drivebase.2wd` and `sensor.ir_front` are
    placed and the reference validates with no findings. Stage 6 done on
    2026-12-18: the owner opened `model.mpd` in LeoCAD and signed off ("all
    good"). Step 1 is complete.
*   **Date:** 2026-12-03
*   **Inputs:** [brainstorm_intake.md](01-geometry/brainstorm_intake.md) (context, spike,
    the owner's four brainstorm answers),
    [concepts_brief.md](01-geometry/concepts_brief.md) (eight Goldfish reviews and the
    owner's four decisions), [architecture.md](../architecture.md) (shared
    contracts this step extends),
    [consolidated_review_report.md](01-geometry/consolidated_review_report.md) (the
    review of the first draft) and
    [goldfish_review_report.md](01-geometry/goldfish_review_report.md) (what changed in
    response).

--------------------------------------------------------------------------------

## Overview

Today `drivebase.2wd` is a list of part counts. Nothing says where any part
sits, so nothing can check whether the robot can be built. Step 1 gives the
drive base and one sensor module real positions, built from real LEGO part
geometry, and adds checks that read those positions: is every intended joint
held by a pin or an axle, do two parts take up the same space, do two gears
mesh. The result is a `model.mpd` file that an LDraw viewer opens and the
owner recognises as a drive base built from the parts of the owner's kit
(LEGO MINDSTORMS EV3 Education 45544 plus expansion 45560; the doc was
written for retail set 31313, see "Departures found during
implementation"), plus a validator that approves
it and rejects broken copies, naming the part and the hole.

The step also prepares the learning loop for step 3, where an LLM will learn
from geometry findings: those findings use the shared finding format, and
only the ones the LLM can act on ever reach it or its lessons.

## The Problem

Three things are wrong or missing today.

1.  **No geometry.** Modules declare part counts by hand. The inventory check
    compares counts against a kit list that was written from memory. Nobody,
    human or code, can see the robot, and no check can catch two parts in the
    same place or a pin that holds nothing.
2.  **A wrong gear rule.** The validator, the prompt, the parameter
    descriptions and the part catalog use `(t1 + t2) / 32` studs for the
    distance between meshing gears. The real Technic rule is
    `(t1 + t2) / 16`: a 12-tooth and a 36-tooth gear sit 3 studs apart, not
    1.5. Every past run that tripped this check wrote a wrong lesson into
    `.botspawn/trace.jsonl`, and `Lessons` keeps putting it in front of the LLM.
3.  **A loop that cannot tell whose mistake a finding is.** `Lessons` counts
    every error that has a hint, and the loop retries on every error. A bug
    in a module's own placement code is not something the LLM can fix, so it
    would use up all six attempts and teach a lesson that does nothing.

The proposed solution:

*   a small `geometry/` package of pure-Python types and checks;
*   a committed table of per-part geometry (connectors and collision boxes),
    extracted with pyldraw3 from LDraw and LDCad shadow library files that
    are also committed, so any session can rebuild the table;
*   a `place()` function on modules that returns part positions and the
    joints it intends;
*   a route on every finding that sends module bugs to the module author
    instead of to the LLM.

## Goals

*   **G1. A drive base the owner can look at.** `botspawn validate
    examples/reference.json --out out/reference` writes
    `out/reference/model.mpd` with no LLM call and no API key. The file opens
    in BrickLink Studio on the owner's Mac as one model with two sub-models.
    The owner checks once, by eye, that it shows: the EV3 brick; two large
    motors under it; a wheel on each motor hub; a caster at the rear; the
    frame beams and pins holding these together; and the IR sensor on top,
    facing forward.
*   **G2. Real parts only.** Every part in that file is in the real kit
    inventory (45544 + 45560 since 2026-12-18; 31313 when this was
    written), imported from one pinned source and committed.
*   **G3. Approval.** The validator returns no error for the reference spec,
    and the library tests pass: re-extracting the table from the committed
    library files gives a byte-identical `table.json`, and pyldraw3 confirms
    the reference's declared joints wherever it has connector data for both
    parts.
*   **G4. Rejection with location.** Three broken models, each built in
    memory by a test, are rejected with a finding whose `location` names the
    instance, the parts and, where there is one, the hole:
    *   a pin removed from the drive base gives `GEOM_CONNECTION_MISSING`;
    *   a frame beam moved into the brick gives `GEOM_COLLISION`;
    *   a 12-tooth and a 36-tooth gear at 1.5 studs on a two-gear test model
        give `GEOM_GEAR_MESH`.
*   **G5. The right audience for each finding.** Findings caused by a
    module's own code are routed to the module author: the LLM never sees
    them, `Lessons` never counts them, and the loop stops at once instead of
    retrying.
*   **G6. The gear rule fixed everywhere at once.** One function computes a
    gear centre distance and every site calls it; a test asserts that 12 and
    36 teeth give 60 LDU (3 studs); no `/ 32` gear rule remains in `src/`,
    `README.md` or `docs/`; and a test loads a trace line written before the
    fix and shows that `Lessons` ignores it.
*   **G7. Tests that run in the cloud.** Every test, the extractor's
    included, runs from committed files, so the sessions that write the code
    can run all of them. The owner is needed only to add library files for a
    new part and for the one look in G1.

## Non-Goals

*   A physical build.
*   Design iteration: the LLM learning from geometry findings is step 3. Step
    1 only makes sure the findings already have the right shape and route.
*   Geared drive bases. The reference is direct drive, as the owner decided;
    the gear rule is tested on a separate two-gear model.
*   Placing modules other than `drivebase.2wd` and `sensor.ir_front`. The
    other library modules keep their hand-written part counts and get a
    warning that they were not placed.
*   Reading `model.mpd` back, and a `botspawn check` command for hand-edited files.
    Broken models are built in memory by the tests (owner's decision on the
    review, E1).
*   Extracting the loop engine and check registry that
    [architecture.md](../architecture.md#how-the-step-design-docs-hang-off-this-one)
    lists for step 1. This doc defers it to step 2, as architecture.md
    allows; step 1 adds only `rules_version` and `checks_run` to the trace.
*   Cable reach and cable choice. They need routed cable lengths, which come
    with the build planner (`BUILD_CABLE`, step 5).
*   Retention (an axle stopped at both ends), rigidity (a link held by two
    pins) and a floor-plane check for wheels and caster. All three are under
    Future Improvements.
*   Angled sockets (45°, triangle liftarms, turntables) and gear pairs that
    are not parallel. Step 1 poses are axis-aligned; the pose type is written
    so angles can be added.
*   CI. Tests run on the owner's machine and in cloud sessions; a CI job
    comes later (owner's brainstorm answer 3).
*   Renaming the project to Botspawn. Done separately, before step 1 is
    implemented.

## Open Questions

*   **Q1. Source and terms for the real 31313 inventory.** The plan imports
    the set's parts list from Rebrickable's public CSV downloads (the
    `inventories`, `inventory_parts` and `parts` files, plus LDraw ids from
    the part-relationship and external-id data), pinned by download date and
    SHA-256. Before committing the result, the implementer reads Rebrickable's
    terms for those downloads and records them in `data/inventories/NOTICE.md`.
    If the terms do not allow a committed derivative, the fallback is LEGO's
    own parts list printed at the back of the 31313 building instructions,
    typed in by hand and checked twice. This is settled in implementation
    stage 2, before the drive base's part list changes.
    **Answered (2026-12-18):** imported from Rebrickable's CSV downloads,
    pinned by date and SHA-256; the owner supplied the terms text for
    `data/inventories/NOTICE.md`.
*   **Q2. Does 31313 contain the caster and wheels the module uses?** The
    caster `32474` + `92911` and the wheel `56145c02` were chosen from the seed
    inventory, which was written from memory. The import in stage 2 answers
    this. If a part is missing, stage 2 picks the closest part the set has
    (for example a smooth beam skid instead of a ball caster) and records the
    change here.
    **Answered (2026-12-18):** the owner's kit has the socket `92911` and the
    steel ball `99948`, not the plastic ball `32474`, so the caster uses
    `99948`. It has wheels `56145` and tyres `44309`, which the kit check
    counts for `56145c02` (see "Departures found during implementation").
*   **Q3. Viewer.** G1 names BrickLink Studio because it runs on macOS and
    opens `.mpd` files. If the owner prefers another viewer, the only change
    is the README line that names it.
    **Answered 2026-12-18:** LeoCAD. Studio 2.0 (2.26.11) on the owner's Mac
    hung at 100% on Import model for every file, even a one-brick `3001`
    file, so the one look was done in LeoCAD 26.09, which opens `.mpd`
    directly with its own parts library.

## Critical User Journeys (CUJs)

### CUJ 1: The owner looks at the drive base once

*   **Given**: the repository checked out on the owner's Mac, `uv sync` run,
    and BrickLink Studio installed.
*   **When**: the owner runs `botspawn validate examples/reference.json --out
    out/reference`.
*   **Then**: the command prints `OK` and the list of checks with their status
    (`ran`, `failed` or `skipped`); it writes `model.mpd`, `bom.json` and
    `findings.json` to `out/reference/`; `model.mpd` opens in an LDraw viewer as one
    model with the drive base and the IR sensor as two sub-models; the owner
    checks the G1 list. This is a one-time sign-off. Later changes are covered
    by the tests.

### CUJ 2: A broken drive base is rejected and the finding says where

*   **Given**: a test that builds the reference spec, then takes the drive
    base's placed parts and removes one pin before the checks run.
*   **When**: the test calls `validate()`.
*   **Then**: the result holds one `GEOM_CONNECTION_MISSING` finding with
    route `module_author`. Its message reads like `joint drive/beam_left hole
    3 to drive/motor_left hole 1 is not held: drive/pin_07 is missing`, and
    its `location` holds `instances=["drive"]`, both parts, both holes and the
    position in LDU, so the test asserts on fields, not text. The same file
    tests the collision and gear cases of G4.

### CUJ 3: The designer only hears what it can fix

*   **Given**: a scripted proposer whose spec attaches `sensor.ir_front` to
    `drive.top` twice.
*   **When**: the design loop runs.
*   **Then**: `SOCKET_CROWDED` (route `designer`) goes back to the proposer and
    into the trace, and `Lessons` counts it. In a second run, a test module
    whose `place()` leaves out a pin produces `GEOM_CONNECTION_MISSING` with
    route `module_author`: the loop records that attempt and stops with
    `stopped_reason="module_fault"`, and `Lessons` ignores it.

### CUJ 4: A cloud session changes geometry code and runs the tests

*   **Given**: a cloud session with no access to library.ldraw.org, after
    `uv sync --extra geometry`.
*   **When**: it runs `pytest`.
*   **Then**: every test runs and passes or fails for real, including the
    tests marked `ldraw_library`, which read the library files committed under
    `data/ldraw/`. Without the `geometry` extra, only the `ldraw_library`
    tests are skipped, and the skip message names the missing package.

### CUJ 5: A part is added or the libraries are updated

*   **Given**: a new part that a module will place, or a new LDraw release or
    shadow-library commit worth adopting.
*   **When**: the owner edits `data/geometry/lock.json` (the part list or the
    pins), fetches the full libraries on the Mac (pyldraw3's `ldraw download`
    at the pinned release, and a clone of the shadow library at the pinned
    commit), and runs `python scripts/extract_geometry.py collect`.
*   **Then**: the script copies the files those parts need into `data/ldraw/`
    and updates its manifest. The owner commits that. From then on any
    session runs `python scripts/extract_geometry.py extract` to regenerate
    `data/geometry/table.json`, and the diff shows exactly which parts
    changed.

## Technical Plan (Architecture)

### Terms

*   **Instance id and part id.** A spec names module instances (`drive`,
    `eye`). `drive.top` is the socket `top` of instance `drive`.
    `drive/beam_left` is the placed part `beam_left` inside instance `drive`.
*   **Socket kinds** (existing): `beam_face`, a row of pin holes on a beam's
    face; `axle_out`, an axle end that sticks out of a module; `front_mount`,
    the place at the front of the drive base for one front sensor. A module's
    `mounts_on` names the socket kind it needs.
*   **`GearPair` and `GearMesh`.** `GearPair` (exists, on `ResolvedModule`)
    names two gear part ids and a centre distance number, for modules that
    are not placed. `GearMesh` (new, on `SubModel`) names two placed gear
    parts that must mesh.
*   **Codegen.** The component that writes the Pybricks program from the
    resolved spec. It reads ports and geometry numbers such as
    `drive_gear_ratio` and `axle_track_mm`.
*   **Route.** Who should act on a finding: `designer` (the proposer of the
    spec, an LLM in step 3) or `module_author` (whoever wrote the module's
    code). [architecture.md](../architecture.md#the-shared-finding-format)
    lists the other routes.

### Where the pieces sit

```text
 data/ldraw/  (committed: the part files, primitives and shadow files the
     │         step-1 parts need, with a manifest and licence notice)
     │
     ▼  scripts/extract_geometry.py extract   (pyldraw3, geometry extra)
 data/geometry/table.json  (committed, read by pure Python, no pyldraw3)
     │
     ▼
 core/findings.py      ValidationError, Location, CheckRun, Route
     ▲                 (imports nothing from the project)
     │
 geometry/  (imports only core)
   units.py    LDU, half-LDU, grid, tolerances, gear centre distance
   pose.py     Pose: half-LDU position + one of 24 rotations
   types.py    Connector, PartGeometry, PlacedPart, Joint, GearMesh,
               SocketFrame, MountFrame, DevicePlacement, SubModel, Assembly
   table.py    load table.json, fingerprint
   seat.py     place a part by one of its connectors
   checks.py   check_assembly(assembly, table) -> findings
   mpd.py      write model.mpd
     ▲
     │ place(params) -> SubModel
 modules/  (imports geometry, core)
   base.py     Module.place, resolve_with_defaults calls place
   library.py  drivebase.2wd and sensor.ir_front placed
     ▲
     │
 validators/  (imports modules, geometry, inventory, core)
   base.py      resolve_spec, existing checks, validate()
   geometry.py  assemble(rs) -> Assembly; check_geometry(rs)
     ▲
     │
 loop.py   proposer sees route=designer errors only; stops on module_author;
           trace gets rules_version and checks_run
```

`inventory/parts.py` imports `geometry/units.py` for the gear rule. Nothing
under `geometry/` imports `modules/`, `validators/` or `inventory/`, so there
is no import cycle.

### Units, frame and poses

*   **Units.** Inside `geometry/` and in every placed artifact, LDraw units
    (LDU): 1 stud = 20 LDU = 8 mm; a half stud = 10 LDU. Positions are stored
    as integers in half-LDU (1 half-LDU = 0.5 LDU), because extracted
    connector positions are rounded to 0.5 LDU. Plate and brick heights (8 and
    24 LDU) do not occur in step 1, because the 31313 parts used are
    studless. Module parameters the LLM sees are in studs or named choices.
    The constants live in `geometry/units.py`.
*   **Frame.** LDraw's axes, unchanged: right-handed, −Y up, −Z toward the
    robot's front. The simulator converts to its own frame in step 4 with a
    proper rotation (determinant +1); a mirror would swap left and right
    motors and their ports.
*   **Pose.** An integer position `(x, y, z)` in half-LDU and a rotation that
    is one of the 24 axis-aligned proper rotations, stored as an index into a
    fixed table and exposed as an exact integer 3×3 matrix. Composition and
    inversion are exact, so there is no float noise and equality is equality.
    When a later step needs an angled part, `Pose` gains a float form and the
    checks use the tolerance already defined for them
    (`POSE_TOLERANCE_LDU = 0.5`).
*   **Module frame.** `place()` seats its first part's anchor connector (see
    the table below) at the identity pose. Every other part, socket and mount
    is placed relative to it.
*   **Grid.** Socket and mount origins must sit on the 10 LDU grid of the
    module frame on all three axes. `SocketFrame` and `MountFrame` check this
    when they are built (a pydantic validator), so an off-grid socket fails
    the module's own tests and is never a runtime finding. Part origins are
    not on a grid: an LDraw part's origin is wherever its author put it, so
    parts are placed by their connectors, not by their origins.

### Per-part geometry: the committed table

`data/geometry/table.json` holds `schema_version: 1`, the fingerprints of its
inputs, and, for each LDraw part a placed module uses:

*   `connectors`: a list in a canonical order, first by kind, then by position
    along the part's x, then y, then z axis. Holes of one kind on a beam are
    therefore numbered from 1 at one end to n at the other; findings print
    that number. Each connector has a `kind` (`pin`, `pin_hole`, `axle`,
    `axle_hole`, `round_hole_axle_ok`, `ball`, `ball_socket`), a full frame
    (origin in half-LDU, its Z axis along the connector, its X axis as a
    reference so rotation about the axis is defined), a `length` along Z, and
    a `source`: `shadow`, `primitive` or `override`.
*   `boxes`: one to four axis-aligned boxes in the part's frame that cover its
    solid volume. A straight beam has one box. An L-beam has two. The large
    motor and the brick have up to four, so their empty corners do not count
    as solid.
*   `anchor`: the index of the connector `seat` uses by default.
*   `gear`: for gears only, `teeth`, `kind` (`spur` or `double_bevel`) and the
    gear's centre point and axis in the part's frame.

The extractor builds connectors in a fixed merge order:

1.  **`shadow`**: connectors from the LDCad shadow library, read through
    pyldraw3.
2.  **`primitive`**: one connector per official hole primitive (`peghole`,
    `axlehole` and similar sub-files) that is not already covered. The spike
    showed why this is needed: with shadow data alone, the 7-hole beam `32524`
    reports one pin hole, not seven.
3.  **`override`**: connectors from `data/overrides/ev3.json`, a file we own,
    for the EV3 electronics, the wheels and the caster, which have no shadow
    data. The extractor refuses to write the table if an override hole does
    not lie on an official hole primitive within 0.5 LDU.

Boxes come from the part's triangles: one box around the whole part, then,
for parts listed in `data/overrides/boxes.json`, the hand-written split planes
in that file produce two to four boxes.

The table's records are pydantic models (`PartGeometry` and its fields); the
same models load `table.json`, `ev3.json` and `boxes.json`, so a malformed
file fails on load. Each of the three files starts with one example record
that the schema test checks.

`table.py` exposes `geometry_fingerprint()`, the SHA-256 of `table.json`,
which the `model.mpd` header records.

### The committed library files

`data/ldraw/` holds the dependency closure of the step-1 parts, laid out as a
small LDraw library tree:

*   the official `.dat` files of those parts and every sub-part and primitive
    they reference, from the LDraw release pinned in `lock.json`;
*   their LDCad shadow files, from the shadow-library commit pinned in
    `lock.json`;
*   `MANIFEST.json`: each file's path, size and SHA-256;
*   `NOTICE.md`: the licence and attribution of each source, copied from the
    pinned release and commit (the LDraw library's notice and the shadow
    library's CC BY-SA 4.0).

`data/geometry/lock.json` pins pyldraw3's version, the LDraw release and the
SHA-256 of its archive, the shadow-library commit, and the list of parts to
extract: the drive base's parts, the IR module's parts, the beams for every
`axle_track_studs` choice, and the 12-tooth and 36-tooth gears for the gear
test.

`scripts/extract_geometry.py` has two modes:

*   `collect` reads a full LDraw library and a shadow-library clone (paths
    from arguments), copies the closure of the parts in `lock.json` into
    `data/ldraw/`, and rewrites `MANIFEST.json`. It needs the full library,
    which cloud sessions cannot download (library.ldraw.org is blocked there),
    so the owner runs it on the Mac when a part is added or a pin changes.
*   `extract` reads only `data/ldraw/` and the override files, checks the
    manifest hashes, and writes `table.json`. Any session can run it.

`data/geometry/NOTICE.md` states that `table.json` and the override files are
derived from those libraries and distributed under CC BY-SA 4.0, separate from
the GPL-3.0 code.

### Placement

The module contract gains one optional function:

```text
Module.place: Callable[[dict[str, Any]], SubModel] | None
```

`place(params)` is pure Python. It reads only `table.json`, never imports
pyldraw3, and returns a `SubModel`:

```text
SubModel
  parts: list[PlacedPart]           # local id, ldraw id, colour, Pose
  joints: list[Joint]               # intended connections
  gear_meshes: list[GearMesh]       # gear pairs that must mesh (none in the drive base)
  allowed_contacts: list[Contact]   # part pairs that may touch without a joint, each with a reason
  sockets: list[SocketFrame]        # name, pose, holes (part id, hole number), turn_deg = 0
  mount: MountFrame | None          # pose, holes; where this module attaches
  devices: dict[str, DevicePlacement]   # device role -> placed part id and facing axis
  measured: dict[str, float]        # geometry numbers measured from the placed parts
```

`resolve_with_defaults` runs `resolve(merged)` as today, then, when the module
has `place`, calls `place(merged)` inside a `try`. With the `SubModel` it:

*   sets `ResolvedModule.parts` from the placed list (one source of truth for
    the bill of materials);
*   updates `ResolvedModule.geometry` with `measured`;
*   stores the `SubModel` on the new field `ResolvedModule.placed`;
*   checks that the socket names in the `SubModel` are exactly those in
    `ResolvedModule.sockets`, that a mount is present exactly when `mounts_on`
    is set, and that every role in `devices` is a role in
    `ResolvedModule.devices`.

`ResolvedModule.sockets`, `.devices` and `.mounts_on` stay the source of names
and kinds; the `SubModel` only adds where things are. `Device` gains no
fields. An exception in `place()`, or a mismatch in the last bullet, becomes a
`DESIGN_CHECK_FAILED` finding with route `module_author`, raised from
`resolve_spec`.

A `Joint` names two placed parts with one connector number on each, plus the
joining part when there is one: `Joint(a="beam_left", a_hole=3,
b="motor_left", b_hole=1, via="pin_07", kind="pin")`. Kinds: `pin`, `axle`
(locked), `turn` (axle in a round hole), `ball`. A joint is **held** when:

*   with a `via` part: the via part exists, and the centre of each of the two
    holes lies on the axis segment of one of the via part's connectors
    (from the connector's origin along its Z axis for its `length`, within
    `POSE_TOLERANCE_LDU`), with the hole's axis parallel or anti-parallel to
    the connector's;
*   without a `via` (an axle in a hub, a ball in its socket): the two
    connectors' origins coincide within `POSE_TOLERANCE_LDU`, their axes are
    parallel or anti-parallel, and their kinds fit (`axle` in `axle_hole`,
    `ball` in `ball_socket`, and so on).

`seat(table, part_id, connector_index, at: Pose) -> Pose` returns the part
pose that puts the given connector's full frame exactly at `at`. Module code
places a pin by seating it in a hole, a beam by seating its hole 1 on a
motor's mount hole, and so on, so most coordinates in `place()` are hole
numbers and grid steps, not raw LDU.

### The two placed modules

**`drivebase.2wd`.**

*   Parameters change. `gear_ratio` and `gear_center_distance_studs` are
    removed (direct drive only). `axle_track_mm` (a float from 80 to 200) is
    replaced by `axle_track_studs`, an integer with the choices `place()` can
    build from the kit's beams; the list is fixed in implementation stage 5
    and each choice must pass the module tests. `Module` gains
    `renamed_params: dict[str, str]`, so a spec that uses `axle_track_mm` gets
    `BAD_PARAMS` with the hint "Use axle_track_studs instead of
    axle_track_mm." A removed parameter gets the hint "Remove {param}; this
    module no longer takes it." There are no saved user specs to migrate.
*   `measured` gives `wheel_diameter_mm` (from the wheel part),
    `axle_track_mm` (distance between the placed wheel centres) and
    `drive_gear_ratio = 1.0`. `mass_g` stays the existing estimate. Codegen
    keeps reading the same keys, now measured instead of echoed, so the
    program and the model agree.
*   Sockets get frames: `top` (`beam_face`, one slot, on a beam above the
    brick), `rear` (`beam_face`, one slot), `front` (`front_mount`, one slot).
*   The caster ball sits in its socket with a `ball` joint; each wheel sits on
    its motor hub through an axle with `axle` joints.

**`sensor.ir_front`** (owner's decision 1): the IR sensor, one 5-hole beam
and four pins, with `place(params)` like any module (it takes no parameters
today). Two pins hold the sensor to the beam; the other two stick out of the
beam's far face and form the mount. It is the only module that exercises a
socket frame, the attach formula and checks between two modules in step 1.
The IR sensor part (`95654`) needs override connectors, which the
override file has to cover anyway for the motors and the brick.

### Attaching a module to a socket

Convention, stated once and tested:

*   **Socket frame.** Its origin is on the outer face of a named hole of one of
    the module's own parts: the hole's centre moved 10 LDU along the hole's
    axis, away from the module. Its +Z points out of the module. Its +X runs
    along the beam toward higher hole numbers. Its `holes` list the socket's
    holes in that order.
*   **Mount frame.** The same rule on the attaching module: the origin is on
    the face of the mount's first hole that touches the parent, +Z points out
    of the attaching module toward the parent, +X toward higher hole numbers.
    Its `holes` list the mount's pins or holes in that order.
*   **Formula.** Attaching module B with mount M to socket S of module A,
    whose pose in the robot frame is P_A:

    ```text
    P_B = P_A ∘ S ∘ Rz(turn) ∘ Rx(180°) ∘ inverse(M)
    ```

    `Rx(180°)` turns B's mount to face A's socket; the two frames' origins
    meet on the shared face, so A's parts lie on one side of it and B's on
    the other. `turn` comes from the socket (`turn_deg`, always 0 in step 1);
    the LLM never chooses it.
*   **Tests that guard the convention.** After attaching `sensor.ir_front` to
    `drive.top`: no box of the sensor module overlaps a box of the drive base
    beyond `COLLISION_TOLERANCE_LDU`; every sensor part has a smaller Y than
    every brick part (it is above, since −Y is up); the mount's holes line up
    with the socket's holes in order; and the IR sensor's facing axis points
    toward −Z (the front).

`validators/geometry.py` has `assemble(rs) -> Assembly`. It walks the spec
from the root, places each instance that has a `SubModel` with the formula,
prefixes every part id and joint with the instance id (`drive/beam_left`),
and adds one joint between instances per mount hole: the mount's pin, held
in the mount module's hole and the socket's hole. Instances without `place`
are listed in `Assembly.unplaced`. The result is stored on
`ResolvedSpec.assembly`.

### Checks

`geometry/checks.py` has one public function, `check_assembly(assembly,
table) -> list[ValidationError]`, which runs the checks below in order.
`validators/geometry.py` has `check_geometry(rs)`, a validator registered last
in `DEFAULT_VALIDATORS`. It:

1.  skips (status `skipped` in `checks_run`) when an earlier finding has one
    of these codes: `UNKNOWN_MODULE`, `BAD_PARAMS`, `DUPLICATE_INSTANCE_ID`,
    `DESIGN_CHECK_FAILED`, `ROOT_*` or `ATTACH_*`, because the geometry of a
    spec that does not resolve or attach is noise;
2.  otherwise calls `assemble(rs)`, then `check_assembly`, then adds a
    `GEOM_NOT_PLACED` warning per unplaced instance.

`validate()` wraps every validator in `try/except`: an exception becomes a
`DESIGN_CHECK_FAILED` finding naming the check and the exception, the other
validators still run, and the attempt is still recorded. Each validator gets a
`CheckRun(name, status)` entry with status `ran`, `failed` or `skipped`, on
the new field `ResolvedSpec.checks_run`.

| Code | Fires when | Route | Severity |
|---|---|---|---|
| `GEOM_CONNECTION_MISSING` | A declared joint is not held: the `via` part is missing, or a hole is not on its axis | `module_author` | error |
| `GEOM_COLLISION` | Two placed parts' boxes overlap by more than `COLLISION_TOLERANCE_LDU = 2` on every axis, and the pair is not exempt (below) | `module_author` if both parts are in one instance; `designer` between instances | error |
| `GEOM_GEAR_MESH` | A declared gear mesh is not parallel, or its centre distance is not `(t1 + t2) × 1.25` LDU (that is `(t1 + t2) / 16` studs) within 0.5 LDU, or the two gears' centre planes are more than 0.5 LDU apart | `module_author` | error |
| `GEOM_STANCE` | The floor plane through the two wheels' and the caster ball's lowest points leans more than 3° (`MAX_TILT_DEG`), or another part reaches more than 2 LDU below that plane | `module_author` | error |
| `GEOM_NO_GEOMETRY_DATA` | A placed part has no entry in `table.json` | `module_author` | error |
| `GEOM_NOT_PLACED` | An instance's module has no `place()`; its parts are not geometry-checked | `module_author` | warning |
| `DESIGN_CHECK_FAILED` | A check or a `place()` raised an exception, or a `SubModel` does not match its module's names | `module_author` | error |

Notes on the table:

*   **Why joints and not a connectivity graph.** Most joints in a Technic frame
    have two pins. Removing one leaves the frame connected, so reachability
    would say nothing. A declared joint names the exact hole. A module test
    (not a runtime check) asserts that each module's declared joints connect
    all its parts into one piece.
*   **Why joint mismatches between modules go to the module author.**
    Geometry runs only after the `ATTACH_*` checks pass, so the socket and
    mount kinds are compatible. If the holes still do not line up, one of the
    two modules declared its frame wrongly. The designer keeps collisions
    between instances, which it can fix by choosing another socket. A module
    test attaches every placed module to every compatible socket of every
    placed module, so such bugs show up before a run.
*   **Collision exemptions.** A pair of parts is not checked when: they are
    joined by a declared joint without a `via` (an axle in a hub, a ball in
    its socket); one is the `via` part of a joint and the other is one of the
    two parts it holds; they form a declared `GearMesh`; or they are listed in
    `allowed_contacts`, which requires a reason. The two parts a pin holds are
    still checked against each other.
*   **Gears.** The 12-tooth and 36-tooth gears in the kit (`32270`, `32498`)
    are double-bevel gears. A pair of double-bevel gears on parallel axes
    meshes like spur gears, so the check treats them as spur gears. A pair
    that is not parallel is an error in step 1. The reference drive base has
    no gears; G4's gear case runs on a two-gear model (two 7-hole beams, two
    axles, the two gears) built in the test. Stage 3 builds it on the
    synthetic test table; stage 4 repeats it on the real table, since the two
    gears are in `lock.json`. At 3 studs it passes; at 1.5 studs it fails
    naming both gears.
*   **Hints.** Every hint is a fixed template per code and route, built only
    from the module type, socket name or parameter name, so `Lessons` can
    count repeats. Part ids, hole numbers and positions go in `message` and
    `location`. Designer route, `GEOM_COLLISION`: "Attach {module_type} to
    another socket than {socket}." Module-author route, any `GEOM_` code: "Module
    bug in {module_type}: fix place()."
*   **One finding per mistake.** A collision is reported once per pair of
    parts. A missing pin produces one `GEOM_CONNECTION_MISSING` per joint
    that pin was meant to hold.

### The finding shape

`ValidationError` moves to `core/findings.py` (re-exported from
`validators/base.py`, so imports keep working) and gains the optional fields
architecture.md proposes, plus `location`, all with defaults so old traces
load unchanged:

```text
stage: str = "designer"
route: Route | None = None        # None means the default for the code
evidence: list[str] = []          # e.g. ["model.mpd"]
location: Location | None = None

Route = Literal["designer", "description", "program", "module_author", "report"]

Location
  instances: list[str]            # e.g. ["drive"] or ["drive", "eye"]
  parts: list[str]                # e.g. ["drive/beam_left", "drive/motor_left"]
  holes: list[HoleRef]            # HoleRef(part, number); up to two
  at_ldu: tuple[float, float, float] | None
```

`model_config = ConfigDict(extra="forbid")`, so a misspelled field fails a
test instead of vanishing. The property `effective_route` returns `route`, or
the default for the code: the prefix default from architecture.md, with
`DESIGN_CHECK_FAILED`, `GEAR_MESH_DISTANCE` and `GEOM_*` (except
`GEOM_COLLISION`, which sets its route per finding) listed as exceptions that
default to `module_author`. `module_author` is a new route value:
architecture.md's finding-format section is changed first to add it and
`location`, as its process requires.

`__str__`, which is what the LLM reads, stays the same one line. It does not
print `location`.

### The loop

Changes to `loop.py`, kept small because the engine extraction is deferred:

*   `RULES_VERSION = 1`. `Attempt` gains `rules_version: int = 0` and
    `checks_run: list[CheckRun] = []`. Old trace lines load as version 0.
    Raising `RULES_VERSION` drops every earlier lesson, not only the gear one;
    that is accepted, because the traces so far are few and the gear lessons
    are wrong.
*   `Lessons.rules()` counts only findings from attempts with the current
    `rules_version`, with severity `error`, a hint, and `effective_route ==
    "designer"`. Trace lines that fail to load are skipped and counted, and
    the count is printed once.
*   After `validate`, if any error has route `module_author`, the loop records
    the attempt and returns with `ok=False` and
    `stopped_reason="module_fault"` (new field on `LoopResult`, default
    `None`). The proposer's `previous_errors` only ever holds errors with
    route `designer`; warnings never enter it.
*   `render_prompt`'s rule about gear distance is removed: no LLM parameter
    sets a gear distance any more.

### The gear fix, all sites at once

*   `geometry/units.py` has `gear_center_distance_ldu(t1, t2) = (t1 + t2) ×
    1.25` and its stud form `(t1 + t2) / 16`. `Part.pitch_radius_studs`
    returns `teeth / 16` through it (an 8-tooth gear has a pitch radius of
    half a stud, a 24-tooth gear 1.5 studs), and its docstring says both
    numbers. `check_gears` and `GEOM_GEAR_MESH` call the same function.
*   `GEOM_GEAR_MESH` checks placed gears. `GEAR_MESH_DISTANCE` and
    `GEAR_DISTANCE_UNBUILDABLE` keep checking the `GearPair`s of modules that
    are not placed.
*   The gear-distance parameter is removed from `arm.gripper` and `arm.lift`
    too: their `resolve` computes the distance from the chosen ratio, so
    `GEAR_MESH_DISTANCE` can only fire on a module bug and is routed
    `module_author` (hint: "Module bug in {module_type}: fix the gear
    distance."). `GEAR_DISTANCE_UNBUILDABLE` stays on the designer route,
    since the designer chose the ratio; its hint becomes "Choose a ratio whose
    tooth sum is a multiple of 16 (whole studs apart)." The check itself still
    accepts half-stud and diagonal distances; the hint names the simplest
    choice. The code names stay, so lesson counts are not split.
*   Every stale `/ 32` text is fixed in the same change: parameter
    descriptions in `library.py`, the rules in `loop.py` and its docstring,
    `validators/base.py`, `README.md`, `docs/architecture.md` and
    `docs/designer.md`.
*   `rules_version` makes `Lessons` ignore the old hints.

### Inventory

*   `scripts/import_inventory.py` (a one-off script, not a runtime module;
    written as `import_31313.py`) reads the pinned source (Q1) for one or
    more sets plus loose parts, maps each part to an LDraw id through
    `data/idmap.json`, and writes `data/inventories/<kit>.json` (now
    `45544-45560.json`) with `source` set to the source name, download date
    and SHA-256 of each file. Spare parts
    are excluded. Colour is ignored: counts are per part, summed over
    colours, because no check in step 1 needs colour; `PlacedPart.colour` is
    used only by the viewer.
*   `data/idmap.json` maps Rebrickable ids to LDraw ids where they differ
    (assemblies, variants such as `32123b`) and names the
    cables, which are inventory lines with no LDraw file and are never placed.
    The made-up ids `ev3cable25/35/50` are replaced by the real ones.
*   `load_inventory` stops raising when the inventory lists a part the catalog
    lacks. The catalog only has to cover parts that modules use; a test checks
    that every part used by any module is in the catalog and the inventory,
    and, for placed modules, in the geometry table.
*   `INVENTORY_SHORT`'s hint drops the instance list, which made the hint
    unique per design; the instances go in `location.instances`.

### Files written

*   `model.mpd`: our own writer, never read back. Header lines give `0 !BOTSPAWN
    SCHEMA 1`, the spec name, the geometry fingerprint and the `lock.json`
    pins. One `0 FILE` sub-model per instance, named `<instance>.ldr` (no "/"
    in names), placed in the main model at its assembly pose. Before each
    part line, a `0 !BOTSPAWN ID <instance>/<part>` comment line, which viewers
    ignore. Coordinates are written in LDU (half-LDU divided by 2).
*   `bom.json`: `{"schema_version": 1, "parts": total_parts()}`, derived from
    placed parts for placed modules.
*   `findings.json`: `{"schema_version": 1, "findings": [...], "checks_run":
    [...]}`.
*   `botspawn validate SPEC --out DIR` writes the three files; without `--out` it
    behaves as today, plus the checks list. `botspawn design` is unchanged.

### pyldraw3

pyldraw3 is imported only by `scripts/extract_geometry.py` and by tests marked
`ldraw_library`, both lazily. The `geometry` extra pins `pyldraw3==1.7.0`.
The library tests:

*   re-run `extract` into a temporary path and compare it byte-for-byte with
    the committed `table.json`;
*   for every part with shadow data, pyldraw3's connectors agree with the
    table's `shadow` connectors (count, kinds, positions within 0.5 LDU);
*   every override hole lies on an official hole primitive;
*   the reference model's declared joints are among pyldraw3's confirmed
    connections, for each joint where pyldraw3 has connector data for both
    parts.

### Departures from architecture.md and designer.md

Each of these is written into the two documents in implementation stage 1:

*   **Units** live in `geometry/units.py`, not `core/units.py`, until a second
    package needs them.
*   **Findings** move to `core/findings.py` now, as architecture.md's layout
    already shows; the rest of `core/` waits.
*   **Assembly** is built in `validators/geometry.py`, not `model/assemble.py`.
    `ResolvedSpec` stays in `validators/base.py` and carries `.assembly`; the
    move to `model/` happens with the engine extraction in step 2.
*   **Per-part geometry** is a separate file (`data/geometry/table.json`), not
    a `geometry` block inside each catalog entry of `data/parts.json` as
    designer.md proposed.
*   **No `inventory/rebrickable.py`.** The import runs once as a script and
    its output is committed.
*   **No `GEOM_SOCKET_OFF_GRID` finding.** An off-grid socket is a
    construction error in the module's own code, caught by its tests.
    designer.md's `GEOM_COLLISION` line changes from "bounding volumes of two
    modules" to boxes per part, and its `build(params) -> LDrawSubmodel`
    becomes `place(params) -> SubModel`.

### Departures found during implementation

Recorded 2026-12-18, after stages 1 to 5:

*   **Kit.** The owner's kit is EV3 Education Core 45544 plus Expansion
    45560, with an extra Medium Motor 99455, IR Beacon 45508 and IR Sensor
    45509, not retail set 31313. The default kit id is `45544-45560`;
    `31313.json` stays as the old seed.
*   **Assemblies.** `data/idmap.json` has an `assemblies` map. The kit check
    counts a composite LDraw part as its kit pieces, so the wheel with tyre
    `56145c02` uses one `56145` and one `44309`.
*   **Plain EV3 ids.** The sensors and the medium motor use their plain
    LDraw ids (`95648`, `95650`, `95652`, `99380`, `99455`), as the library
    and the inventory do; no `c01`.
*   **Caster.** The caster ball is the steel ball `99948` in the socket
    `92911`. Its centre sits 22.5 LDU from its surface, so its bottom is
    about 8.5 LDU (3.4 mm) below the wheels' bottom: the robot would tilt
    about 2.2° on a flat floor. `GEOM_STANCE` (added 2026-12-18) checks
    this: the plane through the two tyres' and the ball's bottoms may lean at
    most 3° (`MAX_TILT_DEG`), and no other part may reach more than 2 LDU
    below it.
*   **Module frame.** A placed module's frame is the brick's own frame
    (brick at the identity pose), not a separate module origin.
*   **Box regions.** `boxes.json` splits a part with regions (2 to 4 boxes,
    each the part's triangles clipped to its region), not split planes.
*   **Hole primitives.** `extract` finds official hole primitives with its
    own walker over the library files; pyldraw3's primitive features are not
    used because it reports `beamhole.dat` 10 LDU off.
*   **Pins without their cylinder.** LDCad gives pins and axles a coaxial
    female cylinder; `extract` drops a part's hole on the line of its own
    pin or axle.
*   **Track choices.** `drivebase.2wd`'s axle track is 14 to 17 studs. At 13
    the wheels collide with the frame; 18 passes the checks but leaves too
    little of the hub engaged, so it is left out.
*   **Wheels written as hub + tyre.** Studio's bundled library has no
    `56145c02`, so `write_mpd` writes each wheel as `56145` plus `44309`
    (colour 256) at the same pose (`SPLIT_ON_WRITE`). The table and the
    checks still use `56145c02`.
*   **Sub-file headers.** Each `0 FILE` sub-model now carries `0 Name:` and
    `0 Author:` lines and ends with `0 NOFILE`, as the LDraw MPD spec expects.

## Alternatives Considered

### Alternative A: Call pyldraw3 from the checks at run time

*   **Pros**: no extraction step; any LDraw part works without regenerating a
    table.
*   **Cons**: the core install could not run the checks; `place()` would need
    pyldraw3 to know hole positions; the checks would depend on a GPL
    library's internals at run time.
*   **Reason for Rejection**: Rejected by author, in line with the owner's
    decision 2: the checks read a small committed table and behave the same
    everywhere.

### Alternative B: Commit only the derived table, not the library files

*   **Pros**: a smaller commit (one JSON file instead of a few MB of `.dat`
    files); fewer licensed files to attribute.
*   **Cons**: only the owner's Mac could regenerate the table, so every
    extractor fix in stages 4 and 5 would be a round trip through the owner;
    the table could not be re-checked in the cloud.
*   **Reason for Rejection**: Rejected by the owner on the review (E2): the
    library files for the step-1 parts are committed, and the owner only adds
    files for new parts.

### Alternative C: Build the reference by hand in Studio or LDCad and load it

*   **Pros**: a person sees and approves the shape before any code; fewer
    coordinates written in Python.
*   **Cons**: someone has to build it; a parametric axle track means splitting
    the file into pieces that code moves anyway; joints would still have to be
    declared by hand; it needs a model reader.
*   **Reason for Rejection**: Rejected by the owner (decision 3): the code
    writes the base and the owner looks once.

### Alternative D: Keep the gear-distance parameter and only fix the divisor

*   **Pros**: smallest code change.
*   **Cons**: a number the LLM chooses would contradict the gears that code
    places; two sources of truth; the parameter's maximum already forbids a
    legal ratio (20:36 needs 3.5 studs).
*   **Reason for Rejection**: Rejected by author: code places gears, so code
    computes their distance.

### Alternative E: Run only checks between modules in `validate()`, and checks inside a module only in module tests

*   **Pros**: the loop never sees module bugs at all.
*   **Cons**: G4 needs the validator itself to reject a broken drive base; a
    module bug that a test missed would pass silently.
*   **Reason for Rejection**: Rejected by author: all checks run in
    `validate()`, and the route keeps module bugs away from the LLM. Module
    tests also sweep every parameter choice and every compatible socket, so a
    module bug should rarely reach a real run.

### Alternative F: Extract the loop engine and check registry now

*   **Pros**: matches architecture.md's plan; every later step plugs into it.
*   **Cons**: a refactor of `loop.py` with no second user yet; it would double
    the size of step 1.
*   **Reason for Rejection**: Rejected by author: deferred until a second
    check family arrives (step 2's kinematic checks), as architecture.md
    allows. Step 1 adds only the two trace fields the new checks need.

### Alternative G: Oriented boxes or mesh collision from the start

*   **Pros**: fewer false collisions on odd-shaped parts.
*   **Cons**: more code and a heavy dependency (trimesh or python-fcl) before
    knowing whether axis-aligned boxes split by hand are enough for about 15
    parts.
*   **Reason for Rejection**: Rejected by author for step 1: measure on the
    reference first. If hand-split boxes give false hits, add a finer shape
    for those parts only.

### Alternative H: Read `model.mpd` back and check files with `botspawn check`

*   **Pros**: a hand-edited file could be checked; the broken-model journey
    would use a real file.
*   **Cons**: a reader, a file format for joints and gears, and a command that
    no goal needs; reading back loses data a placed module holds.
*   **Reason for Rejection**: Rejected by the owner on the review (E1): broken
    models are built in memory by the tests.

--------------------------------------------------------------------------------

## Risks and Mitigations

*   **Boxes give false collisions** on the motors and the brick, whose shapes
    are not boxes. Mitigation: hand-split boxes for those parts; the reference
    must show no collision in stage 5; if one is false, that part gets a finer
    split, not an `allowed_contacts` entry.
*   **The inventory's terms do not allow a committed copy** (Q1). Mitigation:
    LEGO's printed parts list, typed in and checked twice.
*   **pyldraw3 refuses a partial library.** The committed closure is not a
    full LDraw release. Mitigation: `data/ldraw/` keeps the official tree
    layout and `LDConfig.ldr`; the first task of stage 4 runs pyldraw3 on one
    part from the closure. If it still refuses, the extractor reads the
    closure's line-type-1 references itself, which is all it needs to find
    hole primitives.
*   **Overrides drift from the libraries** after an update. Mitigation: the
    extractor refuses to write the table if an override hole is not on an
    official hole primitive.
*   **A library update reorders connectors**, which would shift hole numbers
    that `place()` uses. Mitigation: the canonical order makes numbering
    depend on position only; the byte-for-byte test and the module tests show
    any change in review.
*   **The committed closure grows** as later steps add parts. Mitigation: the
    manifest lists every file's size, so growth shows in review; only the
    parts in `lock.json` are collected.

## Non-Functional Requirements

*   **Performance.** The collision check compares about 60 parts pairwise
    (under 2,000 pairs), each a handful of box tests; the table is loaded
    once per process. No timing assertion is added.
*   **LLM tokens.** No new LLM calls. Module-author findings never reach the
    prompt; the loop stops on them instead of spending up to five more calls.
*   **Storage.** `table.json` is expected under 200 KB and `data/ldraw/` a few
    MB. The full libraries (about 0.5 GB) stay outside the repository on the
    owner's Mac.
*   **Compatibility.** Old `.botspawn/trace.jsonl` lines load (new fields have
    defaults; a committed fixture of an old line is tested). Specs using the
    removed or renamed parameters fail with `BAD_PARAMS` naming the
    replacement. There are no saved user specs.
*   **Licensing.** The committed library files keep their own licences, with
    attribution in `data/ldraw/NOTICE.md`; derived part data is CC BY-SA 4.0
    with attribution in `data/geometry/NOTICE.md`; code stays
    GPL-3.0-or-later. pyldraw3 is GPL-3.0, used only by the extractor and its
    tests.
*   **Rollout.** The new findings are errors from the first commit. No LLM
    designer depends on them until step 3, so there is nothing to protect with
    a warning-only phase.

--------------------------------------------------------------------------------

### Additional Resources

*   [architecture.md](../architecture.md): shared finding format, package
    layout, step table.
*   [designer.md](../designer.md): module contract and the "LLM composes,
    code places" principle.
*   [prior-art.md](../prior-art.md): pyldraw3, LDCad shadow library,
    Rebrickable, licences.
*   [spikes/01-geometry-pyldraw3/README.md](../../spikes/01-geometry-pyldraw3/README.md):
    what pyldraw3 did and did not show without the LDraw library.

### Future Improvements

*   **Retention and rigidity warnings**: an axle needs a stop at both ends; a
    rigid link needs two non-colinear pins or an axle plus a pin.
*   **Floor-plane check**: wheels and caster touch one plane.
*   **Cable reach and choice**: route lengths, and matching devices to the
    kit's cables (step 5, `BUILD_CABLE`).
*   **Angled sockets, socket turns and float poses** for turrets, triangle
    liftarms and legs; non-parallel gear pairs.
*   **Finer collision shapes** if the hand-split boxes give false hits.
*   **A compatibility matrix and quarantine** of modules that keep failing
    (step 3).
*   **Finding caps for the prompt**: group findings per module pair and send at
    most five per attempt once the LLM designer exists (step 3).
*   **Trace path from the project root** instead of the current directory.
*   **CI** running the tests on every push.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

### Stages

Stages run in this order. Each ends with `pytest` green in a cloud session.

1.  **Contracts, findings, loop and the gear fix.** Docs first, then
    `core/findings.py`, routes, `checks_run`, `rules_version`, the gear
    function and every `/ 32` site, the parameter renames, and the tests that
    break.
2.  **Real inventory.** Import, id map, catalog additions (Q1, Q2).
3.  **Pure geometry package and checks**, tested on a small synthetic test
    table.
4.  **Library files and the real table.** Collect (owner), extractor,
    `table.json`, library tests, the gear case on the real gears.
5.  **Placement.** `place()` for `drivebase.2wd` and `sensor.ir_front`,
    assembly, `botspawn validate --out`, the broken-model tests.
6.  **The one look.** The owner opens `model.mpd` in Studio and checks the G1
    list.

### Blocks on owner

*   Approving this doc (before stage 1).
*   Q1, if Rebrickable's terms are unclear or its downloads are not reachable
    from the cloud (stage 2).
*   Running `python scripts/extract_geometry.py collect` once on the Mac, and
    again whenever stage 5 adds a part (stage 4).
*   The one look in Studio (stage 6).

### Target Files to Create/Modify

Docs:

*   `docs/architecture.md` (Modify, 1): finding format gains `location` and
    route `module_author` with the exceptions to the prefix default; package
    layout notes `core/findings.py` and `geometry/` as built; step 1's loop row
    becomes "`rules_version` and `checks_run` in the trace; routes; `GEOM_*`
    checks; the engine and check registry move to step 2"; fix the stale
    gear hint text; close open question 1 with a link here.
*   `docs/designer.md` (Modify, 1): the departures above (`place()`,
    `GEOM_COLLISION` per part, no `GEOM_SOCKET_OFF_GRID`, separate geometry
    table); remove the `/ 32` rule and the gear-distance parameter.
*   `README.md` (Modify, 1 and 5): fix the `/ 32` line (1); a "Geometry"
    section with `botspawn validate --out`, the viewer (Q3), the `geometry` extra
    and `extract_geometry.py collect` and `extract` (5).
*   `docs/design/README.md` (Modify, on approval): step 1's row points to
    `01-geometry.md`.
*   `docs/design/01-geometry.md` (Create, on approval): the approved version
    of this draft.

Code:

*   `pyproject.toml` (Modify, 4): extra `geometry = ["pyldraw3==1.7.0"]`;
    pytest marker `ldraw_library`.
*   `src/botspawn/core/__init__.py` (Create, 1): package marker.
*   `src/botspawn/core/findings.py` (Create, 1): `ValidationError` with
    the new fields, `Route`, `Location`, `HoleRef`, `CheckRun`, default-route
    table.
*   `src/botspawn/validators/base.py` (Modify, 1 and 5): re-export the
    findings types (1); `validate()` wraps each validator and fills
    `checks_run` (1); a validator may raise `SkipCheck` for status `skipped`
    (1); `resolve_spec` turns a `place()` failure into `DESIGN_CHECK_FAILED`
    and uses a `ModuleParamError`'s hint for `BAD_PARAMS` (1);
    `check_gears` uses the shared gear function, route `module_author` for
    `GEAR_MESH_DISTANCE`, new hints (1); `SOCKET_CROWDED` for every socket
    from `Socket.slots` (1); `INVENTORY_SHORT` hint without instances (1);
    `ResolvedSpec.assembly` and `.checks_run` (1 and 5); register
    `check_geometry` last (5).
*   `src/botspawn/validators/geometry.py` (Create, 3 and 5): `assemble`,
    `check_geometry` with the skip list.
*   `src/botspawn/modules/base.py` (Modify, 1 and 5): `Socket.slots: int
    = 1` (1); `Module.renamed_params`, `ModuleParamError.hint` (1);
    `Module.place`, `ResolvedModule.placed`, the place call and name checks in
    `resolve_with_defaults` (5); fix the `geometry` field description (1).
*   `src/botspawn/modules/library.py` (Modify, 1 and 5): drive base loses
    `gear_ratio` and `gear_center_distance_studs`, gains `axle_track_studs`
    with `renamed_params` (1); gripper and lift compute gear distance (1);
    every `/ 32` description fixed (1); `_place_drivebase_2wd` and
    `_place_ir_front` with sockets, mount, devices, measured values, and the
    real part list (5).
*   `src/botspawn/inventory/parts.py` (Modify, 1): `pitch_radius_studs`
    through the shared gear function; docstring; comment on cables.
*   `src/botspawn/inventory/catalog.py` (Modify, 2): `load_inventory`
    tolerates parts missing from the catalog.
*   `src/botspawn/loop.py` (Modify, 1): `RULES_VERSION`, `Attempt`
    fields, `Lessons` filters, tolerant trace loading with a count,
    `module_fault` stop, `previous_errors` filter, prompt rule removed,
    docstring fixed.
*   `src/botspawn/cli.py` (Modify, 5): `botspawn validate SPEC [--out DIR]`
    prints findings, checks with status and `OK`; `--out` writes the three
    files.
*   `src/botspawn/geometry/__init__.py` (Create, 1): package marker;
    exports the pure types as they are added.
*   `src/botspawn/geometry/units.py` (Create, 1): `LDU_PER_STUD = 20`,
    `HALF_LDU_PER_LDU = 2`, `MM_PER_STUD = 8`, `GRID_LDU = 10`,
    `POSE_TOLERANCE_LDU = 0.5`, `COLLISION_TOLERANCE_LDU = 2`,
    `gear_center_distance_ldu`, conversions.
*   `src/botspawn/geometry/pose.py` (Create, 3): `Pose`, the 24
    rotations generated once and checked, `compose`, `inverse`, `apply`,
    named rotations.
*   `src/botspawn/geometry/types.py` (Create, 3): `Connector`,
    `PartGeometry`, `PlacedPart`, `Joint`, `GearMesh`, `Contact`,
    `SocketFrame` and `MountFrame` (grid validator), `DevicePlacement`,
    `SubModel`, `Assembly`.
*   `src/botspawn/geometry/table.py` (Create, 3): `load_table(path)`
    with a cache, `geometry_fingerprint()`, a hook to load another file in
    tests.
*   `src/botspawn/geometry/seat.py` (Create, 3): `seat`,
    `connector_world`.
*   `src/botspawn/geometry/checks.py` (Create, 3): `check_assembly` and
    its parts (joints, collisions with exemptions, gear meshes, missing data),
    with the route rule.
*   `src/botspawn/geometry/mpd.py` (Create, 5): `write_mpd(assembly,
    header) -> str`.
*   `scripts/extract_geometry.py` (Create, 4): `collect` and `extract`;
    canonical order; merge order; box splits; override check.
*   `scripts/import_31313.py` (Create, 2; now `import_inventory.py`):
    one-off importer with a mapping report.

Data:

*   `data/ldraw/` (Create, 4): the closure, `LDConfig.ldr`, `MANIFEST.json`,
    `NOTICE.md`.
*   `data/geometry/table.json` (Create, generated, 4).
*   `data/geometry/lock.json` (Create, 4): pins and the part list.
*   `data/geometry/NOTICE.md` (Create, 4).
*   `data/overrides/ev3.json` (Create, 4): connectors for the brick, large
    motor, IR sensor, wheel and caster, with `schema_version: 1` and an
    example record.
*   `data/overrides/boxes.json` (Create, 4): split planes, with an example
    record.
*   `data/idmap.json` (Create, 2).
*   `data/inventories/31313.json` (Modify, generated, 2).
*   `data/inventories/NOTICE.md` (Create, 2).
*   `data/parts.json` (Modify, 2): entries for parts the drive base will use
    that are missing, and the real cable ids.
*   `examples/reference.json` (Create, 5): `drivebase.2wd` with default
    parameters and `sensor.ir_front` on `drive.top`, ports set.

Tests:

*   `tests/fixtures/trace_v0.jsonl` (Create, 1): one trace line in today's
    format with a `/ 32` gear hint.
*   `tests/test_findings.py` (Create, 1): `trace_v0.jsonl` loads; an unknown
    field raises; `effective_route` defaults, including the exceptions;
    `str()` unchanged; `Location` round-trips.
*   `tests/test_loop.py` (Modify, 1): the bad-then-good fixture drops the gear
    mistake and keeps `PORT_CONFLICT` and `ATTACH_MISSING` as the designer
    mistakes; the lessons test asserts on those codes, not on "1.5"; codegen
    asserts `DRIVE_DRIVE_GEAR_RATIO = 1.0`; new tests: version-0 lessons
    ignored, a module-author finding stops the loop after one attempt and is
    not counted, warnings never reach `previous_errors`, `SOCKET_CROWDED`
    reaches the proposer, a broken trace line is skipped and counted.
*   `tests/test_validators.py` (Modify, 1): drive-base specs use
    `axle_track_studs`; `test_lift_torque_check` drops its gear parameter;
    the gear-distance check is tested with a fake module that sets a wrong
    `GearPair` (route `module_author`); 12 and 36 teeth give 60 LDU;
    `GEAR_DISTANCE_UNBUILDABLE` hint; `BAD_PARAMS` names the replacement for
    `axle_track_mm`; `SOCKET_CROWDED` on a `beam_face` socket;
    `INVENTORY_SHORT` puts instances in `location`; a crashing validator gives
    `DESIGN_CHECK_FAILED` and the others still run.
*   `tests/test_inventory.py` (Create, 2): every part used by any module is in
    the catalog and the inventory; `source` names a date and hash; no made-up
    cable ids; `load_inventory` accepts a part missing from the catalog.
*   `tests/conftest.py` (Create, 3): the synthetic table fixture, a temporary
    trace path, the skip rule for `ldraw_library` (skip naming the missing
    package).
*   `tests/fixtures/test_table.json` (Create, 3): a 5-hole beam, a 7-hole
    beam, a pin, an axle, a 12-tooth and a 36-tooth gear, with hand-computed
    connectors.
*   `tests/test_pose.py` (Create, 3): 24 rotations distinct and proper;
    compose and inverse exact; `Rx(180°)` twice is identity; an off-grid
    socket raises.
*   `tests/test_seat.py` (Create, 3): seating a pin in a hole puts its
    connector frame on the hole's frame, rotation included; seating a beam by
    hole 3 moves it by two holes compared with hole 1.
*   `tests/test_geometry_checks.py` (Create, 3): on the synthetic table: a
    held pin joint passes; a removed pin gives `GEOM_CONNECTION_MISSING` with
    both holes; a hole off the pin's axis fails; a part pushed 10 LDU into
    another gives `GEOM_COLLISION`; touching faces pass; a pin and the beams
    it holds pass; two beams held by one pin but overlapping fail; gears at 60
    LDU pass, at 30 LDU fail, with centre planes 20 LDU apart fail, not
    parallel fail; a part missing from the table gives
    `GEOM_NO_GEOMETRY_DATA`.
*   `tests/test_assemble.py` (Create, 3): two synthetic modules attached by
    the formula: no overlap, mount holes on socket holes, a joint per mount
    hole; an unplaced module listed and warned; the skip list skips geometry
    with status `skipped`.
*   `tests/test_table.py` (Create, 3 and 4): the schema loads each file's
    example record (3); `table.json` loads and every connector list is in
    canonical order (4).
*   `tests/test_extract.py` (Create, 4, marked `ldraw_library`): re-extraction
    is byte-identical; shadow connectors agree with pyldraw3; overrides sit on
    hole primitives; the manifest hashes match; the two-gear model on the real
    table passes at 3 studs and fails at 1.5.
*   `tests/test_placed_modules.py` (Create, 5): for every `axle_track_studs`
    choice: no error; part counts equal the placed list; `axle_track_mm`
    equals the wheel-centre distance; every part is in the catalog, the
    inventory and the table; the declared joints connect all parts. Every
    placed module attached to every compatible socket: no error. The
    convention tests for `sensor.ir_front` on `drive.top`.
*   `tests/test_broken_models.py` (Create, 5): G4's three cases built in
    memory, asserting code, route and `location`; for the library run, the
    reference joints are confirmed by pyldraw3 (marked `ldraw_library`).
*   `tests/test_cli.py` (Create, 5): `botspawn validate --out` writes `model.mpd`,
    `bom.json` and `findings.json` with `schema_version`; the mpd has one
    `!BOTSPAWN ID` line per part; the exit code is 1 on an error.

### Verification Plan

*   **Build**: `uv sync` and `uv sync --extra geometry` both succeed;
    `python -c "import botspawn.geometry"` works without pyldraw3.
*   **Tests**: `pytest` passes in a cloud session with the `geometry` extra,
    and passes with only the `ldraw_library` tests skipped without it.
*   **Owner**: `botspawn validate examples/reference.json --out out/reference`
    prints `OK`; the owner opens `out/reference/model.mpd` in Studio and
    checks the G1 list.
*   **Done when**: G1 to G7 hold and the owner's sign-off is recorded in this
    doc's Status line.

--------------------------------------------------------------------------------

*Drafted with EGM*
