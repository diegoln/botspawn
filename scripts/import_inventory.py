"""Import a kit inventory from Rebrickable's CSV downloads.

Not a runtime module: its output, data/inventories/<id>.json, is committed.
The default kit is the owner's: EV3 Education Core 45544 + Expansion 45560,
the IR Beacon 45508 and IR Sensor 45509, and one extra Medium Motor 99455.

    python scripts/import_inventory.py --downloads DIR \
        [--set 45544-1 --set 45560-1 ...] [--extra 99455=1 ...] [--date YYYY-MM-DD]

DIR holds Rebrickable's `inventories.csv(.gz)`, `inventory_parts.csv(.gz)`
and `parts.csv(.gz)` as downloaded. Before committing the result, read
Rebrickable's terms for those downloads and record them in
data/inventories/NOTICE.md (docs/design/01-geometry.md, Q1).

Counts are per part, summed over colours; spare parts are left out. Part ids
go through data/idmap.json (Rebrickable id -> LDraw id where they differ).
Cables keep their Rebrickable id: they have no LDraw file and are never
placed. The script prints a mapping report: parts the catalog lacks and parts
that modules use but the kit does not have.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DEFAULT_SETS = ["45544-1", "45560-1", "45508-1", "45509-1"]
DEFAULT_EXTRAS = {"99455": 1}
DEFAULT_NAME = (
    "LEGO MINDSTORMS EV3 Education Core 45544 + Expansion 45560, with an extra "
    "Medium Motor 99455, IR Beacon 45508 and IR Sensor 45509"
)


def _open(downloads: Path, name: str) -> tuple[list[dict[str, str]], str, str]:
    """Rows of `name`.csv or `name`.csv.gz, the file name and its SHA-256."""
    for fname in (f"{name}.csv.gz", f"{name}.csv"):
        path = downloads / fname
        if path.exists():
            raw = path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            text = gzip.decompress(raw).decode() if fname.endswith(".gz") else raw.decode()
            return list(csv.DictReader(io.StringIO(text))), fname, digest
    raise SystemExit(f"missing {name}.csv(.gz) in {downloads}")


def _truthy(v: str) -> bool:
    return v.strip().lower() in {"t", "true", "1", "yes"}


def import_sets(
    downloads: Path, set_nums: list[str], extras: dict[str, int], date: str, kit_id: str, name: str
) -> tuple[dict, list[str]]:
    inventories, inv_file, inv_sha = _open(downloads, "inventories")
    inv_parts, ip_file, ip_sha = _open(downloads, "inventory_parts")
    parts, parts_file, parts_sha = _open(downloads, "parts")
    idmap = json.loads((DATA / "idmap.json").read_text())
    to_ldraw: dict[str, str] = idmap["rebrickable_to_ldraw"]
    cables: dict[str, str] = idmap["cables"]
    names = {r["part_num"]: r["name"] for r in parts}

    counts: dict[str, int] = {}
    used_versions: list[str] = []
    seen: set[str] = set()
    for set_num in set_nums:
        versions = [r for r in inventories if r["set_num"] == set_num]
        if not versions:
            raise SystemExit(f"set {set_num} not in {inv_file}")
        inv = max(versions, key=lambda r: int(r["version"]))
        used_versions.append(f"{set_num} (inventory version {inv['version']})")
        for r in inv_parts:
            if r["inventory_id"] != inv["id"] or _truthy(r["is_spare"]):
                continue
            rb = r["part_num"]
            seen.add(rb)
            pid = rb if rb in cables else to_ldraw.get(rb, rb)
            counts[pid] = counts.get(pid, 0) + int(r["quantity"])
    for rb, n in extras.items():
        pid = rb if rb in cables else to_ldraw.get(rb, rb)
        counts[pid] = counts.get(pid, 0) + n

    report = [
        f"looks like a cable but is not in idmap.json cables: {rb} {names[rb]}"
        for rb in sorted(seen)
        if rb not in cables and "cable" in names.get(rb, "").lower()
    ]
    extra_txt = "".join(f" Plus {n} x {rb} bought separately." for rb, n in sorted(extras.items()))
    source = (
        f"Rebrickable CSV downloads, sets {', '.join(used_versions)}, "
        f"downloaded {date}; sha256 {inv_file}={inv_sha}, {ip_file}={ip_sha}, "
        f"{parts_file}={parts_sha}.{extra_txt} Spare parts excluded; counts summed over "
        "colours and sets. Terms: data/inventories/NOTICE.md."
    )
    out = {
        "id": kit_id,
        "name": name,
        "source": source,
        "lines": [{"ldraw_id": k, "qty": v} for k, v in sorted(counts.items())],
    }
    return out, report


def _extra(s: str) -> tuple[str, int]:
    pid, _, n = s.partition("=")
    return pid, int(n or 1)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--downloads", type=Path, required=True)
    p.add_argument("--set", action="append", dest="sets", help="Rebrickable set, repeatable")
    p.add_argument("--extra", action="append", default=[], help="loose part ID=QTY, repeatable")
    p.add_argument("--id", default="45544-45560", help="kit id and file name")
    p.add_argument("--name", default=DEFAULT_NAME)
    p.add_argument("--date", default=dt.datetime.now(dt.UTC).date().isoformat(), help="download date")
    p.add_argument("--out", type=Path, help="default data/inventories/<id>.json")
    a = p.parse_args(argv)
    sets = a.sets or DEFAULT_SETS
    extras = dict(map(_extra, a.extra)) if a.extra or a.sets else DEFAULT_EXTRAS
    out_path = a.out or DATA / "inventories" / f"{a.id}.json"

    out, report = import_sets(a.downloads, sets, extras, a.date, a.id, a.name)
    sys.path.insert(0, str(ROOT / "src"))
    from botspawn.inventory.catalog import expand_assemblies, load_catalog
    from botspawn.modules.library import LIBRARY

    catalog = load_catalog()
    have = {l["ldraw_id"] for l in out["lines"]}
    report += [f"not in data/parts.json: {pid}" for pid in sorted(have - set(catalog._parts))]
    used: set[str] = set()
    for m in LIBRARY.values():
        try:
            used |= set(m.resolve_with_defaults({}).parts)
        except Exception as e:  # noqa: BLE001
            report.append(f"could not resolve {m.info.id} with defaults: {e}")
    used = {s for pid in used for s in expand_assemblies({pid: 1})}
    report += [f"used by a module, missing from the kit: {pid}" for pid in sorted(used - have)]

    out_path.write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {out_path}: {len(out['lines'])} lines, {sum(l['qty'] for l in out['lines'])} parts")
    for line in report:
        print("  " + line)
    print("Record Rebrickable's terms in data/inventories/NOTICE.md before committing.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
