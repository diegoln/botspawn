from pathlib import Path

import pytest
from pydantic import ValidationError as PydanticError

from botspawn.core.findings import (
    HoleRef,
    Location,
    ValidationError,
    default_route,
)
from botspawn.loop import Lessons, Trace

FIXTURES = Path(__file__).parent / "fixtures"


def test_trace_written_before_step_1_loads_as_version_0():
    trace = Trace(FIXTURES / "trace_v0.jsonl")
    assert trace.skipped_lines == 0
    [a] = trace.attempts
    assert a.rules_version == 0 and a.checks_run == []
    assert a.errors[0].hint == "Set gear_center_distance_studs=1.5."


def test_lessons_ignore_the_old_gear_hint(tmp_path: Path):
    old = (FIXTURES / "trace_v0.jsonl").read_text()
    path = tmp_path / "trace.jsonl"
    path.write_text(old * 3)  # three repeats would normally make a lesson
    assert Lessons(Trace(path)).rules() == []


def test_unknown_field_raises():
    with pytest.raises(PydanticError):
        ValidationError(code="X", message="m", sevrity="error")


@pytest.mark.parametrize(
    ("code", "route"),
    [
        ("PORT_CONFLICT", "designer"),
        ("SOCKET_CROWDED", "designer"),
        ("GEAR_DISTANCE_UNBUILDABLE", "designer"),
        ("GEAR_MESH_DISTANCE", "module_author"),
        ("DESIGN_CHECK_FAILED", "module_author"),
        ("GEOM_CONNECTION_MISSING", "module_author"),
        ("GEOM_GEAR_MESH", "module_author"),
        ("GEOM_NOT_PLACED", "module_author"),
        ("GEOM_COLLISION", "designer"),  # sets its route per finding
        ("DESC_MISSING_MOTION", "description"),
        ("PROG_UNKNOWN_ACTION", "program"),
    ],
)
def test_default_routes(code, route):
    assert default_route(code) == route
    assert ValidationError(code=code, message="m").effective_route == route


def test_explicit_route_wins():
    e = ValidationError(code="GEOM_COLLISION", message="m", route="module_author")
    assert e.effective_route == "module_author"


def test_str_is_unchanged_and_omits_location():
    e = ValidationError(
        code="PORT_CONFLICT",
        message="drive.right_motor and drive.left_motor both use B",
        module="drive",
        hint="Assign a free port.",
        location=Location(instances=["drive"]),
    )
    assert str(e) == (
        "ERROR PORT_CONFLICT [drive]: drive.right_motor and drive.left_motor both use B"
        " -> Assign a free port."
    )


def test_location_round_trips():
    e = ValidationError(
        code="GEOM_CONNECTION_MISSING",
        message="m",
        location=Location(
            instances=["drive"],
            parts=["drive/beam_left", "drive/motor_left"],
            holes=[HoleRef(part="drive/beam_left", number=3), HoleRef(part="drive/motor_left", number=1)],
            at_ldu=(40.0, -12.5, 0.0),
        ),
    )
    assert ValidationError.model_validate_json(e.model_dump_json()) == e
