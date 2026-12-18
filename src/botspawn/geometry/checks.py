"""Checks over a placed Assembly (docs/design/01-geometry.md, "Checks").

One public function, check_assembly(assembly, table). Every finding carries a
`location`; hints are fixed templates built only from the module type and
socket name, so Lessons can count repeats.
"""

from __future__ import annotations

import math
from itertools import combinations

from botspawn.core.findings import HoleRef, Location, SubCheck, ValidationError
from botspawn.geometry.obb import OVERLAP_TOL_LDU, overlap, world_aabb
from botspawn.geometry.pose import AnyFrame, PlanarPose, is_exact, parallel
from botspawn.geometry.table import GeometryTable
from botspawn.geometry.types import (
    JOINT_FITS,
    MALE_KINDS,
    Assembly,
    Box,
    Connector,
    Joint,
    PlacedPart,
)
from botspawn.geometry.units import (
    COLLISION_TOLERANCE_LDU,
    GEAR_MESH_TOLERANCE_LDU,
    HALF_LDU_PER_LDU,
    MAX_TILT_DEG,
    POSE_TOLERANCE_LDU,
    gear_center_distance_ldu,
)

_POSE_TOL = POSE_TOLERANCE_LDU * HALF_LDU_PER_LDU  # in half-LDU
_COLLISION_TOL = COLLISION_TOLERANCE_LDU * HALF_LDU_PER_LDU
_GEAR_TOL = GEAR_MESH_TOLERANCE_LDU * HALF_LDU_PER_LDU


def _ldu(v: tuple) -> tuple[float, float, float]:
    return tuple(float(c) / HALF_LDU_PER_LDU for c in v)  # type: ignore[return-value]


def _sub(a: tuple, b: tuple) -> tuple:
    return tuple(x - y for x, y in zip(a, b))


def _dot(a: tuple, b: tuple) -> float:
    return sum(x * y for x, y in zip(a, b))


def _parallel(a: tuple, b: tuple) -> bool:
    # Exact for unit axis-aligned vectors; within AXIS_TOLERANCE_COS for the
    # float axes of planar parts.
    return parallel(a, b)


class _Ctx:
    def __init__(self, assembly: Assembly, table: GeometryTable):
        self.assembly = assembly
        self.table = table
        self.parts: dict[str, PlacedPart] = {p.id: p for p in assembly.parts}

    def instance(self, part_id: str) -> str:
        return self.assembly.instance_of(part_id)

    def module_type(self, instance: str) -> str:
        inst = self.assembly.instances.get(instance)
        return inst.module_type if inst else instance

    def module_author_hint(self, instance: str) -> str:
        return f"Module bug in {self.module_type(instance)}: fix place()."

    def has_data(self, part_id: str) -> bool:
        p = self.parts.get(part_id)
        return p is not None and p.ldraw_id in self.table

    def connector(self, part_id: str, number: int) -> tuple[Connector, AnyFrame]:
        """The connector and its world frame; IndexError if there is none."""
        p = self.parts[part_id]
        c = self.table.parts[p.ldraw_id].connector(number)
        return c, p.pose @ c.frame


# --------------------------------------------------------------------------
# GEOM_NO_GEOMETRY_DATA
# --------------------------------------------------------------------------
def _check_data(ctx: _Ctx) -> list[ValidationError]:
    out = []
    for p in ctx.assembly.parts:
        if p.ldraw_id not in ctx.table:
            inst = ctx.instance(p.id)
            out.append(
                ValidationError(
                    code="GEOM_NO_GEOMETRY_DATA",
                    message=f"{p.id} ({p.ldraw_id}) has no entry in the geometry table",
                    module=inst,
                    hint=ctx.module_author_hint(inst),
                    route="module_author",
                    location=Location(instances=[inst], parts=[p.id]),
                )
            )
    return out


