"""Planar linkages: a chain of joints solved in order, in closed form.

A leg is a list of joints in its leg frame (studs, crank axle at the origin,
x forward, y up). Each joint is fixed (`Ground`), turns about another joint
(`Crank`), or is the meeting point of two circles about joints already
solved (`Dyad`). A dyad carries an explicit branch: +1 when the new joint
lies to the left of the directed line from its first parent to its second,
-1 when to the right. Placement, tier 1 and the search all call `solve`, so
they cannot disagree about where a joint is.

The lambda leg (`LegTemplate`) compiles to such a chain with
`lambda_linkage`. `planar_metrics` measures a template's foot path, and
`nearest_passing` tries one field's values, nearest first, for hints and the
search. Pure Python: this module imports no geometry.

See docs/design/02-legs.md, "The linkage model" and "The lambda template".
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

# --- solver constants (the search uses them too) --------------------------

SINGULAR_TOL_STUDS = 0.05
"""A dyad is singular when its parents' distance is this close to |r1 - r2| or r1 + r2."""

LENGTH_TOL_STUDS = 0.01
"""Every link length must match its template within this, at every sample."""

CONTACT_TOL_STUDS = 0.1
"""Planar stance: samples whose foot y is within this of the path's lowest y."""

PLANAR_STEP_DEG = 1.0
"""Sampling step for classification and planar metrics."""

# Planar gates (docs/design/02-legs.md, "The search" and "Tier 1"). Tier 1
# keeps its own copies of the stride, lift and transmission minimums in
# sim/kinematic.py; these are the leg-only ones the search applies first.
MIN_TRANSMISSION_DEG = 20.0
MIN_STRIDE_STUDS = 4.0
MIN_LIFT_STUDS = 1.0
MIN_PLANAR_DUTY = 0.4
MIN_COUPLER_CLEARANCE_STUDS = 0.5


# --- the chain ----------------------------------------------------------


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Ground(_Frozen):
    kind: Literal["ground"] = "ground"
    id: str
    x: float
    y: float


class Crank(_Frozen):
    kind: Literal["crank"] = "crank"
    id: str
    centre: str
    radius: float
    phase_deg: float = 0.0
    """Added to the crank angle; 0 for every crank in step 2."""


class Dyad(_Frozen):
    kind: Literal["dyad"] = "dyad"
    id: str
    p1: str
    r1: float
    p2: str
    r2: float
    branch: Literal[1, -1]


class Link(_Frozen):
    """A rigid body through two joints; its length is fixed by the chain."""

    id: str
    joints: tuple[str, str]


class Point(_Frozen):
    """A rigid point on a link with joints (P, Q): P + along*u + across*n,
    where u is the unit vector from P to Q and n is u turned +90 degrees."""

    id: str
    link: str
    along: float
    across: float


Joint = Ground | Crank | Dyad
AnyJoint = Annotated[Ground | Crank | Dyad, Field(discriminator="kind")]


class Linkage(_Frozen):
    joints: list[AnyJoint]
    links: list[Link]
    points: list[Point] = []
    foot: str

    def joint(self, jid: str) -> Joint:
        for j in self.joints:
            if j.id == jid:
                return j
        raise KeyError(jid)

    def link(self, lid: str) -> Link:
        for lk in self.links:
            if lk.id == lid:
                return lk
        raise KeyError(lid)


XY = tuple[float, float]


class Solved(_Frozen):
    theta_deg: float
    joints: dict[str, XY]
    points: dict[str, XY]
    transmission_deg: dict[str, float]
    """Per dyad: the acute angle between its two links at the new joint."""
    singular: bool
    singular_dyads: tuple[str, ...] = ()

    def at(self, name: str) -> XY:
        if name in self.joints:
            return self.joints[name]
        return self.points[name]


def _intersect(p1: XY, r1: float, p2: XY, r2: float, branch: int) -> tuple[XY, float] | None:
    """The intersection of circle (p1, r1) and circle (p2, r2) on `branch`,
    and the parents' distance. None when the circles do not meet."""
    ex, ey = p2[0] - p1[0], p2[1] - p1[1]
    d = math.hypot(ex, ey)
    if d == 0.0 or d > r1 + r2 or d < abs(r1 - r2):
        return None
    along = (r1 * r1 - r2 * r2 + d * d) / (2.0 * d)
    h = math.sqrt(max(r1 * r1 - along * along, 0.0))
    ux, uy = ex / d, ey / d
    # left of p1 -> p2 is u turned +90 degrees: (-uy, ux)
    x = p1[0] + along * ux - branch * h * uy
    y = p1[1] + along * uy + branch * h * ux
    return (x, y), d


