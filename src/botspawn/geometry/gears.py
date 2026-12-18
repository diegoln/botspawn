"""Signed gear ratios through a placed gear train (docs/design/02-legs.md,
"Drive").

Parts turn together when an "axle" joint ties them (an axle in an axle
hole); a "turn" joint (an axle in a round hole) or a pin does not. Two
meshed spur gears turn opposite ways, at the inverse ratio of their teeth.
"""

from __future__ import annotations

from collections import deque
from typing import Protocol

from botspawn.geometry.table import GeometryTable
from botspawn.geometry.types import GearMesh, Joint, PlacedPart


class _Train(Protocol):
    parts: list[PlacedPart]
    joints: list[Joint]
    gear_meshes: list[GearMesh]


class GearTrainError(ValueError):
    pass


def gear_ratio(train: _Train, table: GeometryTable, from_part: str, to_part: str) -> float:
    """How many turns `to_part` makes per turn of `from_part`, signed: negative
    when they turn opposite ways about parallel axes. Works on a SubModel or
    an Assembly."""
    ldraw = {p.id: p.ldraw_id for p in train.parts}
    edges: dict[str, list[tuple[str, float]]] = {pid: [] for pid in ldraw}
    for j in train.joints:
        if j.kind == "axle":
            edges[j.a].append((j.b, 1.0))
            edges[j.b].append((j.a, 1.0))
    for m in train.gear_meshes:
        ta, tb = (_teeth(table, ldraw[pid], pid) for pid in (m.a, m.b))
        edges[m.a].append((m.b, -ta / tb))
        edges[m.b].append((m.a, -tb / ta))
    speed = {from_part: 1.0}
    todo = deque([from_part])
    while todo:
        pid = todo.popleft()
        for other, k in edges[pid]:
            w = speed[pid] * k
            if other in speed:
                if abs(speed[other] - w) > 1e-9:
                    raise GearTrainError(f"{other} is driven at two speeds ({speed[other]:g} and {w:g}): the train locks")
                continue
            speed[other] = w
            todo.append(other)
    if to_part not in speed:
        raise GearTrainError(f"{to_part} is not driven by {from_part}")
    return speed[to_part]


def _teeth(table: GeometryTable, ldraw_id: str, pid: str) -> int:
    geo = table.get(ldraw_id)
    if geo is None or geo.gear is None:
        raise GearTrainError(f"{pid} ({ldraw_id}) is meshed but the table has no gear data for it")
    return geo.gear.teeth
