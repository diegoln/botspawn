"""The step-2 example specs (docs/design/02-legs.md, CUJ 1 to 3)."""

from __future__ import annotations

from pathlib import Path

import pytest

from botspawn.spec import RobotSpec
from botspawn.validators.base import validate

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
WALKER_PARTS = ("6632", "32140", "32524", "32525", "60484", "3648b", "3649", "95646c01")


def _spec(name: str) -> RobotSpec:
    return RobotSpec.model_validate_json((EXAMPLES / f"{name}.json").read_text())


def test_the_lock_example_differs_from_the_walker_only_in_the_rocker():
    good, lock = _spec("walker4"), _spec("walker4-lock")
    assert lock.modules[0].params == {"rocker_span_studs": 6}
    assert [m.model_copy(update={"params": {}}) for m in lock.modules] == list(good.modules)


def test_the_walker_example_passes_with_hand_parts(walker_table):
    rs = validate(_spec("walker4"))
    assert rs.errors == []


def test_the_lock_example_is_rejected(walker_table):
    # Stage 5 turns this into one SIM_LINKAGE_LOCK finding on rocker_span_studs.
    assert validate(_spec("walker4-lock")).errors


@pytest.mark.ldraw_library
@pytest.mark.needs_parts(*WALKER_PARTS)
def test_the_walker_example_passes_with_collected_parts():
    rs = validate(_spec("walker4"))
    assert rs.errors == []
