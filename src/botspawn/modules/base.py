"""Module library contract.

A Module is a parametric, pre-validated sub-assembly. Given parameters it
*resolves* into a ResolvedModule: concrete parts, sockets it offers, the
socket it needs to mount on, the devices it brings (motors/sensors needing
ports), and the geometry numbers codegen and validators care about.

The LLM only ever picks modules and parameters. It never places parts.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from botspawn.geometry.types import SubModel
from botspawn.model.mechanism import LegSheet, MechanismFragment, PlanarMechanism


class DeviceKind(str, Enum):
    MOTOR_LARGE = "motor_large"
    MOTOR_MEDIUM = "motor_medium"
    SENSOR_COLOR = "sensor_color"
    SENSOR_TOUCH = "sensor_touch"
    SENSOR_IR = "sensor_ir"
    SENSOR_ULTRASONIC = "sensor_ultrasonic"
    SENSOR_GYRO = "sensor_gyro"

    @property
    def is_motor(self) -> bool:
        return self.value.startswith("motor")


class Device(BaseModel):
    role: str = Field(description="Name the module uses, e.g. 'left_motor'")
    kind: DeviceKind


class Socket(BaseModel):
    """A place another module can attach. `kind` is matched against the
    attaching module's `mounts_on`."""

    name: str
    kind: str  # e.g. "beam_face", "axle_out", "front_mount"
    load_capacity: str = Field(
        default="light", description="light | medium | heavy — what can hang here"
    )
    slots: int = Field(default=1, ge=1, description="How many modules can attach here")


class GearPair(BaseModel):
    """Two gears that must mesh. Validators check the center distance."""

    driver_ldraw: str
    driven_ldraw: str
    center_distance_studs: float


class ParamSpec(BaseModel):
    name: str
    type: str  # "int" | "float" | "str" | "enum"
    description: str
    default: Any = None
    choices: list[Any] | None = None
    min: float | None = None
    max: float | None = None


class ModuleInfo(BaseModel):
    """What the LLM sees when choosing modules."""

    id: str
    summary: str
    params: list[ParamSpec]
    mounts_on: str | None = Field(
        default=None, description="Socket kind this module needs, or None if it is a root"
    )
    provides_sockets: list[str] = Field(default_factory=list)


class ResolvedModule(BaseModel):
    module_id: str
    parts: dict[str, int] = Field(description="ldraw_id -> qty")
    sockets: list[Socket] = Field(default_factory=list)
    mounts_on: str | None = None
    devices: list[Device] = Field(default_factory=list)
    gear_pairs: list[GearPair] = Field(default_factory=list)
    geometry: dict[str, float | str] = Field(
        default_factory=dict,
        description="Numbers codegen and checks read: wheel_diameter_mm, axle_track_mm, "
        "drive_gear_ratio, lift_gear_ratio, mass_g, ...",
    )
    load: str = Field(default="light", description="How heavy this module is on its socket")
    placed: SubModel | None = Field(
        default=None, description="Where the parts sit, from Module.place; None if the module has no place()"
    )
    not_placed: str | None = Field(
        default=None, description="Why place() could not place this design (CannotPlace); None otherwise"
    )
    missing_parts: list[str] = Field(
        default_factory=list, description="Parts the geometry table lacks, when that is why it is not placed"
    )


class CannotPlace(ValueError):
    """Raised by place() when this design cannot be placed but the module is
    not at fault: its parts are not collected yet, or its legs do not close
    at the build angle. The module resolves without a placement, geometry
    warns, and tier 1 still runs its planar steps (docs/design/02-legs.md,
    CUJ 2 and CUJ 5)."""

    def __init__(self, message: str, missing: list[str] | None = None):
        super().__init__(message)
        self.missing = list(missing or [])


class ModuleParamError(ValueError):
    """Raised by a module when parameters are invalid. Message is LLM-facing.

    `hint` is a fixed template (no values), so Lessons can count repeats; None
    means the generic BAD_PARAMS hint.
    """

    def __init__(self, message: str, hint: str | None = None):
        super().__init__(message)
        self.hint = hint