def _acute_deg(v1: XY, v2: XY) -> float:
    n1, n2 = math.hypot(*v1), math.hypot(*v2)
    if n1 == 0.0 or n2 == 0.0:
        return 0.0
    c = abs(v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)
    return math.degrees(math.acos(min(1.0, c)))


def _point_on(p: XY, q: XY, along: float, across: float) -> XY:
    dx, dy = q[0] - p[0], q[1] - p[1]
    n = math.hypot(dx, dy)
    ux, uy = dx / n, dy / n
    return (p[0] + along * ux - across * uy, p[1] + along * uy + across * ux)


def solve(l: Linkage, theta_deg: float) -> Solved | None:
    """Place every joint and point at crank angle `theta_deg` (degrees, from
    +x toward +y). None when a dyad's circles do not meet."""
    pos: dict[str, XY] = {}
    trans: dict[str, float] = {}
    singular: list[str] = []
    for j in l.joints:
        if isinstance(j, Ground):
            pos[j.id] = (j.x, j.y)
        elif isinstance(j, Crank):
            cx, cy = pos[j.centre]
            a = math.radians(theta_deg + j.phase_deg)
            pos[j.id] = (cx + j.radius * math.cos(a), cy + j.radius * math.sin(a))
        else:
            p1, p2 = pos[j.p1], pos[j.p2]
            hit = _intersect(p1, j.r1, p2, j.r2, j.branch)
            if hit is None:
                return None
            xy, d = hit
            pos[j.id] = xy
            if (
                abs(d - abs(j.r1 - j.r2)) <= SINGULAR_TOL_STUDS
                or abs(d - (j.r1 + j.r2)) <= SINGULAR_TOL_STUDS
            ):
                singular.append(j.id)
            trans[j.id] = _acute_deg((p1[0] - xy[0], p1[1] - xy[1]), (p2[0] - xy[0], p2[1] - xy[1]))
    pts: dict[str, XY] = {}
    for p in l.points:
        a, b = l.link(p.link).joints
        pts[p.id] = _point_on(pos[a], pos[b], p.along, p.across)
    return Solved(
        theta_deg=theta_deg,
        joints=pos,
        points=pts,
        transmission_deg=trans,
        singular=bool(singular),
        singular_dyads=tuple(singular),
    )


# --- guards a caller runs on every sample ---------------------------------


def branch_flips(l: Linkage, s: Solved) -> list[str]:
    """Dyads whose solved joint lies on the other side of p1 -> p2 from its
    branch. A guard against solver bugs and near-singular samples."""
    out: list[str] = []
    for j in l.joints:
        if not isinstance(j, Dyad):
            continue
        p1, p2, q = s.joints[j.p1], s.joints[j.p2], s.joints[j.id]
        cross = (p2[0] - p1[0]) * (q[1] - p1[1]) - (p2[1] - p1[1]) * (q[0] - p1[0])
        if cross == 0.0 or (cross > 0) != (j.branch > 0):
            out.append(j.id)
    return out


def _expected_length(l: Linkage, a: str, b: str) -> float | None:
    ja, jb = l.joint(a), l.joint(b)
    if isinstance(ja, Ground) and isinstance(jb, Ground):
        return math.hypot(ja.x - jb.x, ja.y - jb.y)
    for x, y in ((ja, jb), (jb, ja)):
        if isinstance(x, Crank) and x.centre == y.id:
            return x.radius
        if isinstance(x, Dyad):
            if x.p1 == y.id:
                return x.r1
            if x.p2 == y.id:
                return x.r2
    return None


def length_errors(l: Linkage, s: Solved) -> list[str]:
    """Links whose solved length differs from the chain's by more than
    `LENGTH_TOL_STUDS`."""
    out: list[str] = []
    for lk in l.links:
        want = _expected_length(l, *lk.joints)
        if want is None:
            continue
        (ax, ay), (bx, by) = s.joints[lk.joints[0]], s.joints[lk.joints[1]]
        if abs(math.hypot(bx - ax, by - ay) - want) > LENGTH_TOL_STUDS:
            out.append(lk.id)
    return out


