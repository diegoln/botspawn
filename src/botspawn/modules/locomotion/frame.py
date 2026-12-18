"""One side of the walker: side frame, drive and motor mount
(docs/design/02-legs.md, "Side frame and layer stack", "Drive", "Motor,
mount and frame spacing").

Frames. The walker's module frame is LDraw's (-Y up, -Z forward) with the
robot's centre plane at X = 0 and the crankshafts at Y = Z = 0. Each side
is built in the front leg frame (studs, x forward, y up), whose z is module
-X: `SIDE` carries it into the module frame. The left side frame sits at
X = -W/2 and the right at +W/2 (W in studs). Layers are LDU from the side
frame's centre plane, positive outward: the left side's outward is leg +z
and the right side's is leg -z, so the right side is the left side's mirror
image with every layer offset negated. Parts whose two ends differ (an
axle-pin, an axle with a stop) are turned over on the right side; every
other part is symmetric about its hole axis and keeps its rotation.

A back leg's plane is the side frame turned 180 degrees about the leg's y
(`BACK`), so it is solved at 180 - theta.
"""

from __future__ import annotations

import itertools
import math

from botspawn.geometry.pose import FloatFrame, PlanarPose, Pose, Ry, rotation_from_axes
from botspawn.geometry.table import GeometryTable
from botspawn.geometry.types import GearMesh
from botspawn.modules.placed import _Builder

H = 2  # half-LDU per LDU
LDU_PER_STUD = 20

# --------------------------------------------------------------------------
# Rotations
# --------------------------------------------------------------------------
LEG_ROT = rotation_from_axes((0, 0, -1), (-1, 0, 0))  # leg x -> -Z, leg z -> -X
SIDE = Pose(rot=LEG_ROT)
BACK_TURN = Ry(180)  # leg y kept, x and z reversed

# Part rotations into a leg plane (part frame -> leg frame).
ALONG_X = rotation_from_axes((0, 1, 0), (1, 0, 0))  # a beam along leg x, holes along leg z
ALONG_X_FLIP = rotation_from_axes((0, -1, 0), (1, 0, 0))  # the same, turned over
VERTICAL = rotation_from_axes((1, 0, 0), (0, 1, 0))  # a beam along leg y
T_DOWN = rotation_from_axes((1, 0, 0), (0, 1, 0))  # 60484: bar (part x) along leg x, stem (part z) up to it
T_STEM = 2  # studs from 60484's origin (the stem's end hole) up to its bar
AXIAL_OUT = rotation_from_axes((0, 0, 1), (1, 0, 0))  # a pin or axle along +leg z
AXIAL_IN = rotation_from_axes((0, 0, -1), (1, 0, 0))  # along -leg z
FLAT = Pose().rot  # a gear or bush: its axle along leg z
MOTOR_ROT = rotation_from_axes((0, 0, -1), (-1, 0, 0))  # axle along leg z, body forward, tab up
RISER_ROT = rotation_from_axes((-1, 0, 0), (0, 1, 0))  # 3x5 L: long arm up from (3, 4), short arm aft at y = 8

# --------------------------------------------------------------------------
# Layers (LDU outward from the side frame's centre plane) and holes (studs)
# --------------------------------------------------------------------------
L_ROCKER, L_FOOT_ARM, L_COUPLER, L_CRANK = 100, 80, 60, 45
L_T, L_VERTICAL, L_MIDDLE = 40, 20, 0
L_AXLE_PIN, L_PIN_C, L_PIN_CORNER = 50, 80, 70
L_BUSH, L_CRANK_SPACER = 60, 35
L_RISER, L_MOUNT_OUT, L_HUB, L_MOUNT_IN = -100, -120, -160, -200

CRANKSHAFT = (0, 0)
TRANSFER = (0, 4)
FRAME_AXLES_X = (-1, 0, 1)  # through-axles at y = 8
PIVOT_ROW_Y = 8  # the horizontal beam's row: the rocker pivots sit on it
HORIZONTAL_HOLES_X = tuple(range(-4, 5))  # the 9L horizontal beam's holes
T_PINS_Y = (7, 6)
MOTOR_PINS = ((-1, 4), (1, 4), (7, 4), (9, 4))  # hub face and body rail holes
FRAME_TIES = ((2, 8), (3, 8))  # 6L axles from the horizontal beam to the riser


