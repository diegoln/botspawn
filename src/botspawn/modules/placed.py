"""place() for the step-1 modules: drivebase.2wd and sensor.ir_front
(docs/design/01-geometry.md, "The two placed modules").

Coordinates below are written in LDU for readability and converted to
half-LDU when a Pose is built. The drive base's frame is the brick's own
frame: LDraw axes, -Y up, -Z toward the robot's front, origin at the brick's
origin. Parts are placed by their holes: `_put` seats a part so that one of
its connectors lands on a point, and every joint is found by looking up the
connector that sits at a point, so a wrong number fails loudly here instead
of in the checks.
"""

from __future__ import annotations

import itertools
from typing import Any

from botspawn.core.findings import HoleRef
from botspawn.geometry.pose import (
    IDENTITY_ROT,
    PlanarPose,
    Pose,
    Rx,
    Ry,
    parallel,
    rotation_from_axes,
)
from botspawn.geometry.table import GeometryTable, load_table
from botspawn.geometry.types import (
    DevicePlacement,
    Joint,
    MountFrame,
    PlacedPart,
    SocketFrame,
    SubModel,
)
from botspawn.geometry.units import HALF_LDU_PER_LDU, MM_PER_LDU, POSE_TOLERANCE_LDU

BRICK, MOTOR_L, IR = "95646c01", "95658", "95654"
BEAM5, BEAM7, BEAM11 = "32316", "32524", "32525"
PIN, PIN3, AXLE5 = "2780", "6558", "32073"
WHEEL, BALL, SOCKET = "56145c02", "99948", "92911"

# LDraw colours (the viewer only).
INHERIT, BLACK, BLUE, GREY, WHITE = 16, 0, 1, 71, 15

# Rotations used here, as (x axis, z axis) of the part in the module frame.
# A beam lies along its own z with holes along its own y.
UPRIGHT_BEAM = rotation_from_axes((0, 0, 1), (0, 1, 0))  # beam along y, holes along x
FLAT_BEAM = rotation_from_axes((0, -1, 0), (0, 0, 1))  # beam along z, holes along x
MOTOR = Ry(180).rot  # hub axle along x, body toward the rear (+z), fin up
WHEEL_RIGHT, WHEEL_LEFT = Ry(90).rot, Ry(270).rot  # wheel axle along +x / -x
SOCKET_DOWN = rotation_from_axes((0, 0, -1), (0, -1, 0))  # cup opens down, arm holes along x
BALL_DOWN = Rx(180).rot  # the ball's round side down, its axle hole up
STRAIGHT = IDENTITY_ROT

# Axle track choices place() builds (studs between wheel centres). Each wheel
# sits on a 5L axle whose outer end is at the wheel's centre; below 14 the
# wheel hits the struts, above 17 the axle no longer reaches into the hub.
AXLE_TRACK_STUDS_CHOICES = [14, 15, 16, 17]


def _h(*ldu: float) -> tuple[int, int, int]:
    return tuple(round(v * HALF_LDU_PER_LDU) for v in ldu)  # type: ignore[return-value]


def _ldu(half: tuple) -> tuple[float, ...]:
    return tuple(v / HALF_LDU_PER_LDU for v in half)


def _near(a: tuple, b: tuple) -> bool:
    """Two points (half-LDU) within POSE_TOLERANCE_LDU on every axis; exact
    for the integer points of plain parts."""
    tol = POSE_TOLERANCE_LDU * HALF_LDU_PER_LDU
    return all(abs(x - y) <= tol for x, y in zip(a, b))


