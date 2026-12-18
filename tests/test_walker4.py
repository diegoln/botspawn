"""Stage 4 of step 2: the walker module, `locomotion.walker4_crank`
(docs/design/02-legs.md, "The walker", "Motor, mount and frame spacing").

The `walker_table` fixture is the committed table with the collected leg
parts; `uncollected_table` drops them."""

from __future__ import annotations

import itertools
import json
import math
from collections import Counter
from pathlib import Path

import pytest

from botspawn.geometry.checks import check_assembly
from botspawn.geometry.pose import FloatFrame, Pose
from botspawn.geometry.table import load_table
from botspawn.geometry.types import (
    Assembly,
    GearMesh,
    InstancePlacement,
    PlacedPart,
    SubModel,
)
from botspawn.model.linkage import DEFAULT_LEG
from botspawn.model.mechanism import leg_angle, pose_moving
from botspawn.modules.library import LIBRARY
from botspawn.modules.locomotion import frame, walker4
from botspawn.modules.locomotion.frame import (
    L_FOOT_ARM,
    SIDE,
    TRANSFER,
    H,
    SideBuilder,
    leg_point,
)
from botspawn.modules.locomotion.links import UnbuildableLeg, leg_parts
from botspawn.modules.placed import _Builder
from botspawn.spec import ModuleInstance, RobotSpec
from botspawn.validators.base import validate

DEFAULTS = {p.name: p.default for p in walker4.WALKER4.info.params}


def _params(**kw) -> dict:
    return {**DEFAULTS, **kw}


def _build(theta: float = 0.0):
    return walker4.build(_params(build_angle_deg=theta))


def _assembly(sub: SubModel) -> Assembly:
    def pre(x: str) -> str:
        return f"w/{x}"

    return Assembly(
        parts=[q.model_copy(update={"id": pre(q.id)}) for q in sub.parts],
        joints=[j.model_copy(update={"a": pre(j.a), "b": pre(j.b), "via": pre(j.via) if j.via else None})
                for j in sub.joints],
        gear_meshes=[GearMesh(a=pre(m.a), b=pre(m.b)) for m in sub.gear_meshes],
        instances={"w": InstancePlacement(module_type=walker4.MODULE_ID, pose=Pose())},
    )


def _errors(sub: SubModel) -> list:
    return check_assembly(_assembly(sub), load_table())


def _det(m) -> float:
    return (
        m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
        - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
        + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
    )


def test_the_walker_passes_every_check_through_a_turn(walker_table):
    bad = {}
    for theta in range(360):
        for e in _errors(_build(theta)[0]):
            bad.setdefault((e.code, e.message), theta)
    assert not bad, bad


def test_the_module_resolves_with_its_placed_parts(walker_table):
    r = LIBRARY[walker4.MODULE_ID].resolve_with_defaults({})
    assert r.placed is not None
    assert r.parts["95658"] == 2
    assert {d.role for d in r.devices} == {"left_drive", "right_drive"}
    assert r.geometry["side_spacing_studs"] == 22
    assert (r.geometry["outer_track_studs"], r.geometry["inner_track_studs"]) == (30, 14)


def test_without_the_collected_parts_place_names_them(uncollected_table):
    r = LIBRARY[walker4.MODULE_ID].resolve_with_defaults({})
    assert r.placed is None and "6632" in r.missing_parts and "collect" in r.not_placed


def test_a_leg_that_does_not_close_at_the_build_angle_is_not_placed(walker_table):
    # rocker 4 with the default pivot cannot reach C at all: not a module bug
    r = LIBRARY[walker4.MODULE_ID].resolve_with_defaults({"rocker_span_studs": 4})
    assert r.placed is None and r.missing_parts == [] and "does not close" in r.not_placed


def test_both_crankshafts_turn_at_minus_three_fifths(walker_table):
    _, frag = _build()
    assert {c.id: c.ratio for c in frag.crankshafts} == {
        "left_crankshaft": pytest.approx(-0.6), "right_crankshaft": pytest.approx(-0.6)}
    assert {c.motor_port_role for c in frag.crankshafts} == {"left_drive", "right_drive"}


def test_the_right_side_runs_half_a_turn_behind(walker_table):
    _, frag = _build(30)
    assert frag.build_angles == {"left_crankshaft": 30, "right_crankshaft": 210}
    assert frag.side_phase_deg == 180