# --- classification -------------------------------------------------------


class Classification(_Frozen):
    ok: bool
    reason: Literal["closes", "no_closure", "singular", "full_turn"]
    theta_deg: float | None = None
    """The first crank angle at which the linkage fails, for a phase in findings."""
    joint: str | None = None
    """The dyad that fails to close or is singular, or the link that turns fully."""


def _sample_angles(step_deg: float) -> list[float]:
    n = round(360.0 / step_deg)
    return [i * step_deg for i in range(n)]


def _grounded_rockers(l: Linkage) -> list[tuple[Link, str, str]]:
    """Links between a ground and a non-crank joint: (link, ground, moving)."""
    out = []
    for lk in l.links:
        a, b = (l.joint(x) for x in lk.joints)
        if isinstance(a, Ground) and isinstance(b, Dyad):
            out.append((lk, a.id, b.id))
        elif isinstance(b, Ground) and isinstance(a, Dyad):
            out.append((lk, b.id, a.id))
    return out


def classify(l: Linkage, step_deg: float = PLANAR_STEP_DEG) -> Classification:
    """Solve at every `step_deg` over a full crank turn. Reject a sample
    with no closure, a singular sample, or a grounded link other than a crank
    that turns through 360 degrees (for the lambda: the rocker)."""
    rockers = _grounded_rockers(l)
    turned = {lk.id: 0.0 for lk, _, _ in rockers}
    last: dict[str, float] = {}
    for th in _sample_angles(step_deg) + [360.0]:
        s = solve(l, th)
        if s is None:
            failing = _first_open_dyad(l, th)
            return Classification(ok=False, reason="no_closure", theta_deg=th % 360.0, joint=failing)
        if s.singular:
            return Classification(
                ok=False, reason="singular", theta_deg=th % 360.0, joint=s.singular_dyads[0]
            )
        for lk, g, m in rockers:
            (gx, gy), (mx, my) = s.joints[g], s.joints[m]
            ang = math.atan2(my - gy, mx - gx)
            if lk.id in last:
                d = ang - last[lk.id]
                d = (d + math.pi) % (2 * math.pi) - math.pi
                turned[lk.id] += d
            last[lk.id] = ang
    for lk, _, _ in rockers:
        if abs(turned[lk.id]) >= math.pi:  # a full turn nets +/- 2*pi; a rocker nets 0
            return Classification(ok=False, reason="full_turn", theta_deg=None, joint=lk.id)
    return Classification(ok=True, reason="closes")


def _first_open_dyad(l: Linkage, theta_deg: float) -> str | None:
    pos: dict[str, XY] = {}
    for j in l.joints:
        if isinstance(j, Ground):
            pos[j.id] = (j.x, j.y)
        elif isinstance(j, Crank):
            cx, cy = pos[j.centre]
            a = math.radians(theta_deg + j.phase_deg)
            pos[j.id] = (cx + j.radius * math.cos(a), cy + j.radius * math.sin(a))
        else:
            hit = _intersect(pos[j.p1], j.r1, pos[j.p2], j.r2, j.branch)
            if hit is None:
                return j.id
            pos[j.id] = hit[0]
    return None


# --- the lambda template --------------------------------------------------


class LegTemplate(_Frozen):
    """A Chebyshev lambda leg with whole-stud links, in the front leg frame."""

    leg_type: Literal["lambda"] = "lambda"
    crank_span: int  # c
    pivot_dx: int  # D, front leg frame
    pivot_dy: int
    rocker_span: int  # r
    coupler_span: int  # k, B to C
    foot_along: int  # a, from B along B->C
    foot_across: int  # b, away from D
    branch: Literal[1, -1]  # of dyad C

    def with_field(self, field: str, value: int) -> LegTemplate:
        return self.model_copy(update={field: value})


DEFAULT_LEG = LegTemplate(
    crank_span=2,
    pivot_dx=4,
    pivot_dy=8,
    rocker_span=10,
    coupler_span=4,
    foot_along=5,
    foot_across=3,
    branch=-1,
)
"""The default leg, from the lattice spike (docs/design/02-legs.md, "The default leg")."""