# --------------------------------------------------------------------------
# GEOM_CONNECTION_MISSING
# --------------------------------------------------------------------------
def _on_segment(male: Connector, frame: AnyFrame, point: tuple) -> bool:
    """Is `point` on the male connector's axis segment, within tolerance?"""
    d = _sub(point, frame.pos)
    z = frame.rotate((0, 0, 1))
    t = _dot(d, z)
    perp2 = _dot(d, d) - t * t
    return -_POSE_TOL <= t <= male.length + _POSE_TOL and perp2 <= _POSE_TOL**2


def _why_not_held(ctx: _Ctx, j: Joint) -> str | None:
    for pid in (j.a, j.b):
        if pid not in ctx.parts:
            return f"{pid} is missing"
    if j.via is not None and j.via not in ctx.parts:
        return f"{j.via} is missing"
    holes = []
    for pid, n in ((j.a, j.a_hole), (j.b, j.b_hole)):
        try:
            holes.append((pid, n, *ctx.connector(pid, n)))
        except IndexError:
            return f"{pid} has no connector {n}"
    fits = JOINT_FITS[j.kind]

    if j.via is not None:
        via = ctx.parts[j.via]
        via_geo = ctx.table.parts[via.ldraw_id]
        males = [
            (c, via.pose @ c.frame) for c in via_geo.connectors if c.kind in MALE_KINDS
        ]
        for pid, n, hole, hframe in holes:
            ok = False
            for male, mframe in males:
                if (male.kind, hole.kind) not in fits:
                    continue
                if _parallel(mframe.rotate((0, 0, 1)), hframe.rotate((0, 0, 1))) and _on_segment(
                    male, mframe, hframe.pos
                ):
                    ok = True
                    break
            if not ok:
                return f"hole {n} of {pid} is not on the axis of {j.via}"
        return None

    # No via: one side is the male connector (an axle in a hub, a ball in its
    # socket, a mount pin in a socket hole).
    (_, _, ca, fa), (_, _, cb, fb) = holes
    if ca.kind in MALE_KINDS and cb.kind not in MALE_KINDS:
        male, mframe, female, fframe = ca, fa, cb, fb
    elif cb.kind in MALE_KINDS and ca.kind not in MALE_KINDS:
        male, mframe, female, fframe = cb, fb, ca, fa
    else:
        return f"kinds {ca.kind} and {cb.kind} cannot join without a part between them"
    if (male.kind, female.kind) not in fits:
        return f"kinds {male.kind} and {female.kind} do not fit a {j.kind} joint"
    if not _parallel(mframe.rotate((0, 0, 1)), fframe.rotate((0, 0, 1))):
        return "their axes are not parallel"
    if not _on_segment(male, mframe, fframe.pos):
        return "the two connectors do not meet"
    return None


def _check_joints(ctx: _Ctx) -> list[ValidationError]:
    out = []
    for j in ctx.assembly.joints:
        # Joints on parts without data were already reported.
        if any(pid in ctx.parts and not ctx.has_data(pid) for pid in (j.a, j.b, j.via) if pid):
            continue
        why = _why_not_held(ctx, j)
        if why is None:
            continue
        insts = sorted({ctx.instance(j.a), ctx.instance(j.b)})
        at = None
        for pid, n in ((j.a, j.a_hole), (j.b, j.b_hole)):
            try:
                at = _ldu(ctx.connector(pid, n)[1].pos)
                break
            except (KeyError, IndexError):
                continue
        inst = ctx.instance(j.a)
        out.append(
            ValidationError(
                code="GEOM_CONNECTION_MISSING",
                message=f"joint {j.a} hole {j.a_hole} to {j.b} hole {j.b_hole} is not held: {why}",
                module=inst,
                hint=ctx.module_author_hint(inst),
                route="module_author",
                location=Location(
                    instances=insts,
                    parts=[j.a, j.b],
                    holes=[HoleRef(part=j.a, number=j.a_hole), HoleRef(part=j.b, number=j.b_hole)],
                    at_ldu=at,
                ),
            )
        )
    return out