def test_pose_moving_matches_place(walker_table):
    _, start = _build(0)
    for theta in (17, 133, 251):
        sub, frag = _build(theta)
        poses = pose_moving(start, frag.build_angles)
        assert set(poses) == set(sub.mechanism_parts)
        for q in sub.parts:
            if q.id not in poses:
                continue
            got, want = poses[q.id], q.pose
            assert (got.plane, got.part_rot) == (want.plane, want.part_rot), q.id
            assert got.u_studs == pytest.approx(want.u_studs, abs=1e-9), q.id
            assert got.v_studs == pytest.approx(want.v_studs, abs=1e-9), q.id
            assert math.remainder(got.angle_deg - want.angle_deg, 360) == pytest.approx(0, abs=1e-9), q.id


def _foot(frag, leg_id: str, shaft_deg: float) -> tuple[float, float, float]:
    """A foot's position in the module frame (LDU) at its crankshaft's angle."""
    from botspawn.model.linkage import solve

    leg = next(l for l in frag.legs if l.id == leg_id)
    s = solve(leg.linkage, leg_angle(leg, shaft_deg))
    sign = 1 if leg_id.startswith("left") else -1
    return leg_point(leg.plane, s.at("foot"), sign * L_FOOT_ARM)


def test_front_foot_moves_back_while_down_as_theta_decreases(walker_table):
    # Forward walking turns the crank toward smaller theta; through the
    # middle of the stance (theta 320 down to 225) the foot is on its lowest
    # line and moves toward +Z, the module's rear, as the body moves to -Z.
    _, frag = _build()
    stance = range(320, 224, -1)
    feet = [_foot(frag, "left_front", th) for th in stance]
    assert all(f[1] > 99.0 for f in feet)
    zs = [f[2] for f in feet]
    assert all(b > a for a, b in itertools.pairwise(zs))
    assert zs[-1] - zs[0] > 2.5 * 20  # more than 2.5 studs


def test_back_and_right_legs_are_the_left_front_leg_turned_and_moved(walker_table):
    _, frag = _build()
    for th in (0, 37, 90, 200, 311):
        fx, fy, fz = _foot(frag, "left_front", 180 - th)
        assert _foot(frag, "left_back", th) == pytest.approx((-440 - fx, fy, -fz))
        rx, ry, rz = _foot(frag, "right_front", th)
        lx, ly, lz = _foot(frag, "left_front", th)
        assert (rx, ry, rz) == pytest.approx((-lx, ly, lz))
    sub, _ = _build(37)
    for p in sub.parts:
        assert _det(FloatFrame.of(p.pose).rot) == pytest.approx(1.0), p.id


def _box_gap_2d(local: tuple, box, skip: int) -> float:
    d2 = 0.0
    for i in range(3):
        if i == skip:
            continue
        d = max(box.min[i] - local[i], 0.0, local[i] - box.max[i])
        d2 += d * d
    return math.sqrt(d2)


def _back_leg_gap_to(sub: SubModel, uv: tuple[float, float]) -> tuple[float, str]:
    """The smallest in-plane distance (studs) from the line through the left
    side's leg point uv, along the leg z, to a moving left back-leg part."""
    t = load_table()
    axis = SIDE.rotate((0, 0, 1))
    world = [c * H for c in leg_point(Pose(pos=(-440, 0, 0)) @ SIDE, uv, 0)]
    best = (math.inf, "")
    for part in sub.parts:
        if not part.id.startswith("left_back_") or part.id.startswith("left_back_pivot"):
            continue
        inv = FloatFrame.of(part.pose).inverse()
        local_axis = inv.rotate(axis)
        skip = max(range(3), key=lambda i: abs(local_axis[i]))
        local = inv.apply(world)
        for box in t.parts[part.ldraw_id].boxes:
            g = _box_gap_2d(local, box, skip) / (20 * H)
            best = min(best, (g, part.id))
    return best


def test_transfer_axle_clears_the_back_leg(walker_table):
    # Open Question 1: the transfer axle's outline is 0.3 stud about its line.
    gap = min(_back_leg_gap_to(_build(th)[0], TRANSFER)[0] for th in range(0, 360, 2))
    assert gap > 0.3 + 0.15


