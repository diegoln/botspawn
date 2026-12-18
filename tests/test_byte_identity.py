"""Step 1's reference outputs keep their bytes (docs/design/02-legs.md,
"Byte identity"). The golden files in tests/fixtures/reference_outputs were
written by step 1's code before step 2 changed the geometry package."""

from __future__ import annotations

from pathlib import Path

from botspawn.cli import _geometry_header, write_outputs
from botspawn.spec import RobotSpec
from botspawn.validators.base import validate

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = Path(__file__).parent / "fixtures" / "reference_outputs"
HEADER_KEYS = ("SPEC", "GEOMETRY", "LDRAW", "SHADOW", "PYLDRAW3")


def _body(text: str) -> list[str]:
    return [
        line for line in text.splitlines()
        if not any(line.startswith(f"0 !BOTSPAWN {k} ") for k in HEADER_KEYS)
    ]


def test_reference_outputs_are_byte_identical(tmp_path):
    spec = RobotSpec.model_validate_json((ROOT / "examples" / "reference.json").read_text())
    rs = validate(spec)
    write_outputs(rs, tmp_path)
    for name in ("bom.json", "findings.json"):
        assert (tmp_path / name).read_bytes() == (GOLDEN / name).read_bytes(), name
    model = (tmp_path / "model.mpd").read_text()
    assert _body(model) == _body((GOLDEN / "model.mpd").read_text())
    header = _geometry_header(spec.name)
    for key, value in header.items():
        assert f"0 !BOTSPAWN {key.upper()} {value}" in model.splitlines()