def foot_across_sign(branch: int) -> int:
    """The sign of `across` that puts the foot on the side of B->C away from D.

    The branch puts C on side `branch` of B->D, so D lies on side `-branch`
    of B->C; the foot goes on side `branch`."""
    return branch


def lambda_linkage(t: LegTemplate) -> Linkage:
    """Compile a lambda template: ground O and D, crank B about O, dyad C
    (p1 = B, r1 = k, p2 = D, r2 = r), links O-B, B-C, D-C, foot on B-C."""
    return Linkage(
        joints=[
            Ground(id="O", x=0.0, y=0.0),
            Ground(id="D", x=float(t.pivot_dx), y=float(t.pivot_dy)),
            Crank(id="B", centre="O", radius=float(t.crank_span)),
            Dyad(id="C", p1="B", r1=float(t.coupler_span), p2="D", r2=float(t.rocker_span), branch=t.branch),
        ],
        links=[
            Link(id="crank", joints=("O", "B")),
            Link(id="coupler", joints=("B", "C")),
            Link(id="rocker", joints=("D", "C")),
        ],
        points=[
            Point(
                id="foot",
                link="coupler",
                along=float(t.foot_along),
                across=float(foot_across_sign(t.branch) * t.foot_across),
            )
        ],
        foot="foot",
    )


def coupler_holes(t: LegTemplate) -> list[tuple[int, int]]:
    """The coupler's holes as (along, across-steps away from D), foot excluded.

    The main beam runs from hole -1 to max(k, a) on the B-C line; the foot
    arm rises from hole a to the foot, one hole per stud. links.py refines
    the parts in stage 4; the clearance only needs the holes."""
    t_max = max(t.coupler_span, t.foot_along)
    holes = [(i, 0) for i in range(-1, t_max + 1)]
    holes += [(t.foot_along, j) for j in range(1, t.foot_across)]
    return [h for h in holes if h != (t.foot_along, t.foot_across)]


# --- planar metrics -------------------------------------------------------


class LegMetrics(_Frozen):
    closes: bool
    classification: Classification
    stride_studs: float = 0.0
    lift_studs: float = 0.0
    planar_duty: float = 0.0
    min_transmission_deg: float = 0.0
    min_transmission_at_deg: float | None = None
    coupler_clearance_studs: float = 0.0
    foot_y_min: float = 0.0
    foot_y_max: float = 0.0
    stance_x_min: float = 0.0
    stance_x_max: float = 0.0
    stance_dx_per_deg: float = 0.0
    """Median foot dx per degree of increasing crank angle during planar
    stance. Positive means the foot moves toward -x as theta decreases,
    which is forward walking."""


def _median(xs: Sequence[float]) -> float:
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return 0.0
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])


def foot_path(t: LegTemplate, step_deg: float = PLANAR_STEP_DEG) -> list[Solved] | None:
    lk = lambda_linkage(t)
    out = []
    for th in _sample_angles(step_deg):
        s = solve(lk, th)
        if s is None:
            return None
        out.append(s)
    return out


def planar_metrics(t: LegTemplate, step_deg: float = PLANAR_STEP_DEG) -> LegMetrics:
    """Measure a template's foot path in its leg frame at `step_deg`."""
    lk = lambda_linkage(t)
    cls = classify(lk, step_deg)
    if not cls.ok:
        return LegMetrics(closes=False, classification=cls)
    path = foot_path(t, step_deg)
    assert path is not None
    feet = [s.points["foot"] for s in path]
    ys = [y for _, y in feet]
    y_min, y_max = min(ys), max(ys)
    stance = [i for i, y in enumerate(ys) if y <= y_min + CONTACT_TOL_STUDS]
    xs = [feet[i][0] for i in stance]
    n = len(feet)
    dx = [(feet[(i + 1) % n][0] - feet[i - 1][0]) / (2 * step_deg) for i in stance]
    tr = [(s.transmission_deg["C"], s.theta_deg) for s in path]
    tmin, tat = min(tr)
    # coupler clearance: the lowest other hole over the cycle, above the foot's stance height
    sign = foot_across_sign(t.branch)
    low_other = math.inf
    for s in path:
        b, c = s.joints["B"], s.joints["C"]
        for along, across in coupler_holes(t):
            low_other = min(low_other, _point_on(b, c, along, sign * across)[1])
    return LegMetrics(
        closes=True,
        classification=cls,
        stride_studs=max(xs) - min(xs),
        lift_studs=y_max - y_min,
        planar_duty=len(stance) / n,
        min_transmission_deg=tmin,
        min_transmission_at_deg=tat,
        coupler_clearance_studs=low_other - y_min,
        foot_y_min=y_min,
        foot_y_max=y_max,
        stance_x_min=min(xs),
        stance_x_max=max(xs),
        stance_dx_per_deg=_median(dx),
    )