def _moved(sub: SubModel, pid: str, du: float) -> list:
    parts = []
    for p in sub.parts:
        if p.id == pid:
            p = PlacedPart(**{**p.model_dump(), "pose": p.pose.model_copy(update={"u_studs": p.pose.u_studs + du})})
        parts.append(p)
    return _errors(sub.model_copy(update={"parts": parts}))


def test_a_misplaced_rocker_loses_its_joints(walker_table):
    codes = {e.code for e in _moved(_build(120)[0], "right_back_rocker", 1.0)}
    assert "GEOM_CONNECTION_MISSING" in codes


def test_an_axle_in_the_legs_path_collides(walker_table):
    # The transfer axle one stud lower, at (0, 3), is in the back crank's
    # sweep at some angle.
    hits = set()
    for th in range(0, 360, 10):
        sub, _ = _build(th)
        parts = []
        for p in sub.parts:
            if p.id == "left_transfer_axle":
                down = SIDE.rotate((0, -40, 0))
                p = p.model_copy(update={"pose": Pose(pos=tuple(a + b for a, b in zip(p.pose.pos, down)), rot=p.pose.rot)})
            parts.append(p)
        for e in _errors(sub.model_copy(update={"parts": parts})):
            if e.code == "GEOM_COLLISION" and "transfer_axle" in e.message:
                hits.add(e.message)
    assert any("back_" in m for m in hits), hits


def test_motor_output_is_on_the_transfer_axle(walker_table):
    sub, _ = _build()
    kinds = {(j.a, j.b): j.kind for j in sub.joints}
    for side in ("left", "right"):
        assert kinds[(f"{side}_transfer_axle", f"{side}_motor")] == "axle"
        assert kinds[(f"{side}_transfer_axle", f"{side}_mount_out")] == "turn"


def _x_range(sub: SubModel, pid: str) -> tuple[float, float]:
    """A part's extent along the module's X (LDU), from its boxes' corners."""
    t = load_table()
    part = next(p for p in sub.parts if p.id == pid)
    frame = FloatFrame.of(part.pose)
    xs = [frame.apply((bx, by, bz))[0] / H
          for box in t.parts[part.ldraw_id].boxes
          for bx in (box.min[0], box.max[0]) for by in (box.min[1], box.max[1])
          for bz in (box.min[2], box.max[2])]
    return min(xs), max(xs)


def test_only_the_centre_beam_and_its_pins_cross_the_middle(walker_table):
    # The centre beam fills -10 to 10 LDU; each side keeps to its half.
    for th in (0, 90, 180, 270):
        sub, _ = _build(th)
        for part in sub.parts:
            lo, hi = _x_range(sub, part.id)
            if part.id == "centre_beam":
                assert (lo, hi) == pytest.approx((-10, 10), abs=1)
            elif part.id == "brick":
                assert (lo, hi) == pytest.approx((-90, 90), abs=1)
            elif part.id.startswith("pin_centre_"):
                assert (lo, hi) == pytest.approx((-30, 30), abs=1)
            elif part.id.startswith("left_"):
                assert hi <= -10 + 0.5, part.id
            else:
                assert part.id.startswith("right_") and lo >= 10 - 0.5, part.id


def test_a_narrower_frame_collides(walker_table):
    # At W = 20 the two inner mount beams take the same layer.
    t = load_table()
    b = _Builder(t)
    for name, sign in walker4.SIDES:
        side = SideBuilder(b, t, name, sign, w_studs=20)
        side.frame()
        side.drive()
        side.motor()
    sub = SubModel(parts=b.parts, joints=b.joints)
    assert "GEOM_COLLISION" in {e.code for e in _errors(sub)}


def _box(sub: SubModel, pid: str) -> tuple[tuple, tuple]:
    """A placed part's world bounds (LDU)."""
    part = next(q for q in sub.parts if q.id == pid)
    corners = [FloatFrame.of(part.pose).apply(c) for b in load_table().parts[part.ldraw_id].boxes
               for c in itertools.product(*zip(b.min, b.max))]
    return (tuple(min(c[i] for c in corners) / H for i in range(3)),
            tuple(max(c[i] for c in corners) / H for i in range(3)))


def _joined(sub: SubModel, a: str, b: str) -> int:
    return sum({j.a, j.b} == {a, b} for j in sub.joints)


