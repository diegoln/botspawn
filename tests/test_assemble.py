"""assemble() and check_geometry() with synthetic placed modules.

test.base: one 7-hole beam; socket `top` on the +Z face of holes 1 and 2.
test.arm: one 5-hole beam with two pins in holes 1 and 2 sticking out of its
-Z face, which is the mount.
"""

from __future__ import annotations

import pytest

from botspawn.core.findings import HoleRef
from botspawn.geometry.pose import Pose, Rx
from botspawn.geometry.seat import seat
from botspawn.geometry.table import load_table, use_table
from botspawn.geometry.types import (
    Joint,
    MountFrame,
    PlacedPart,
    SocketFrame,
    SubModel,
)
from botspawn.modules import library
from botspawn.modules.base import Module, ModuleInfo, ResolvedModule, Socket
from botspawn.spec import ModuleInstance, RobotSpec
from botspawn.validators.base import validate
from botspawn.validators.geometry import assemble


def L(n: float) -> int:
    return int(n * 2)


def _base_place(sockets: dict[str, SocketFrame], extra_parts=()):
    def place(params):
        return SubModel(
            parts=[PlacedPart(id="beam", ldraw_id="32524", pose=Pose()), *extra_parts],
            sockets=list(sockets.values()),
        )

    return place


TOP = SocketFrame(
    name="top",
    pose=Pose(pos=(0, 0, L(10))),
    holes=[HoleRef(part="beam", number=1), HoleRef(part="beam", number=2)],
)
# A socket whose frame points into the base's own beam (a module author bug
# the designer can still avoid by choosing `top`).
INWARD = SocketFrame(
    name="side",
    pose=Pose(pos=(L(60), 0, L(10)), rot=Rx(180).rot),
    holes=[HoleRef(part="beam", number=4), HoleRef(part="beam", number=5)],
)


def _arm_place(n_pins: int = 2):
    def place(params):
        t = load_table()
        parts = [PlacedPart(id="beam", ldraw_id="32316", pose=Pose())]
        joints = []
        for i in range(n_pins):
            # Pin connector starts 10 LDU inside the +Z face and runs out of the -Z face.
            at = Pose(pos=(L(20 * i), 0, L(10)), rot=Rx(180).rot)
            parts.append(PlacedPart(id=f"pin{i + 1}", ldraw_id="2780", pose=seat(t, "2780", 1, at)))
            joints.append(Joint(a=f"pin{i + 1}", a_hole=1, b="beam", b_hole=i + 1, kind="pin"))
        return SubModel(
            parts=parts,
            joints=joints,
            mount=MountFrame(
                pose=Pose(pos=(0, 0, L(-10)), rot=Rx(180).rot),
                holes=[HoleRef(part=f"pin{i + 1}", number=1) for i in range(n_pins)],
            ),
        )

    return place


def _module(mid, place, sockets=(), mounts_on=None):
    def resolve(params):
        return ResolvedModule(module_id=mid, parts={}, sockets=list(sockets), mounts_on=mounts_on)

    return Module(
        info=ModuleInfo(id=mid, summary="test", params=[], mounts_on=mounts_on),
        resolve=resolve,
        place=place,
    )


@pytest.fixture
def modules(monkeypatch, test_table):
    def add(mid, place, sockets=(), mounts_on=None):
        monkeypatch.setitem(library.LIBRARY, mid, _module(mid, place, sockets, mounts_on))

    add(
        "test.base",
        _base_place({"top": TOP, "side": INWARD}),
        sockets=[Socket(name="top", kind="beam_face"), Socket(name="side", kind="beam_face")],
    )
    add("test.arm", _arm_place(), mounts_on="beam_face")
    return add


def _spec(*modules: tuple[str, str, str | None]) -> RobotSpec:
    return RobotSpec(
        name="t",
        task="test",
        modules=[ModuleInstance(id=i, module=m, attach_to=a) for i, m, a in modules],
    )


def geom(rs):
    return [e for e in rs.errors if e.code.startswith("GEOM_") or e.code == "DESIGN_CHECK_FAILED"]


def test_arm_on_top_assembles_cleanly(modules):
    rs = validate(_spec(("base", "test.base", None), ("arm", "test.arm", "base.top")))
    assert geom(rs) == []
    assert {"name": "check_geometry", "status": "ran"} in [c.model_dump() for c in rs.checks_run]
    asm = rs.assembly
    assert asm.instances["arm"].pose.pos == (0, 0, L(20))  # the arm sits on the base's +Z face
    assert asm.instances["arm"].pose.rot == Pose().rot
    ids = {p.id for p in asm.parts}
    assert {"base/beam", "arm/beam", "arm/pin1", "arm/pin2"} <= ids
    mount_joints = [j for j in asm.joints if j.b.startswith("base/")]
    assert [(j.a, j.b, j.b_hole) for j in mount_joints] == [
        ("arm/pin1", "base/beam", 1),
        ("arm/pin2", "base/beam", 2),
    ]


