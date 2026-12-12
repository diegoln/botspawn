"""check_assembly on hand-built assemblies over the synthetic table.

Positions are in half-LDU; `L(n)` converts LDU.
"""

from botspawn.geometry.checks import check_assembly
from botspawn.geometry.pose import Pose, Rx, Ry
from botspawn.geometry.types import (
    Assembly,
    Contact,
    GearMesh,
    InstancePlacement,
    Joint,
    PlacedPart,
)


def L(n: float) -> int:
    return int(n * 2)


def part(pid, ldraw, x=0, y=0, z=0, rot=0):
    return PlacedPart(id=pid, ldraw_id=ldraw, pose=Pose(pos=(L(x), L(y), L(z)), rot=rot))


def codes(found):
    return sorted(f.code for f in found)


def asm(parts, joints=(), gears=(), contacts=(), instances=None):
    instances = instances or {"m": InstancePlacement(module_type="test.m", pose=Pose())}
    return Assembly(
        parts=parts,
        joints=list(joints),
        gear_meshes=list(gears),
        contacts=list(contacts),
        instances=instances,
    )


# ---------------------------------------------------------------- gears
def two_gear_model(distance_ldu: float) -> Assembly:
    """Two 7-hole beams 40 LDU apart in z, two axles through them, a 12t and a
    36t gear between the beams on their centre plane (z = 20 LDU)."""
    parts = [
        part("m/beam_a", "32524", z=0),
        part("m/beam_b", "32524", z=40),
        part("m/axle_1", "32073", x=0, z=20),
        part("m/axle_2", "32073", x=distance_ldu, z=20),
        part("m/gear_12", "32270", x=0, z=20),
        part("m/gear_36", "32498", x=distance_ldu, z=20),
    ]
    hole_2 = int(distance_ldu // 20) + 1
    joints = [
        Joint(a="m/axle_1", a_hole=1, b="m/beam_a", b_hole=1, kind="turn"),
        Joint(a="m/axle_1", a_hole=1, b="m/beam_b", b_hole=1, kind="turn"),
        Joint(a="m/axle_2", a_hole=1, b="m/beam_a", b_hole=hole_2, kind="turn"),
        Joint(a="m/axle_2", a_hole=1, b="m/beam_b", b_hole=hole_2, kind="turn"),
        Joint(a="m/axle_1", a_hole=1, b="m/gear_12", b_hole=1, kind="axle"),
        Joint(a="m/axle_2", a_hole=1, b="m/gear_36", b_hole=1, kind="axle"),
    ]
    return asm(parts, joints, gears=[GearMesh(a="m/gear_12", b="m/gear_36")])


def test_gears_three_studs_apart_mesh(test_table):
    assert check_assembly(two_gear_model(60), test_table) == []


def test_gears_one_and_a_half_studs_apart_fail_naming_both(test_table):
    found = [f for f in check_assembly(two_gear_model(30), test_table) if f.code == "GEOM_GEAR_MESH"]
    assert len(found) == 1
    f = found[0]
    assert set(f.location.parts) == {"m/gear_12", "m/gear_36"}
    assert "need 60 LDU" in f.message and "got 30" in f.message
    assert f.effective_route == "module_author"
    assert f.hint == "Module bug in test.m: fix place()."


def test_gear_centre_planes_must_coincide(test_table):
    a = two_gear_model(60)
    a.parts[5] = part("m/gear_36", "32498", x=60, z=24)
    found = [f for f in check_assembly(a, test_table) if f.code == "GEOM_GEAR_MESH"]
    assert found and "centre planes" in found[0].message


def test_non_parallel_gears_are_an_error(test_table):
    a = two_gear_model(60)
    a.parts[5] = part("m/gear_36", "32498", x=60, z=20, rot=Ry(90).rot)
    found = [f for f in check_assembly(a, test_table) if f.code == "GEOM_GEAR_MESH"]
    assert found and "not parallel" in found[0].message


# ---------------------------------------------------------------- joints
def pinned_beams(pin_z_start: float = -10, with_pin: bool = True) -> Assembly:
    """Two 5-hole beams stacked in z, one pin through hole 2 of each.
    The pin's connector starts at z = pin_z_start LDU and runs 40 LDU up."""
    parts = [part("m/beam_a", "32316", z=0), part("m/beam_b", "32316", z=20)]
    if with_pin:
        parts.append(part("m/pin", "2780", x=20, z=pin_z_start + 20))
    joints = [Joint(a="m/beam_a", a_hole=2, b="m/beam_b", b_hole=2, via="m/pin", kind="pin")]
    return asm(parts, joints)


def test_a_seated_pin_holds_its_joint(test_table):
    assert check_assembly(pinned_beams(), test_table) == []


def test_a_pin_pulled_out_breaks_the_joint_with_location(test_table):
    found = check_assembly(pinned_beams(pin_z_start=20), test_table)
    assert codes(found) == ["GEOM_CONNECTION_MISSING"]
    f = found[0]
    assert "hole 2 of m/beam_a" in f.message
    assert [(h.part, h.number) for h in f.location.holes] == [("m/beam_a", 2), ("m/beam_b", 2)]
    assert f.location.at_ldu == (20.0, 0.0, 0.0)


def test_a_missing_pin_breaks_the_joint(test_table):
    found = check_assembly(pinned_beams(with_pin=False), test_table)
    assert codes(found) == ["GEOM_CONNECTION_MISSING"]
    assert "m/pin is missing" in found[0].message


def test_a_hole_number_that_does_not_exist(test_table):
    a = pinned_beams()
    a.joints[0] = a.joints[0].model_copy(update={"a_hole": 9})
    found = check_assembly(a, test_table)
    assert codes(found) == ["GEOM_CONNECTION_MISSING"]
    assert "no connector 9" in found[0].message


def test_direct_joint_needs_fitting_kinds(test_table):
    # A pin straight into a gear's axle hole: wrong kinds for an axle joint.
    parts = [part("m/pin", "2780", z=-20), part("m/gear", "32270", z=0)]
    found = check_assembly(asm(parts, [Joint(a="m/pin", a_hole=1, b="m/gear", b_hole=1, kind="axle")]), test_table)
    assert codes(found) == ["GEOM_CONNECTION_MISSING"]
    assert "do not fit" in found[0].message


# ---------------------------------------------------------------- collisions
def test_overlapping_beams_in_one_instance(test_table):
    parts = [part("m/beam_a", "32316"), part("m/beam_b", "32316", x=20)]
    found = check_assembly(asm(parts), test_table)
    assert codes(found) == ["GEOM_COLLISION"]
    f = found[0]
    assert f.effective_route == "module_author"
    assert f.hint == "Module bug in test.m: fix place()."
    assert f.location.parts == ["m/beam_a", "m/beam_b"]


def test_touching_faces_are_not_a_collision(test_table):
    parts = [part("m/beam_a", "32316"), part("m/beam_b", "32316", z=20)]
    assert check_assembly(asm(parts), test_table) == []


def test_overlap_within_tolerance_is_not_a_collision(test_table):
    parts = [part("m/beam_a", "32316"), part("m/beam_b", "32316", z=18)]
    assert check_assembly(asm(parts), test_table) == []
    parts = [part("m/beam_a", "32316"), part("m/beam_b", "32316", z=17)]
    assert codes(check_assembly(asm(parts), test_table)) == ["GEOM_COLLISION"]


def test_allowed_contact_is_exempt(test_table):
    parts = [part("m/beam_a", "32316"), part("m/beam_b", "32316", x=20)]
    contact = Contact(a="m/beam_a", b="m/beam_b", reason="test overlap")
    assert check_assembly(asm(parts, contacts=[contact]), test_table) == []


def test_the_two_parts_a_pin_holds_are_still_checked(test_table):
    a = pinned_beams()
    a.parts[1] = part("m/beam_b", "32316", z=10)  # half inside beam_a
    assert "GEOM_COLLISION" in codes(check_assembly(a, test_table))


def test_collision_between_instances_blames_the_child(test_table):
    instances = {
        "base": InstancePlacement(module_type="test.base", pose=Pose(), order=0),
        "arm": InstancePlacement(module_type="test.arm", pose=Pose(), parent="base", socket="top", order=1),
    }
    parts = [part("base/beam", "32316"), part("arm/beam", "32316", z=10)]
    found = check_assembly(asm(parts, instances=instances), test_table)
    assert codes(found) == ["GEOM_COLLISION"]
    f = found[0]
    assert f.module == "arm" and f.effective_route == "designer"
    assert f.hint == "Attach test.arm to another socket than top."
    assert f.location.instances == ["arm", "base"]


# ---------------------------------------------------------------- data
def test_part_without_geometry_data(test_table):
    parts = [part("m/beam", "32316"), part("m/mystery", "99999")]
    found = check_assembly(asm(parts), test_table)
    assert codes(found) == ["GEOM_NO_GEOMETRY_DATA"]
    assert found[0].location.parts == ["m/mystery"]


def test_rotated_beam_holes_follow_the_pose(test_table):
    # Beam_b turned 180° about x still has its hole 2 on the pin's axis.
    a = pinned_beams()
    a.parts[1] = part("m/beam_b", "32316", z=20, rot=Rx(180).rot)
    assert check_assembly(a, test_table) == []
