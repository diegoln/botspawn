"""Oriented-box overlap by the separating-axis test (docs/design/02-legs.md,
"Collision: one oriented-box primitive").

A part's boxes are axis-aligned in its own frame; placed by a PlanarPose or
FloatFrame they are oriented boxes in the module frame. `overlap` returns how
deep two such boxes interpenetrate, in LDU: the smallest overlap of their
projections over the 15 candidate separating axes (3 face normals of each
box and the 9 cross products of their edges). 0 when some axis separates
them.
"""

from __future__ import annotations

import math

from botspawn.geometry.pose import AnyFrame, FloatFrame
from botspawn.geometry.types import Box
from botspawn.geometry.units import HALF_LDU_PER_LDU

OVERLAP_TOL_LDU = 0.5  # deeper than this is a collision; faces that touch are not

_DEGENERATE = 1e-9


def _oriented(box: Box, frame: AnyFrame) -> tuple[tuple, list[tuple], tuple]:
    """Centre (half-LDU), the three unit axes and the three half-extents."""
    f = FloatFrame.of(frame)
    centre_local = tuple((a + b) / 2 for a, b in zip(box.min, box.max))
    half = tuple((b - a) / 2 for a, b in zip(box.min, box.max))
    axes = [f.rotate(tuple(1.0 if i == k else 0.0 for i in range(3))) for k in range(3)]
    return f.apply(centre_local), axes, half


def _dot(a: tuple, b: tuple) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: tuple, b: tuple) -> tuple:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def overlap(box_a: Box, frame_a: AnyFrame, box_b: Box, frame_b: AnyFrame) -> float:
    """Penetration depth in LDU of two boxes, each in its part's frame."""
    ca, axa, ha = _oriented(box_a, frame_a)
    cb, axb, hb = _oriented(box_b, frame_b)
    d = tuple(y - x for x, y in zip(ca, cb))
    candidates = list(axa) + list(axb)
    for u in axa:
        for w in axb:
            c = _cross(u, w)
            n = math.sqrt(_dot(c, c))
            if n > _DEGENERATE:
                candidates.append(tuple(x / n for x in c))
    depth = math.inf
    for axis in candidates:
        ra = sum(h * abs(_dot(u, axis)) for h, u in zip(ha, axa))
        rb = sum(h * abs(_dot(u, axis)) for h, u in zip(hb, axb))
        gap = ra + rb - abs(_dot(d, axis))
        if gap <= 0:
            return 0.0
        depth = min(depth, gap)
    return depth / HALF_LDU_PER_LDU


def world_aabb(box: Box, frame: AnyFrame) -> tuple[tuple, tuple]:
    """The axis-aligned bounds (half-LDU) of a box placed by any frame."""
    corners = [
        frame.apply((x, y, z))
        for x in (box.min[0], box.max[0])
        for y in (box.min[1], box.max[1])
        for z in (box.min[2], box.max[2])
    ]
    return tuple(map(min, *corners)), tuple(map(max, *corners))
