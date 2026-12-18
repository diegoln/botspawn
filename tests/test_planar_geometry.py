"""Step 2, stage 1: PlanarPose, FloatFrame, oriented boxes, and the checks
and writer on planar parts (docs/design/02-legs.md, "Angled parts")."""

from __future__ import annotations

import math

import pytest

from botspawn.geometry.checks import check_assembly
from botspawn.geometry.mpd import write_mpd
from botspawn.geometry.obb import OVERLAP_TOL_LDU, overlap
from botspawn.geometry.pose import (
    FloatFrame,
    PlanarPose,
    Pose,
    Rx,
    Ry,
    Rz,
    parallel,
    rotation_from_axes,
)
from botspawn.geometry.table import load_table
from botspawn.geometry.types import (
    Assembly,
    Box,
    InstancePlacement,
    Joint,
    PlacedPart,
    SubModel,
)

# A beam lies along its own z with its holes along its own y; laid in a leg
# plane its length runs along the plane's x and its holes along the plane's z.
BEAM_IN_PLANE = rotation_from_axes((0, 1, 0), (1, 0, 0))


def _close(a, b, tol=1e-9):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def _close_m(a, b, tol=1e-9):
    return all(_close(ra, rb, tol) for ra, rb in zip(a, b))


# --------------------------------------------------------------------------
# Frames
# --------------------------------------------------------------------------
def test_planar_pose_at_right_angles_equals_the_exact_pose():
    plane = Pose(pos=(10, -20, 90), rot=Ry(90).rot)
    pp = PlanarPose(plane=plane, u_studs=2, v_studs=-1, angle_deg=90, part_rot=Rx(90).rot)
    exact = plane @ Pose(pos=(80, -40, 0)) @ Rz(90) @ Rx(90)
    assert _close(pp.pos, exact.pos)
    assert _close_m(pp.matrix, exact.matrix)
    q = (3, -7, 11)
    assert _close(pp.apply(q), exact.apply(q))


def test_world_formula():
    pp = PlanarPose(plane=Pose(), u_studs=1.5, v_studs=0.25, angle_deg=30)
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    q = (10.0, 4.0, 2.0)
    want = (c * 10 - s * 4 + 60, s * 10 + c * 4 + 10, 2.0)  # half-LDU: 1 stud = 40
    assert _close(pp.apply(q), want)


def test_composition_rules():
    plane = Pose(pos=(0, 0, 90), rot=Ry(180).rot)
    pp = PlanarPose(plane=plane, u_studs=1, v_studs=2, angle_deg=37)
    module = Pose(pos=(40, 0, -80), rot=Ry(90).rot)
    moved = module @ pp
    assert isinstance(moved, PlanarPose)
    assert moved.plane == module @ plane
    assert _close(moved.apply((1, 2, 3)), module.apply(pp.apply((1, 2, 3))))
    conn = Pose(pos=(0, 0, 40), rot=Rx(90).rot)
    f = pp @ conn
    assert isinstance(f, FloatFrame)
    assert _close(f.apply((5, 6, 7)), pp.apply(conn.apply((5, 6, 7))))
    with pytest.raises(TypeError):
        pp @ pp