def free_pivot_dx() -> tuple[int, ...]:
    """Rocker pivot positions the frame holds: the front leg's pivot at x =
    dx and the back leg's at x = -dx on the horizontal beam, both on a hole
    the frame's own axles and ties leave free."""
    used = set(FRAME_AXLES_X) | {x for x, y in FRAME_TIES if y == PIVOT_ROW_Y}
    return tuple(dx for dx in HORIZONTAL_HOLES_X if dx not in used and -dx not in used)
RISER_AT = (3, 4)
MOUNT_AT = (4, 4)  # the mount beams' middle hole

# Frame spacing. W must be even: then the side frames' layers and the
# robot's centre plane share one stud lattice, so a part centred on the
# robot (the EV3 brick) can be pinned to a part of a side. W = 20 collides
# (the motors meet the centre pins); W = 22 leaves one beam's gap between
# the two inner mount beams, filled by a centre beam and three 3L pins.
W_STUDS = 22
CENTRE_PINS = ((0, 4), (3, 4), (5, 4))

# The brick mount (stage 4). The brick lies flat across the robot's centre
# plane with its side-hole row at leg y = BRICK_ROW_Y, its bottom just above
# the motors (y 9.5). Each side holds it by a rail pinned into the brick's
# side wall, tied to the riser through a strut, a brace and a top tie that
# make a triangle: (3, 15), (1, 15), (1, 8). The top tie runs on past the
# brick's front; its holes at x = 7 and 5 are the IR sensor's socket.
BRICK_ROW_Y = 15
L_TIE, L_RAIL = -100, -120  # the top tie beside the riser; strut, brace and rail beside the mount
STRUT_AT, BRACE_AT = 3, 1  # x of the 11L strut (y 5 to 15) and the 9L brace (y 7 to 15)
STRUT_PINS_Y = (5, 6, 7)  # into the riser's long arm
RAIL_HOLES_X = tuple(range(-6, 1))  # the 7L rail
TIE_HOLES_X = tuple(range(-1, 8))  # the 9L top tie
TIE_RAIL_PINS_X = (-1, 0)
SOCKET_HOLES_X = (7, 5)  # the top tie's holes for the sensor socket, front first
BRICK_HOLES_STUDS = (-4, -3, -2, 2, 3, 4)  # the brick's side holes at its top row, fore (+) of its centre
BRICK_X_CHOICES = (-5, -4, -3)  # the brick's centre along the rail, leg x

# Centre of mass (docs/design/02-legs.md, "Body and centre of mass"). Coarse:
# the brick, the two large motors, and the rest of the walker lumped at the
# frame's centre.
BRICK_MASS_G = 420.0  # the EV3 brick (about 280 g) with six AA cells
MOTOR_L_MASS_G = 76.0  # a large motor
COM_X_TARGET_STUDS = -0.4  # behind the crankshafts
REST_AT = (0.0, 4.0)  # leg x, y (studs) where the rest of the walker is lumped

# Parts (LDraw names).
BEAM9, BEAM11, BEAM_L35 = "40490", "32525", "32526"
TBEAM, THIN3, LBEAM24 = "60484", "6632", "32140"
PIN, PIN3, AXLE_PIN = "2780", "6558", "3749"
AXLE5, AXLE6, AXLE7, AXLE8_STOP, AXLE10 = "32073", "3706", "44294", "55013", "3737"
BUSH, HALF_BUSH = "3713", "32123b"
BEAM7 = "32524"
BRICK = "95646c01"
GEAR40, GEAR24 = "3649", "3648b"
MOTOR_L = "95658"
GEAR_TEETH = {GEAR40: 40, GEAR24: 24}

# LDraw colours (the viewer only).
INHERIT, BLACK, BLUE, DARK_GREY, LIGHT_GREY = 16, 0, 1, 72, 71


def studs_to_half(v: float) -> float:
    return v * LDU_PER_STUD * H


