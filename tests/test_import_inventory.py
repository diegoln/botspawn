"""The importer sums several Rebrickable sets plus loose parts into one kit."""

import csv
import gzip
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("import_inventory", ROOT / "scripts" / "import_inventory.py")
imp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(imp)


def _write(path: Path, header: list[str], rows: list[list]) -> None:
    with gzip.open(path, "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def test_sets_and_extras_are_summed_and_spares_dropped(tmp_path):
    _write(tmp_path / "inventories.csv.gz", ["id", "version", "set_num"],
           [[1, 1, "45544-1"], [2, 2, "45544-1"], [3, 1, "45560-1"]])
    _write(tmp_path / "inventory_parts.csv.gz",
           ["inventory_id", "part_num", "color_id", "quantity", "is_spare", "img_url"],
           [[2, "2780", 0, 10, "f", ""], [2, "2780", 0, 3, "t", ""], [1, "2780", 0, 99, "f", ""],
            [3, "2780", 0, 5, "f", ""], [3, "11145", 0, 4, "f", ""], [2, "99455", 0, 1, "f", ""]])
    _write(tmp_path / "parts.csv.gz", ["part_num", "name", "part_cat_id", "part_material"],
           [["2780", "Technic Pin", 1, "Plastic"], ["11145", "Cable, Connector, 25cm for EV3", 1, "x"],
            ["99455", "Motor, Medium, EV3", 1, "x"]])
    out, report = imp.import_sets(tmp_path, ["45544-1", "45560-1"], {"99455": 1}, "2026-12-17", "k", "n")
    qty = {l["ldraw_id"]: l["qty"] for l in out["lines"]}
    assert qty == {"2780": 15, "11145": 4, "99455": 2}
    assert "45544-1 (inventory version 2)" in out["source"]
    assert "Plus 1 x 99455 bought separately" in out["source"]
    assert report == []  # 11145 is a known cable in data/idmap.json


def test_committed_kit_matches_the_importer_defaults():
    kit = json.loads((ROOT / "data" / "inventories" / "45544-45560.json").read_text())
    assert kit["id"] == "45544-45560" and kit["name"] == imp.DEFAULT_NAME
    for s in imp.DEFAULT_SETS:
        assert s in kit["source"]
