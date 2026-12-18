"""Tier 1: a walker's legs over a full crank turn (docs/design/02-legs.md,
"Tier 1").

Six steps, each a sub-check of one `CheckRun`:

1.  classify: every distinct leg closes over 360 degrees as a crank-rocker
    (`SIM_LINKAGE_LOCK`, fail fast);
2.  solve: no branch flip, lengths held, transmission angle at least
    `MIN_TRANSMISSION_DEG` (`SIM_BRANCH_FLIP`, `SIM_LOW_TRANSMISSION`);
3.  collide: the placed mechanism parts re-posed every `SAMPLE_DEG`
    against everything else (`SIM_SELF_COLLISION`);
4.  rest: the robot on its feet over the side-phase and centre-of-mass
    bands (`SIM_TIPS`, `SIM_ROCK`), then the body's clearance above the rest
    facet (`SIM_BELLY_CONTACT`), listed as its own sub-check `clearance`;
5.  metrics: stride and lift (`SIM_RANGE_SHORT`);
6.  refine: steps 2 and 3 again at `REFINE_SAMPLE_DEG` (`botspawn sim` only).

The leg-only steps (classify, solve, metrics) run at the planar step
(`PLANAR_STEP_DEG`, 1 degree): each distinct leg is solved once, so the
cost is small, and the hints' `nearest_passing` gates measure at the same
step. `SAMPLE_DEG` paces the collide and rest steps, which pose the whole
robot.

Findings that name a parameter carry the template field's `ParamSpec` name
in `param`, the nearest value that passes in the hint, and `direction`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from botspawn.core.findings import Location, SubCheck, ValidationError
from botspawn.model import linkage as lk
from botspawn.model.linkage import (
    CONTACT_TOL_STUDS,
    PLANAR_STEP_DEG,
    LegMetrics,
    LegTemplate,
    branch_flips,
    classify,
    lambda_linkage,
    length_errors,
    nearest_passing,
    planar_gate,
    planar_metrics,
)
from botspawn.model.mechanism import (
    LegSpot,
    MechanismFragment,
    PlanarMechanism,
    foot_at,
    pose_moving,
)
from botspawn.sim.rest import Vec, rest

SAMPLE_DEG = 5.0
REFINE_SAMPLE_DEG = 1.0
SIDE_PHASE_BAND_DEG = 30.0
SIDE_PHASE_STEP_DEG = 15.0
FOOT_DROP_STUDS = 0.5
"""A foot's contact point is this far below the foot hole's centre."""
MIN_TRANSMISSION_DEG = lk.MIN_TRANSMISSION_DEG  # 20
MIN_STRIDE_STUDS = lk.MIN_STRIDE_STUDS  # 4
MIN_LIFT_STUDS = lk.MIN_LIFT_STUDS  # 1
MAX_ROCK_DEG = 8.0
MIN_BELLY_CLEARANCE_STUDS = 0.5
COM_X_BAND_STUDS = 0.75
BODY_BAND_STUDS = 3.0
"""Body points: the still parts' box corners within this of the lowest."""

# The fields a hint may name, in tie order (docs/design/02-legs.md,
# "Findings"). The foot's fields come last and only for range and rock,
# where they change the result; closure and transmission do not depend on
# them.
LINK_FIELDS = ("rocker_span", "coupler_span", "crank_span", "pivot_dy", "pivot_dx")
FOOT_FIELDS = ("foot_along", "foot_across")

TIER = 1
STEPS = ("classify", "solve", "collide", "rest", "clearance", "metrics", "refine")


class RestSample(BaseModel):
    model_config = ConfigDict(frozen=True)

    side_phase_deg: float
    com_fwd_studs: float
    phase_deg: float  # left crankshaft angle
    tilt_deg: float | None  # None: no stable facet of feet, it tips
    feet: list[str] = Field(default_factory=list)  # legs on the rest facet
    clearance_studs: float | None = None  # body above the rest facet


