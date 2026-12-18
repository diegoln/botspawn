"""Collect the LDraw files the step-1 parts need, and extract the geometry table.

Not a runtime module (docs/design/01-geometry.md, "The committed library
files"). Two modes:

    python scripts/extract_geometry.py collect --library DIR --shadow DIR
        [--release NAME] [--archive complete.zip] [--shadow-commit SHA]

        Run by the owner, on a machine with a full LDraw library (unzipped
        complete.zip) and a clone of the LDCad shadow library. Copies the
        dependency closure of the parts in data/geometry/lock.json into
        data/ldraw/, writes data/ldraw/MANIFEST.json, copies the licence files,
        and records the pins in lock.json.

    python scripts/extract_geometry.py extract

        Any session. Reads only data/ldraw/ and data/overrides/, checks the
        manifest hashes, and writes data/geometry/table.json. Needs the
        `geometry` extra (pyldraw3).

data/ldraw/ layout:

    library/LDConfig.ldr, library/parts/..., library/p/...   official files
    shadow/...                                               LDCad shadow files
    MANIFEST.json                                            path, size, SHA-256
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
LOCK = DATA / "geometry" / "lock.json"
OUT = DATA / "ldraw"

# Where a reference in a type-1 line is looked up, in order (LDraw spec).
SEARCH_DIRS = ("parts", "p")
LICENCE_FILES = ("CAreadme.txt", "CAlicense.txt", "CAlicense4.txt", "LICENSE", "LICENSE.md", "README.md")
_SNAP_INCL_REF = re.compile(r"\[ref=([^\]]+)\]", re.IGNORECASE)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _norm(name: str) -> str:
    """LDraw names are case-insensitive and may use backslashes."""
    return name.strip().replace("\\", "/").lower()


class Tree:
    """A case-insensitive index of a library tree: lower-case relative path ->
    real path."""

    def __init__(self, root: Path):
        self.root = root
        self.files: dict[str, Path] = {}
        for p in root.rglob("*"):
            if p.is_file():
                self.files[_norm(str(p.relative_to(root)))] = p

    def find(self, rel: str) -> tuple[str, Path] | None:
        key = _norm(rel)
        hit = self.files.get(key)
        return (key, hit) if hit else None

    def resolve(self, ref: str, prefixes: tuple[str, ...] = SEARCH_DIRS) -> tuple[str, Path] | None:
        """A reference from a type-1 line, looked up under each search dir."""
        for d in prefixes:
            hit = self.find(f"{d}/{ref}")
            if hit:
                return hit
        return None


def _type1_refs(text: str) -> list[str]:
    refs = []
    for line in text.splitlines():
        tok = line.split()
        if len(tok) >= 15 and tok[0] == "1":
            refs.append(" ".join(tok[14:]))
    return refs


def _shadow_refs(text: str) -> list[str]:
    refs = []
    for line in text.splitlines():
        if line.lstrip().startswith("0 !LDCAD SNAP_INCL"):
            refs += _SNAP_INCL_REF.findall(line)
    return refs


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def shadow_root(shadow: Path) -> Path:
    """The shadow library mirrors the official tree, under offLib/ in its repo."""
    return shadow / "offLib" if (shadow / "offLib").is_dir() else shadow


def closure(library: Path, shadow: Path, parts: list[str]) -> tuple[dict[str, Path], dict[str, Path], list[str]]:
    """Official files and shadow files the parts need, and what is missing.

    Returns ({rel: src} official, {rel: src} shadow, [missing references]).
    """
    lib, sh = Tree(library), Tree(shadow_root(shadow))
    official: dict[str, Path] = {}
    shadowed: dict[str, Path] = {}
    missing: list[str] = []

    queue: list[tuple[str, Path]] = []
    for pid in parts:
        hit = lib.find(f"parts/{pid}.dat")
        if hit is None:
            missing.append(f"parts/{pid}.dat")
        else:
            queue.append(hit)
    while queue:
        rel, src = queue.pop()
        if rel in official:
            continue
        official[rel] = src
        for ref in _type1_refs(_read(src)):
            hit = lib.resolve(ref)
            if hit is None:
                missing.append(f"{ref} (from {rel})")
            elif hit[0] not in official:
                queue.append(hit)

    # Shadow files for every official file that has one, and what they include.
    squeue = [h for h in (sh.find(rel) for rel in official) if h]
    while squeue:
        rel, src = squeue.pop()
        if rel in shadowed:
            continue
        shadowed[rel] = src
        for ref in _shadow_refs(_read(src)):
            hit = sh.resolve(ref)
            if hit is None:
                missing.append(f"shadow {ref} (from {rel})")
            elif hit[0] not in shadowed:
                squeue.append(hit)
    return official, shadowed, sorted(set(missing))


def write_manifest(out: Path) -> dict:
    files = {}
    for p in sorted(out.rglob("*")):
        rel = p.relative_to(out).as_posix()
        if p.is_file() and rel != "MANIFEST.json":
            files[rel] = {"size": p.stat().st_size, "sha256": _sha256(p)}
    manifest = {"schema_version": 1, "files": files}
    (out / "MANIFEST.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    return manifest


def check_manifest(out: Path) -> list[str]:
    """Files that differ from MANIFEST.json, or are missing or extra."""
    mpath = out / "MANIFEST.json"
    if not mpath.exists():
        return [f"{mpath} is missing: run collect first"]
    want = json.loads(mpath.read_text())["files"]
    problems = []
    have = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()} - {"MANIFEST.json"}
    for rel in sorted(set(want) - have):
        problems.append(f"missing: {rel}")
    for rel in sorted(have - set(want)):
        problems.append(f"not in manifest: {rel}")
    for rel in sorted(have & set(want)):
        if _sha256(out / rel) != want[rel]["sha256"]:
            problems.append(f"changed: {rel}")
    return problems


def _git_head(path: Path) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"], capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return r.stdout.strip() or None


def collect(
    library: Path,
    shadow: Path,
    out: Path = OUT,
    lock_path: Path = LOCK,
    release: str | None = None,
    archive: Path | None = None,
    shadow_commit: str | None = None,
) -> int:
    lock = json.loads(lock_path.read_text())
    parts = sorted(lock["parts"])
    official, shadowed, missing = closure(library, shadow, parts)
    if missing:
        print("These references were not found; nothing was written:", file=sys.stderr)
        for m in missing:
            print(f"  {m}", file=sys.stderr)
        return 1

    for sub in ("library", "shadow"):  # a fresh copy, so removed parts leave no files
        if (out / sub).exists():
            shutil.rmtree(out / sub)
    for rel, src in official.items():
        dst = out / "library" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    for rel, src in shadowed.items():
        dst = out / "shadow" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    ldconfig = Tree(library).find("LDConfig.ldr")
    if ldconfig:
        shutil.copy2(ldconfig[1], out / "library" / "LDConfig.ldr")
    licences = []
    for name in LICENCE_FILES:
        for src_root, sub in ((library, "library"), (shadow, "shadow")):
            src = src_root / name
            if src.is_file():
                shutil.copy2(src, out / sub / name)
                licences.append(f"{sub}/{name}")
    write_manifest(out)

    lock["ldraw"]["release"] = release or lock["ldraw"].get("release")
    if archive is not None:
        lock["ldraw"]["archive_sha256"] = _sha256(archive)
    lock["shadow"]["commit"] = shadow_commit or _git_head(shadow) or lock["shadow"].get("commit")
    lock_path.write_text(json.dumps(lock, indent=1) + "\n")

    print(f"Copied {len(official)} official files and {len(shadowed)} shadow files into {out}.")
    print(f"Licence files copied: {', '.join(licences) or 'none found'}.")
    unpinned = [k for k, v in (("ldraw release", lock["ldraw"]["release"]),
                               ("ldraw archive_sha256", lock["ldraw"]["archive_sha256"]),
                               ("shadow commit", lock["shadow"]["commit"])) if not v]
    if unpinned:
        print(f"Not pinned yet: {', '.join(unpinned)} (pass --release, --archive, --shadow-commit).")
    print("Check data/ldraw/NOTICE.md against the licence files, then commit data/ldraw and lock.json.")
    return 0


# --------------------------------------------------------------------------
# extract: data/ldraw -> data/geometry/table.json
# --------------------------------------------------------------------------
TABLE = DATA / "geometry" / "table.json"
OVERRIDES = DATA / "overrides"
KINDS = ("pin", "pin_hole", "axle", "axle_hole")  # what shadow features give us
FEMALE = {"pin_hole", "axle_hole", "round_hole_axle_ok"}
MALE = {"pin", "axle", "ball"}
KIND_ORDER = ("pin", "pin_hole", "axle", "axle_hole", "round_hole_axle_ok", "ball", "ball_socket")
_GEAR = re.compile(r"Gear (\d+) Tooth( Double Bevel)?", re.IGNORECASE)


class ExtractError(Exception):
    pass


def _half(v: float, what: str) -> int:
    """LDU -> integer half-LDU; LDraw data is exact to well under 0.05 LDU."""
    h = round(v * 2)
    if abs(v * 2 - h) > 0.1:
        raise ExtractError(f"{what}: {v} LDU is not on the half-LDU grid")
    return int(h)


def _unit(v, what: str) -> tuple[int, int, int]:
    r = tuple(round(c) for c in v)
    if sorted(abs(c) for c in r) != [0, 0, 1] or any(abs(a - b) > 1e-3 for a, b in zip(v, r)):
        raise ExtractError(f"{what}: axis {tuple(v)} is not axis-aligned")
    return r  # type: ignore[return-value]


def _ref_axis(z: tuple[int, int, int]) -> list[int]:
    """The connector's x axis: the first positive unit axis not along z."""
    i = next(k for k in range(3) if z[k] == 0)
    return [1 if k == i else 0 for k in range(3)]