def test_float_frame_inverse():
    pp = PlanarPose(plane=Pose(pos=(4, 8, 12), rot=Rx(90).rot), u_studs=-2, v_studs=3, angle_deg=-71)
    f = pp.frame
    back = f.inverse() @ f
    assert _close(back.pos, (0, 0, 0), 1e-9)
    assert _close_m(back.rot, ((1, 0, 0), (0, 1, 0), (0, 0, 1)), 1e-12)
    # Determinant +1: never a mirror.
    m = f.rot
    det = (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
           - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
           + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
    assert det == pytest.approx(1.0)


def test_parallel_tolerance():
    assert parallel((1, 0, 0), (-1, 0, 0))
    assert not parallel((1, 0, 0), (0, 1, 0))
    a = math.radians(0.01)
    assert parallel((1.0, 0.0, 0.0), (math.cos(a), math.sin(a), 0.0))
    a = math.radians(1)
    assert not parallel((1.0, 0.0, 0.0), (math.cos(a), math.sin(a), 0.0))


# --------------------------------------------------------------------------
# Oriented boxes
# --------------------------------------------------------------------------
BOX = Box(min=(-20, -20, -20), max=(20, 20, 20))  # 20 LDU cube


def test_overlap_of_axis_aligned_boxes_is_the_smaller_overlap():
    a = Pose()
    b = Pose(pos=(30, 0, 0))
    assert overlap(BOX, a, BOX, b) == pytest.approx(5.0)  # 10 half-LDU


def test_faces_that_touch_do_not_collide():
    a = FloatFrame.of(Pose())
    b = PlanarPose(plane=Pose(), u_studs=1, v_studs=0, angle_deg=0)  # 20 LDU away
    assert overlap(BOX, a, BOX, b) <= OVERLAP_TOL_LDU


def test_turned_box_separated_by_an_edge_axis():
    # A cube turned 45 degrees about z, its corner 2 LDU short of the other's face.
    reach = 10 * math.sqrt(2)  # LDU from centre to corner
    u = (10 + reach + 2) / 20
    b = PlanarPose(plane=Pose(), u_studs=u, v_studs=0, angle_deg=45)
    assert overlap(BOX, Pose(), BOX, b) == 0.0
    b2 = PlanarPose(plane=Pose(), u_studs=(10 + reach - 2) / 20, v_studs=0, angle_deg=45)
    assert overlap(BOX, Pose(), BOX, b2) == pytest.approx(2.0, abs=1e-6)


# --------------------------------------------------------------------------
# SubModel rule
# --------------------------------------------------------------------------
def test_planar_parts_must_be_mechanism_parts():
    pp = PlanarPose(plane=Pose(), u_studs=0, v_studs=0, angle_deg=10, part_rot=BEAM_IN_PLANE)
    part = PlacedPart(id="coupler", ldraw_id="32524", pose=pp)
    with pytest.raises(ValueError, match="not mechanism parts"):
        SubModel(parts=[part])
    SubModel(parts=[part], mechanism_parts=["coupler"])
    with pytest.raises(ValueError, match="not placed"):
        SubModel(parts=[part], mechanism_parts=["coupler", "ghost"])


# --------------------------------------------------------------------------
# Checks and writer on planar parts (real table records)
# --------------------------------------------------------------------------
def _assembly(parts, joints=()):
    return Assembly(
        parts=parts,
        joints=list(joints),
        instances={"m": InstancePlacement(module_type="test.m", pose=Pose())},
    )


def _beam_at(pid, angle, u=0.0, v=0.0, layer_ldu=0):
    # Holes along the plane's z; layer_ldu moves the beam along that z.
    plane = Pose(pos=(0, 0, 2 * layer_ldu))
    return PlacedPart(
        id=pid, ldraw_id="32524",
        pose=PlanarPose(plane=plane, u_studs=u, v_studs=v, angle_deg=angle, part_rot=BEAM_IN_PLANE),
    )


def _hole_world(part, n):
    table = load_table()
    return part.pose.apply(table.parts[part.ldraw_id].connector(n).pos)


def test_beam_in_plane_holes_run_along_the_plane():
    b = _beam_at("m/a", 0)
    # 32524 holes run -3..3 studs along the beam; laid in the plane they lie on the plane's x.
    xs = sorted(round(_hole_world(b, n)[0]) for n in range(1, 8))
    assert xs == [-120, -80, -40, 0, 40, 80, 120]
    assert all(abs(_hole_world(b, n)[2]) < 1e-9 for n in range(1, 8))


def test_pin_through_two_turned_beams_is_held_and_offset_pin_is_not():
    table = load_table()
    # Two beams in adjacent layers crossing at their middle holes (hole 4).
    a = _beam_at("m/a", 30, layer_ldu=0)
    b = _beam_at("m/b", -50, layer_ldu=20)
    pin = PlacedPart(id="m/pin", ldraw_id="2780", pose=Pose(pos=(0, 0, 20), rot=Ry(90).rot))
    asm = _assembly([a, b, pin], [Joint(a="m/a", a_hole=4, b="m/b", b_hole=4, via="m/pin", kind="pin")])
    assert not [e for e in check_assembly(asm, table) if e.code == "GEOM_CONNECTION_MISSING"]
    # Hole 5 of beam a is a stud away from the pin: not held.
    asm = _assembly([a, b, pin], [Joint(a="m/a", a_hole=5, b="m/b", b_hole=4, via="m/pin", kind="pin")])
    assert [e for e in check_assembly(asm, table) if e.code == "GEOM_CONNECTION_MISSING"]


def test_turned_beams_collide_in_one_layer_but_not_in_adjacent_layers():
    table = load_table()
    a = _beam_at("m/a", 30)
    same = _beam_at("m/b", -40)
    asm = _assembly([a, same])
    hits = [e for e in check_assembly(asm, table) if e.code == "GEOM_COLLISION"]
    assert len(hits) == 1 and hits[0].location.at_ldu is not None
    beside = _beam_at("m/b", -40, layer_ldu=20)  # faces touch, 20 LDU apart
    asm = _assembly([a, beside])
    assert not [e for e in check_assembly(asm, table) if e.code == "GEOM_COLLISION"]


def test_planar_beam_against_a_plain_beam():
    table = load_table()
    turned = _beam_at("m/a", 90)  # along the plane's y now
    plain = PlacedPart(id="m/b", ldraw_id="32524", pose=Pose(rot=BEAM_IN_PLANE))  # along x
    hits = [e for e in check_assembly(_assembly([turned, plain]), table) if e.code == "GEOM_COLLISION"]
    assert len(hits) == 1
    far = PlacedPart(id="m/b", ldraw_id="32524", pose=Pose(pos=(0, 0, 40), rot=BEAM_IN_PLANE))
    assert not [e for e in check_assembly(_assembly([turned, far]), table) if e.code == "GEOM_COLLISION"]


def test_mpd_writes_float_matrices_for_planar_parts_only():
    a = _beam_at("m/a", 30, u=1, v=0.5)
    plain = PlacedPart(id="m/b", ldraw_id="2780", pose=Pose(pos=(40, 0, 0)))
    text = write_mpd(_assembly([a, plain]), {})
    lines = [ln for ln in text.splitlines() if ln.startswith("1 ") and ln.endswith(".dat")]
    beam_line = next(ln for ln in lines if ln.endswith("32524.dat"))
    pin_line = next(ln for ln in lines if ln.endswith("2780.dat"))
    assert pin_line == "1 71 20 0 0 1 0 0 0 1 0 0 0 1 2780.dat"
    nums = [float(x) for x in beam_line.split()[2:14]]
    m = a.pose.matrix
    assert nums[:3] == pytest.approx([20.0, 10.0, 0.0])
    assert nums[3:] == pytest.approx([m[r][c] for r in range(3) for c in range(3)], abs=1e-6)
    assert "0.866025" in beam_line