GateName = Literal["closure", "transmission", "range", "duty", "clearance", "planar"]


def planar_gate(name: GateName = "planar") -> Callable[[LegTemplate], bool]:
    """A pass/fail gate on a template's planar metrics. "planar" is every
    leg-only gate the search applies first (buildability comes from links.py
    in stage 4)."""

    def gate(t: LegTemplate) -> bool:
        m = planar_metrics(t)
        if not m.closes:
            return False
        checks = {
            "closure": True,
            "transmission": m.min_transmission_deg >= MIN_TRANSMISSION_DEG,
            "range": m.stride_studs >= MIN_STRIDE_STUDS and m.lift_studs >= MIN_LIFT_STUDS,
            "duty": m.planar_duty >= MIN_PLANAR_DUTY,
            "clearance": m.coupler_clearance_studs >= MIN_COUPLER_CLEARANCE_STUDS,
        }
        if name == "planar":
            return all(checks.values())
        return checks[name]

    return gate


# --- field ranges and nearest_passing -------------------------------------

FIELD_RANGES: dict[str, tuple[int, int]] = {
    "crank_span": (2, 2),
    "pivot_dx": (2, 6),
    "pivot_dy": (4, 10),
    "rocker_span": (4, 14),
    "coupler_span": (2, 8),
    "foot_across": (1, 4),
}
"""Whole-stud ranges the kit can build (docs/design/02-legs.md, "The
search"). The foot's along range depends on the coupler: see `field_values`.
links.py narrows these to what it can build in stage 4."""


def field_values(t: LegTemplate, field: str) -> list[int]:
    if field == "foot_along":
        return list(range(-1, t.coupler_span + 3))
    if field == "branch":
        return [t.branch]
    lo, hi = FIELD_RANGES[field]
    return list(range(lo, hi + 1))


def nearest_first(start: int, values: Iterable[int]) -> list[int]:
    """Values other than `start`, nearest first; on a tie the larger first."""
    return sorted((v for v in values if v != start), key=lambda v: (abs(v - start), -v))


def nearest_passing(
    template: LegTemplate,
    field: str,
    gate: Callable[[LegTemplate], bool],
    allowed: Iterable[int] | None = None,
) -> int | None:
    """Try `field`'s values across its range (cut to `allowed` when given),
    nearest first, and return the first whose template passes `gate`. None
    when none does."""
    start = getattr(template, field)
    values = field_values(template, field)
    if allowed is not None:
        keep = set(allowed)
        values = [v for v in values if v in keep]
    for v in nearest_first(start, values):
        if gate(template.with_field(field, v)):
            return v
    return None


# --- the planar gate over a family of feet --------------------------------
#
# The search space has far more templates than four-bars: each four-bar
# (crank, pivot, rocker, coupler, branch) carries every foot choice. Solve
# the four-bar once with the same `_intersect` as `solve`, then measure each
# foot as a cheap transform of the solved joints. A test checks this path
# against `planar_metrics`.


class PlanarResult(_Frozen):
    foot_along: int
    foot_across: int
    stride_studs: float
    lift_studs: float
    planar_duty: float
    min_transmission_deg: float
    coupler_clearance_studs: float

    def passes(self) -> bool:
        return (
            self.min_transmission_deg >= MIN_TRANSMISSION_DEG
            and self.stride_studs >= MIN_STRIDE_STUDS
            and self.lift_studs >= MIN_LIFT_STUDS
            and self.planar_duty >= MIN_PLANAR_DUTY
            and self.coupler_clearance_studs >= MIN_COUPLER_CLEARANCE_STUDS
        )


