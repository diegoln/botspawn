"""Deliberately broken copies of the drive base are rejected, and the finding
says where (goal G4 of docs/design/01-geometry.md)."""

from __future__ import annotations

import pytest

from botspawn.core.findings import HoleRef
from botspawn.geometry.checks import check_assembly
from botspawn.geometry.pose import Pose
from botspawn.geometry.table import load_table
from botspawn.geometry.types import Assembly
from botspawn.modules import placed


@pytest.fixture(scope="module")
def table():
    return load_table()


@pytest.fixture(scope="module")
def base():
    return placed.place_drivebase_2wd({"axle_track_studs": 15})


def _check(base, parts, table):
    return check_assembly(
        Assembly(parts=parts, joints=base.joints, contacts=base.allowed_contacts), table
    )


def _moved(base, pid, d_ldu):
    d = tuple(2 * v for v in d_ldu)  # poses are in half-LDU
    out = []
    for p in base.parts:
        if p.id == pid:
            pos = tuple(a + b for a, b in zip(p.pose.pos, d, strict=True))
            p = p.model_copy(update={"pose": Pose(pos=pos, rot=p.pose.rot)})
        out.append(p)
    return out


def test_the_unbroken_base_is_clean(base, table):
    assert _check(base, base.parts, table) == []


def test_pin_pulled_out_names_the_joint_and_holes(base, table):
    errs = _check(base, _moved(base, "pin_right_0_motor", (40, 0, 0)), table)
    assert [e.code for e in errs] == ["GEOM_CONNECTION_MISSING"]
    loc = errs[0].location
    assert set(loc.parts) == {"strut_right_front", "motor_right"}
    assert sorted(loc.holes, key=lambda h: h.part) == [
        HoleRef(part="motor_right", number=11),
        HoleRef(part="strut_right_front", number=11),
    ]
    assert loc.at_ldu == (100.0, 160.0, -80.0)


def test_missing_pin_says_which_pin(base, table):
    parts = [p for p in base.parts if p.id != "pin_right_0_motor"]
    errs = _check(base, parts, table)
    assert [e.code for e in errs] == ["GEOM_CONNECTION_MISSING"]
    assert "pin_right_0_motor is missing" in errs[0].message


def test_wheel_pushed_in_collides(base, table):
    errs = _check(base, _moved(base, "wheel_right", (-40, 0, 0)), table)
    assert errs and {e.code for e in errs} == {"GEOM_COLLISION"}
    assert all("wheel_right" in e.location.parts for e in errs)


def test_strut_dropped_a_stud_loses_its_joints(base, table):
    errs = _check(base, _moved(base, "strut_right_front", (0, 20, 0)), table)
    missing = [e for e in errs if e.code == "GEOM_CONNECTION_MISSING"]
    assert missing and all("strut_right_front" in e.location.parts for e in missing)


def test_track_13_collides(table, monkeypatch):
    monkeypatch.setattr(placed, "AXLE_TRACK_STUDS_CHOICES", [*placed.AXLE_TRACK_STUDS_CHOICES, 13])
    sm = placed.place_drivebase_2wd({"axle_track_studs": 13})
    errs = check_assembly(Assembly(parts=sm.parts, joints=sm.joints, contacts=sm.allowed_contacts), table)
    assert errs and {e.code for e in errs} == {"GEOM_COLLISION"}


def test_the_base_leans_about_two_degrees_on_its_caster(base, table):
    from botspawn.geometry.checks import stance_tilt_deg

    # The steel ball's bottom sits 8.5 LDU below the tyres', 220 LDU behind them.
    assert stance_tilt_deg(Assembly(parts=base.parts), table) == pytest.approx(2.21, abs=0.01)


def test_caster_too_low_leans_the_robot_too_far(base, table):
    parts = base.parts
    for pid in ("caster_ball", "caster_socket", "pin_socket_80", "pin_socket_120"):
        parts = _moved(base.model_copy(update={"parts": parts}), pid, (0, 40, 0))
    errs = [e for e in _check(base, parts, table) if e.code == "GEOM_STANCE"]
    assert len(errs) == 1
    assert "leans 12.4°" in errs[0].message
    assert errs[0].location.parts == ["wheel_right", "wheel_left", "caster_ball"]


def test_part_below_the_floor_is_named(base, table):
    errs = [
        e
        for e in _check(base, _moved(base, "caster_beam_outer", (0, 80, 0)), table)
        if e.code == "GEOM_STANCE"
    ]
    assert [e.location.parts for e in errs] == [["caster_beam_outer"]]
    assert "below the floor" in errs[0].message