def _open_library(out: Path, tmp: Path):
    """pyldraw3's Parts over a copy of data/ldraw/library with a generated
    parts.lst (Parts needs one), plus the shadow tree."""
    from ldraw.parts import Parts

    lib = tmp / "library"
    shutil.copytree(out / "library", lib)
    lines = []
    for f in sorted((lib / "parts").glob("*.dat")):
        first = _read(f).splitlines()[0] if _read(f) else "0"
        lines.append(f"{f.name:<20}{first[2:].strip()}")
    (lib / "parts.lst").write_text("\n".join(lines) + "\n")
    parts = Parts(str(lib / "parts.lst"))
    parts.add_connection_shadow(str(out / "shadow"))
    return parts, lib


def _segments(features, pid: str) -> list[tuple[str, int, tuple[float, float], tuple[float, float, float]]]:
    """Shadow features as (kind, axis index, (lo, hi) along it, a point on the line)."""
    segs = []
    for f in features:
        if f.source.value != "ldcad_shadow" or f.kind.value not in KINDS:
            continue
        if (f.name or "").startswith("craneArm"):  # LDCad's beam-to-beam snap, not a connector
            continue
        rows = f.frame.rows
        ax = _unit((rows[0][1], rows[1][1], rows[2][1]), f"{pid} {f.kind.value}")
        i = next(k for k in range(3) if ax[k])
        p = (f.position.x, f.position.y, f.position.z)
        length = float(f.profile.length)
        a = p[i] - length / 2 if f.profile.centered else (p[i] if ax[i] > 0 else p[i] - length)
        segs.append((f.kind.value, i, (a, a + length), p))
    return segs


