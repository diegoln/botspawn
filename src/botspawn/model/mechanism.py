"""The mechanism contract (docs/design/02-legs.md, "The mechanism contract").

A module with moving parts returns, beside its SubModel, a MechanismFragment:
its legs as planar linkages, the crankshafts that drive them, and for every
mechanism part the link it rides on. `pose_moving` re-poses those parts at
any crank angles by the same `solve()` that `place()` used, with no
geometry-table lookups, so tier 1 can sweep a crank turn without placing
the module again.

Frames. A leg's linkage lives in its leg frame (studs, x forward, y up);
`LegInstance.plane` is the front leg frame in the module frame (a step-1
Pose). A back leg's plane is turned 180 degrees about the leg's y, so it is
solved at 180 - theta of its crankshaft.
"""

from __future__ import annotations

import math
from functools import lru_cache

from pydantic import BaseModel, ConfigDict

from botspawn.geometry.pose import PlanarPose, Pose
from botspawn.model.linkage import LegTemplate, Linkage, Solved, lambda_linkage, solve


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Rider(_Model):
    """A mechanism part fixed to one link of a leg: its PlanarPose origin is
    `along` and `across` studs from the link's first joint, in the link's
    direction and to its left, and its angle is the link's plus
    `angle_deg`. `plane` and `part_rot` are the PlanarPose's own (the layer
    is in the plane)."""

    part: str
    link: str
    along: float
    across: float
    angle_deg: float
    plane: Pose
    part_rot: int


class LegInstance(_Model):
    id: str  # "left_front"
    template: LegTemplate
    linkage: Linkage  # lambda_linkage(template)
    plane: Pose  # the leg frame in the module frame
    back: bool  # plane turned 180 degrees about the leg's y
    crankshaft: str
    parts: dict[str, str]  # link or point id -> placed part id
    riders: list[Rider] = []


class Crankshaft(_Model):
    id: str
    axle_part: str
    motor_port_role: str  # "left_drive"
    ratio: float  # signed, crankshaft turns per motor turn, from gear_ratio()


class MechanismFragment(_Model):
    module: str
    legs: list[LegInstance]
    crankshafts: list[Crankshaft]
    side_phase_deg: float
    build_angles: dict[str, float]  # crankshaft id -> the angle place() built at
    param_of: dict[str, str]  # template field -> ParamSpec name


def leg_angle(leg: LegInstance, shaft_deg: float) -> float:
    """The angle a leg is solved at when its crankshaft is at shaft_deg."""
    return 180.0 - shaft_deg if leg.back else shaft_deg


def _link_frame(linkage: Linkage, s: Solved, link: str) -> tuple[tuple[float, float], float]:
    a, b = linkage.link(link).joints
    p, q = s.at(a), s.at(b)
    return p, math.atan2(q[1] - p[1], q[0] - p[0])


def make_rider(part: str, pose: PlanarPose, linkage: Linkage, s: Solved, link: str) -> Rider:
    """The rider of a part placed at `pose` on `link` of a leg solved as `s`."""
    p, phi = _link_frame(linkage, s, link)
    du, dv = pose.u_studs - p[0], pose.v_studs - p[1]
    c, sn = math.cos(phi), math.sin(phi)
    return Rider(
        part=part,
        link=link,
        along=du * c + dv * sn,
        across=-du * sn + dv * c,
        angle_deg=pose.angle_deg - math.degrees(phi),
        plane=pose.plane,
        part_rot=pose.part_rot,
    )


def rider_pose(r: Rider, linkage: Linkage, s: Solved) -> PlanarPose:
    p, phi = _link_frame(linkage, s, r.link)
    c, sn = math.cos(phi), math.sin(phi)
    return PlanarPose(
        plane=r.plane,
        u_studs=p[0] + r.along * c - r.across * sn,
        v_studs=p[1] + r.along * sn + r.across * c,
        angle_deg=math.degrees(phi) + r.angle_deg,
        part_rot=r.part_rot,
    )


class LinkageOpen(ValueError):
    """A leg does not close at the angle it was asked for."""

    def __init__(self, leg: str, angle_deg: float):
        super().__init__(f"leg {leg} does not close at {angle_deg:g} degrees")
        self.leg = leg
        self.angle_deg = angle_deg


def solve_legs(fragment: MechanismFragment, angles: dict[str, float]) -> dict[str, Solved]:
    out: dict[str, Solved] = {}
    for leg in fragment.legs:
        a = leg_angle(leg, angles[leg.crankshaft])
        s = solve(leg.linkage, a)
        if s is None:
            raise LinkageOpen(leg.id, a)
        out[leg.id] = s
    return out


def pose_moving(fragment: MechanismFragment, angles: dict[str, float]) -> dict[str, PlanarPose]:
    """Every mechanism part's pose (module frame) at these crankshaft angles
    (crankshaft id -> degrees). Raises LinkageOpen if a leg does not close."""
    solved = solve_legs(fragment, angles)
    out: dict[str, PlanarPose] = {}
    for leg in fragment.legs:
        for r in leg.riders:
            out[r.part] = rider_pose(r, leg.linkage, solved[leg.id])
    return out


# --- the planar view tier 1 rests and measures ----------------------------


class LegSpot(_Model):
    """Where a leg sits on the robot, for tier 1's planar steps: the
    template, whether it is a back leg, its crankshaft, how far right of the
    robot's centre plane its foot is (studs, negative is left) and where its
    crank axle is (studs forward of and above the robot's crank origin)."""

    id: str
    template: LegTemplate
    back: bool
    crankshaft: str
    right_studs: float
    crank_fwd_studs: float = 0.0
    crank_up_studs: float = 0.0


class PlanarMechanism(_Model):
    """What tier 1 needs that does not depend on part geometry. A module
    builds it from its parameters alone, so a cloud session without the
    collected parts still runs tier 1's planar steps (CUJ 5)."""

    module: str
    legs: list[LegSpot]
    crankshafts: list[str]
    side_phase_deg: float
    param_of: dict[str, str]
    com_fwd_studs: float
    com_up_studs: float
    com_source: str  # "estimate": from the placed parts; "target": the module's default
    # Template field -> the values the module can build (its ParamSpec range
    # and frame). Hints name only these; a field not listed takes any value
    # in its FIELD_RANGES.
    field_values: dict[str, list[int]] = {}


@lru_cache(maxsize=256)
def _linkage(t: LegTemplate) -> Linkage:
    return lambda_linkage(t)


def foot_at(spot: LegSpot, shaft_deg: float) -> tuple[float, float, float] | None:
    """The leg's foot (right, forward, up, studs) with its crankshaft at
    shaft_deg, or None when the leg does not close there."""
    a = 180.0 - shaft_deg if spot.back else shaft_deg
    s = solve(_linkage(spot.template), a)
    if s is None:
        return None
    u, v = s.points["foot"]
    fwd = -u if spot.back else u
    return (spot.right_studs, spot.crank_fwd_studs + fwd, spot.crank_up_studs + v)


class SheetHole(_Model):
    """A hole on the side frame, in the front leg frame (studs), with what
    goes in it, for `foot_path.svg`."""

    x: float
    y: float
    use: str  # "crankshaft", "transfer axle", "frame axle", "frame tie", "rocker pivot", "free"


class LegSheet(_Model):
    """What the printed leg sheet needs from a module: the front leg's
    template, the side frame's holes around it and the parts of one leg
    (LDraw id -> quantity)."""

    template: LegTemplate
    holes: list[SheetHole]
    parts: dict[str, int]