def leg_point(base: Pose, uv: tuple[float, float], z_ldu: float) -> tuple[float, float, float]:
    """A point of a leg plane (studs, layer in LDU) in the module frame (LDU)."""
    p = base.apply((studs_to_half(uv[0]), studs_to_half(uv[1]), z_ldu * H))
    return tuple(c / H for c in p)  # type: ignore[return-value]


def module_rot(base: Pose, rot: int) -> int:
    return (base @ Pose(rot=rot)).rot


class SideBuilder:
    """Places one side's fixed parts into a shared _Builder, and gives the
    leg code (links.py) the same helpers. `sign` is +1 for the left side
    and -1 for the right; part ids start with `prefix`."""

    def __init__(self, b: _Builder, table: GeometryTable, name: str, sign: int, w_studs: int = W_STUDS):
        self.b = b
        self.table = table
        self.name = name
        self.prefix = f"{name}_"
        self.sign = sign
        offset = Pose(pos=(-sign * int(studs_to_half(w_studs / 2)), 0, 0))
        self.front = offset @ SIDE
        self.back = offset @ SIDE @ BACK_TURN
        self.out_axial = AXIAL_OUT if sign > 0 else AXIAL_IN  # a part's +x outward
        self.in_axial = AXIAL_IN if sign > 0 else AXIAL_OUT
        self.mechanism: list[str] = []
        self.meshes: list[GearMesh] = []

    # -- ids and layers -----------------------------------------------------
    def id(self, local: str) -> str:
        return self.prefix + local

    def z(self, layer_ldu: float) -> float:
        """A layer (LDU, positive outward) as a leg-frame z (LDU)."""
        return self.sign * layer_ldu

    def point(self, base: Pose, uv, layer: float) -> tuple[float, float, float]:
        return leg_point(base, uv, self.z(layer))

    # -- placing ------------------------------------------------------------
    def plain(self, local: str, ldraw: str, base: Pose, uv, layer: float, rot: int, colour: int = INHERIT) -> str:
        pid = self.id(local)
        self.b.add(pid, ldraw, module_rot(base, rot), self.point(base, uv, layer), colour=colour)
        return pid

    def planar(self, local: str, ldraw: str, base: Pose, uv, layer: float, angle: float, rot: int,
               colour: int = INHERIT) -> PlanarPose:
        """A mechanism part whose origin is at leg point uv in `layer`, turned
        `angle` degrees after `rot` lays it in the plane."""
        pid = self.id(local)
        plane = base @ Pose(pos=(0, 0, round(self.z(layer) * H)))
        part = self.b.add_planar(pid, ldraw, plane, uv[0], uv[1], angle, part_rot=rot, colour=colour)
        self.mechanism.append(pid)
        return part.pose  # type: ignore[return-value]

    def link(self, local: str, ldraw: str, base: Pose, layer: float, rot: int,
             holes: tuple[int, int], at: tuple[tuple[float, float], tuple[float, float]],
             colour: int = INHERIT) -> PlanarPose:
        """A planar part whose holes holes[0] and holes[1] land on the leg
        points at[0] and at[1] (studs) in `layer`."""
        geo = self.table.parts[ldraw]
        laid = Pose(rot=rot)
        ha, hb = (laid.apply(geo.connector(n).pos) for n in holes)
        pa, pb = at
        ang = math.atan2(pb[1] - pa[1], pb[0] - pa[0]) - math.atan2(hb[1] - ha[1], hb[0] - ha[0])
        c, s = math.cos(ang), math.sin(ang)
        ra = (c * ha[0] - s * ha[1], s * ha[0] + c * ha[1])
        k = LDU_PER_STUD * H
        u, v = pa[0] - ra[0] / k, pa[1] - ra[1] / k
        # The plane sits at the layer, minus the hole's own z after laying.
        plane = base @ Pose(pos=(0, 0, round(self.z(layer) * H - ha[2])))
        pid = self.id(local)
        part = self.b.add_planar(pid, ldraw, plane, u, v, math.degrees(ang), part_rot=rot, colour=colour)
        self.mechanism.append(pid)
        return part.pose  # type: ignore[return-value]

    def drop(self, local: str) -> None:
        pid = self.id(local)
        part = self.b._by_id.pop(pid)
        self.b.parts.remove(part)
        if pid in self.mechanism:
            self.mechanism.remove(pid)

    def moving_pin(self, local: str, ldraw: str, base: Pose, uv, layer: float, angle: float,
                   holders: list[str], colour: int = BLACK) -> PlanarPose:
        """A pin through moving links, centred at leg point uv in `layer`,
        turned with the link it rides in (angle, degrees), so its square
        outline does not stand in for a round pin at an angle. Joins the
        holes of `holders` (local ids) in turn, like _Builder.pin."""
        pose = self.planar(local, ldraw, base, uv, layer, angle, AXIAL_OUT, colour=colour)
        pid = self.id(local)
        male = self.table.parts[ldraw].connectors[0]
        axis = FloatFrame.of(pose).rotate(male.z)
        centre = self.point(base, uv, layer)
        half = male.length / H / 2
        found = [(h, self.b._hole_on_line(h, centre, half, axis)) for h in map(self.id, holders)]
        for (p1, n1), (p2, n2) in itertools.pairwise(found):
            self.b.joint(p1, n1, p2, n2, "pin")
            self.b.joints[-1] = self.b.joints[-1].model_copy(update={"via": pid})
        return pose

    def hole(self, local: str, base: Pose, uv, layer: float, kinds=("pin_hole", "axle_hole")) -> int:
        return self.b.hole(self.id(local), self.point(base, uv, layer), kinds)

    def through(self, axle: str, holders: list[tuple[str, Pose, tuple, float]]) -> None:
        """No-via joints from an axle (local id) to each hole it passes."""
        for local, base, uv, layer in holders:
            n = self.hole(local, base, uv, layer)
            kind = self.table.parts[self.b._by_id[self.id(local)].ldraw_id].connector(n).kind
            self.b.joint(self.id(axle), 1, self.id(local), n, "axle" if kind == "axle_hole" else "turn")

    def pin(self, local: str, base: Pose, uv, layer: float, a: str, b: str, ldraw: str = PIN,
            extra: str | None = None) -> None:
        """A pin across the layers at leg point uv, centred at `layer`."""
        self.b.pin(self.id(local), self.point(base, uv, layer), self.id(a), self.id(b), ldraw=ldraw,
                   rot=module_rot(base, AXIAL_OUT), colour=BLUE if ldraw == PIN3 else BLACK,
                   extra=self.id(extra) if extra else None)

    # -- the side frame -------------------------------------------------------
    def frame(self) -> None:
        S = self.front
        for side, layer in (("out", L_VERTICAL), ("in", -L_VERTICAL)):
            self.plain(f"vertical_{side}", BEAM9, S, (0, 4), layer, VERTICAL, colour=DARK_GREY)
        self.plain("horizontal", BEAM9, S, (0, 8), L_MIDDLE, ALONG_X, colour=DARK_GREY)
        for side, layer in (("out", L_T), ("in", -L_T)):
            # 60484's origin is the stem's end hole, T_STEM studs below the bar.
            self.plain(f"tbeam_{side}", TBEAM, S, (0, 8 - T_STEM), layer, T_DOWN, colour=DARK_GREY)
        # Three through-axles at y = 8 with a bush at each end.
        for k, x in enumerate(FRAME_AXLES_X):
            ax = f"frame_axle_{k}"
            self.plain(ax, AXLE7, S, (x, 8), 0, AXIAL_OUT, colour=LIGHT_GREY)
            holders = [(f"tbeam_{s}", S, (x, 8), layer) for s, layer in (("out", L_T), ("in", -L_T))]
            holders.append(("horizontal", S, (x, 8), L_MIDDLE))
            if x == 0:
                holders += [(f"vertical_{s}", S, (0, 8), layer) for s, layer in (("out", L_VERTICAL), ("in", -L_VERTICAL))]
            for s, layer in (("out", L_BUSH), ("in", -L_BUSH)):
                bush = f"frame_bush_{k}_{s}"
                self.plain(bush, BUSH, S, (x, 8), layer, FLAT, colour=LIGHT_GREY)
                holders.append((bush, S, (x, 8), layer))
            self.through(ax, holders)
        # 2L pins from each T-beam's stem into its vertical beam.
        for s, sign in (("out", 1), ("in", -1)):
            for y in T_PINS_Y:
                self.pin(f"pin_t_{s}_{y}", S, (0, y), sign * (L_T + L_VERTICAL) / 2, f"tbeam_{s}", f"vertical_{s}")

    # -- drive ------------------------------------------------------------------
    def drive(self) -> None:
        S = self.front
        self.plain("crankshaft", AXLE5, S, CRANKSHAFT, 0, AXIAL_OUT, colour=LIGHT_GREY)
        self.plain("gear40", GEAR40, S, CRANKSHAFT, L_MIDDLE, FLAT, colour=LIGHT_GREY)
        self.plain("gear24", GEAR24, S, TRANSFER, L_MIDDLE, FLAT, colour=LIGHT_GREY)
        self.meshes.append(GearMesh(a=self.id("gear40"), b=self.id("gear24")))
        # Half bushes between each crank and its vertical beam take up the
        # crank's play toward the frame (Open Question 3).
        for side, layer in (("out", L_CRANK_SPACER), ("in", -L_CRANK_SPACER)):
            self.plain(f"crank_spacer_{side}", HALF_BUSH, S, CRANKSHAFT, layer, FLAT, colour=LIGHT_GREY)
        self.through("crankshaft", [
            ("crank_spacer_out", S, CRANKSHAFT, L_CRANK_SPACER),
            ("crank_spacer_in", S, CRANKSHAFT, -L_CRANK_SPACER),
            ("vertical_out", S, CRANKSHAFT, L_VERTICAL),
            ("gear40", S, CRANKSHAFT, L_MIDDLE),
            ("vertical_in", S, CRANKSHAFT, -L_VERTICAL),
        ])
        # The transfer axle: from the outer vertical beam's outer face inward.
        self.plain("transfer_axle", AXLE10, S, TRANSFER, 30 - 100, AXIAL_OUT, colour=LIGHT_GREY)
        self.through("transfer_axle", [
            ("vertical_out", S, TRANSFER, L_VERTICAL),
            ("gear24", S, TRANSFER, L_MIDDLE),
            ("vertical_in", S, TRANSFER, -L_VERTICAL),
        ])

    # -- motor and mount ----------------------------------------------------------
    def motor(self) -> None:
        """The large motor inward of the back leg, its output on the transfer
        axle and its body forward, held between two 11L beams pinned into
        its faces. The outer beam hangs from a 3x5 L riser tied to the
        horizontal beam by two 6L axles; the inner beam is pinned through a
        centre beam to the other side's (walker4.py), so the two motors are
        the frame-to-frame member."""
        S = self.front
        self.plain("motor", MOTOR_L, S, TRANSFER, L_HUB, MOTOR_ROT, colour=DARK_GREY)
        for local, layer in (("mount_out", L_MOUNT_OUT), ("mount_in", L_MOUNT_IN)):
            self.plain(local, BEAM11, S, MOUNT_AT, layer, ALONG_X, colour=DARK_GREY)
            face = layer - 10 if layer > L_HUB else layer + 10  # the beam's face on the motor
            for x, y in MOTOR_PINS:
                self.pin(f"pin_{local}_{x}", S, (x, y), face, local, "motor")
        self.through("transfer_axle", [
            ("mount_out", S, TRANSFER, L_MOUNT_OUT),
            ("motor", S, TRANSFER, L_HUB),
        ])
        self.plain("riser", BEAM_L35, S, RISER_AT, L_RISER, RISER_ROT, colour=DARK_GREY)
        self.pin("pin_riser", S, RISER_AT, (L_RISER + L_MOUNT_OUT) / 2, "riser", "mount_out")
        for k, uv in enumerate(FRAME_TIES):
            ax = f"frame_tie_{k}"
            self.plain(ax, AXLE6, S, uv, (L_MIDDLE + 10 + L_RISER - 10) / 2, AXIAL_OUT, colour=LIGHT_GREY)
            self.through(ax, [("horizontal", S, uv, L_MIDDLE), ("riser", S, uv, L_RISER)])

    # -- the brick mount -----------------------------------------------------------
    def brick_mount(self, brick: str, brick_x: int) -> None:
        """Strut, brace, top tie and rail on this side, and the pins from the
        rail into `brick` (a part id outside this side), whose centre is at
        leg x `brick_x`. The strut takes three pins into the riser's long
        arm; the brace one into the riser's short arm; the top tie joins the
        strut's and the brace's top holes and the rail's; the rail takes a
        pin into every brick side hole it crosses (a 3L pin where the top
        tie's pin is in the same hole)."""
        assert {STRUT_AT, BRACE_AT, *TIE_RAIL_PINS_X, *SOCKET_HOLES_X} <= set(TIE_HOLES_X)
        S = self.front
        self.plain("strut", BEAM11, S, (STRUT_AT, BRICK_ROW_Y - 5), L_RAIL, VERTICAL, colour=DARK_GREY)
        self.plain("brace", BEAM9, S, (BRACE_AT, BRICK_ROW_Y - 4), L_RAIL, VERTICAL, colour=DARK_GREY)
        mid = lambda holes: (holes[0] + holes[-1]) // 2
        self.plain("top_tie", BEAM9, S, (mid(TIE_HOLES_X), BRICK_ROW_Y), L_TIE, ALONG_X, colour=DARK_GREY)
        self.plain("rail", BEAM7, S, (mid(RAIL_HOLES_X), BRICK_ROW_Y), L_RAIL, ALONG_X, colour=DARK_GREY)
        between = (L_TIE + L_RAIL) / 2
        for y in STRUT_PINS_Y:
            self.pin(f"pin_strut_{y}", S, (STRUT_AT, y), between, "riser", "strut")
        self.pin("pin_brace", S, (BRACE_AT, 8), between, "riser", "brace")
        self.pin("pin_tie_strut", S, (STRUT_AT, BRICK_ROW_Y), between, "top_tie", "strut")
        self.pin("pin_tie_brace", S, (BRACE_AT, BRICK_ROW_Y), between, "top_tie", "brace")
        holes = {brick_x + d for d in BRICK_HOLES_STUDS} & set(RAIL_HOLES_X)
        rot = module_rot(S, AXIAL_OUT)
        for x in TIE_RAIL_PINS_X:
            if x in holes:
                self.b.pin(self.id(f"pin_tie_rail_{x}"), self.point(S, (x, BRICK_ROW_Y), L_RAIL), self.id("top_tie"),
                           self.id("rail"), ldraw=PIN3, rot=rot, colour=BLUE, extra=brick)
            else:
                self.pin(f"pin_tie_rail_{x}", S, (x, BRICK_ROW_Y), between, "top_tie", "rail")
        wall = L_RAIL - 10  # the rail's face on the brick's side wall
        for x in sorted(holes - set(TIE_RAIL_PINS_X)):
            self.b.pin(self.id(f"pin_brick_{x}"), self.point(S, (x, BRICK_ROW_Y), wall), self.id("rail"), brick,
                       rot=rot)


# --------------------------------------------------------------------------
# Centre of mass
# --------------------------------------------------------------------------
def part_centre(table: GeometryTable, ldraw: str, pose) -> tuple[float, float]:
    """The volume-weighted centre of a part's boxes, as leg (x, y) studs.
    Module -Z is leg x and module -Y leg y, the same on both sides."""
    acc, vol = [0.0, 0.0, 0.0], 0.0
    for box in table.parts[ldraw].boxes:
        lo, hi = box.min, box.max
        v = math.prod(h - l for l, h in zip(lo, hi))
        c = pose.apply(tuple((l + h) / 2 for l, h in zip(lo, hi)))
        acc = [a + v * ci for a, ci in zip(acc, c)]
        vol += v
    k = LDU_PER_STUD * H
    return -acc[2] / vol / k, -acc[1] / vol / k


def com_estimate(masses: list[tuple[float, tuple[float, float]]]) -> tuple[float, float]:
    """The centre of mass of (mass, (x, y)) items, leg studs."""
    total = sum(m for m, _ in masses)
    return (sum(m * p[0] for m, p in masses) / total, sum(m * p[1] for m, p in masses) / total)