def _merge(segs, pid: str) -> list[dict]:
    """Collinear features of one kind that touch or overlap become one
    connector: two half-depth features of a through hole, a pin's halves and
    the whole pin, duplicate snaps from nested shadow files."""
    groups: dict[tuple, list[tuple[float, float]]] = {}
    for kind, i, span, p in segs:
        line = tuple(_half(p[k], f"{pid} position") for k in range(3) if k != i)
        groups.setdefault((kind, i, line), []).append(span)
    # LDCad gives pins and axles a coaxial female cylinder too (for its own
    # internal fits); a part's hole on the line of its own pin is not a hole.
    male_lines = {(i, line) for (kind, i, line) in groups if kind in MALE}
    connectors = []
    for (kind, i, line), spans in groups.items():
        if kind in FEMALE and (i, line) in male_lines:
            continue
        spans.sort()
        merged: list[list[float]] = []
        for lo, hi in spans:
            if merged and lo <= merged[-1][1] + 0.5:
                merged[-1][1] = max(merged[-1][1], hi)
            else:
                merged.append([lo, hi])
        for lo, hi in merged:
            z = tuple(1 if k == i else 0 for k in range(3))
            # Along the axis, positions are rounded to the half-LDU grid (a
            # blind hole may be, say, 19.25 LDU deep); across it they must be
            # exact, which _half checked when grouping.
            it = iter(line)
            pos = [next(it) if k != i else 0 for k in range(3)]
            pos[i] = round(lo * 2) if kind in MALE else round(lo + hi)  # centre, in half-LDU
            connectors.append({"kind": kind, "pos": pos, "z": list(z), "x": _ref_axis(z),
                               "length": round((hi - lo) * 2), "source": "shadow"})
    return connectors