# --------------------------------------------------------------------------
# GEOM_COLLISION
# --------------------------------------------------------------------------
def _world_box(b: Box, pose: AnyFrame) -> tuple[tuple, tuple]:
    if not is_exact(pose):
        return world_aabb(b, pose)
    p1, p2 = pose.apply(b.min), pose.apply(b.max)
    return tuple(map(min, p1, p2)), tuple(map(max, p1, p2))


def _exempt_pairs(ctx: _Ctx) -> set[frozenset[str]]:
    pairs: set[frozenset[str]] = set()
    for j in ctx.assembly.joints:
        if j.via is None:
            pairs.add(frozenset((j.a, j.b)))
        else:
            pairs.add(frozenset((j.via, j.a)))
            pairs.add(frozenset((j.via, j.b)))
    for g in ctx.assembly.gear_meshes:
        pairs.add(frozenset((g.a, g.b)))
    for c in ctx.assembly.contacts:
        pairs.add(frozenset((c.a, c.b)))
    return pairs


def _blame(ctx: _Ctx, i1: str, i2: str) -> str:
    """Of two instances, the one the designer should move: not the root, and
    otherwise the one placed later in the spec."""
    a, b = ctx.assembly.instances.get(i1), ctx.assembly.instances.get(i2)
    if a is None or b is None:
        return i2
    if a.parent is None:
        return i2
    if b.parent is None:
        return i1
    return i1 if a.order > b.order else i2


def _aabb_hit(boxes_a: list, boxes_b: list) -> tuple | None:
    """Step 1's test for two plain parts: their world boxes overlap by more
    than COLLISION_TOLERANCE_LDU on every axis."""
    for amin, amax in boxes_a:
        for bmin, bmax in boxes_b:
            lo = tuple(map(max, amin, bmin))
            hi = tuple(map(min, amax, bmax))
            if all(h - l > _COLLISION_TOL for l, h in zip(lo, hi)):
                return tuple((l + h) / 2 for l, h in zip(lo, hi))
    return None


def _oriented_hit(ctx: _Ctx, pa: PlacedPart, pb: PlacedPart, aabbs_a: list, aabbs_b: list) -> tuple | None:
    """Step 2's test when either part is planar: the oriented boxes overlap
    deeper than OVERLAP_TOL_LDU. The point reported is the middle of the
    overlap of their world bounds."""
    boxes_a = ctx.table.parts[pa.ldraw_id].boxes
    boxes_b = ctx.table.parts[pb.ldraw_id].boxes
    for ba, (amin, amax) in zip(boxes_a, aabbs_a):
        for bb, (bmin, bmax) in zip(boxes_b, aabbs_b):
            lo = tuple(map(max, amin, bmin))
            hi = tuple(map(min, amax, bmax))
            if any(h <= l for l, h in zip(lo, hi)):
                continue  # their bounds do not even meet
            if overlap(ba, pa.pose, bb, pb.pose) > OVERLAP_TOL_LDU:
                return tuple((l + h) / 2 for l, h in zip(lo, hi))
    return None


def _check_collisions(ctx: _Ctx) -> list[ValidationError]:
    exempt = _exempt_pairs(ctx)
    boxes = {
        p.id: [_world_box(b, p.pose) for b in ctx.table.parts[p.ldraw_id].boxes]
        for p in ctx.assembly.parts
        if p.ldraw_id in ctx.table
    }
    out = []
    for a, b in combinations([p.id for p in ctx.assembly.parts if p.id in boxes], 2):
        if frozenset((a, b)) in exempt:
            continue
        pa, pb = ctx.parts[a], ctx.parts[b]
        if is_exact(pa.pose) and is_exact(pb.pose):
            hit = _aabb_hit(boxes[a], boxes[b])
        else:
            hit = _oriented_hit(ctx, pa, pb, boxes[a], boxes[b])
        if hit is None:
            continue
        ia, ib = ctx.instance(a), ctx.instance(b)
        if ia == ib:
            inst, route = ia, "module_author"
            hint = ctx.module_author_hint(ia)
        else:
            inst, route = _blame(ctx, ia, ib), "designer"
            placement = ctx.assembly.instances.get(inst)
            socket = placement.socket if placement and placement.socket else "?"
            hint = f"Attach {ctx.module_type(inst)} to another socket than {socket}."
        out.append(
            ValidationError(
                code="GEOM_COLLISION",
                message=f"{a} and {b} take up the same space",
                module=inst,
                hint=hint,
                route=route,
                location=Location(
                    instances=sorted({ia, ib}), parts=[a, b], at_ldu=_ldu(hit)
                ),
            )
        )
    return out


