"""The two placed step-1 modules on the real committed geometry table."""

from __future__ import annotations

import pytest

from botspawn.geometry.checks import check_assembly
from botspawn.geometry.table import load_table
from botspawn.geometry.types import Assembly
from botspawn.modules import placed
from botspawn.spec import ModuleInstance, RobotSpec
from botspawn.validators.base import validate

TRACKS = placed.AXLE_TRACK_STUDS_CHOICES


@pytest.fixture(scope="module")
def table():
    return load_table()


def _check(sm, table):
    return check_assembly(
        Assembly(parts=sm.parts, joints=sm.joints, contacts=sm.allowed_contacts), table
    )


def test_track_choices_are_14_to_17():
    assert TRACKS == [14, 15, 16, 17]


@pytest.mark.parametrize("track", TRACKS)
def test_every_track_is_clean(track, table):
    sm = placed.place_drivebase_2wd({"axle_track_studs": track})
    assert _check(sm, table) == []
    assert len(sm.parts) == 31
    assert sm.measured["axle_track_mm"] == track * 8.0
    assert sm.measured["wheel_diameter_mm"] == pytest.approx(43.2)
    assert sm.measured["drive_gear_ratio"] == 1.0


def test_drive_base_uses_the_kit_caster_and_wheels():
    sm = placed.place_drivebase_2wd({"axle_track_studs": 15})
    by_id = {p.id: p.ldraw_id for p in sm.parts}
    assert by_id["caster_ball"] == "99948"
    assert by_id["caster_socket"] == "92911"
    assert by_id["wheel_left"] == by_id["wheel_right"] == "56145c02"


def test_ir_sensor_module_is_clean(table):
    sm = placed.place_sensor_ir_front({})
    assert _check(sm, table) == []
    assert set(sm.devices) == {"distance"}
    assert sm.devices["distance"].facing == (0, 0, -1)


@pytest.mark.parametrize("socket", ["top", "rear"])
def test_ir_sensor_on_a_drive_base_socket(socket):
    spec = RobotSpec(
        name="t",
        task="drive forward and stop before a wall",
        kit="45544-45560",
        modules=[
            ModuleInstance(id="drive", module="drivebase.2wd", ports={"left_motor": "B", "right_motor": "C"}),
            ModuleInstance(id="eye", module="sensor.ir_front", attach_to=f"drive.{socket}", ports={"distance": "S4"}),
        ],
    )
    rs = validate(spec)
    geom = [e for e in rs.errors if e.code.startswith("GEOM_")]
    assert geom == []
    assert {"name": "check_geometry", "status": "ran"} in [c.model_dump() for c in rs.checks_run]