def _sort(connectors: list[dict]) -> list[dict]:
    return sorted(connectors, key=lambda c: (KIND_ORDER.index(c["kind"]), *c["pos"], *c["z"]))


_HOLE_PRIMITIVE = re.compile(r"^(peghole|npeghol\w*|beamhole|connhole|axlehol\w*|axl\dhol\w*)\.dat$")


def _hole_primitives(tree: Tree, name: str, cache: dict) -> list:
    """(origin, axis) of every official hole primitive a part uses, in the
    part's frame. A hole primitive's axis is its local Y. pyldraw3's own
    primitive features are not used: it reports beamhole.dat 10 LDU off."""
    key = _norm(name)
    if key in cache:
        return cache[key]
    hit = tree.find(name) or tree.resolve(name)
    if hit is None:
        raise ExtractError(f"primitives: {name} not found")
    out = []
    for line in _read(hit[1]).splitlines():
        t = line.split()
        if len(t) >= 15 and t[0] == "1":
            v = [float(x) for x in t[2:14]]
            pos, m = v[:3], [v[3:6], v[6:9], v[9:12]]
            ref = " ".join(t[14:])
            if _HOLE_PRIMITIVE.match(_norm(ref).split("/")[-1]):
                out.append((pos, [m[0][1], m[1][1], m[2][1]]))
            else:
                for o, a in _hole_primitives(tree, ref, cache):
                    out.append(([sum(m[r][k] * o[k] for k in range(3)) + pos[r] for r in range(3)],
                                [sum(m[r][k] * a[k] for k in range(3)) for r in range(3)]))
    cache[key] = out
    return out


def _on_primitive(c: dict, primitives: list) -> bool:
    """An override hole lies on an official hole primitive: parallel to it,
    and its centre within 0.5 LDU of the primitive's line."""
    i = next(k for k in range(3) if c["z"][k])
    centre = [v / 2 for v in c["pos"]]
    for origin, axis in primitives:
        n = sum(a * a for a in axis) ** 0.5
        if n == 0 or abs(abs(axis[i]) / n - 1) > 1e-6:
            continue
        if all(abs(origin[k] - centre[k]) <= 0.5 for k in range(3) if k != i):
            return True
    return False


# Triangles, for boxes. pyldraw3 gives vertices; boxes clipped to a region
# need the triangles themselves.
def _mul(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(3)) for c in range(3)] for r in range(3)]


def _triangles(tree: Tree, name: str, cache: dict) -> list:
    key = _norm(name)
    if key in cache:
        return cache[key]
    hit = tree.find(name) or tree.resolve(name)
    if hit is None:
        raise ExtractError(f"triangles: {name} not found")
    out = []
    for line in _read(hit[1]).splitlines():
        t = line.split()
        if not t:
            continue
        if t[0] == "1" and len(t) >= 15:
            v = [float(x) for x in t[2:14]]
            pos, m = v[:3], [v[3:6], v[6:9], v[9:12]]
            for tri in _triangles(tree, " ".join(t[14:]), cache):
                out.append([[sum(m[r][k] * q[k] for k in range(3)) + pos[r] for r in range(3)] for q in tri])
        elif t[0] in ("3", "4"):
            n = int(t[0])
            pts = [[float(x) for x in t[2 + 3 * j: 5 + 3 * j]] for j in range(n)]
            out.append(pts[:3])
            if n == 4:
                out.append([pts[0], pts[2], pts[3]])
    cache[key] = out
    return out


