"""botspawn validate --out and the .mpd writer."""

from __future__ import annotations

import json
from pathlib import Path

from botspawn.cli import main
from botspawn.geometry.mpd import write_mpd
from botspawn.validators.base import validate

from .test_assemble import _spec, modules  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parents[1]


def test_reference_spec_validates_ok(tmp_path, capsys):
    out = tmp_path / "ref"
    assert main(["validate", str(ROOT / "examples/reference.json"), "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert printed.rstrip().endswith("OK")
    assert "check_geometry ran" in printed
    for name in ("model.mpd", "bom.json", "findings.json"):
        assert (out / name).exists()
    bom = json.loads((out / "bom.json").read_text())
    findings = json.loads((out / "findings.json").read_text())
    assert bom["schema_version"] == 1 and bom["parts"]
    assert findings["schema_version"] == 1
    assert {c["name"] for c in findings["checks_run"]} >= {"check_ports", "check_geometry"}
    assert (out / "model.mpd").read_text().startswith(
        "0 FILE model.ldr\n0 model\n0 Name: model.ldr\n0 Author: Botspawn\n0 !BOTSPAWN SCHEMA 1\n"
    )


def test_exit_code_is_1_on_an_error(tmp_path):
    spec = json.loads((ROOT / "examples/reference.json").read_text())
    spec["modules"][1]["attach_to"] = "drive.nowhere"
    p = tmp_path / "bad.json"
    p.write_text(json.dumps(spec))
    assert main(["validate", str(p)]) == 1


def test_mpd_has_one_id_line_per_part_and_ldu_coordinates(modules):  # noqa: F811
    rs = validate(_spec(("base", "test.base", None), ("arm", "test.arm", "base.top")))
    text = write_mpd(rs.assembly, {"spec": "t"})
    ids = [line.split()[-1] for line in text.splitlines() if line.startswith("0 !BOTSPAWN ID ")]
    assert sorted(ids) == sorted(p.id for p in rs.assembly.parts)
    assert "0 FILE base.ldr" in text and "0 FILE arm.ldr" in text
    # The arm sub-model sits 20 LDU above the base in the main model.
    assert "1 16 0 0 20 1 0 0 0 1 0 0 0 1 arm.ldr" in text
    # Parts are written in their instance's frame: the arm's beam at its origin.
    lines = text.splitlines()
    beam = lines[lines.index("0 !BOTSPAWN ID arm/beam") + 1]
    assert beam == "1 71 0 0 0 1 0 0 0 1 0 0 0 1 32316.dat"