class Tier1Result(BaseModel):
    """What tier 1 measured, for tier1.json and the search."""

    module: str
    instance: str
    side_phase_deg: float
    com_fwd_studs: float
    com_up_studs: float
    com_source: str
    legs: dict[str, LegMetrics] = Field(default_factory=dict)  # leg id -> its template's metrics
    contact_share: dict[str, float] = Field(default_factory=dict)  # leg id -> share of nominal samples on the facet
    samples: list[RestSample] = Field(default_factory=list)
    worst_rock_deg: float | None = None
    tipping_samples: int = 0
    min_clearance_studs: float | None = None
    collisions: list[tuple[str, str, float]] = Field(default_factory=list)  # part, part, first phase
    sub: list[SubCheck] = Field(default_factory=list)
    findings: list[ValidationError] = Field(default_factory=list)


# --------------------------------------------------------------------------
# Hints
# --------------------------------------------------------------------------
def best_change(
    t: LegTemplate,
    fields: Iterable[str],
    gate: Callable[[LegTemplate], bool],
    allowed: dict[str, list[int]] | None = None,
) -> tuple[str, int] | None:
    """The single-field change nearest to `t` that passes `gate`: the field
    and its value, among the values `allowed` lists for that field (any in
    its range when it lists none). Ties go to the earlier field."""
    best: tuple[float, int, str, int] | None = None
    for order, field in enumerate(fields):
        v = nearest_passing(t, field, gate, (allowed or {}).get(field))
        if v is None:
            continue
        key = (abs(v - getattr(t, field)), order, field, v)
        if best is None or key < best:
            best = key
    return None if best is None else (best[2], best[3])


def _param_finding(
    code: str,
    message: str,
    inst: str,
    t: LegTemplate,
    param_of: dict[str, str],
    change: tuple[str, int] | None,
    what: str,
    location: Location,
) -> ValidationError:
    if change is None:
        return ValidationError(
            code=code,
            message=message,
            module=inst,
            hint=f"No single leg length fixes this; change two at once or start from the defaults ({what}).",
            stage="simulator",
            tier=TIER,
            location=location,
        )
    field, value = change
    param = param_of.get(field, field)
    old = getattr(t, field)
    return ValidationError(
        code=code,
        message=message,
        module=inst,
        hint=f"Set {param} to {value} (now {old}), the nearest value that {what}.",
        stage="simulator",
        tier=TIER,
        param=param,
        direction="increase" if value > old else "decrease",
        location=location,
    )


# --------------------------------------------------------------------------
# Angles and contacts
# --------------------------------------------------------------------------
def shaft_angles(mech: PlanarMechanism, left_deg: float, side_phase_deg: float) -> dict[str, float]:
    """Crankshaft angles with the left one at `left_deg`: the second
    crankshaft (the right) runs `side_phase_deg` behind."""
    first, *rest_ = mech.crankshafts
    out = {first: left_deg % 360.0}
    for c in rest_:
        out[c] = (left_deg - side_phase_deg) % 360.0
    return out


def left_phase(mech: PlanarMechanism, spot: LegSpot, leg_deg: float) -> float:
    """The left crankshaft angle at which `spot`'s leg is at `leg_deg` in
    its own frame, at the nominal side phase."""
    shaft = 180.0 - leg_deg if spot.back else leg_deg
    if spot.crankshaft != mech.crankshafts[0]:
        shaft += mech.side_phase_deg
    return round(shaft % 360.0, 6)


def contacts_at(mech: PlanarMechanism, angles: dict[str, float]) -> list[Vec] | None:
    out = []
    for spot in mech.legs:
        f = foot_at(spot, angles[spot.crankshaft])
        if f is None:
            return None
        out.append((f[0], f[1], f[2] - FOOT_DROP_STUDS))
    return out


def side_phases(nominal: float) -> list[float]:
    n = round(SIDE_PHASE_BAND_DEG / SIDE_PHASE_STEP_DEG)
    return [nominal] + [nominal + s * k * SIDE_PHASE_STEP_DEG for k in range(1, n + 1) for s in (-1, 1)]


def com_band(mech: PlanarMechanism) -> list[float]:
    x = mech.com_fwd_studs
    return [x, x - COM_X_BAND_STUDS, x + COM_X_BAND_STUDS]