class _Builder:
    """Collects placed parts and joints, finding connectors by position."""

    def __init__(self, table: GeometryTable):
        self.t = table
        self.parts: list[PlacedPart] = []
        self.joints: list[Joint] = []
        self._by_id: dict[str, PlacedPart] = {}

    def add(self, pid: str, ldraw: str, rot: int, at: tuple[float, float, float],
            connector: int | None = None, colour: int = INHERIT) -> PlacedPart:
        """Place `ldraw` with rotation `rot` so that its connector `connector`
        (None: the part's origin) is at `at` (LDU, module frame)."""
        target = _h(*at)
        if connector is None:
            pos = target
        else:
            c = Pose(rot=rot).apply(self.t.parts[ldraw].connector(connector).pos)
            pos = tuple(int(a - b) for a, b in zip(target, c))
        part = PlacedPart(id=pid, ldraw_id=ldraw, colour=colour, pose=Pose(pos=pos, rot=rot))
        self.parts.append(part)
        self._by_id[pid] = part
        return part

    def add_planar(self, pid: str, ldraw: str, plane: Pose, u: float, v: float, angle: float,
                   part_rot: int = IDENTITY_ROT, colour: int = INHERIT) -> PlacedPart:
        """Place a mechanism part by a PlanarPose: its origin at (u, v) studs
        in `plane`, turned `angle` degrees about the plane's z after
        `part_rot` lays it in the plane (docs/design/02-legs.md, "Angled
        parts")."""
        pose = PlanarPose(plane=plane, u_studs=u, v_studs=v, angle_deg=angle, part_rot=part_rot)
        part = PlacedPart(id=pid, ldraw_id=ldraw, colour=colour, pose=pose)
        self.parts.append(part)
        self._by_id[pid] = part
        return part

    def hole(self, pid: str, at: tuple[float, float, float], kinds=("pin_hole", "axle_hole")) -> int:
        """The number of `pid`'s connector of one of `kinds` whose origin is at `at` (LDU)."""
        part = self._by_id[pid]
        target = _h(*at)
        for n, c in enumerate(self.t.parts[part.ldraw_id].connectors, 1):
            if c.kind in kinds and _near(part.pose.apply(c.pos), target):
                return n
        raise ValueError(f"{pid} ({part.ldraw_id}) has no {'/'.join(kinds)} at {at} LDU")

    def pin(self, pid: str, centre: tuple[float, float, float], a: str, b: str,
            ldraw: str = PIN, colour: int = BLACK, extra: str | None = None,
            rot: int = STRAIGHT, kinds: tuple[str, ...] = ("pin_hole",),
            kind: str = "pin") -> None:
        """A pin (or axle) centred at `centre`, along x unless `rot` turns
        it, joining the holes of `a` and `b` (and of `extra`, for a 3L pin)
        that it passes through."""
        geo = self.t.parts[ldraw]
        male = geo.connectors[0]
        half = male.length / HALF_LDU_PER_LDU / 2
        self.add(pid, ldraw, rot, centre, colour=colour)
        axis = Pose(rot=rot).rotate(male.z)
        holders = [a, b] + ([extra] if extra else [])
        found = []
        for h in holders:
            n = self._hole_on_line(h, centre, half, axis, kinds)
            found.append((h, n))
        for (p1, n1), (p2, n2) in itertools.pairwise(found):
            self.joints.append(Joint(a=p1, a_hole=n1, b=p2, b_hole=n2, via=pid, kind=kind))  # type: ignore[arg-type]

    def _hole_on_line(self, pid: str, centre: tuple[float, float, float], half: float,
                      axis: tuple = (1, 0, 0), kinds: tuple[str, ...] = ("pin_hole",)) -> int:
        """The hole of `pid` whose centre lies on the segment of length 2 *
        half (LDU) about `centre` along `axis`, with its own axis parallel."""
        part = self._by_id[pid]
        tol = POSE_TOLERANCE_LDU
        for n, c in enumerate(self.t.parts[part.ldraw_id].connectors, 1):
            if c.kind not in kinds:
                continue
            d = tuple(p - q for p, q in zip(_ldu(part.pose.apply(c.pos)), centre))
            t = sum(x * a for x, a in zip(d, axis))
            off = tuple(x - t * a for x, a in zip(d, axis))
            if (all(abs(x) <= tol for x in off) and -half - tol <= t <= half + tol
                    and parallel(part.pose.rotate(c.z), axis)):
                return n
        raise ValueError(f"no {'/'.join(kinds)} of {pid} lies on a pin at {centre} LDU")

    def joint(self, a: str, a_hole: int, b: str, b_hole: int, kind: str) -> None:
        self.joints.append(Joint(a=a, a_hole=a_hole, b=b, b_hole=b_hole, kind=kind))  # type: ignore[arg-type]


