"""What tier 1 writes for people and for later steps (docs/design/02-legs.md,
"Outputs"): `tier1.json`, `mechanism.json` and the printed leg sheet
`foot_path.svg`.

Pure Python: the CLI hands in what the module and the validators produced,
so this module imports nothing from `modules/`.
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any
from xml.sax.saxutils import escape

from botspawn.model.linkage import CONTACT_TOL_STUDS, foot_path, lambda_linkage, solve
from botspawn.model.mechanism import LegSheet, MechanismFragment, PlanarMechanism
from botspawn.sim.kinematic import FOOT_DROP_STUDS, Tier1Result, shaft_angles

TIER1_SCHEMA = 1
MECHANISM_SCHEMA = 0  # no stable schema until step 4 (docs/design/02-legs.md)
MM_PER_STUD = 8.0
SCALE_BAR_STUDS = 10
HOLE_MM = 4.8
MARGIN_STUDS = 2.0
SHEET_MIN_WIDTH_MM = 170.0  # room for the scale bar's label and the parts list


def spec_hash(spec: Any) -> str:
    """sha256 of the spec's canonical JSON."""
    data = spec.model_dump(mode="json") if hasattr(spec, "model_dump") else spec
    text = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# tier1.json
# --------------------------------------------------------------------------


def _round(x: float | None, nd: int = 3) -> float | None:
    return None if x is None else round(x, nd)


def _feet(mech: PlanarMechanism, left_deg: float, side_phase_deg: float) -> dict[str, dict[str, Any]]:
    """Each leg's foot hole (right, forward, up, studs), its contact point
    and its transmission angle at these crank angles."""
    angles = shaft_angles(mech, left_deg, side_phase_deg)
    out: dict[str, dict[str, Any]] = {}
    for spot in mech.legs:
        shaft = angles[spot.crankshaft]
        a = 180.0 - shaft if spot.back else shaft
        s = solve(lambda_linkage(spot.template), a)
        if s is None:
            out[spot.id] = {"closes": False}
            continue
        u, v = s.points["foot"]
        fwd = spot.crank_fwd_studs + (-u if spot.back else u)
        up = spot.crank_up_studs + v
        out[spot.id] = {
            "closes": True,
            "foot": [_round(spot.right_studs), _round(fwd), _round(up)],
            "contact_up": _round(up - FOOT_DROP_STUDS),
            "transmission_deg": _round(min(s.transmission_deg.values()), 2),
        }
    return out


def tier1_json(results: dict[str, Tier1Result], mechs: dict[str, PlanarMechanism]) -> dict[str, Any]:
    """Per instance: the summary numbers, the sub-checks, every finding with
    its phase, every rest sample (side phase, centre of mass, crank angle,
    rock, the feet that carry the robot, clearance) and, per side phase and
    crank angle, each foot's position and each leg's transmission angle."""
    instances: dict[str, Any] = {}
    for inst, res in results.items():
        mech = mechs[inst]
        # The feet depend on the crank angles only, not on the centre of
        # mass, so they are listed once per (side phase, crank angle).
        seen: set[tuple[float, float]] = set()
        feet_at = []
        for s in res.samples:
            key = (s.side_phase_deg, s.phase_deg)
            if key not in seen:
                seen.add(key)
                feet_at.append({"side_phase_deg": key[0], "phase_deg": key[1],
                                "legs": _feet(mech, s.phase_deg, s.side_phase_deg)})
        body = res.model_dump(mode="json", exclude={"samples", "findings", "sub"})
        body["sub"] = [c.model_dump(mode="json") for c in res.sub]
        body["findings"] = [f.model_dump(mode="json") for f in res.findings]
        body["samples"] = [s.model_dump(mode="json") for s in res.samples]
        body["feet_at"] = feet_at
        instances[inst] = body
    return {"schema_version": TIER1_SCHEMA, "instances": instances}


# --------------------------------------------------------------------------
# mechanism.json
# --------------------------------------------------------------------------


def mechanism_json(
    spec: Any,
    geometry: str,
    fragments: dict[str, MechanismFragment | None],
    not_placed: dict[str, str],
) -> dict[str, Any]:
    """The fragments with the spec hash and the geometry fingerprint. An
    instance that could not be placed has `null` and the reason."""
    out: dict[str, Any] = {}
    for inst, frag in fragments.items():
        out[inst] = (
            {"placed": True, "fragment": frag.model_dump(mode="json")}
            if frag is not None
            else {"placed": False, "reason": not_placed.get(inst, "not placed")}
        )
    return {
        "schema_version": MECHANISM_SCHEMA,
        "spec": getattr(spec, "name", None),
        "spec_hash": spec_hash(spec),
        "geometry": geometry,
        "instances": out,
    }


