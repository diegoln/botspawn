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


def test_wheels_are_written_as_hub_and_tyre():
    """Studio's bundled library has no 56145c02, so the .mpd carries its two
    pieces, each at the composite's pose."""
    from pathlib import Path

    from botspawn.geometry.mpd import SPLIT_ON_WRITE, write_mpd

    spec = RobotSpec(name="t", task="drive", kit="45544-45560",
                     modules=[ModuleInstance(id="drive", module="drivebase.2wd",
                                             ports={"left_motor": "B", "right_motor": "C"})])
    text = write_mpd(validate(spec).assembly, {})
    lines = text.splitlines()
    assert "56145c02.dat" not in text
    for side in ("left", "right"):
        i = lines.index(f"0 !BOTSPAWN ID drive/wheel_{side}")
        hub, tyre = lines[i + 1].split(), lines[i + 2].split()
        assert (hub[-1], tyre[-1]) == ("56145.dat", "44309.dat")
        assert hub[2:14] == tyre[2:14]
    # The split matches the composite file in the committed library.
    lib = Path(__file__).parents[1] / "data/ldraw/library/parts"
    for composite, pieces in SPLIT_ON_WRITE.items():
        refs = [ln.split() for ln in (lib / f"{composite}.dat").read_text().splitlines() if ln.startswith("1 ")]
        assert [(r[-1], int(r[1])) for r in refs] == [(f"{p}.dat", c) for p, c, _ in pieces]
        assert all(r[2:14] == ["0", "0", "0", "1", "0", "0", "0", "1", "0", "0", "0", "1"] for r in refs)