# --------------------------------------------------------------------------
# GEOM_GEAR_MESH
# --------------------------------------------------------------------------
def _check_gears(ctx: _Ctx) -> list[ValidationError]:
    out = []
    for g in ctx.assembly.gear_meshes:
        inst = ctx.instance(g.a)
        loc = Location(instances=sorted({inst, ctx.instance(g.b)}), parts=[g.a, g.b])
        why = None
        if g.a not in ctx.parts or g.b not in ctx.parts:
            why = f"{g.a if g.a not in ctx.parts else g.b} is missing"
        elif not (ctx.has_data(g.a) and ctx.has_data(g.b)):
            continue  # reported as GEOM_NO_GEOMETRY_DATA
        else:
            pa, pb = ctx.parts[g.a], ctx.parts[g.b]
            ga, gb = ctx.table.parts[pa.ldraw_id].gear, ctx.table.parts[pb.ldraw_id].gear
            if ga is None or gb is None:
                why = f"{g.a if ga is None else g.b} is not a gear"
            else:
                ca, cb = pa.pose.apply(ga.centre), pb.pose.apply(gb.centre)
                axa, axb = pa.pose.rotate(ga.axis), pb.pose.rotate(gb.axis)
                loc.at_ldu = _ldu(tuple((x + y) / 2 for x, y in zip(ca, cb)))
                if not _parallel(axa, axb):
                    why = "their axes are not parallel (only parallel gears mesh in step 1)"
                else:
                    d = _sub(cb, ca)
                    axial = _dot(d, axa)
                    radial = math.sqrt(max(_dot(d, d) - axial * axial, 0))
                    need = gear_center_distance_ldu(ga.teeth, gb.teeth)
                    got = radial / HALF_LDU_PER_LDU
                    if abs(radial - need * HALF_LDU_PER_LDU) > _GEAR_TOL:
                        why = (
                            f"{ga.teeth}t and {gb.teeth}t gears need {need:g} LDU between axles, "
                            f"got {got:g}"
                        )
                    elif abs(axial) > _GEAR_TOL:
                        why = f"their centre planes are {abs(axial) / HALF_LDU_PER_LDU:g} LDU apart"
        if why:
            out.append(
                ValidationError(
                    code="GEOM_GEAR_MESH",
                    message=f"gears {g.a} and {g.b} do not mesh: {why}",
                    module=inst,
                    hint=ctx.module_author_hint(inst),
                    route="module_author",
                    location=loc,
                )
            )
    return out


# --------------------------------------------------------------------------
# GEOM_STANCE
# --------------------------------------------------------------------------
# The parts a robot stands on. Step 1 has one wheel and one caster ball.
GROUND_WHEELS = frozenset({"56145c02"})
GROUND_CASTERS = frozenset({"99948"})


def _cross(a: tuple, b: tuple) -> tuple:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _corners(lo: tuple, hi: tuple) -> list[tuple]:
    return [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]


def _contact(ctx: _Ctx, part: PlacedPart) -> tuple:
    """The lowest point of a wheel or ball: the bottom centre of its lowest
    world box (+y is down in LDraw)."""
    lo, hi = max(
        (_world_box(b, part.pose) for b in ctx.table.parts[part.ldraw_id].boxes),
        key=lambda box: box[1][1],
    )
    return ((lo[0] + hi[0]) / 2, hi[1], (lo[2] + hi[2]) / 2)