def test_the_brick_sits_on_both_rails_above_the_motors(walker_table):
    sub, _ = _build()
    bottom = _box(sub, "brick")[1][1]  # LDraw -Y is up: the brick's largest Y
    for side in ("left", "right"):
        assert _joined(sub, f"{side}_rail", "brick") >= 4
        assert bottom <= _box(sub, f"{side}_motor")[0][1]


def test_the_brick_mount_is_a_triangle_on_the_riser(walker_table):
    sub, _ = _build()
    for side in ("left", "right"):
        def n(a: str, b: str, side=side) -> int:
            return _joined(sub, f"{side}_{a}", f"{side}_{b}")

        assert n("strut", "riser") == 3 and n("brace", "riser") == 1
        assert n("top_tie", "strut") == 1 and n("top_tie", "brace") == 1 and n("top_tie", "rail") == 2


def test_the_centre_of_mass_estimate_is_near_its_target(walker_table):
    m = _build()[0].measured
    assert m["brick_x_studs"] in frame.BRICK_X_CHOICES
    assert m["com_x_studs"] == pytest.approx(frame.COM_X_TARGET_STUDS, abs=0.5)
    assert 6 < m["com_up_studs"] < 12


def test_a_lighter_brick_moves_back(walker_table, monkeypatch):
    # The motors sit ahead of the crankshafts, so a lighter brick must go
    # further back to keep the estimate near its target.
    monkeypatch.setattr(walker4, "BRICK_MASS_G", 100.0)
    walker4._cache.clear()
    try:
        assert _build()[0].measured["brick_x_studs"] == min(frame.BRICK_X_CHOICES)
    finally:
        walker4._cache.clear()


def test_the_walker_fits_the_kit(walker_table):
    use = Counter(p.ldraw_id for p in _build()[0].parts)
    path = Path(__file__).parents[1] / "data" / "inventories" / "45544-45560.json"
    kit = {line["ldraw_id"]: line["qty"] for line in json.loads(path.read_text())["lines"]}
    over = {k: (n, kit.get(k, 0)) for k, n in use.items() if n > kit.get(k, 0)}
    assert not over, over


def test_leg_parts_follow_the_template():
    lp = leg_parts(DEFAULT_LEG)
    assert (lp.crank, lp.coupler, lp.foot_arm, lp.rocker) == ("6632", "32524", "32140", "32525")
    assert lp.coupler_holes == (2, 6) and lp.foot_arm_short == 4
    longer = leg_parts(DEFAULT_LEG.with_field("coupler_span", 6))
    assert longer.coupler == "40490" and longer.coupler_holes == (2, 8)
    l35 = leg_parts(DEFAULT_LEG.with_field("foot_across", 4).with_field("foot_along", 6))
    assert (l35.foot_arm, l35.foot_arm_holes, l35.foot_arm_short) == ("32526", (5, 1), 7)


@pytest.mark.parametrize("field,value", [("crank_span", 3), ("foot_across", 5), ("rocker_span", 15)])
def test_an_unbuildable_leg_names_its_field(field, value):
    with pytest.raises(UnbuildableLeg) as e:
        leg_parts(DEFAULT_LEG.with_field(field, value))
    assert e.value.field == field


def test_the_ir_sensor_attaches_to_the_front_socket(walker_table):
    spec = RobotSpec(
        name="t",
        task="walk forward and stop before a wall",
        kit="45544-45560",
        modules=[
            ModuleInstance(id="walker", module=walker4.MODULE_ID,
                           ports={"left_drive": "B", "right_drive": "C"}),
            ModuleInstance(id="eye", module="sensor.ir_front", attach_to="walker.front", ports={"distance": "S4"}),
        ],
    )
    rs = validate(spec)
    assert [e for e in rs.errors if e.code.startswith("GEOM_")] == []
    assert ("check_geometry", "ran") in [(c.name, c.status) for c in rs.checks_run]
    eye = [p for p in rs.assembly.parts if p.id.startswith("eye/")]
    assert eye and all(_x(rs.assembly, p) > 0 for p in eye)  # on the right, in front of the brick


def _x(asm: Assembly, part: PlacedPart) -> float:
    return FloatFrame.of(part.pose).apply((0, 0, 0))[0]
