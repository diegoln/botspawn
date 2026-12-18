from botspawn.geometry.units import gear_center_distance_ldu
from botspawn.modules import library
from botspawn.modules.base import GearPair, Module, ModuleInfo, ResolvedModule
from botspawn.spec import ModuleInstance, Port, RobotSpec
from botspawn.validators.base import DEFAULT_VALIDATORS, hard_errors, validate


def codes(rs):
    return sorted(e.code for e in hard_errors(rs))


def line_follower(**drive_params):
    return RobotSpec(
        name="liner",
        task="follow a black line",
        modules=[
            ModuleInstance(
                id="drive",
                module="drivebase.2wd",
                params=drive_params,
                ports={"left_motor": Port.B, "right_motor": Port.C},
            ),
            ModuleInstance(
                id="eye",
                module="sensor.color_down",
                attach_to="drive.front",
                ports={"color": Port.S3},
            ),
        ],
    )


def test_clean_line_follower_passes():
    rs = validate(line_follower())
    assert codes(rs) == []


def test_port_conflict_and_wrong_kind():
    spec = line_follower()
    spec.modules[0].ports["right_motor"] = Port.B  # same as left
    assert "PORT_CONFLICT" in codes(validate(spec))
    spec = line_follower()
    spec.modules[1].ports = {"color": Port.A}  # sensor on a motor port
    assert "PORT_WRONG_KIND" in codes(validate(spec))


def test_missing_port():
    spec = line_follower()
    spec.modules[1].ports = {}
    assert codes(validate(spec)) == ["PORT_MISSING"]


def test_gear_center_distance_rule():
    assert gear_center_distance_ldu(12, 36) == 60  # 3 studs
    assert gear_center_distance_ldu(8, 24) == 40


def _fake_gear_module(monkeypatch, driver: str, driven: str, distance: float) -> None:
    def resolve(p):
        return ResolvedModule(
            module_id="test.gears",
            parts={},
            mounts_on="front_mount",
            gear_pairs=[GearPair(driver_ldraw=driver, driven_ldraw=driven,
                                 center_distance_studs=distance)],
        )

    mod = Module(
        info=ModuleInfo(id="test.gears", summary="test", params=[], mounts_on="front_mount"),
        resolve=resolve,
    )
    monkeypatch.setitem(library.LIBRARY, "test.gears", mod)


def gear_spec():
    spec = line_follower()
    spec.modules[1] = ModuleInstance(id="g", module="test.gears", attach_to="drive.front")
    return spec


def test_wrong_gear_distance_is_a_module_bug(monkeypatch):
    _fake_gear_module(monkeypatch, library.G12, library.G36, 1.5)  # the old /32 number
    [e] = [e for e in validate(gear_spec()).errors if e.code == "GEAR_MESH_DISTANCE"]
    assert e.effective_route == "module_author"
    assert e.hint == "Module bug in test.gears: fix the gear distance."
    assert "need 3 studs" in e.message


def test_right_gear_distance_passes(monkeypatch):
    _fake_gear_module(monkeypatch, library.G12, library.G36, 3.0)
    assert not [e for e in validate(gear_spec()).errors if e.code.startswith("GEAR_")]


def test_unbuildable_gear_distance_hint(monkeypatch):
    _fake_gear_module(monkeypatch, library.G8, library.G12, 1.25)  # right, but off-grid
    [e] = [e for e in validate(gear_spec()).errors if e.code == "GEAR_DISTANCE_UNBUILDABLE"]
    assert e.effective_route == "designer"
    assert e.hint == "Choose a ratio whose tooth sum is a multiple of 16 (whole studs apart)."


def test_library_gear_modules_compute_their_distance():
    spec = line_follower()
    spec.task = "pick up a cube"
    for ratio in ["12:20", "12:36", "20:36"]:
        spec.modules[1] = ModuleInstance(
            id="claw", module="arm.gripper", params={"gear_ratio": ratio},
            attach_to="drive.front", ports={"gripper_motor": Port.A},
        )
        assert codes(validate(spec)) == []