# --------------------------------------------------------------------------
# drivebase.2wd
# --------------------------------------------------------------------------
# Where things sit, in LDU, for the right side; the left side is the mirror
# image in x. The brick's side walls are 20 LDU thick at x = 70..90.
HUB_Y, HUB_Z = 220, -120  # motor output axle; the wheels' centres
STRUT_X = 100  # upright 11L beams just outside the brick walls (x 90..110)
STRUT_ZS = (-80, -40)  # front and rear strut
STRUT_TOP_Y = -40  # hole 1, one stud above the brick's top face
CASTER_Z = 100  # centre of the caster ball, behind the wheels


def place_drivebase_2wd(p: dict[str, Any]) -> SubModel:
    t = load_table()
    b = _Builder(t)
    track = int(p["axle_track_studs"])
    if track not in AXLE_TRACK_STUDS_CHOICES:
        raise ValueError(f"axle_track_studs={track} is not one of {AXLE_TRACK_STUDS_CHOICES}")
    wheel_x = track * 20 / 2  # wheel centre, LDU from the middle

    b.add("brick", BRICK, STRAIGHT, (0, 0, 0))
    for side, s in (("right", 1), ("left", -1)):
        motor = f"motor_{side}"
        # The motor's fin (holes 60 LDU above the hub) sits just outside the
        # brick wall line, its body under the brick, its hub at the front.
        b.add(motor, MOTOR_L, MOTOR, (s * 80, HUB_Y, HUB_Z), colour=INHERIT)
        for k, z in enumerate(STRUT_ZS):
            strut = f"strut_{side}_{'front' if k == 0 else 'rear'}"
            b.add(strut, BEAM11, UPRIGHT_BEAM, (s * STRUT_X, STRUT_TOP_Y, z), connector=1, colour=BLACK)
            # Pins through the strut and the brick wall (y 0, and y 20 and 40
            # on the front strut where the brick has more holes) ...
            for y in ((0, 20, 40) if k == 0 else (0,)):
                b.pin(f"pin_{side}_{k}_brick_{y}", (s * 90, y, z), strut, "brick")
            # ... and through the strut's bottom hole and the motor's fin.
            b.pin(f"pin_{side}_{k}_motor", (s * 90, HUB_Y - 60, z), strut, motor)
        # Wheel on a 5L axle whose outer end is at the wheel's centre.
        axle, wheel = f"axle_{side}", f"wheel_{side}"
        b.add(axle, AXLE5, STRAIGHT, (s * (wheel_x - 50), HUB_Y, HUB_Z), colour=GREY)
        b.add(wheel, WHEEL, WHEEL_RIGHT if s > 0 else WHEEL_LEFT, (s * wheel_x, HUB_Y, HUB_Z))
        b.joint(axle, 1, motor, b.hole(motor, (s * 80, HUB_Y, HUB_Z), ("axle_hole",)), "axle")
        b.joint(axle, 1, wheel, b.hole(wheel, (s * (wheel_x - 10), HUB_Y, HUB_Z), ("axle_hole",)), "axle")

    # Caster: two flat 7L beams side by side under the right motor's inner
    # wall, held by 3L pins in the motor's bottom side holes; the socket hangs
    # from the inner beam, centred on the robot, with the ball in it.
    for name, x in (("caster_beam_inner", 20), ("caster_beam_outer", 40)):
        b.add(name, BEAM7, FLAT_BEAM, (x, HUB_Y, 0), connector=1, colour=BLACK)
    for z in (20, 60):
        b.pin(f"pin_caster_{z}", (40, HUB_Y, z), "caster_beam_inner", "caster_beam_outer",
              ldraw=PIN3, colour=BLUE, extra="motor_right")
    b.add("caster_socket", SOCKET, SOCKET_DOWN, (0, HUB_Y + 40, CASTER_Z), colour=BLACK)
    for z in (CASTER_Z - 20, CASTER_Z + 20):
        b.pin(f"pin_socket_{z}", (10, HUB_Y, z), "caster_socket", "caster_beam_inner")
    b.add("caster_ball", BALL, BALL_DOWN, (0, HUB_Y + 40, CASTER_Z), colour=WHITE)
    b.joint("caster_ball", _kind_number(t, BALL, "ball"), "caster_socket",
            _kind_number(t, SOCKET, "ball_socket"), "ball")

    sockets = [
        # Inner faces of the top holes of the right struts, above the brick;
        # +z points into the space over the brick, +x from front to rear.
        _socket(b, "top", [("strut_right_front", (STRUT_X, STRUT_TOP_Y, -80)),
                           ("strut_right_rear", (STRUT_X, STRUT_TOP_Y, -40))],
                origin=(90, STRUT_TOP_Y, -80), x=(0, 0, 1), z=(-1, 0, 0)),
        # The same on the left struts, ordered rear to front, so a module on it
        # faces the rear.
        _socket(b, "rear", [("strut_left_rear", (-STRUT_X, STRUT_TOP_Y, -40)),
                            ("strut_left_front", (-STRUT_X, STRUT_TOP_Y, -80))],
                origin=(-90, STRUT_TOP_Y, -40), x=(0, 0, -1), z=(1, 0, 0)),
        # Under the brick's front end, between the motors: two of its bottom holes.
        _socket(b, "front", [("brick", (-20, 80, -120)), ("brick", (20, 80, -120))],
                origin=(-20, 90, -120), x=(1, 0, 0), z=(0, 1, 0)),
    ]
    return SubModel(
        parts=b.parts,
        joints=b.joints,
        sockets=sockets,
        devices={
            "right_motor": DevicePlacement(part="motor_right", facing=(1, 0, 0)),
            "left_motor": DevicePlacement(part="motor_left", facing=(-1, 0, 0)),
        },
        measured={
            "wheel_diameter_mm": _wheel_diameter_mm(t),
            "axle_track_mm": round(2 * wheel_x * MM_PER_LDU, 3),
            "drive_gear_ratio": 1.0,
        },
    )


