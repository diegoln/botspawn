import json

from botspawn.inventory import catalog as catalog_mod
from botspawn.inventory.catalog import expand_assemblies, load_catalog, load_inventory
from botspawn.modules.library import LIBRARY

KIT = "45544-45560"


def _used_parts() -> set[str]:
    used: set[str] = set()
    for m in LIBRARY.values():
        used |= set(m.resolve_with_defaults({}).parts)
    return used


def test_every_part_a_module_uses_is_in_the_catalog(walker_table):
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


def test_every_part_a_module_uses_is_in_the_kit(walker_table):
    inv = load_inventory(KIT)
    need = expand_assemblies({p: 1 for p in _used_parts()})
    assert sorted(p for p in need if inv.qty(p) == 0) == []


def test_source_names_a_date_and_hashes():
    src = load_inventory(KIT).source
    assert "downloaded" in src and "sha256" in src


def test_no_made_up_cable_ids():
    ids = {l.ldraw_id for l in load_inventory(KIT).lines}
    assert not ids & {"ev3cable25", "ev3cable35", "ev3cable50"}


def test_default_kit_is_the_owners_sets():
    from botspawn.spec import RobotSpec

    assert RobotSpec.model_fields["kit"].default == KIT


def test_wheel_with_tyre_counts_against_its_parts():
    assert expand_assemblies({"56145c02": 2, "2780": 3}) == {"56145": 2, "44309": 2, "2780": 3}
    inv = load_inventory(KIT)
    assert min(inv.qty("56145"), inv.qty("44309")) >= 2


def test_cables_are_named_in_the_idmap():
    import json

    cables = json.loads((catalog_mod.DATA_DIR / "idmap.json").read_text())["cables"]
    ids = {l.ldraw_id for l in load_inventory(KIT).lines}
    assert {"10916", "11145", "55805", "55806"} <= ids & set(cables)