def _fourbar_samples(t: LegTemplate, step_deg: float) -> tuple[list[XY], list[XY], float] | None:
    """B, C at every sample and the minimum transmission angle, or None when
    the four-bar fails `classify`'s rules (no closure, singular, rocker turns)."""
    c, k, r = float(t.crank_span), float(t.coupler_span), float(t.rocker_span)
    d = (float(t.pivot_dx), float(t.pivot_dy))
    bs: list[XY] = []
    cs: list[XY] = []
    tmin = 180.0
    turned = 0.0
    last = None
    for th in _sample_angles(step_deg) + [360.0]:
        a = math.radians(th)
        b = (c * math.cos(a), c * math.sin(a))
        hit = _intersect(b, k, d, r, t.branch)
        if hit is None:
            return None
        cc, dist = hit
        if abs(dist - abs(k - r)) <= SINGULAR_TOL_STUDS or abs(dist - (k + r)) <= SINGULAR_TOL_STUDS:
            return None
        ang = math.atan2(cc[1] - d[1], cc[0] - d[0])
        if last is not None:
            turned += (ang - last + math.pi) % (2 * math.pi) - math.pi
        last = ang
        if th < 360.0:
            bs.append(b)
            cs.append(cc)
            tmin = min(tmin, _acute_deg((b[0] - cc[0], b[1] - cc[1]), (d[0] - cc[0], d[1] - cc[1])))
    if abs(turned) >= math.pi:
        return None
    return bs, cs, tmin


def planar_family(
    t: LegTemplate,
    feet: Iterable[tuple[int, int]],
    step_deg: float = PLANAR_STEP_DEG,
) -> list[PlanarResult] | None:
    """Planar metrics for every (foot_along, foot_across) in `feet` on `t`'s
    four-bar (its own foot fields are ignored). None when the four-bar fails
    classification."""
    sampled = _fourbar_samples(t, step_deg)
    if sampled is None:
        return None
    bs, cs, tmin = sampled
    k = float(t.coupler_span)
    sign = foot_across_sign(t.branch)
    n = len(bs)
    ux = [(cs[i][0] - bs[i][0]) / k for i in range(n)]
    uy = [(cs[i][1] - bs[i][1]) / k for i in range(n)]
    cache: dict[tuple[int, int], tuple[list[float], list[float]]] = {}

    def series(along: int, across: int) -> tuple[list[float], list[float]]:
        key = (along, across)
        if key not in cache:
            s = sign * across
            cache[key] = (
                [bs[i][0] + along * ux[i] - s * uy[i] for i in range(n)],
                [bs[i][1] + along * uy[i] + s * ux[i] for i in range(n)],
            )
        return cache[key]

    low: dict[tuple[int, int], float] = {}

    def lowest(along: int, across: int) -> float:
        key = (along, across)
        if key not in low:
            low[key] = min(series(along, across)[1])
        return low[key]

    out: list[PlanarResult] = []
    for a, b in feet:
        ft = t.model_copy(update={"foot_along": a, "foot_across": b})
        xs, ys = series(a, b)
        y_min = min(ys)
        stance_x = [xs[i] for i in range(n) if ys[i] <= y_min + CONTACT_TOL_STUDS]
        clearance = min(lowest(i, j) for i, j in coupler_holes(ft)) - y_min
        out.append(
            PlanarResult(
                foot_along=a,
                foot_across=b,
                stride_studs=max(stance_x) - min(stance_x),
                lift_studs=max(ys) - y_min,
                planar_duty=len(stance_x) / n,
                min_transmission_deg=tmin,
                coupler_clearance_studs=clearance,
            )
        )
    return out


def search_fourbars(start: LegTemplate) -> list[LegTemplate]:
    """Every four-bar in the search space, with `start`'s crank, branch and foot."""
    out = []
    for dx in field_values(start, "pivot_dx"):
        for dy in field_values(start, "pivot_dy"):
            for r in field_values(start, "rocker_span"):
                for k in field_values(start, "coupler_span"):
                    out.append(
                        start.model_copy(
                            update={"pivot_dx": dx, "pivot_dy": dy, "rocker_span": r, "coupler_span": k}
                        )
                    )
    return out


def search_feet(t: LegTemplate) -> list[tuple[int, int]]:
    """Every foot choice on `t`'s coupler: along -1 to k + 2, across 1 to 4."""
    lo, hi = FIELD_RANGES["foot_across"]
    return [(a, b) for a in field_values(t, "foot_along") for b in range(lo, hi + 1)]