def _kind_number(t: GeometryTable, ldraw: str, kind: str) -> int:
    for n, c in enumerate(t.parts[ldraw].connectors, 1):
        if c.kind == kind:
            return n
    raise ValueError(f"{ldraw} has no {kind}")


def _wheel_diameter_mm(t: GeometryTable) -> float:
    """The wheel's diameter across its axle, from its box (tyre included)."""
    box = t.parts[WHEEL].boxes[0]
    return round((box.max[1] - box.min[1]) / HALF_LDU_PER_LDU * MM_PER_LDU, 3)


def _socket(b: _Builder, name: str, holes: list[tuple[str, tuple]], origin, x, z) -> SocketFrame:
    return SocketFrame(
        name=name,
        pose=Pose(pos=_h(*origin), rot=rotation_from_axes(x, z)),
        holes=[HoleRef(part=pid, number=b.hole(pid, at, ("pin_hole",))) for pid, at in holes],
    )


# --------------------------------------------------------------------------
# sensor.ir_front
# --------------------------------------------------------------------------
def place_sensor_ir_front(p: dict[str, Any]) -> SubModel:
    """The IR sensor on a flat 5L beam. Built as it sits on drivebase.2wd's
    `top` socket (beam against the inner face of the right struts' top
    holes), then expressed in the beam's own frame, which is the module frame.

    Beam holes, front to rear: 1 empty, 2 and 4 hold the sensor's tab,
    3 and 5 carry the two mount pins that go into the struts.
    """
    t = load_table()
    b = _Builder(t)
    beam = b.add("beam", BEAM5, FLAT_BEAM, (80, -40, -120), connector=1, colour=BLACK)
    b.add("sensor", IR, STRAIGHT, (60, -40, -80))
    for k, z in enumerate((-100, -60), 1):
        b.pin(f"pin_sensor_{k}", (70, -40, z), "sensor", "beam")
    mount_holes = []
    for k, z in enumerate((-80, -40), 1):
        pid = f"pin_mount_{k}"
        b.add(pid, PIN, STRAIGHT, (90, -40, z), colour=BLACK)
        b.joint(pid, 1, "beam", b.hole("beam", (80, -40, z), ("pin_hole",)), "pin")
        mount_holes.append(HoleRef(part=pid, number=1))

    # Re-express everything in the beam's frame.
    to_module = beam.pose.inverse()
    parts = [q.model_copy(update={"pose": to_module @ q.pose}) for q in b.parts]
    mount = to_module @ Pose(pos=_h(90, -40, -80), rot=rotation_from_axes((0, 0, 1), (1, 0, 0)))
    return SubModel(
        parts=parts,
        joints=b.joints,
        mount=MountFrame(pose=mount, holes=mount_holes),
        devices={"distance": DevicePlacement(part="sensor", facing=to_module.rotate((0, 0, -1)))},
    )