# --------------------------------------------------------------------------
# foot_path.svg
# --------------------------------------------------------------------------


def _fmt(x: float) -> str:
    s = f"{x:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def foot_path_svg(sheet: LegSheet, part_names: dict[str, str] | None = None, title: str = "") -> str:
    """The front leg's foot path in its leg frame at 1:1 (1 stud = 8 mm, SVG
    units in mm): the path, its stance segment, the crankshaft, the rocker
    pivot and the side frame's holes, the leg drawn at crank angle 0, one
    leg's parts and a 10-stud (80 mm) scale bar. Print at 100 %."""
    t = sheet.template
    path = foot_path(t)
    if path is None:
        raise ValueError("the leg does not close over a full turn, so it has no foot path")
    feet = [s.points["foot"] for s in path]
    y_min = min(y for _, y in feet)
    stance = [y <= y_min + CONTACT_TOL_STUDS for _, y in feet]

    xs = [x for x, _ in feet] + [h.x for h in sheet.holes] + [0.0, float(t.pivot_dx)]
    ys = [y for _, y in feet] + [h.y for h in sheet.holes] + [0.0, float(t.pivot_dy)]
    x0, x1 = min(xs) - MARGIN_STUDS, max(xs) + MARGIN_STUDS
    y0, y1 = min(ys) - MARGIN_STUDS, max(ys) + MARGIN_STUDS
    names = part_names or {}
    text_lines = [title or "Front leg, foot path at 1:1",
                  ("Blue: the foot's path. Orange: stance, the foot on the ground. "
                   "Circles: side frame holes."),
                  "Grey: the leg at crank angle 0. Dashed: the crank pin's circle. One leg's parts:"]
    text_lines += [f"{n} x {names.get(pid, pid)} ({pid})" for pid, n in sorted(sheet.parts.items())]
    legend_h = 6.0 * (len(text_lines) + 1)
    plot_w = (x1 - x0) * MM_PER_STUD
    width = max(plot_w, SHEET_MIN_WIDTH_MM)
    plot_h = (y1 - y0) * MM_PER_STUD
    height = plot_h + 14.0 + legend_h

    def px(x: float) -> float:
        return (x - x0) * MM_PER_STUD

    def py(y: float) -> float:
        return (y1 - y) * MM_PER_STUD

    def polyline(points: list[tuple[float, float]], **attrs: str) -> str:
        pts = " ".join(f"{_fmt(px(x))},{_fmt(py(y))}" for x, y in points)
        a = " ".join(f'{k.replace("_", "-")}="{v}"' for k, v in attrs.items())
        return f'<polyline points="{pts}" {a}/>'

    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (f'<svg xmlns="http://www.w3.org/2000/svg" width="{_fmt(width)}mm" height="{_fmt(height)}mm" '
         f'viewBox="0 0 {_fmt(width)} {_fmt(height)}" font-family="sans-serif">'),
        f'<rect x="0" y="0" width="{_fmt(width)}" height="{_fmt(height)}" fill="white"/>',
    ]
    # Stud grid.
    out.append('<g id="grid" stroke="#e6e6e6" stroke-width="0.2">')
    for i in range(math.ceil(x0), math.floor(x1) + 1):
        out.append(f'<line x1="{_fmt(px(i))}" y1="0" x2="{_fmt(px(i))}" y2="{_fmt(plot_h)}"/>')
    for j in range(math.ceil(y0), math.floor(y1) + 1):
        out.append(f'<line x1="0" y1="{_fmt(py(j))}" x2="{_fmt(plot_w)}" y2="{_fmt(py(j))}"/>')
    out.append("</g>")
    # Frame holes.
    out.append('<g id="holes" stroke-width="0.4">')
    for h in sheet.holes:
        fill = {"crankshaft": "#333", "rocker pivot": "#c03"}.get(h.use, "none")
        stroke = "#c03" if h.use == "rocker pivot" else "#333"
        out.append(f'<circle cx="{_fmt(px(h.x))}" cy="{_fmt(py(h.y))}" r="{_fmt(HOLE_MM / 2)}" '
                   f'fill="{fill}" stroke="{stroke}"><title>{escape(h.use)}</title></circle>')
    out.append("</g>")
    # The leg at crank angle 0: crank, coupler with the foot arm, rocker.
    s0 = path[0]
    O, B, C, D = (s0.at(j) for j in ("O", "B", "C", "D"))
    foot0 = s0.points["foot"]
    k = t.coupler_span
    corner = (B[0] + t.foot_along * (C[0] - B[0]) / k, B[1] + t.foot_along * (C[1] - B[1]) / k)
    out.append(f'<circle id="crank_circle" cx="{_fmt(px(0))}" cy="{_fmt(py(0))}" '
               f'r="{_fmt(t.crank_span * MM_PER_STUD)}" fill="none" stroke="#999" stroke-width="0.3" '
               f'stroke-dasharray="1.5,1.5"/>')
    out.append('<g id="leg" fill="none" stroke="#7a7a7a" stroke-width="1.2" stroke-linecap="round">')
    out.append(polyline([O, B]))
    out.append(polyline([B, C, corner, foot0] if t.foot_along > k else [B, corner, C]))
    if t.foot_along <= k:
        out.append(polyline([corner, foot0]))
    out.append(polyline([D, C]))
    out.append("</g>")
    # Foot path, then the stance segment over it.
    out.append('<g id="foot_path">')
    out.append(polyline([*feet, feet[0]], fill="none", stroke="#1f5fbf", stroke_width="0.6"))
    runs: list[list[tuple[float, float]]] = []
    n = len(feet)
    start = next((i for i in range(n) if not stance[i]), None)
    if start is None:
        runs = [list(feet)]
    else:
        cur: list[tuple[float, float]] = []
        for k_ in range(1, n + 1):
            i = (start + k_) % n
            if stance[i]:
                cur.append(feet[i])
            elif cur:
                runs.append(cur)
                cur = []
        if cur:
            runs.append(cur)
    for run in runs:
        out.append(polyline(run, id="stance", fill="none", stroke="#e07000", stroke_width="1.6",
                            stroke_linecap="round"))
    out.append("</g>")
    # Labels.
    out.append('<g font-size="3" fill="#333">')
    out.append(f'<text x="{_fmt(px(0) + 3)}" y="{_fmt(py(0) - 3)}">crankshaft</text>')
    out.append(f'<text x="{_fmt(px(D[0]) + 3)}" y="{_fmt(py(D[1]) - 3)}">rocker pivot</text>')
    out.append(f'<text x="{_fmt(px(feet[0][0]) + 3)}" y="{_fmt(py(y_min) + 5)}" fill="#e07000">stance</text>')
    out.append("</g>")
    # Scale bar: 10 studs = 80 mm.
    bar = SCALE_BAR_STUDS * MM_PER_STUD
    by = plot_h + 6.0
    out.append(f'<g id="scale_bar" stroke="#000" stroke-width="0.5">'
               f'<line x1="5" y1="{_fmt(by)}" x2="{_fmt(5 + bar)}" y2="{_fmt(by)}"/>'
               f'<line x1="5" y1="{_fmt(by - 2)}" x2="5" y2="{_fmt(by + 2)}"/>'
               f'<line x1="{_fmt(5 + bar)}" y1="{_fmt(by - 2)}" x2="{_fmt(5 + bar)}" y2="{_fmt(by + 2)}"/>'
               f'<text x="{_fmt(7 + bar)}" y="{_fmt(by + 1)}" font-size="3" stroke="none">'
               f"{SCALE_BAR_STUDS} studs = {_fmt(bar)} mm: print at 100 %</text></g>")
    # Parts list.
    out.append('<g id="parts" font-size="3.5" fill="#000">')
    for i, line in enumerate(text_lines):
        weight = ' font-weight="bold"' if i == 0 else ""
        out.append(f'<text x="5" y="{_fmt(plot_h + 16 + 6 * i)}"{weight}>{escape(line)}</text>')
    out.append("</g>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


__all__ = [
    "MECHANISM_SCHEMA",
    "MM_PER_STUD",
    "SCALE_BAR_STUDS",
    "TIER1_SCHEMA",
    "foot_path_svg",
    "mechanism_json",
    "spec_hash",
    "tier1_json",
]
