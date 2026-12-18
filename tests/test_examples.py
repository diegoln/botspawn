"""The step-2 example specs (docs/design/02-legs.md, CUJ 1 to 3)."""

from __future__ import annotations

from pathlib import Path

import pytest

from botspawn.modules.locomotion.walker4 import WALKER4, _needed, template_of
from botspawn.spec import RobotSpec
from botspawn.validators.base import validate

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
WALKER_PARTS = tuple(sorted(_needed(template_of(WALKER4.with_defaults({})))))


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
    # CUJ 2: one SIM_LINKAGE_LOCK naming the rocker, 7 the nearest value
    rs = validate(_spec("walker4-lock"))
    [lock] = [e for e in rs.errors if e.code == "SIM_LINKAGE_LOCK"]
    assert (lock.param, lock.direction, lock.tier, lock.stage) == ("rocker_span_studs", "increase", 1, "simulator")
    assert "to 7 " in lock.hint and lock.effective_route == "designer"
    assert lock.location.phase_deg is not None and lock.location.side_phase_deg == 180


def test_the_lock_example_is_rejected_without_the_parts():
    # CUJ 5: tier 1's planar steps need only the parameters
    rs = validate(_spec("walker4-lock"))
    assert [e.param for e in rs.errors if e.code == "SIM_LINKAGE_LOCK"] == ["rocker_span_studs"]


def test_the_walker_example_without_the_parts_skips_collide_and_clearance(monkeypatch):
    from botspawn.geometry import table as table_mod

    t = table_mod.load_table(table_mod.DEFAULT_TABLE)
    if all(p in t.parts for p in WALKER_PARTS):
        pytest.skip("every walker part is collected")
    rs = validate(_spec("walker4"))
    assert [e.code for e in rs.errors if e.severity == "error"] == []
    [run] = [c for c in rs.checks_run if c.name == "check_tier1"]
    steps = {s.name: (s.status, s.reason) for s in run.sub}
    assert steps["collide"][0] == steps["clearance"][0] == "skipped"
    assert steps["collide"][1].startswith("missing parts ")
    assert steps["rest"] == ("ran", None) and steps["classify"] == ("ran", None)


@pytest.mark.ldraw_library
@pytest.mark.needs_parts(*WALKER_PARTS)
def test_the_walker_example_passes_with_collected_parts():
    rs = validate(_spec("walker4"))
    assert rs.errors == []