def test_axle_track_mm_is_renamed():
    rs = validate(line_follower(axle_track_mm=120))
    [e] = [e for e in rs.errors if e.code == "BAD_PARAMS"]
    assert e.hint == "Use axle_track_studs instead of axle_track_mm."


def test_removed_drive_params_are_named():
    rs = validate(line_follower(gear_ratio="12:36"))
    [e] = [e for e in rs.errors if e.code == "BAD_PARAMS"]
    assert e.hint == "Remove gear_ratio; this module no longer takes it."


def test_axle_track_studs_sets_measured_track():
    rs = validate(line_follower(axle_track_studs=14))
    assert codes(rs) == []
    assert rs.resolved["drive"].geometry["axle_track_mm"] == 14 * 8


def test_attach_errors():
    spec = line_follower()
    spec.modules[1].attach_to = None
    assert "ATTACH_MISSING" in codes(validate(spec))
    spec.modules[1].attach_to = "drive.nowhere"
    assert "ATTACH_UNKNOWN_SOCKET" in codes(validate(spec))
    spec.modules[1].attach_to = "drive.top"  # beam_face, needs front_mount
    assert "ATTACH_KIND_MISMATCH" in codes(validate(spec))


def test_unknown_module_is_an_error_not_a_crash():
    spec = line_follower()
    spec.modules.append(ModuleInstance(id="x", module="jetpack.v1"))
    assert "UNKNOWN_MODULE" in codes(validate(spec))


def test_inventory_short_when_two_drive_bases():
    spec = line_follower()
    spec.modules.append(
        ModuleInstance(
            id="drive2",
            module="drivebase.2wd",
            ports={"left_motor": Port.A, "right_motor": Port.D},
        )
    )
    rs = validate(spec)
    c = codes(rs)
    assert "INVENTORY_SHORT" in c  # only 2 large motors / 1 brick in the kit
    assert "ROOT_COUNT" in c
    short = [e for e in rs.errors if e.code == "INVENTORY_SHORT"]
    assert all(e.location.instances == ["drive", "drive2"] for e in short)
    assert len({e.hint for e in short}) == 1  # one hint, so Lessons can count it


def test_task_coverage_asks_for_gripper():
    spec = line_follower()
    spec.task = "pick up a cube and bring it back"
    assert "TASK_NEEDS_MANIPULATOR" in codes(validate(spec))


def test_lift_torque_check():
    spec = line_follower()
    spec.task = "lift things"
    spec.modules[1] = ModuleInstance(
        id="arm",
        module="arm.lift",
        params={"arm_length_holes": 13, "gear_ratio": "1:1", "payload_g": 600},
        attach_to="drive.front",
        ports={"lift_motor": Port.A},
    )
    c = codes(validate(spec))
    assert "TORQUE_INSUFFICIENT" in c


def test_socket_crowded_on_a_beam_face():
    spec = line_follower()
    for i, port in [(1, Port.S1), (2, Port.S2)]:
        spec.modules.append(
            ModuleInstance(id=f"ir{i}", module="sensor.ir_front", attach_to="drive.top",
                           ports={"distance": port})
        )
    rs = validate(spec)
    [e] = [e for e in rs.errors if e.code == "SOCKET_CROWDED"]
    assert e.effective_route == "designer"
    assert e.hint == "Move a module from socket top to another socket or drop it."
    assert e.location.instances == ["drive", "ir1", "ir2"]


def test_crashing_validator_becomes_a_finding_and_the_rest_still_run():
    def check_boom(rs):
        raise RuntimeError("boom")

    rs = validate(line_follower(), [check_boom, *DEFAULT_VALIDATORS])
    [e] = [e for e in rs.errors if e.code == "DESIGN_CHECK_FAILED"]
    assert e.effective_route == "module_author" and "boom" in e.message
    status = {c.name: c.status for c in rs.checks_run}
    assert status["check_boom"] == "failed"
    assert status["check_ports"] == "ran"
    # check_tier1 adds no CheckRun to a robot without legs
    assert len(rs.checks_run) == 1 + len(DEFAULT_VALIDATORS) - 1