def _check_stance(ctx: _Ctx) -> list[ValidationError]:
    """The robot rests on its two wheels and its caster. That floor plane may
    lean at most MAX_TILT_DEG, and no other part may reach below it."""
    wheels = [p for p in ctx.assembly.parts if p.ldraw_id in GROUND_WHEELS and ctx.has_data(p.id)]
    casters = [p for p in ctx.assembly.parts if p.ldraw_id in GROUND_CASTERS and ctx.has_data(p.id)]
    if len(wheels) < 2 or not casters:
        return []
    w1, w2, cst = wheels[0], wheels[1], casters[0]
    a, b, c = _contact(ctx, w1), _contact(ctx, w2), _contact(ctx, cst)
    n = _cross(_sub(b, a), _sub(c, a))
    size = math.sqrt(_dot(n, n))
    if size == 0:
        return []
    n = tuple(x / size for x in n)
    if n[1] < 0:
        n = tuple(-x for x in n)  # point the normal down, into the floor
    tilt = math.degrees(math.acos(min(1.0, n[1])))
    out = []
    inst = ctx.instance(cst.id)
    if tilt > MAX_TILT_DEG:
        out.append(
            ValidationError(
                code="GEOM_STANCE",
                message=(
                    f"the robot leans {tilt:.1f}° on {w1.id}, {w2.id} and {cst.id} "
                    f"(at most {MAX_TILT_DEG:g}°)"
                ),
                module=inst,
                hint=ctx.module_author_hint(inst),
                route="module_author",
                location=Location(
                    instances=sorted({ctx.instance(w1.id), ctx.instance(w2.id), inst}),
                    parts=[w1.id, w2.id, cst.id],
                    at_ldu=_ldu(c),
                ),
            )
        )
    ground = {w1.id, w2.id, cst.id}
    for p in ctx.assembly.parts:
        if p.id in ground or not ctx.has_data(p.id):
            continue
        deepest, at = 0.0, None
        for box in ctx.table.parts[p.ldraw_id].boxes:
            for q in _corners(*_world_box(box, p.pose)):
                d = _dot(n, _sub(q, a))
                if d > deepest:
                    deepest, at = d, q
        if at is None or deepest <= _COLLISION_TOL:
            continue
        pi = ctx.instance(p.id)
        out.append(
            ValidationError(
                code="GEOM_STANCE",
                message=f"{p.id} reaches {deepest / HALF_LDU_PER_LDU:g} LDU below the floor",
                module=pi,
                hint=ctx.module_author_hint(pi),
                route="module_author",
                location=Location(instances=[pi], parts=[p.id], at_ldu=_ldu(at)),
            )
        )
    return out


def stance_tilt_deg(assembly: Assembly, table: GeometryTable) -> float | None:
    """How far the robot leans on its wheels and caster, or None without them."""
    ctx = _Ctx(assembly, table)
    wheels = [p for p in assembly.parts if p.ldraw_id in GROUND_WHEELS and ctx.has_data(p.id)]
    casters = [p for p in assembly.parts if p.ldraw_id in GROUND_CASTERS and ctx.has_data(p.id)]
    if len(wheels) < 2 or not casters:
        return None
    a, b, c = (_contact(ctx, p) for p in (wheels[0], wheels[1], casters[0]))
    n = _cross(_sub(b, a), _sub(c, a))
    return math.degrees(math.acos(min(1.0, abs(n[1]) / math.sqrt(_dot(n, n)))))


def _stands_on_wheels(ctx: _Ctx) -> bool:
    wheels = [p for p in ctx.assembly.parts if p.ldraw_id in GROUND_WHEELS]
    casters = [p for p in ctx.assembly.parts if p.ldraw_id in GROUND_CASTERS]
    return len(wheels) >= 2 and bool(casters)


