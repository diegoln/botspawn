"""Step 2's additions to findings and CheckRun (docs/design/02-legs.md,
"Findings", "CheckRun and applicable checks", "Byte identity")."""

from __future__ import annotations

import json
from pathlib import Path

from botspawn.cli import write_outputs
from botspawn.core.findings import (
    CheckRun,
    Location,
    SubCheck,
    ValidationError,
    default_route,
    findings_schema_version,
)
from botspawn.modules.locomotion import walker4
from botspawn.spec import ModuleInstance, RobotSpec
from botspawn.validators.base import DEFAULT_VALIDATORS, Checked, SkipCheck, validate

ROOT = Path(__file__).resolve().parents[1]
STEP1_KEYS = {"code", "message", "module", "hint", "severity", "stage", "route", "evidence", "location"}


def _sim_finding() -> ValidationError:
    return ValidationError(
        code="SIM_LINKAGE_LOCK",
        message="the left front leg does not close",
        stage="simulator",
        tier=1,
        param="rocker_span_studs",
        direction="increase",
        hint="Set rocker_span_studs to 7.",
        location=Location(instances=["walk"], phase_deg=35.0),
    )


def test_new_fields_are_left_out_while_at_their_defaults():
    e = ValidationError(code="GEOM_COLLISION", message="m", location=Location(parts=["a"]))
    assert set(e.model_dump()) == STEP1_KEYS
    assert set(e.model_dump()["location"]) == {"instances", "parts", "holes", "at_ldu"}
    assert CheckRun(name="check_ports", status="ran").model_dump() == {"name": "check_ports", "status": "ran"}
    assert findings_schema_version([e], [CheckRun(name="c", status="ran")]) == 1


def test_a_simulator_finding_carries_its_fields_and_round_trips():
    e = _sim_finding()
    d = json.loads(e.model_dump_json())
    assert (d["tier"], d["param"], d["direction"]) == (1, "rocker_span_studs", "increase")
    assert d["location"]["phase_deg"] == 35.0 and "side_phase_deg" not in d["location"]
    assert ValidationError.model_validate(d) == e
    assert findings_schema_version([e], []) == 2
    assert str(e) == "ERROR SIM_LINKAGE_LOCK: the left front leg does not close -> Set rocker_span_studs to 7."


def test_simulator_codes_route_to_the_designer():
    for code in ("SIM_LINKAGE_LOCK", "SIM_BRANCH_FLIP", "SIM_LOW_TRANSMISSION", "SIM_SELF_COLLISION",
                 "SIM_RANGE_SHORT", "SIM_ROCK", "SIM_TIPS", "SIM_BELLY_CONTACT"):
        assert default_route(code) == "designer", code


def test_a_check_run_with_steps_is_schema_two():
    run = CheckRun(name="check_tier1", status="ran", sub=[SubCheck(name="collide", status="skipped",
                                                                   reason="missing parts 6632")])
    assert run.model_dump()["sub"] == [{"name": "collide", "status": "skipped", "reason": "missing parts 6632"}]
    assert findings_schema_version([], [run]) == 2


def _reference() -> RobotSpec:
    return RobotSpec.model_validate_json((ROOT / "examples" / "reference.json").read_text())


def test_validate_records_reasons_and_steps():
    def check_skips(rs):
        raise SkipCheck("no legs")

    def check_steps(rs):
        return Checked(findings=[_sim_finding()], sub=[SubCheck(name="classify", status="failed")])

    def check_boom(rs):
        raise RuntimeError("boom")

    rs = validate(_reference(), [check_skips, check_steps, check_boom, *DEFAULT_VALIDATORS])
    runs = {c.name: c for c in rs.checks_run}
    assert runs["check_skips"].reason == "no legs"
    assert runs["check_steps"].status == "ran" and runs["check_steps"].sub[0].name == "classify"
    assert runs["check_boom"].reason == "RuntimeError: boom"
    assert "SIM_LINKAGE_LOCK" in [e.code for e in rs.errors]


def test_findings_json_switches_to_schema_two_only_when_needed(tmp_path):
    rs = validate(_reference())
    write_outputs(rs, tmp_path / "a")
    assert json.loads((tmp_path / "a" / "findings.json").read_text())["schema_version"] == 1
    rs.errors.append(_sim_finding())
    write_outputs(rs, tmp_path / "b")
    doc = json.loads((tmp_path / "b" / "findings.json").read_text())
    assert doc["schema_version"] == 2 and doc["findings"][-1]["param"] == "rocker_span_studs"


def test_stance_is_checked_on_wheels_and_skipped_on_legs(walker_table):
    rs = validate(_reference())
    [geom] = [c for c in rs.checks_run if c.name == "check_geometry"]
    assert geom.status == "ran" and geom.sub == []
    walker = RobotSpec(name="w", task="walk", kit="45544-45560", modules=[
        ModuleInstance(id="walk", module=walker4.MODULE_ID, ports={"left_drive": "B", "right_drive": "C"})])
    rs = validate(walker)
    [geom] = [c for c in rs.checks_run if c.name == "check_geometry"]
    assert geom.sub == [SubCheck(name="stance", status="skipped", reason="no wheels")]
    assert not [e for e in rs.errors if e.code == "GEOM_STANCE"]
