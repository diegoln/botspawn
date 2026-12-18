"""scripts/extract_geometry.py: `collect` on a tiny synthetic library (runs
everywhere), and the checks on the committed files (marked ldraw_library)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("extract_geometry", ROOT / "scripts" / "extract_geometry.py")
xg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(xg)

ID = "1 16 0 0 0 1 0 0 0 1 0 0 0 1"


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


@pytest.fixture
def mini(tmp_path):
    lib, shadow = tmp_path / "ldraw", tmp_path / "shadow"
    _write(lib, "LDConfig.ldr", "0 colours\n")
    _write(lib, "CAreadme.txt", "readme\n")
    _write(lib, "parts/32524.dat", f"0 Beam 7\n{ID} s\\32524s01.dat\n{ID} peghole.dat\n")
    _write(lib, "parts/s/32524s01.dat", f"0 sub\n{ID} 48\\4-4cyli.dat\n")
    _write(lib, "p/peghole.dat", "0 hole\n")
    _write(lib, "p/48/4-4Cyli.dat", "0 cyl\n")  # case differs from the reference
    _write(lib, "parts/2780.dat", f"0 Pin\n{ID} peghole.dat\n")
    _write(lib, "parts/9999.dat", "0 not in the lock\n")
    _write(shadow, "offLib/parts/32524.dat", "0 !LDCAD SNAP_INCL [ref=connhole.dat] [pos=0 0 0]\n")
    _write(shadow, "offLib/p/connhole.dat", "0 !LDCAD SNAP_CYL [gender=F]\n")
    _write(shadow, "LICENSE", "CC BY-SA 4.0\n")
    lock = tmp_path / "lock.json"
    lock.write_text(json.dumps({
        "schema_version": 1, "pyldraw3": "1.7.0",
        "ldraw": {"release": None, "archive_sha256": None}, "shadow": {"commit": None},
        "parts": {"32524": "beam", "2780": "pin"},
    }))
    return lib, shadow, lock, tmp_path / "out"


def test_closure_follows_references_case_insensitively(mini):
    lib, shadow, _, _ = mini
    official, shadowed, missing = xg.closure(lib, shadow, ["32524", "2780"])
    assert missing == []
    assert sorted(official) == ["p/48/4-4cyli.dat", "p/peghole.dat", "parts/2780.dat", "parts/32524.dat", "parts/s/32524s01.dat"]
    assert sorted(shadowed) == ["p/connhole.dat", "parts/32524.dat"]


def test_collect_copies_closure_writes_manifest_and_pins(mini, tmp_path):
    lib, shadow, lock, out = mini
    archive = tmp_path / "complete.zip"
    archive.write_bytes(b"zip")
    assert xg.collect(lib, shadow, out=out, lock_path=lock, release="2026-01", archive=archive, shadow_commit="abc") == 0
    assert (out / "library/parts/32524.dat").exists()
    assert (out / "library/LDConfig.ldr").exists() and (out / "library/CAreadme.txt").exists()
    assert (out / "shadow/p/connhole.dat").exists() and (out / "shadow/LICENSE").exists()
    assert not (out / "library/parts/9999.dat").exists()
    assert xg.check_manifest(out) == []
    pins = json.loads(lock.read_text())
    assert pins["ldraw"] == {"release": "2026-01", "archive_sha256": xg._sha256(archive)}
    assert pins["shadow"]["commit"] == "abc"


def test_manifest_catches_edits(mini):
    lib, shadow, lock, out = mini
    xg.collect(lib, shadow, out=out, lock_path=lock)
    (out / "library/p/peghole.dat").write_text("edited\n")
    (out / "library/extra.dat").write_text("x\n")
    assert xg.check_manifest(out) == ["not in manifest: library/extra.dat", "changed: library/p/peghole.dat"]


def test_collect_refuses_missing_references(mini):
    lib, shadow, lock, out = mini
    (lib / "p/peghole.dat").unlink()
    assert xg.collect(lib, shadow, out=out, lock_path=lock) == 1
    assert not out.exists()


def test_extract_needs_collected_files(tmp_path):
    assert xg.extract(out=tmp_path / "nothing") == 1


@pytest.mark.ldraw_library
def test_committed_library_matches_manifest():
    assert xg.check_manifest(xg.OUT) == []


def test_pyldraw3_reads_a_partial_shadow_tree(tmp_path):
    """Risk check from the design: pyldraw3 reads shadow files laid out as
    collect copies them (shadow/parts, shadow/p), with SNAP_INCL and grids."""
    ldraw = pytest.importorskip("ldraw.connection_metadata", reason="pyldraw3 is not installed")
    _write(tmp_path, "parts/32524.dat",
           "0 !LDCAD SNAP_INCL [ref=connhole.dat] [pos=0 0 0] [ori=1 0 0 0 0 -1 0 1 0] [grid=C 7 1 20 20]\n")
    _write(tmp_path, "p/connhole.dat",
           "0 !LDCAD SNAP_CYL [id=connhole] [gender=F] [caps=none] [secs=R 8 2 R 6 16 R 8 2] [center=true]\n")
    result = ldraw.LDCadShadowLibrary(tmp_path).connections_for("32524")
    assert not result.diagnostics
    assert [f.kind for f in result.features] == ["pin_hole"] * 7
    assert sorted(f.position.x for f in result.features) == [-60, -40, -20, 0, 20, 40, 60]


# ---------------------------------------------------------------- extract
# These read the committed library through pyldraw3.
@pytest.mark.ldraw_library
def test_extract_reproduces_the_committed_table_byte_for_byte():
    assert xg._dump(xg.build_table()) == xg.TABLE.read_text()


@pytest.mark.ldraw_library
def test_real_beam_holes_are_numbered_end_to_end():
    from botspawn.geometry.table import load_table

    beam = load_table(xg.TABLE).parts["32524"]
    assert [c.kind for c in beam.connectors] == ["pin_hole"] * 7
    assert [c.pos[2] for c in beam.connectors] == [-120 + 40 * i for i in range(7)]  # 20 LDU apart


@pytest.mark.ldraw_library
def test_pins_lose_their_coaxial_hole_and_halves():
    from botspawn.geometry.table import load_table

    pin = load_table(xg.TABLE).parts["2780"]
    assert [(c.kind, c.pos, c.length) for c in pin.connectors] == [("pin", (-40, 0, 0), 80)]


def _overrides_copy(tmp_path: Path) -> Path:
    import shutil

    d = tmp_path / "overrides"
    shutil.copytree(xg.OVERRIDES, d)
    return d


@pytest.mark.ldraw_library
def test_an_override_hole_off_every_primitive_is_refused(tmp_path):
    d = _overrides_copy(tmp_path)
    ev3 = json.loads((d / "ev3.json").read_text())
    ev3["parts"]["32524"] = {"ldraw_id": "32524", "connectors": [
        {"kind": "pin_hole", "pos": [0, 0, 20], "z": [0, 1, 0], "x": [1, 0, 0], "length": 40, "source": "override"}]}
    (d / "ev3.json").write_text(json.dumps(ev3))
    with pytest.raises(xg.ExtractError, match=r"32524: override pin_hole at \(0, 0, 20\)"):
        xg.build_table(overrides_dir=d)


@pytest.mark.ldraw_library
def test_box_regions_must_cover_every_vertex(tmp_path):
    d = _overrides_copy(tmp_path)
    boxes = json.loads((d / "boxes.json").read_text())
    boxes["parts"]["32524"] = {"ldraw_id": "32524", "regions": [{"max": [None, None, -100]}, {"min": [None, None, 100]}]}
    (d / "boxes.json").write_text(json.dumps(boxes))
    with pytest.raises(xg.ExtractError, match="32524: vertex .* is in none of the regions"):
        xg.build_table(overrides_dir=d)


@pytest.mark.ldraw_library
@pytest.mark.parametrize("distance_ldu, ok", [(60, True), (30, False)])
def test_kit_gears_mesh_three_studs_apart_on_the_real_table(distance_ldu, ok):
    from botspawn.geometry.checks import check_assembly
    from botspawn.geometry.pose import Pose
    from botspawn.geometry.table import load_table
    from botspawn.geometry.types import (
        Assembly,
        GearMesh,
        InstancePlacement,
        PlacedPart,
    )

    parts = [PlacedPart(id="m/g12", ldraw_id="32270", pose=Pose(pos=(0, 0, 0))),
             PlacedPart(id="m/g36", ldraw_id="32498", pose=Pose(pos=(distance_ldu * 2, 0, 0)))]
    a = Assembly(parts=parts, joints=[], gear_meshes=[GearMesh(a="m/g12", b="m/g36")], contacts=[],
                 instances={"m": InstancePlacement(module_type="test.m", pose=Pose())})
    found = [f for f in check_assembly(a, load_table(xg.TABLE)) if f.code == "GEOM_GEAR_MESH"]
    assert (found == []) is ok