def assembly_checks(assembly: Assembly, table: GeometryTable) -> tuple[list[ValidationError], list[SubCheck]]:
    """The geometry checks in order (data, joints, collisions, gear meshes,
    stance), and the steps they skipped. Stance is skipped for a robot
    without wheels; tier 1's rest step checks a walker instead."""
    ctx = _Ctx(assembly, table)
    found = _check_data(ctx) + _check_joints(ctx) + _check_collisions(ctx) + _check_gears(ctx)
    if not _stands_on_wheels(ctx):
        return found, [SubCheck(name="stance", status="skipped", reason="no wheels")]
    return found + _check_stance(ctx), []


def check_assembly(assembly: Assembly, table: GeometryTable) -> list[ValidationError]:
    """Run the geometry checks in order: data, joints, collisions, gear
    meshes, stance."""
    return assembly_checks(assembly, table)[0]


# --------------------------------------------------------------------------
# Moving parts (tier 1's collide step, docs/design/02-legs.md "Tier 1")
# --------------------------------------------------------------------------
def _bounds(boxes: list) -> tuple[tuple, tuple]:
    return (tuple(min(b[0][i] for b in boxes) for i in range(3)),
            tuple(max(b[1][i] for b in boxes) for i in range(3)))


def _apart(a: tuple, b: tuple) -> bool:
    return any(a[1][i] <= b[0][i] or b[1][i] <= a[0][i] for i in range(3))


class MovingCollisions:
    """Collision tests for an assembly whose `moving` parts are re-posed
    again and again: the exemptions and the still parts' boxes are worked
    out once. `at(poses)` tests every pair in which a part moves, with the
    same tests as GEOM_COLLISION, and returns the colliding pairs (sorted
    part ids) with the middle of each overlap."""

    def __init__(self, assembly: Assembly, table: GeometryTable, moving: set[str]):
        self.ctx = _Ctx(assembly, table)
        self.exempt = _exempt_pairs(self.ctx)
        self.moving = [p for p in assembly.parts if p.id in moving and p.ldraw_id in table]
        self.still = [p for p in assembly.parts if p.id not in moving and p.ldraw_id in table]
        self.still_boxes = {p.id: [_world_box(b, p.pose) for b in table.parts[p.ldraw_id].boxes] for p in self.still}
        self.still_bounds = {k: _bounds(v) for k, v in self.still_boxes.items() if v}

    def _hit(self, pa: PlacedPart, pb: PlacedPart, ba: list, bb: list) -> tuple | None:
        if is_exact(pa.pose) and is_exact(pb.pose):
            return _aabb_hit(ba, bb)
        return _oriented_hit(self.ctx, pa, pb, ba, bb)

    def at(self, poses: dict[str, PlanarPose]) -> list[tuple[tuple[str, str], tuple]]:
        table = self.ctx.table
        moved = [p.model_copy(update={"pose": poses[p.id]}) if p.id in poses else p for p in self.moving]
        boxes = {p.id: [_world_box(b, p.pose) for b in table.parts[p.ldraw_id].boxes] for p in moved}
        bounds = {k: _bounds(v) for k, v in boxes.items() if v}
        out = []
        for i, pa in enumerate(moved):
            if pa.id not in bounds:
                continue
            others = [(pb, boxes[pb.id], bounds.get(pb.id)) for pb in moved[i + 1:]]
            others += [(pb, self.still_boxes[pb.id], self.still_bounds.get(pb.id)) for pb in self.still]
            for pb, bb, bnd in others:
                if bnd is None or _apart(bounds[pa.id], bnd) or frozenset((pa.id, pb.id)) in self.exempt:
                    continue
                hit = self._hit(pa, pb, boxes[pa.id], bb)
                if hit is not None:
                    out.append((tuple(sorted((pa.id, pb.id))), _ldu(hit)))
        return out