def _clip(poly: list, axis: int, bound: float, keep_above: bool) -> list:
    """Sutherland-Hodgman against one axis-aligned plane."""
    res = []
    for j, cur in enumerate(poly):
        prev = poly[j - 1]
        ci = cur[axis] >= bound if keep_above else cur[axis] <= bound
        pi = prev[axis] >= bound if keep_above else prev[axis] <= bound
        if ci != pi:
            t = (bound - prev[axis]) / (cur[axis] - prev[axis])
            res.append([prev[k] + t * (cur[k] - prev[k]) for k in range(3)])
        if ci:
            res.append(cur)
    return res


def _box(tris: list, region=None) -> dict | None:
    lo, hi = [float("inf")] * 3, [float("-inf")] * 3
    for tri in tris:
        poly = tri
        if region is not None:
            for k in range(3):
                if region.min[k] is not None and poly:
                    poly = _clip(poly, k, region.min[k] / 2, True)
                if region.max[k] is not None and poly:
                    poly = _clip(poly, k, region.max[k] / 2, False)
        for q in poly:
            for k in range(3):
                lo[k], hi[k] = min(lo[k], q[k]), max(hi[k], q[k])
    if lo[0] == float("inf"):
        return None
    import math
    return {"min": [math.floor(v * 2) for v in lo], "max": [math.ceil(v * 2) for v in hi]}


def _boxes(pid: str, tris: list, split) -> list[dict]:
    if split is None:
        return [_box(tris)]
    for tri in tris:
        for q in tri:
            if not any(r.contains(tuple(v * 2 for v in q), slack=0.01) for r in split.regions):
                raise ExtractError(f"{pid}: vertex {q} is in none of the regions in boxes.json")
    boxes = [_box(tris, r) for r in split.regions]
    if any(b is None for b in boxes):
        raise ExtractError(f"{pid}: a region in boxes.json holds no triangles")
    return boxes


def build_part(pid: str, parts, tree: Tree, overrides, splits, cache: dict, pcache: dict) -> dict:
    from ldraw.part_geometry import part_geometry

    g = part_geometry(parts, pid)
    connectors = _merge(_segments(g.connections, pid), pid)
    record = overrides.parts.get(pid)
    if record is not None:
        for c in record.connectors:
            d = c.model_dump()
            if d["kind"] in FEMALE and not _on_primitive(d, _hole_primitives(tree, f"parts/{pid}.dat", pcache)):
                raise ExtractError(f"{pid}: override {d['kind']} at {d['pos']} (half-LDU) is on no official "
                                   "hole primitive within 0.5 LDU")
            connectors.append(d)
    connectors = _sort(connectors)
    tris = _triangles(tree, f"parts/{pid}.dat", cache)
    out: dict = {"ldraw_id": pid, "connectors": connectors,
                 "boxes": _boxes(pid, tris, splits.parts.get(pid)), "anchor": 1}
    gear = record.gear.model_dump() if record is not None and record.gear is not None else None
    m = _GEAR.search(_read(tree.find(f"parts/{pid}.dat")[1]).splitlines()[0])
    if gear is None and m:
        # The gear's centre is on the axle hole whose line passes through the
        # part's origin (the 36-tooth gear has three axle holes).
        holes = [c for c in connectors if c["kind"] == "axle_hole"
                 and all(c["pos"][k] == 0 for k in range(3) if not c["z"][k])]
        if len(holes) != 1:
            raise ExtractError(f"{pid}: a gear needs one axle hole through its origin, found {len(holes)}")
        gear = {"teeth": int(m.group(1)), "kind": "double_bevel" if m.group(2) else "spur",
                "centre": holes[0]["pos"], "axis": holes[0]["z"]}
    if gear is not None:
        out["gear"] = gear
    return out