def _samples(step_deg: float) -> list[float]:
    return [i * step_deg for i in range(round(360.0 / step_deg))]


def rest_sweep(
    mech: PlanarMechanism,
    body: list[Vec] | None = None,
    sample_deg: float = SAMPLE_DEG,
    phases: list[float] | None = None,
    coms: list[float] | None = None,
) -> list[RestSample]:
    """Rest the robot at every sample, side phase and centre-of-mass x.
    Raises ValueError if a leg does not close (classify first)."""
    out = []
    for ph in phases if phases is not None else side_phases(mech.side_phase_deg):
        for cx in coms if coms is not None else com_band(mech):
            com = (0.0, cx, mech.com_up_studs)
            for th in _samples(sample_deg):
                contacts = contacts_at(mech, shaft_angles(mech, th, ph))
                if contacts is None:
                    raise ValueError(f"a leg does not close at {th:g} degrees")
                r = rest(contacts, com, body or [], CONTACT_TOL_STUDS)
                if r is None:
                    out.append(RestSample(side_phase_deg=ph, com_fwd_studs=cx, phase_deg=th, tilt_deg=None))
                    continue
                out.append(
                    RestSample(
                        side_phase_deg=ph,
                        com_fwd_studs=cx,
                        phase_deg=th,
                        tilt_deg=round(r.tilt_deg, 6),
                        feet=[mech.legs[i].id for i in r.feet],
                        clearance_studs=None if not body else round(r.clearance_studs, 6),
                    )
                )
    return out


def with_template(mech: PlanarMechanism, t: LegTemplate) -> PlanarMechanism:
    return mech.model_copy(update={"legs": [s.model_copy(update={"template": t}) for s in mech.legs]})


def rock_gate(mech: PlanarMechanism) -> Callable[[LegTemplate], bool]:
    """A template passes when the walker with it on every leg closes, never
    tips and rocks no more than MAX_ROCK_DEG over both bands (feet only)."""

    def gate(t: LegTemplate) -> bool:
        if not classify(lambda_linkage(t)).ok:
            return False
        samples = rest_sweep(with_template(mech, t))
        return all(s.tilt_deg is not None and s.tilt_deg <= MAX_ROCK_DEG for s in samples)

    return gate


# --------------------------------------------------------------------------
# Body points
# --------------------------------------------------------------------------
def body_points(assembly: Any, table: Any, moving: set[str]) -> list[Vec]:
    """The still parts' lowest box corners, in robot studs (right, forward,
    up from the crankshafts)."""
    from botspawn.geometry.checks import _world_box
    from botspawn.geometry.units import HALF_LDU_PER_LDU, LDU_PER_STUD

    scale = HALF_LDU_PER_LDU * LDU_PER_STUD
    pts: list[Vec] = []
    for p in assembly.parts:
        if p.id in moving or p.ldraw_id not in table:
            continue
        for b in table.parts[p.ldraw_id].boxes:
            lo, hi = _world_box(b, p.pose)
            for x in (lo[0], hi[0]):
                for z in (lo[2], hi[2]):
                    pts.append((x / scale, -z / scale, -hi[1] / scale))  # hi Y is the box's bottom (-Y up)
    if not pts:
        return []
    low = min(q[2] for q in pts)
    return sorted({q for q in pts if q[2] <= low + BODY_BAND_STUDS})


# --------------------------------------------------------------------------
# The steps
# --------------------------------------------------------------------------
def _distinct(mech: PlanarMechanism) -> list[tuple[LegTemplate, LegSpot]]:
    """Each distinct template with the first leg that uses it."""
    seen: dict[LegTemplate, LegSpot] = {}
    for s in mech.legs:
        seen.setdefault(s.template, s)
    return list(seen.items())


