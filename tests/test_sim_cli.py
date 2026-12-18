"""Stage 8 (docs/design/02-legs.md, "Outputs" and "CLI"): `botspawn sim`
and `botspawn tune`, tier1.json, mechanism.json and foot_path.svg; CUJs 1,
2, 3 and 5 at the command line."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from botspawn.cli import main
from botspawn.model.linkage import DEFAULT_LEG
from botspawn.model.mechanism import LegSheet
from botspawn.modules.locomotion.walker4 import WALKER4
from botspawn.sim.report import MM_PER_STUD, foot_path_svg, spec_hash
from botspawn.spec import RobotSpec

ROOT = Path(__file__).resolve().parents[1]
WALKER = ROOT / "examples/walker4.json"
LOCK = ROOT / "examples/walker4-lock.json"
SIM_FILES = ("model.mpd", "bom.json", "findings.json", "tier1.json", "mechanism.json", "foot_path.svg")


def _sub(tier1: dict, name: str) -> dict:
    return next(s for s in tier1["instances"]["walk"]["sub"] if s["name"] == name)


def test_sim_writes_every_output_without_the_collected_parts(uncollected_table, tmp_path, capsys):
    out = tmp_path / "w"
    assert main(["sim", str(WALKER), "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert printed.splitlines()[0].startswith("walker4: OK")
    assert "check_tier1 ran" in printed and "refine ran" in printed
    for name in SIM_FILES:
        assert (out / name).exists(), name
    tier1 = json.loads((out / "tier1.json").read_text())
    walk = tier1["instances"]["walk"]
    assert tier1["schema_version"] == 1
    assert walk["worst_rock_deg"] < 8 and walk["tipping_samples"] == 0
    # CUJ 5: the parts are not collected, so collide and clearance say why.
    for name in ("collide", "clearance"):
        sub = _sub(tier1, name)
        assert sub["status"] == "skipped" and sub["reason"].startswith("missing parts")
    assert walk["samples"] and walk["feet_at"]
    first = walk["feet_at"][0]
    assert set(first["legs"]) == {"left_front", "left_back", "right_front", "right_back"}
    assert all(leg["closes"] and len(leg["foot"]) == 3 for leg in first["legs"].values())
    mech = json.loads((out / "mechanism.json").read_text())
    spec = RobotSpec.model_validate_json(WALKER.read_text())
    assert mech["spec_hash"] == spec_hash(spec) and mech["spec"] == "walker4"
    assert mech["instances"]["walk"]["placed"] is False
    assert "collect them first" in mech["instances"]["walk"]["reason"]


def test_sim_rejects_the_lock_with_the_parameter_to_change(tmp_path):
    out = tmp_path / "lock"
    assert main(["sim", str(LOCK), "--out", str(out)]) == 1
    findings = json.loads((out / "findings.json").read_text())["findings"]
    lock = [f for f in findings if f["code"] == "SIM_LINKAGE_LOCK"]
    assert len(lock) == 1 and lock[0]["param"] == "rocker_span_studs" and lock[0]["direction"] == "increase"
    tier1 = json.loads((out / "tier1.json").read_text())
    assert [f["code"] for f in tier1["instances"]["walk"]["findings"]] == ["SIM_LINKAGE_LOCK"]
    # A leg that does not close has no foot path to print.
    assert not (out / "foot_path.svg").exists()


def test_tune_repairs_the_lock_and_sim_passes_the_tuned_spec(tmp_path, capsys):
    out = tmp_path / "tune"
    assert main(["tune", str(LOCK), "--instance", "walk", "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert "tried 1078 of 1078 candidates" in printed and "space exhausted" in printed
    assert "winner: rocker_span_studs 10" in printed and ": met" in printed
    tuned = out / "walker4-lock.tuned.json"
    lines = (out / "search.jsonl").read_text().splitlines()
    assert lines and all(json.loads(x)["params"] for x in lines)
    assert main(["sim", str(tuned)]) == 0


def test_tune_names_an_unknown_instance(tmp_path, capsys):
    assert main(["tune", str(LOCK), "--instance", "nope", "--out", str(tmp_path)]) == 2
    assert "nope" in capsys.readouterr().err


# --- foot_path.svg ---------------------------------------------------------


def _sheet() -> LegSheet:
    return WALKER4.leg_sheet(WALKER4.with_defaults({}))


def test_the_sheet_is_1_to_1_with_an_80_mm_scale_bar():
    svg = foot_path_svg(_sheet())
    m = re.search(r'width="([\d.]+)mm" height="([\d.]+)mm" viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    assert m and m.group(1) == m.group(3) and m.group(2) == m.group(4)  # 1 SVG unit = 1 mm
    bar = re.search(r'<g id="scale_bar".*?<line x1="([\d.]+)" y1="[\d.]+" x2="([\d.]+)"', svg)
    assert bar and float(bar.group(2)) - float(bar.group(1)) == pytest.approx(10 * MM_PER_STUD) == 80
    assert 'id="stance"' in svg and "10 studs = 80 mm" in svg
    # The crankshaft and the rocker pivot are marked, 8 studs (64 mm) apart vertically.
    found = re.findall(r'cy="([\d.]+)" r="2.4"[^>]*><title>(crankshaft|rocker pivot)</title>', svg)
    holes = {use: cy for cy, use in found}
    assert float(holes["crankshaft"]) - float(holes["rocker pivot"]) == pytest.approx(8 * MM_PER_STUD)


def test_the_sheet_lists_one_legs_parts_and_marks_the_holes():
    sheet = _sheet()
    assert sheet.template == DEFAULT_LEG
    assert sum(sheet.parts.values()) == 9
    uses = [h.use for h in sheet.holes]
    assert uses.count("rocker pivot") == 1 and uses.count("crankshaft") == 1
    pivot = next(h for h in sheet.holes if h.use == "rocker pivot")
    assert (pivot.x, pivot.y) == (4, 8)
    svg = foot_path_svg(sheet, {"6632": "Technic Liftarm Thin 1 x 3"})
    assert "1 x Technic Liftarm Thin 1 x 3 (6632)" in svg


def test_a_leg_that_does_not_close_has_no_sheet():
    sheet = _sheet().model_copy(update={"template": DEFAULT_LEG.with_field("rocker_span", 6)})
    with pytest.raises(ValueError, match="does not close"):
        foot_path_svg(sheet)


def test_spec_hash_ignores_key_order():
    spec = RobotSpec.model_validate_json(WALKER.read_text())
    raw = json.loads(WALKER.read_text())
    assert spec_hash(spec) == spec_hash(RobotSpec.model_validate(dict(reversed(list(raw.items())))))


# --- with the collected parts -----------------------------------------------


def test_sim_with_the_collected_parts_places_the_walker_and_its_sensor(walker_table, tmp_path):
    out = tmp_path / "w"
    assert main(["sim", str(WALKER), "--out", str(out)]) == 0
    mech = json.loads((out / "mechanism.json").read_text())
    frag = mech["instances"]["walk"]
    assert frag["placed"] is True and len(frag["fragment"]["legs"]) == 4
    assert mech["geometry"] != "none"
    tier1 = json.loads((out / "tier1.json").read_text())
    assert tier1["instances"]["walk"]["min_clearance_studs"] > 0.5
    assert {s["status"] for s in tier1["instances"]["walk"]["sub"]} == {"ran"}
    findings = json.loads((out / "findings.json").read_text())["findings"]
    assert not [f for f in findings if f["severity"] == "error"]
    # The IR sensor mounts on the walker.
    assert "eye.ldr" in (out / "model.mpd").read_text()