def test_spec_order_does_not_matter(modules):
    rs = validate(_spec(("arm", "test.arm", "base.top"), ("base", "test.base", None)))
    assert geom(rs) == []
    assert rs.assembly.instances["arm"].pose.pos == (0, 0, L(20))


def test_resolved_parts_come_from_the_placed_list(modules):
    rs = validate(_spec(("base", "test.base", None), ("arm", "test.arm", "base.top")))
    assert rs.resolved["arm"].parts == {"32316": 1, "2780": 2}
    assert rs.resolved["arm"].placed is not None


def test_socket_into_the_parent_collides_and_blames_the_child(modules):
    rs = validate(_spec(("base", "test.base", None), ("arm", "test.arm", "base.side")))
    coll = [e for e in rs.errors if e.code == "GEOM_COLLISION"]
    assert coll
    assert all(e.module == "arm" and e.effective_route == "designer" for e in coll)
    assert coll[0].hint == "Attach test.arm to another socket than side."


def test_mount_with_more_holes_than_the_socket(modules):
    modules("test.arm3", _arm_place(3), mounts_on="beam_face")
    rs = validate(_spec(("base", "test.base", None), ("arm", "test.arm3", "base.top")))
    missing = [e for e in rs.errors if e.code == "GEOM_CONNECTION_MISSING"]
    assert missing and "3 holes" in missing[0].message
    assert missing[0].effective_route == "module_author"


def test_unplaced_modules_get_warnings(modules):
    modules("test.noplace", None, sockets=[Socket(name="top", kind="beam_face")], mounts_on="beam_face")
    rs = validate(
        _spec(
            ("base", "test.base", None),
            ("mid", "test.noplace", "base.top"),
            ("arm", "test.arm", "mid.top"),
        )
    )
    warns = {e.module: e for e in rs.errors if e.code == "GEOM_NOT_PLACED"}
    assert set(warns) == {"mid", "arm"}
    assert all(w.severity == "warning" and w.effective_route == "module_author" for w in warns.values())
    assert "has no place()" in warns["mid"].message
    assert "because mid is not placed" in warns["arm"].message
    assert warns["arm"].hint == "Module bug in test.noplace: fix place()."
    assert set(rs.assembly.unplaced) == {"mid", "arm"}


def test_place_that_raises_is_a_module_bug_and_skips_geometry(modules):
    def boom(params):
        raise RuntimeError("bad pin")

    modules("test.boom", boom, mounts_on="beam_face")
    rs = validate(_spec(("base", "test.base", None), ("arm", "test.boom", "base.top")))
    dcf = [e for e in rs.errors if e.code == "DESIGN_CHECK_FAILED"]
    assert len(dcf) == 1 and "bad pin" in dcf[0].message
    assert dcf[0].hint == "Module bug in test.boom: fix place()."
    assert "arm" in rs.resolved  # the other checks still see the module
    assert {"name": "check_geometry", "status": "skipped"} in [c.model_dump() for c in rs.checks_run]


def test_socket_names_must_match_the_module(modules):
    modules("test.badbase", _base_place({"top": TOP}), sockets=[Socket(name="front", kind="beam_face")])
    rs = validate(_spec(("base", "test.badbase", None)))
    dcf = [e for e in rs.errors if e.code == "DESIGN_CHECK_FAILED"]
    assert dcf and "socket frames ['top'] but sockets ['front']" in dcf[0].message


def test_mount_frame_needed_exactly_when_mounting(modules):
    modules("test.nomount", _base_place({}), mounts_on="beam_face")
    rs = validate(_spec(("base", "test.base", None), ("arm", "test.nomount", "base.top")))
    assert any("mount frame" in e.message for e in rs.errors if e.code == "DESIGN_CHECK_FAILED")


def test_collision_inside_one_module(modules):
    extra = [PlacedPart(id="beam2", ldraw_id="32316", pose=Pose(pos=(L(20), 0, 0)))]
    modules(
        "test.messy",
        _base_place({"top": TOP}, extra),
        sockets=[Socket(name="top", kind="beam_face")],
    )
    rs = validate(_spec(("base", "test.messy", None)))
    coll = [e for e in rs.errors if e.code == "GEOM_COLLISION"]
    assert len(coll) == 1
    assert coll[0].effective_route == "module_author"
    assert coll[0].hint == "Module bug in test.messy: fix place()."


def test_unplaced_library_loads_no_table(tmp_path):
    """Today's modules have no place(): geometry warns and never reads the table."""
    use_table(tmp_path / "missing.json")
    try:
        rs = validate(
            _spec(("drive", "drivebase.2wd", None)),
        )
    finally:
        use_table(None)
    assert [e.code for e in rs.errors if e.code.startswith("GEOM_")] == ["GEOM_NOT_PLACED"]
    assert rs.assembly is not None and rs.assembly.unplaced == ["drive"]


def test_assemble_without_validate(modules):
    from botspawn.validators.base import resolve_spec

    rs = resolve_spec(_spec(("base", "test.base", None), ("arm", "test.arm", "base.top")))
    a = assemble(rs)
    assert set(a.instances) == {"base", "arm"} and a.unplaced == []