def run_tier1(
    mech: PlanarMechanism,
    instance: str,
    *,
    fragment: MechanismFragment | None = None,
    assembly: Any = None,
    table: Any = None,
    missing_parts: list[str] | None = None,
    known_collisions: set[frozenset[str]] | None = None,
    body: list[Vec] | None = None,
    sample_deg: float = SAMPLE_DEG,
    refine: bool = False,
) -> Tier1Result:
    """Run the six steps on one walker. `fragment`, `assembly` and `table`
    come from the placed robot; without them the collide and clearance
    steps are skipped and `missing_parts` names why. `body` overrides the
    body points (tests); otherwise they come from the assembly."""
    res = Tier1Result(
        module=mech.module,
        instance=instance,
        side_phase_deg=mech.side_phase_deg,
        com_fwd_studs=mech.com_fwd_studs,
        com_up_studs=mech.com_up_studs,
        com_source=mech.com_source,
    )
    sub: dict[str, SubCheck] = {}
    found: list[ValidationError] = []
    templates = _distinct(mech)
    placed = fragment is not None and assembly is not None and table is not None
    why_unplaced = (
        f"missing parts {', '.join(missing_parts)}" if missing_parts else "the walker is not placed"
    )

    def done(name: str, status: str = "ran", reason: str | None = None) -> None:
        sub[name] = SubCheck(name=name, status=status, reason=reason)

    def finish() -> Tier1Result:
        for name in STEPS:
            sub.setdefault(name, SubCheck(name=name, status="skipped", reason="an earlier step failed"))
        res.sub = [sub[n] for n in STEPS]
        res.findings = found
        return res

    # 1. classify
    locked = False
    for t, spot in templates:
        c = classify(lambda_linkage(t))
        if c.ok:
            continue
        locked = True
        why = {"no_closure": "does not close", "singular": "passes a dead point",
               "full_turn": "turns its rocker all the way round"}[c.reason]
        at = f" at crank angle {left_phase(mech, spot, c.theta_deg):g} degrees" if c.theta_deg is not None else ""
        found.append(
            _param_finding(
                "SIM_LINKAGE_LOCK",
                f"leg {spot.id} {why}{at} (joint {c.joint})",
                instance,
                t,
                mech.param_of,
                best_change(t, LINK_FIELDS, planar_gate("closure"), mech.field_values),
                "lets the leg turn a full circle",
                Location(
                    instances=[instance],
                    phase_deg=None if c.theta_deg is None else left_phase(mech, spot, c.theta_deg),
                    side_phase_deg=mech.side_phase_deg,
                ),
            )
        )
    done("classify")
    if locked:
        return finish()

    # 2. solve
    _solve_step(mech, templates, instance, PLANAR_STEP_DEG, found)
    done("solve")

    # 3. collide
    if placed:
        _collide(mech, fragment, assembly, table, instance, sample_deg, known_collisions or set(), found, res)
        done("collide")
    else:
        done("collide", "skipped", why_unplaced)

    # 4. rest, and the body's clearance
    if body is None and placed:
        moving = {f"{instance}/{p}" for p in _moving_parts(fragment)}
        body = body_points(assembly, table, moving)
    samples = rest_sweep(mech, body, sample_deg)
    res.samples = samples
    _rest_findings(mech, instance, samples, found, res)
    done("rest")
    if body:
        _clearance_findings(instance, samples, found, res)
        done("clearance")
    else:
        done("clearance", "skipped", why_unplaced)

    # 5. metrics
    for t, spot in templates:
        m = planar_metrics(t)
        for s in mech.legs:
            if s.template == t:
                res.legs[s.id] = m
        if m.stride_studs < MIN_STRIDE_STUDS or m.lift_studs < MIN_LIFT_STUDS:
            found.append(
                _param_finding(
                    "SIM_RANGE_SHORT",
                    f"leg {spot.id} strides {m.stride_studs:.2f} studs and lifts {m.lift_studs:.2f} "
                    f"(at least {MIN_STRIDE_STUDS:g} and {MIN_LIFT_STUDS:g})",
                    instance,
                    t,
                    mech.param_of,
                    best_change(t, LINK_FIELDS + FOOT_FIELDS, planar_gate("range"), mech.field_values),
                    f"gives a stride of {MIN_STRIDE_STUDS:g} and a lift of {MIN_LIFT_STUDS:g} studs",
                    Location(instances=[instance]),
                )
            )
    nominal = [s for s in samples if s.side_phase_deg == mech.side_phase_deg and s.com_fwd_studs == mech.com_fwd_studs]
    for s in mech.legs:
        res.contact_share[s.id] = round(sum(s.id in x.feet for x in nominal) / max(1, len(nominal)), 4)
    done("metrics")

    # 6. refine
    if refine:
        n = len(found)
        _solve_step(mech, templates, instance, REFINE_SAMPLE_DEG, found)
        if placed:
            _collide(mech, fragment, assembly, table, instance, REFINE_SAMPLE_DEG,
                     (known_collisions or set()) | {frozenset(c[:2]) for c in res.collisions}, found, res)
        done("refine", reason=None if len(found) == n else "new findings at the finer step")
    else:
        done("refine", "skipped", "botspawn sim refines")
    return finish()


