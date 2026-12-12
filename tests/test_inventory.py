import json

import pytest

from botspawn.inventory import catalog as catalog_mod
from botspawn.inventory.catalog import load_catalog, load_inventory
from botspawn.modules.library import LIBRARY

SEED = load_inventory("31313").source.startswith("SEED")
seed_only = pytest.mark.skipif(
    SEED, reason="seed inventory: run scripts/import_31313.py (stage 2, needs the owner)"
)


def _used_parts() -> set[str]:
    used: set[str] = set()
    for m in LIBRARY.values():
        used |= set(m.resolve_with_defaults({}).parts)
    return used


def test_every_part_a_module_uses_is_in_the_catalog():
    catalog = load_catalog()
    assert sorted(p for p in _used_parts() if p not in catalog) == []


def test_load_inventory_accepts_parts_the_catalog_lacks(tmp_path, monkeypatch):
    (tmp_path / "inventories").mkdir()
    (tmp_path / "parts.json").write_text((catalog_mod.DATA_DIR / "parts.json").read_text())
    (tmp_path / "inventories" / "kit.json").write_text(json.dumps({
        "id": "kit", "name": "k", "source": "test",
        "lines": [{"ldraw_id": "not-in-catalog", "qty": 3}],
    }))
    monkeypatch.setattr(catalog_mod, "DATA_DIR", tmp_path)
    load_inventory.cache_clear()
    try:
        assert load_inventory("kit").qty("not-in-catalog") == 3
    finally:
        load_inventory.cache_clear()


@seed_only
def test_every_part_a_module_uses_is_in_the_kit():
    inv = load_inventory("31313")
    assert sorted(p for p in _used_parts() if inv.qty(p) == 0) == []


@seed_only
def test_source_names_a_date_and_hashes():
    src = load_inventory("31313").source
    assert "downloaded" in src and "sha256" in src


@seed_only
def test_no_made_up_cable_ids():
    ids = {l.ldraw_id for l in load_inventory("31313").lines}
    assert not ids & {"ev3cable25", "ev3cable35", "ev3cable50"}
