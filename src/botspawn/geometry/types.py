"""Geometry records (docs/design/01-geometry.md, "Per-part geometry" and
"Placement").

All positions and lengths are integers in half-LDU (1 half-LDU = 0.5 LDU) in
the frame named by each field: a part's own frame for table records, the
module frame for a SubModel, the robot frame for an Assembly.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from botspawn.core.findings import HoleRef
from botspawn.geometry.pose import PlanarPose, Pose, Vec, rotation_from_axes
from botspawn.geometry.units import GRID_LDU, HALF_LDU_PER_LDU

ConnectorKind = Literal[
    "pin", "pin_hole", "axle", "axle_hole", "round_hole_axle_ok", "ball", "ball_socket"
]
# Canonical connector order: by kind (this order), then x, then y, then z.
CONNECTOR_KIND_ORDER: list[str] = [
    "pin", "pin_hole", "axle", "axle_hole", "round_hole_axle_ok", "ball", "ball_socket"
]
MALE_KINDS = {"pin", "axle", "ball"}

JointKind = Literal["pin", "axle", "turn", "ball"]
# Which connector kinds a joint of each kind may join (male, female).
JOINT_FITS: dict[str, set[tuple[str, str]]] = {
    "pin": {("pin", "pin_hole"), ("pin", "round_hole_axle_ok")},
    "axle": {("axle", "axle_hole")},
    "turn": {("axle", "pin_hole"), ("axle", "round_hole_axle_ok")},
    "ball": {("ball", "ball_socket")},
}

_STRICT = ConfigDict(extra="forbid", frozen=True)


def _unit_axis(v: Vec) -> Vec:
    if sorted(abs(c) for c in v) != [0, 0, 1]:
        raise ValueError(f"axis {v} is not a unit axis (step 1 is axis-aligned)")
    return v


class Connector(BaseModel):
    """A pin, hole, axle or ball on a part.

    `pos` is the origin: a hole's centre, or a male connector's start, from
    which it runs along `z` for `length`. `x` is the reference axis, so
    rotation about `z` is defined.
    """

    model_config = _STRICT

    kind: ConnectorKind
    pos: Vec
    z: Vec
    x: Vec
    length: int = Field(ge=0, description="half-LDU along z")
    source: Literal["shadow", "primitive", "override", "test"]

    _z = field_validator("z")(lambda cls, v: _unit_axis(v))
    _x = field_validator("x")(lambda cls, v: _unit_axis(v))

    @model_validator(mode="after")
    def _perpendicular(self) -> Connector:
        if sum(a * b for a, b in zip(self.x, self.z)) != 0:
            raise ValueError("connector x and z axes must be perpendicular")
        return self

    @property
    def frame(self) -> Pose:
        return Pose(pos=self.pos, rot=rotation_from_axes(self.x, self.z))

    def sort_key(self) -> tuple:
        return (CONNECTOR_KIND_ORDER.index(self.kind), *self.pos)


class Box(BaseModel):
    model_config = _STRICT

    min: Vec
    max: Vec

    @model_validator(mode="after")
    def _ordered(self) -> Box:
        if any(a > b for a, b in zip(self.min, self.max)):
            raise ValueError(f"box min {self.min} exceeds max {self.max}")
        return self


class GearInfo(BaseModel):
    model_config = _STRICT

    teeth: int = Field(gt=0)
    kind: Literal["spur", "double_bevel"]
    centre: Vec
    axis: Vec

    _axis = field_validator("axis")(lambda cls, v: _unit_axis(v))


class PartGeometry(BaseModel):
    """One part's record in data/geometry/table.json."""

    model_config = _STRICT

    ldraw_id: str
    connectors: list[Connector]
    boxes: list[Box] = Field(min_length=1, max_length=4)
    anchor: int = Field(default=1, ge=1, description="1-based connector number seat uses")
    gear: GearInfo | None = None

    @model_validator(mode="after")
    def _check(self) -> PartGeometry:
        if self.connectors and self.anchor > len(self.connectors):
            raise ValueError(f"{self.ldraw_id}: anchor {self.anchor} out of range")
        keys = [c.sort_key() for c in self.connectors]
        if keys != sorted(keys):
            raise ValueError(f"{self.ldraw_id}: connectors are not in canonical order")
        return self

    def connector(self, number: int) -> Connector:
        """1-based, as findings print it."""
        if not 1 <= number <= len(self.connectors):
            raise IndexError(f"{self.ldraw_id} has no connector {number}")
        return self.connectors[number - 1]


class PlacedPart(BaseModel):
    model_config = _STRICT

    id: str = Field(pattern=r"^[A-Za-z0-9_./-]+$")
    ldraw_id: str
    colour: int = 71  # LDraw colour code; used only by the viewer
    # A PlanarPose only for a part in SubModel.mechanism_parts (step 2).
    pose: Pose | PlanarPose