def _dump(obj) -> str:
    return json.dumps(obj, indent=1) + "\n"


def build_table(out: Path = OUT, lock_path: Path = LOCK, overrides_dir: Path = OVERRIDES) -> dict:
    import tempfile
    from importlib.metadata import version

    sys.path.insert(0, str(ROOT / "src"))
    from botspawn.geometry.table import GeometryTable, load_box_splits, load_overrides

    lock = json.loads(lock_path.read_text())
    overrides = load_overrides(overrides_dir / "ev3.json")
    splits = load_box_splits(overrides_dir / "boxes.json")
    for name, f in (("ev3.json", overrides), ("boxes.json", splits)):
        unknown = set(f.parts) - set(lock["parts"])
        if unknown:
            raise ExtractError(f"{name} lists parts that are not in lock.json: {sorted(unknown)}")
    with tempfile.TemporaryDirectory() as tmp:
        parts, lib = _open_library(out, Path(tmp))
        tree, cache, pcache = Tree(lib), {}, {}
        table_parts = {pid: build_part(pid, parts, tree, overrides, splits, cache, pcache) for pid in sorted(lock["parts"])}
    table = {
        "schema_version": 1,
        "inputs": {
            "manifest_sha256": _sha256(out / "MANIFEST.json"),
            "ev3_overrides_sha256": _sha256(overrides_dir / "ev3.json"),
            "box_splits_sha256": _sha256(overrides_dir / "boxes.json"),
            "lock_sha256": _sha256(lock_path),
            "pyldraw3": version("pyldraw3"),
        },
        "example": {
            "ldraw_id": "EXAMPLE",
            "connectors": [{"kind": "pin_hole", "pos": [0, 0, 0], "z": [0, 1, 0], "x": [1, 0, 0],
                            "length": 40, "source": "shadow"}],
            "boxes": [{"min": [-20, -20, -20], "max": [20, 20, 20]}],
            "anchor": 1,
        },
        "parts": table_parts,
    }
    GeometryTable.model_validate(table)  # the runtime model must load what we write
    return table


def extract(out: Path = OUT, table_path: Path = TABLE) -> int:
    problems = check_manifest(out)
    if problems:
        print("data/ldraw does not match its manifest:", file=sys.stderr)
        for p in problems:
            print(f"  {p}", file=sys.stderr)
        return 1
    try:
        import ldraw  # noqa: F401  (pyldraw3, the geometry extra)
    except ImportError:
        print("extract needs pyldraw3: run `uv sync --extra geometry` first.", file=sys.stderr)
        return 2
    try:
        table = build_table(out)
    except ExtractError as e:
        print(f"extract: {e}; nothing was written.", file=sys.stderr)
        return 1
    table_path.write_text(_dump(table))
    n = sum(len(p["connectors"]) for p in table["parts"].values())
    print(f"Wrote {table_path.relative_to(ROOT)}: {len(table['parts'])} parts, {n} connectors.")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)
    c = sub.add_parser("collect", help="copy the parts' closure from a full library (owner)")
    c.add_argument("--library", type=Path, required=True, help="unzipped LDraw complete.zip (the folder with parts/ and p/)")
    c.add_argument("--shadow", type=Path, required=True, help="clone of the LDCad shadow library")
    c.add_argument("--release", help="LDraw release name, e.g. 2026-01")
    c.add_argument("--archive", type=Path, help="the complete.zip the library came from, to pin its SHA-256")
    c.add_argument("--shadow-commit", help="shadow library commit, if --shadow is not a git clone")
    sub.add_parser("extract", help="write data/geometry/table.json from data/ldraw")
    args = ap.parse_args(argv)
    if args.mode == "collect":
        return collect(args.library, args.shadow, release=args.release, archive=args.archive,
                       shadow_commit=args.shadow_commit)
    return extract()


if __name__ == "__main__":
    sys.exit(main())