class ModulePlaceError(Exception):
    """`place()` raised, or its SubModel does not match the module's names.

    Carries the module as resolved without placement, so the other checks
    still see it.
    """

    def __init__(self, message: str, resolved: ResolvedModule):
        super().__init__(message)
        self.resolved = resolved


@dataclass
class Module:
    info: ModuleInfo
    resolve: Callable[[dict[str, Any]], ResolvedModule]
    tags: list[str] = field(default_factory=list)
    renamed_params: dict[str, str] = field(default_factory=dict)  # old name -> new name
    place: Callable[[dict[str, Any]], SubModel] | None = None  # where the parts sit
    # Modules with moving parts (step 2): the legs and crankshafts tier 1
    # moves, and the parameters the search may change.
    mechanism: Callable[[dict[str, Any]], MechanismFragment] | None = None
    search_space: Callable[[dict[str, Any]], Any] | None = None
    # Tier 1's planar view (legs, where they sit, centre of mass), from the
    # parameters alone, so it works without the collected parts.
    planar: Callable[[dict[str, Any]], PlanarMechanism] | None = None
    # The printed leg sheet (foot_path.svg): the front leg, the frame's holes
    # and one leg's parts, from the parameters alone.
    leg_sheet: Callable[[dict[str, Any]], LegSheet] | None = None

    def with_defaults(self, params: dict[str, Any]) -> dict[str, Any]:
        return {**{p.name: p.default for p in self.info.params if p.default is not None}, **params}

    def resolve_with_defaults(self, params: dict[str, Any]) -> ResolvedModule:
        merged = {p.name: p.default for p in self.info.params if p.default is not None}
        merged.update(params)
        for p in self.info.params:
            if p.name not in merged:
                raise ModuleParamError(f"{self.info.id}: missing required param {p.name!r}")
            v = merged[p.name]
            if p.choices is not None and v not in p.choices:
                raise ModuleParamError(
                    f"{self.info.id}: {p.name}={v!r} not in {p.choices}"
                )
            if p.min is not None and v < p.min:
                raise ModuleParamError(f"{self.info.id}: {p.name}={v} below min {p.min}")
            if p.max is not None and v > p.max:
                raise ModuleParamError(f"{self.info.id}: {p.name}={v} above max {p.max}")
        unknown = sorted(set(merged) - {p.name for p in self.info.params})
        if unknown:
            first = unknown[0]
            if first in self.renamed_params:
                hint = f"Use {self.renamed_params[first]} instead of {first}."
            else:
                hint = f"Remove {first}; this module no longer takes it."
            raise ModuleParamError(f"{self.info.id}: unknown params {unknown}", hint=hint)
        resolved = self.resolve(merged)
        if self.place is None:
            return resolved
        try:
            sub = self.place(merged)
        except CannotPlace as e:
            return resolved.model_copy(update={"not_placed": str(e), "missing_parts": e.missing})
        except Exception as e:
            raise ModulePlaceError(
                f"{self.info.id}: place() raised {type(e).__name__}: {e}", resolved
            ) from e
        problems = _name_mismatches(resolved, sub)
        if problems:
            raise ModulePlaceError(f"{self.info.id}: place() does not match the module: {'; '.join(problems)}", resolved)
        counts: dict[str, int] = {}
        for p in sub.parts:
            counts[p.ldraw_id] = counts.get(p.ldraw_id, 0) + 1
        return resolved.model_copy(
            update={
                "parts": counts,
                "geometry": {**resolved.geometry, **sub.measured},
                "placed": sub,
            }
        )


def _name_mismatches(resolved: ResolvedModule, sub: SubModel) -> list[str]:
    """The SubModel adds positions only; names and kinds come from the module."""
    problems = []
    want = sorted(s.name for s in resolved.sockets)
    got = sorted(s.name for s in sub.sockets)
    if want != got:
        problems.append(f"socket frames {got} but sockets {want}")
    if (resolved.mounts_on is None) != (sub.mount is None):
        problems.append("a mount frame is needed exactly when the module mounts on a socket")
    roles = {d.role for d in resolved.devices}
    extra = sorted(set(sub.devices) - roles)
    if extra:
        problems.append(f"device placements {extra} are not devices of the module")
    return problems