def _moving_parts(fragment: MechanismFragment) -> set[str]:
    return {r.part for leg in fragment.legs for r in leg.riders}


def _solve_step(
    mech: PlanarMechanism,
    templates: list[tuple[LegTemplate, LegSpot]],
    instance: str,
    step_deg: float,
    found: list[ValidationError],
) -> None:
    have = {(f.code, f.module, (f.message.split(' ') + ['', ''])[1]) for f in found}
    for t, spot in templates:
        link = lambda_linkage(t)
        worst: tuple[float, float] | None = None
        flipped: tuple[float, list[str]] | None = None
        for th in _samples(step_deg):
            s = lk.solve(link, th)
            if s is None:  # classify passed at 1 degree; a finer step can still miss
                raise RuntimeError(f"leg {spot.id} classified as closing but does not close at {th:g}")
            bad = length_errors(link, s)
            if bad:
                raise RuntimeError(f"solver bug: leg {spot.id} links {bad} change length at {th:g}")
            flips = branch_flips(link, s)
            if flips and flipped is None:
                flipped = (th, flips)
            tr = min(s.transmission_deg.values())
            if worst is None or tr < worst[0]:
                worst = (tr, th)
        loc = Location(instances=[instance], side_phase_deg=mech.side_phase_deg)
        if flipped is not None:
            f = _param_finding(
                "SIM_BRANCH_FLIP",
                f"leg {spot.id} joint {', '.join(flipped[1])} crosses to its other branch at crank angle "
                f"{left_phase(mech, spot, flipped[0]):g} degrees",
                instance, t, mech.param_of,
                best_change(t, LINK_FIELDS, planar_gate("closure"), mech.field_values),
                "keeps the joint on its side",
                loc.model_copy(update={"phase_deg": left_phase(mech, spot, flipped[0])}),
            )
            if (f.code, f.module, spot.id) not in have:
                found.append(f)
        if worst is not None and worst[0] < MIN_TRANSMISSION_DEG:
            f = _param_finding(
                "SIM_LOW_TRANSMISSION",
                f"leg {spot.id} transmission angle falls to {worst[0]:.1f} degrees at crank angle "
                f"{left_phase(mech, spot, worst[1]):g} (at least {MIN_TRANSMISSION_DEG:g})",
                instance, t, mech.param_of,
                best_change(t, LINK_FIELDS, planar_gate("transmission"), mech.field_values),
                f"keeps the transmission angle at {MIN_TRANSMISSION_DEG:g} degrees or more",
                loc.model_copy(update={"phase_deg": left_phase(mech, spot, worst[1])}),
            )
            if (f.code, f.module, spot.id) not in have:
                found.append(f)


