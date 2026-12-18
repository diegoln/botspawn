"""Place a part by one of its connectors."""

from __future__ import annotations

from botspawn.geometry.pose import FloatFrame, Pose
from botspawn.geometry.table import GeometryTable
from botspawn.geometry.types import PlacedPart


def seat(table: GeometryTable, part_id: str, connector: int | None, at: Pose) -> Pose:
    """The part pose that puts connector `connector` (1-based; None = the
    part's anchor) exactly on the frame `at`, rotation included."""
    geo = table.parts[part_id]
    c = geo.connector(connector if connector is not None else geo.anchor)
    return at @ c.frame.inverse()


def connector_world(table: GeometryTable, part: PlacedPart, connector: int) -> Pose | FloatFrame:
    """The frame of a placed part's connector in the frame the part is placed
    in: a Pose for a plain part, a FloatFrame for a planar one."""
    return part.pose @ table.parts[part.ldraw_id].connector(connector).frame
