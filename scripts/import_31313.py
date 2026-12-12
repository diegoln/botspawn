"""One-off import of the real 31313 inventory from Rebrickable's CSV downloads.

Not a runtime module: its output, data/inventories/31313.json, is committed.

    python scripts/import_31313.py --downloads DIR [--set 31313-1] [--date YYYY-MM-DD]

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


def import_set(downloads: Path, set_num: str, date: str) -> tuple[dict, list[str]]:
    inventories, inv_file, inv_sha = _open(downloads, "inventories")
    inv_parts, ip_file, ip_sha = _open(downloads, "inventory_parts")
    parts, parts_file, parts_sha = _open(downloads, "parts")
    idmap = json.loads((DATA / "idmap.json").read_text())
    to_ldraw: dict[str, str] = idmap["rebrickable_to_ldraw"]
    cables: dict[str, str] = idmap["cables"]
    names = {r["part_num"]: r["name"] for r in parts}

    versions = [r for r in inventories if r["set_num"] == set_num]
    if not versions:
        raise SystemExit(f"set {set_num} not in {inv_file}")
    inv = max(versions, key=lambda r: int(r["version"]))

    counts: dict[str, int] = {}
    for r in inv_parts:
        if r["inventory_id"] != inv["id"] or _truthy(r["is_spare"]):
            continue
        rb = r["part_num"]
        pid = rb if rb in cables else to_ldraw.get(rb, rb)
        counts[pid] = counts.get(pid, 0) + int(r["quantity"])

    report = []
    for rb in sorted({r["part_num"] for r in inv_parts if r["inventory_id"] == inv["id"]}):
        if rb not in cables and "cable" in names.get(rb, "").lower():
            report.append(f"looks like a cable but is not in idmap.json cables: {rb} {names[rb]}")

    source = (
        f"Rebrickable CSV downloads, set {set_num} inventory version {inv['version']}, "
        f"downloaded {date}; sha256 {inv_file}={inv_sha}, {ip_file}={ip_sha}, "
        f"{parts_file}={parts_sha}. Spare parts excluded; counts summed over colours. "
        "Terms: data/inventories/NOTICE.md."
    )
    out = {
        "id": set_num.split("-")[0],
        "name": "LEGO MINDSTORMS EV3 (retail, 31313)",
        "source": source,
        "lines": [{"ldraw_id": k, "qty": v} for k, v in sorted(counts.items())],
    }
    return out, report


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--downloads", type=Path, required=True)
    p.add_argument("--set", default="31313-1")
    p.add_argument("--date", default=dt.date.today().isoformat(), help="download date")
    p.add_argument("--out", type=Path, default=DATA / "inventories" / "31313.json")
    a = p.parse_args(argv)

    out, report = import_set(a.downloads, a.set, a.date)
    sys.path.insert(0, str(ROOT / "src"))
    from botspawn.inventory.catalog import load_catalog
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
    report += [f"used by a module, missing from the kit: {pid}" for pid in sorted(used - have)]

    a.out.write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {a.out}: {len(out['lines'])} lines, {sum(l['qty'] for l in out['lines'])} parts")
    for line in report:
        print("  " + line)
    print("Record Rebrickable's terms in data/inventories/NOTICE.md before committing.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