def _collide(
    mech: PlanarMechanism,
    fragment: MechanismFragment,
    assembly: Any,
    table: Any,
    instance: str,
    step_deg: float,
    known: set[frozenset[str]],
    found: list[ValidationError],
    res: Tier1Result,
) -> None:
    from botspawn.geometry.checks import MovingCollisions

    moving = _moving_parts(fragment)
    ids = {f"{instance}/{p}" for p in moving}
    mc = MovingCollisions(assembly, table, ids)
    inst_pose = assembly.instances[instance].pose
    seen = set(known) | {frozenset(c[:2]) for c in res.collisions}
    for th in _samples(step_deg):
        poses = pose_moving(fragment, shaft_angles(mech, th, mech.side_phase_deg))
        world = {f"{instance}/{k}": inst_pose @ v for k, v in poses.items()}
        for (a, b), at in mc.at(world):
            key = frozenset((a, b))
            if key in seen:
                continue
            seen.add(key)
            res.collisions.append((a, b, th))
            found.append(
                ValidationError(
                    code="SIM_SELF_COLLISION",
                    message=f"{a} and {b} meet at crank angle {th:g} degrees",
                    module=instance,
                    hint="Change the leg's lengths or the side phase so the moving parts clear each other.",
                    stage="simulator",
                    tier=TIER,
                    location=Location(
                        instances=[instance], parts=[a, b], at_ldu=at,
                        phase_deg=th, side_phase_deg=mech.side_phase_deg,
                    ),
                )
            )


def _rest_findings(
    mech: PlanarMechanism, instance: str, samples: list[RestSample], found: list[ValidationError], res: Tier1Result
) -> None:
    tips = [s for s in samples if s.tilt_deg is None]
    res.tipping_samples = len(tips)
    rocks = [s for s in samples if s.tilt_deg is not None]
    worst = max(rocks, key=lambda s: s.tilt_deg, default=None)
    res.worst_rock_deg = None if worst is None else worst.tilt_deg
    if tips:
        first = tips[0]
        found.append(
            ValidationError(
                code="SIM_TIPS",
                message=(
                    f"the walker tips at crank angle {first.phase_deg:g} with side phase "
                    f"{first.side_phase_deg:g} degrees and centre of mass {first.com_fwd_studs:+.2f} studs "
                    f"fore of the crankshafts ({len(tips)} of {len(samples)} samples tip)"
                ),
                module=instance,
                hint="Move the centre of mass toward the crankshafts or set side_phase_deg nearer 180.",
                stage="simulator",
                tier=TIER,
                evidence=[f"{s.side_phase_deg:g}/{s.com_fwd_studs:+.2f}/{s.phase_deg:g}" for s in tips[:10]],
                location=Location(instances=[instance], phase_deg=first.phase_deg, side_phase_deg=first.side_phase_deg),
            )
        )
    if worst is not None and worst.tilt_deg > MAX_ROCK_DEG:
        t = _distinct(mech)[0][0]
        found.append(
            _param_finding(
                "SIM_ROCK",
                f"the walker rocks {worst.tilt_deg:.1f} degrees at crank angle {worst.phase_deg:g} with side "
                f"phase {worst.side_phase_deg:g} (at most {MAX_ROCK_DEG:g})",
                instance,
                t,
                mech.param_of,
                best_change(t, LINK_FIELDS + FOOT_FIELDS, rock_gate(mech), mech.field_values),
                f"keeps the rock at {MAX_ROCK_DEG:g} degrees or less",
                Location(instances=[instance], phase_deg=worst.phase_deg, side_phase_deg=worst.side_phase_deg),
            )
        )


def _clearance_findings(instance: str, samples: list[RestSample], found: list[ValidationError], res: Tier1Result) -> None:
    rested = [s for s in samples if s.clearance_studs is not None]
    low = min(rested, key=lambda s: s.clearance_studs, default=None)
    res.min_clearance_studs = None if low is None else low.clearance_studs
    if low is not None and low.clearance_studs < MIN_BELLY_CLEARANCE_STUDS:
        on = "touches the ground" if low.clearance_studs <= CONTACT_TOL_STUDS else (
            f"comes within {low.clearance_studs:.2f} studs of the ground")
        found.append(
            ValidationError(
                code="SIM_BELLY_CONTACT",
                message=(
                    f"the body {on} at crank angle {low.phase_deg:g} with side phase {low.side_phase_deg:g} "
                    f"(at least {MIN_BELLY_CLEARANCE_STUDS:g} stud clear)"
                ),
                module=instance,
                hint="Lengthen the legs (rocker_pivot_dy_studs, rocker_span_studs) or raise the body's lowest parts.",
                stage="simulator",
                tier=TIER,
                location=Location(instances=[instance], phase_deg=low.phase_deg, side_phase_deg=low.side_phase_deg),
            )
        )
