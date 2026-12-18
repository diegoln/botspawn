"""The committed per-part geometry table, data/geometry/table.json.

Pure Python: the table is written by scripts/extract_geometry.py (pyldraw3)
and only read here.
"""

from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from botspawn.geometry.types import Connector, GearInfo, PartGeometry

DATA_DIR = Path(__file__).resolve().parents[3] / "data"
DEFAULT_TABLE = DATA_DIR / "geometry" / "table.json"


class GeometryTable(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    inputs: dict[str, str] = Field(default_factory=dict, description="fingerprints of the inputs")
    example: PartGeometry | None = Field(default=None, description="schema example, not a part")
    parts: dict[str, PartGeometry]

    def get(self, ldraw_id: str) -> PartGeometry | None:
        return self.parts.get(ldraw_id)

    def __contains__(self, ldraw_id: str) -> bool:
        return ldraw_id in self.parts


@lru_cache(maxsize=8)
def _load(path: Path) -> GeometryTable:
    return GeometryTable.model_validate_json(path.read_text())


def load_table(path: Path | str | None = None) -> GeometryTable:
    """Load (once per path) the table at `path`, or the default one.

    Tests point the default elsewhere with `use_table(path)`.
    """
    return _load(Path(path) if path is not None else _default_path)


_default_path: Path = DEFAULT_TABLE


def use_table(path: Path | str | None) -> None:
    """Make load_table() read `path` by default (None restores the committed table)."""
    global _default_path
    _default_path = Path(path) if path is not None else DEFAULT_TABLE


def geometry_fingerprint(path: Path | str | None = None) -> str:
    """SHA-256 of the table file, recorded in the model.mpd header."""
    p = Path(path) if path is not None else _default_path
    return hashlib.sha256(p.read_bytes()).hexdigest()


# --------------------------------------------------------------------------
# The two override files we own (data/overrides/), read by the extractor.
# --------------------------------------------------------------------------
class OverrideRecord(BaseModel):
    """Connectors (and gear data) for a part the shadow library does not cover:
    the EV3 electronics, the wheel and the caster. Positions in half-LDU in the
    part's own frame; every connector's source is "override"."""

    model_config = ConfigDict(extra="forbid")

    ldraw_id: str
    connectors: list[Connector] = Field(min_length=1)
    gear: GearInfo | None = None
    note: str = ""


class OverrideFile(BaseModel):
    """data/overrides/ev3.json."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    comment: str = Field(default="", alias="_comment")
    example: OverrideRecord
    parts: dict[str, OverrideRecord] = Field(default_factory=dict)


class Region(BaseModel):
    """An axis-aligned region of a part's frame (half-LDU). A missing bound is
    open: `min: [null, null, 0]` is everything with z >= 0."""

    model_config = ConfigDict(extra="forbid")

    min: tuple[int | None, int | None, int | None] = (None, None, None)
    max: tuple[int | None, int | None, int | None] = (None, None, None)

    def contains(self, p: tuple[float, float, float], slack: float = 0.0) -> bool:
        return all(
            (lo is None or v >= lo - slack) and (hi is None or v <= hi + slack)
            for v, lo, hi in zip(p, self.min, self.max)
        )


class BoxSplit(BaseModel):
    """Two to four regions of a part's frame. Each becomes one box: the
    bounding box of the part's triangles clipped to the region. Together the
    regions must cover every vertex, so no solid is lost; the space they
    leave out is the part's empty corners."""

    model_config = ConfigDict(extra="forbid")

    ldraw_id: str
    regions: list[Region] = Field(min_length=2, max_length=4)
    note: str = ""


class BoxSplitFile(BaseModel):
    """data/overrides/boxes.json."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    comment: str = Field(default="", alias="_comment")
    example: BoxSplit
    parts: dict[str, BoxSplit] = Field(default_factory=dict)


OVERRIDES_DIR = DATA_DIR / "overrides"


def load_overrides(path: Path | str | None = None) -> OverrideFile:
    p = Path(path) if path is not None else OVERRIDES_DIR / "ev3.json"
    return OverrideFile.model_validate_json(p.read_text())


def load_box_splits(path: Path | str | None = None) -> BoxSplitFile:
    p = Path(path) if path is not None else OVERRIDES_DIR / "boxes.json"
    return BoxSplitFile.model_validate_json(p.read_text())
