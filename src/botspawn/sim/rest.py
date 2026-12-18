"""Where a walker rests (docs/design/02-legs.md, "Tier 1", step 4).

Points are (right, forward, up) in studs. The robot rests on a facet of the
lower convex hull of its contact points: a facet is stable when the centre
of mass, projected along the facet's normal, falls inside it, and of the
stable facets the robot takes the one with the least tilt. Pure Python.
"""

from __future__ import annotations

import math
from itertools import combinations

from pydantic import BaseModel, ConfigDict

Vec = tuple[float, float, float]

HULL_EPS_STUDS = 1e-6
"""A contact this far below a facet still counts as on it (rounding)."""


class Rest(BaseModel):
    model_config = ConfigDict(frozen=True)

    tilt_deg: float
    feet: tuple[int, ...]  # indices of the contacts within the contact tolerance of the facet
    clearance_studs: float | None  # lowest body point above the facet; None without body points
    normal: Vec
    origin: Vec


def _sub(a: Vec, b: Vec) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _inside(p: Vec, a: Vec, b: Vec, c: Vec, n: Vec) -> bool:
    """p (in the triangle's plane) is inside or on the triangle, whichever
    way round its corners run."""
    sides = [_dot(_cross(_sub(v, u), _sub(p, u)), n) for u, v in ((a, b), (b, c), (c, a))]
    return all(x >= -1e-9 for x in sides) or all(x <= 1e-9 for x in sides)


def lower_facets(contacts: list[Vec]) -> list[tuple[tuple[int, int, int], Vec]]:
    """Triangles of contacts with every other contact on or above them, and
    each one's upward unit normal."""
    out = []
    for i, j, k in combinations(range(len(contacts)), 3):
        a, b, c = contacts[i], contacts[j], contacts[k]
        n = _cross(_sub(b, a), _sub(c, a))
        size = math.sqrt(_dot(n, n))
        if size < 1e-9:
            continue
        n = tuple(x / size for x in n)
        if n[2] < 0:
            n = (-n[0], -n[1], -n[2])
        if n[2] <= 1e-9:
            continue  # a vertical facet carries nothing
        if all(_dot(_sub(q, a), n) >= -HULL_EPS_STUDS for q in contacts):
            out.append(((i, j, k), n))
    return out


def rest(contacts: list[Vec], com: Vec, body: list[Vec], contact_tol_studs: float) -> Rest | None:
    """The facet the robot rests on, or None when no facet is stable (it
    tips)."""
    best: Rest | None = None
    for (i, j, k), n in lower_facets(contacts):
        a, b, c = contacts[i], contacts[j], contacts[k]
        p = _sub(com, tuple(x * _dot(_sub(com, a), n) for x in n))
        if not _inside(p, a, b, c, n):
            continue
        tilt = math.degrees(math.acos(min(1.0, n[2])))
        if best is not None and tilt >= best.tilt_deg:
            continue
        feet = tuple(m for m, q in enumerate(contacts) if abs(_dot(_sub(q, a), n)) <= contact_tol_studs)
        clearance = min((_dot(_sub(q, a), n) for q in body), default=None)
        best = Rest(tilt_deg=tilt, feet=feet, clearance_studs=clearance, normal=n, origin=a)
    return best