class Joint(BaseModel):
    """An intended connection: hole `a_hole` of part `a` to hole `b_hole` of
    part `b`, through the part `via` when there is one (a pin, an axle)."""

    model_config = _STRICT

    a: str
    a_hole: int = Field(ge=1)
    b: str
    b_hole: int = Field(ge=1)
    via: str | None = None
    kind: JointKind


class GearMesh(BaseModel):
    model_config = _STRICT

    a: str
    b: str


class Contact(BaseModel):
    """Two parts that may touch without a joint, and why."""

    model_config = _STRICT

    a: str
    b: str
    reason: str = Field(min_length=3)


def _on_grid(pose: Pose) -> Pose:
    step = GRID_LDU * HALF_LDU_PER_LDU
    if any(c % step for c in pose.pos):
        raise ValueError(f"origin {pose.pos} (half-LDU) is not on the {GRID_LDU} LDU grid")
    return pose


class SocketFrame(BaseModel):
    """Where another module attaches: origin on the outer face of a named hole,
    +Z out of the module, +X toward higher hole numbers."""

    model_config = _STRICT

    name: str
    pose: Pose
    holes: list[HoleRef] = Field(min_length=1)
    turn_deg: Literal[0] = 0

    _grid = field_validator("pose")(lambda cls, v: _on_grid(v))


class MountFrame(BaseModel):
    """Where this module attaches: origin on the face that touches the
    parent, +Z toward the parent, +X toward higher hole numbers. `holes` are
    the mount's pins (part id, connector number), in that order."""

    model_config = _STRICT

    pose: Pose
    holes: list[HoleRef] = Field(min_length=1)

    _grid = field_validator("pose")(lambda cls, v: _on_grid(v))


class DevicePlacement(BaseModel):
    model_config = _STRICT

    part: str
    facing: Vec  # unit axis in the module frame the device points along

    _facing = field_validator("facing")(lambda cls, v: _unit_axis(v))


class SubModel(BaseModel):
    """What place(params) returns, in the module frame."""

    model_config = ConfigDict(extra="forbid")

    parts: list[PlacedPart]
    joints: list[Joint] = Field(default_factory=list)
    gear_meshes: list[GearMesh] = Field(default_factory=list)
    allowed_contacts: list[Contact] = Field(default_factory=list)
    sockets: list[SocketFrame] = Field(default_factory=list)
    mount: MountFrame | None = None
    devices: dict[str, DevicePlacement] = Field(default_factory=dict)
    measured: dict[str, float] = Field(default_factory=dict)
    # Parts that move with a mechanism (step 2); only these may be planar.
    mechanism_parts: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _planar_only_in_mechanism(self) -> SubModel:
        moving = set(self.mechanism_parts)
        stray = sorted(p.id for p in self.parts if isinstance(p.pose, PlanarPose) and p.id not in moving)
        if stray:
            raise ValueError(f"parts with a PlanarPose that are not mechanism parts: {stray}")
        return self

    @model_validator(mode="after")
    def _references(self) -> SubModel:
        ids = [p.id for p in self.parts]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate placed part ids")
        known = set(ids)
        refs: list[str] = []
        for j in self.joints:
            refs += [j.a, j.b] + ([j.via] if j.via else [])
        for g in self.gear_meshes:
            refs += [g.a, g.b]
        for c in self.allowed_contacts:
            refs += [c.a, c.b]
        for s in self.sockets:
            refs += [h.part for h in s.holes]
        if self.mount:
            refs += [h.part for h in self.mount.holes]
        refs += [d.part for d in self.devices.values()]
        refs += self.mechanism_parts
        missing = sorted(set(refs) - known)
        if missing:
            raise ValueError(f"references to parts that are not placed: {missing}")
        return self

    def part(self, pid: str) -> PlacedPart:
        for p in self.parts:
            if p.id == pid:
                return p
        raise KeyError(pid)


class InstancePlacement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    module_type: str
    pose: Pose
    parent: str | None = None
    socket: str | None = None
    order: int = 0  # position in the spec


class Assembly(BaseModel):
    """Every placed instance in the robot frame. Part ids are prefixed with
    the instance id: "drive/beam_left"."""

    model_config = ConfigDict(extra="forbid")

    parts: list[PlacedPart] = Field(default_factory=list)
    joints: list[Joint] = Field(default_factory=list)
    gear_meshes: list[GearMesh] = Field(default_factory=list)
    contacts: list[Contact] = Field(default_factory=list)
    instances: dict[str, InstancePlacement] = Field(default_factory=dict)
    unplaced: list[str] = Field(default_factory=list)

    def instance_of(self, part_id: str) -> str:
        return part_id.split("/", 1)[0]
