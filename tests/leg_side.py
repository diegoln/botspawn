"""Test-only placement of one side of the walker (docs/design/02-legs.md,
stage 1): the side frame, a front and a back default leg on one crankshaft,
the 40T/24T drive and the transfer axle, at any crank angle.

The leg parts that are not collected yet get hand-entered records here
(source "test"), in the step-1 beam convention: a beam lies along its own z
with its holes along its own y, a pin or axle runs along its own x. Their
outlines are boxes from the parts' nominal Technic sizes; stage 2 replaces
them with collected records and the walker module (stage 4) replaces this
file.

Frames. The side frame `SIDE` carries the front leg frame into the module
frame: leg x to module -Z (forward), leg y to module -Y (up), leg z to
module -X, which points to the robot's left, so leg z points outward on the
left side. A layer offset in LDU (positive outward) is the leg z. The back
leg's plane is the side frame turned 180 degrees about the leg's y, so its
z points inward and its angles are 180 - theta.
"""

from __future__ import annotations

import itertools
import math
from functools import lru_cache

from botspawn.geometry.pose import FloatFrame, Pose, Ry, rotation_from_axes
from botspawn.geometry.table import GeometryTable, load_table
from botspawn.geometry.types import (
    Assembly,
    Box,
    Connector,
    GearInfo,
    GearMesh,
    InstancePlacement,
    PartGeometry,
)
from botspawn.model.linkage import (
    DEFAULT_LEG,
    LegTemplate,
    Solved,
    lambda_linkage,
    solve,
)
from botspawn.modules.placed import _Builder

H = 2  # half-LDU per LDU

# --------------------------------------------------------------------------
# Hand-entered records (half-LDU)
# --------------------------------------------------------------------------
_Y, _X = (0, 1, 0), (1, 0, 0)


def _hole(kind: str, z: int, x: int = 0, length: int = 40) -> Connector:
    return Connector(kind=kind, pos=(x, 0, z), z=_Y, x=_X, length=length, source="test")


def _male(kind: str, start: int, length: int) -> Connector:
    return Connector(kind=kind, pos=(start, 0, 0), z=_X, x=_Y, length=length, source="test")


def _box(lo, hi) -> Box:
    return Box(min=lo, max=hi)


HAND_PARTS: dict[str, PartGeometry] = {
    # Thin liftarm 1x3, axle holes at both ends, 10 LDU thick.
    "6632": PartGeometry(
        ldraw_id="6632",
        connectors=[_hole("pin_hole", 0, length=20), _hole("axle_hole", -40, length=20),
                    _hole("axle_hole", 40, length=20)],
        boxes=[_box((-18, -10, -58), (18, 10, 58))],
    ),
    # L-beam 2x4 thick: corner at the origin, long arm along +z (4 holes),
    # short arm along +x (the corner and one more hole).
    "32140": PartGeometry(
        ldraw_id="32140",
        connectors=[_hole("pin_hole", z) for z in (0, 40, 80, 120)] + [_hole("pin_hole", 0, x=40)],
        boxes=[_box((-18, -20, -18), (18, 20, 138)), _box((18, -20, -18), (58, 20, 18))],
    ),
    # Axle-pin: pin end along +x, axle end along -x, each one stud.
    "3749": PartGeometry(
        ldraw_id="3749",
        connectors=[_male("pin", 0, 40), _male("axle", -40, 40)],
        boxes=[_box((-40, -16, -16), (40, 16, 16))],
    ),
    # T-beam 3x3: bar along z, stem along +x.
    "60484": PartGeometry(
        ldraw_id="60484",
        connectors=[_hole("pin_hole", z) for z in (-40, 0, 40)]
        + [_hole("pin_hole", 0, x=40), _hole("pin_hole", 0, x=80)],
        boxes=[_box((-18, -20, -58), (18, 20, 58)), _box((18, -20, -18), (98, 20, 18))],
    ),
    # Axle 7L.
    "44294": PartGeometry(
        ldraw_id="44294", connectors=[_male("axle", -140, 280)],
        boxes=[_box((-139, -12, -12), (139, 12, 12))],
    ),
    # Axle 8L with stop at the -x end (the stop is 6 LDU thick).
    "55013": PartGeometry(
        ldraw_id="55013", connectors=[_male("axle", -148, 308)],
        boxes=[_box((-147, -12, -12), (159, 12, 12)), _box((-160, -18, -18), (-148, 18, 18))],
    ),
    # Axle 6L.
    "3706": PartGeometry(
        ldraw_id="3706", connectors=[_male("axle", -120, 240)],
        boxes=[_box((-119, -12, -12), (119, 12, 12))],
    ),
    # Axle 10L.
    "3737": PartGeometry(
        ldraw_id="3737", connectors=[_male("axle", -200, 400)],
        boxes=[_box((-199, -12, -12), (199, 12, 12))],
    ),
    # Half bush: axle hole along z, 10 LDU long.
    "32123b": PartGeometry(
        ldraw_id="32123b",
        connectors=[Connector(kind="axle_hole", pos=(0, 0, 0), z=(0, 0, 1), x=_X, length=20, source="test")],
        boxes=[_box((-16, -16, -10), (16, 16, 10))],
    ),
    # Gears: axle hole along z, 8 LDU thick, boxes to the tooth tips.
    "3649": PartGeometry(
        ldraw_id="3649",
        connectors=[Connector(kind="axle_hole", pos=(0, 0, 0), z=(0, 0, 1), x=_X, length=16, source="test")],
        boxes=[_box((-105, -105, -8), (105, 105, 8))],
        gear=GearInfo(teeth=40, kind="spur", centre=(0, 0, 0), axis=(0, 0, 1)),
    ),
    "3648b": PartGeometry(
        ldraw_id="3648b",
        connectors=[Connector(kind="axle_hole", pos=(0, 0, 0), z=(0, 0, 1), x=_X, length=16, source="test")],
        boxes=[_box((-65, -65, -8), (65, 65, 8))],
        gear=GearInfo(teeth=24, kind="spur", centre=(0, 0, 0), axis=(0, 0, 1)),
    ),
}


@lru_cache(maxsize=1)
def side_table() -> GeometryTable:
    t = load_table()
    return t.model_copy(update={"parts": {**t.parts, **HAND_PARTS}})


# --------------------------------------------------------------------------
# Frames and rotations
# --------------------------------------------------------------------------
LEG_ROT = rotation_from_axes((0, 0, -1), (-1, 0, 0))  # leg x -> -Z, leg z -> -X (left)
SIDE = Pose(rot=LEG_ROT)
BACK = SIDE @ Ry(180)  # leg y kept, x and z reversed

# Part rotations into a leg plane (part frame -> leg frame).
ALONG_X = rotation_from_axes((0, 1, 0), (1, 0, 0))  # a beam along leg x, holes along leg z
ALONG_X_FLIP = rotation_from_axes((0, -1, 0), (1, 0, 0))  # the same, turned over
VERTICAL = rotation_from_axes((1, 0, 0), (0, 1, 0))  # a beam along leg y
T_DOWN = rotation_from_axes((0, -1, 0), (1, 0, 0))  # T bar along leg x, stem down (-y)
AXIAL_OUT = rotation_from_axes((0, 0, 1), (1, 0, 0))  # a pin or axle along +leg z
AXIAL_IN = rotation_from_axes((0, 0, -1), (1, 0, 0))  # along -leg z
FLAT = Pose().rot  # a gear: its axle along leg z

# Layer centres, LDU outward from the frame's centre plane (front leg's side).
L_ROCKER, L_FOOT_ARM, L_COUPLER, L_CRANK = 100, 80, 60, 45
L_T, L_VERTICAL, L_MIDDLE = 40, 20, 0

CRANKSHAFT = (0, 0)
TRANSFER = (0, 4)

# Motor and mount (Open Question 2), layers inward of the back leg's stack.
MOTOR_ROT = rotation_from_axes((0, 0, -1), (-1, 0, 0))  # axle along leg z, body forward, tab up
RISER_ROT = rotation_from_axes((-1, 0, 0), (0, 1, 0))  # 3x5 L: long arm up from (3, 4), short arm aft at y = 8
L_RISER, L_MOUNT_OUT, L_HUB, L_MOUNT_IN = -100, -120, -160, -200
W_STUDS = 21  # frame spacing: the two inner mount beams meet at the robot's centre plane
L_CENTRE = -W_STUDS * 10  # the robot's centre plane, LDU from this side's centre plane
L_PARTNER = L_CENTRE - 10  # the other side's inner mount beam (a stand-in, mirrored)
MOTOR_PINS = ((-1, 4), (1, 4), (7, 4), (9, 4))  # hub face and body rail holes
FRAME_TIES = ((2, 8), (3, 8))  # 6L axles from the horizontal beam to the riser
CENTRE_PINS = ((0, 4), (3, 4), (5, 4))  # the two inner mount beams pinned together
GEAR_RATIO_TEETH = (40, 24)


def _studs_to_half(v: float) -> float:
    return v * 20 * H


def leg_point(base: Pose, uv: tuple[float, float], z_ldu: float) -> tuple[float, float, float]:
    """A point of a leg plane (studs, layer in LDU) in the module frame (LDU)."""
    p = base.apply((_studs_to_half(uv[0]), _studs_to_half(uv[1]), z_ldu * H))
    return tuple(c / H for c in p)  # type: ignore[return-value]


def _module_rot(base: Pose, rot: int) -> int:
    return (base @ Pose(rot=rot)).rot


# --------------------------------------------------------------------------
# The side
# --------------------------------------------------------------------------
class Side:
    """One side, built at crank angle theta (degrees, the front leg's)."""

    def __init__(self, theta: float, template: LegTemplate = DEFAULT_LEG):
        self.theta = theta
        self.template = template
        self.table = side_table()
        self.b = _Builder(self.table)
        self.linkage = lambda_linkage(template)
        front = solve(self.linkage, theta)
        back = solve(self.linkage, 180 - theta)
        if front is None or back is None:
            raise ValueError(f"the default leg does not close at {theta}")
        self.solved = {"front": front, "back": back}
        self.mechanism: list[str] = []
        self.meshes: list[GearMesh] = []
        self._frame()
        self._drive()
        self._motor()
        for leg, base in (("front", SIDE), ("back", BACK)):
            self._leg(leg, base, self.solved[leg])

    # -- helpers ----------------------------------------------------------
    def plain(self, pid: str, ldraw: str, base: Pose, uv, z: float, rot: int, colour: int = 16) -> None:
        self.b.add(pid, ldraw, _module_rot(base, rot), leg_point(base, uv, z), colour=colour)

    def link(self, pid: str, ldraw: str, base: Pose, z: float, rot: int,
             holes: tuple[int, int], at: tuple[tuple[float, float], tuple[float, float]]) -> None:
        """A planar part whose holes holes[0] and holes[1] land on the leg
        points at[0] and at[1] (studs) in layer z."""
        geo = self.table.parts[ldraw]
        laid = Pose(rot=rot)
        ha, hb = (laid.apply(geo.connector(n).pos) for n in holes)
        (pa, pb) = at
        ang = math.atan2(pb[1] - pa[1], pb[0] - pa[0]) - math.atan2(hb[1] - ha[1], hb[0] - ha[0])
        c, s = math.cos(ang), math.sin(ang)
        ra = (c * ha[0] - s * ha[1], s * ha[0] + c * ha[1])
        u = pa[0] - ra[0] / (20 * H)
        v = pa[1] - ra[1] / (20 * H)
        # The plane sits at the layer, minus the hole's own z after laying.
        plane = base @ Pose(pos=(0, 0, round(z * H - ha[2])))
        self.b.add_planar(pid, ldraw, plane, u, v, math.degrees(ang), part_rot=rot)
        self.mechanism.append(pid)

    def _drop(self, pid: str) -> None:
        part = self.b._by_id.pop(pid)
        self.b.parts.remove(part)
        self.mechanism.remove(pid)

    def moving_pin(self, pid: str, ldraw: str, base: Pose, uv, z: float, angle: float,
                   holders: list[str], colour: int = 0) -> None:
        """A pin through moving links, centred at leg point uv, layer z (LDU),
        turned with the link it rides in (angle, degrees), so its square
        outline does not stand in for a round pin at an angle. Joins the
        holes of `holders` in turn, like _Builder.pin."""
        plane = base @ Pose(pos=(0, 0, round(z * H)))
        part = self.b.add_planar(pid, ldraw, plane, uv[0], uv[1], angle, part_rot=AXIAL_OUT, colour=colour)
        self.mechanism.append(pid)
        male = self.table.parts[ldraw].connectors[0]
        axis = part.pose.rotate(male.z)
        centre = leg_point(base, uv, z)
        half = male.length / H / 2
        found = [(h, self.b._hole_on_line(h, centre, half, axis)) for h in holders]
        for (p1, n1), (p2, n2) in itertools.pairwise(found):
            self.b.joint(p1, n1, p2, n2, "pin")
            self.b.joints[-1] = self.b.joints[-1].model_copy(update={"via": pid})

    def hole(self, pid: str, base: Pose, uv, z: float, kinds=("pin_hole", "axle_hole")) -> int:
        return self.b.hole(pid, leg_point(base, uv, z), kinds)

    def through(self, axle: str, holders: list[tuple[str, Pose, tuple, float]]) -> None:
        """No-via joints from an axle to each hole it passes."""
        for pid, base, uv, z in holders:
            n = self.hole(pid, base, uv, z)
            kind = self.table.parts[self.b._by_id[pid].ldraw_id].connector(n).kind
            self.b.joint(axle, 1, pid, n, "axle" if kind == "axle_hole" else "turn")

    # -- frame --------------------------------------------------------------
    def _frame(self) -> None:
        S = SIDE
        for side, z in (("out", L_VERTICAL), ("in", -L_VERTICAL)):
            self.plain(f"vertical_{side}", "40490", S, (0, 4), z, VERTICAL, colour=72)
        self.plain("horizontal", "40490", S, (0, 8), L_MIDDLE, ALONG_X, colour=72)
        for side, z in (("out", L_T), ("in", -L_T)):
            self.plain(f"tbeam_{side}", "60484", S, (0, 8), z, T_DOWN, colour=72)
        # Three through-axles at y = 8 with a bush at each end.
        for k, x in enumerate((-1, 0, 1)):
            ax = f"frame_axle_{k}"
            self.plain(ax, "44294", S, (x, 8), 0, AXIAL_OUT, colour=71)
            holders = [(f"tbeam_{s}", S, (x, 8), z) for s, z in (("out", L_T), ("in", -L_T))]
            holders.append(("horizontal", S, (x, 8), L_MIDDLE))
            if x == 0:
                holders += [(f"vertical_{s}", S, (0, 8), z) for s, z in (("out", L_VERTICAL), ("in", -L_VERTICAL))]
            for s, z in (("out", 60), ("in", -60)):
                bush = f"frame_bush_{k}_{s}"
                self.plain(bush, "3713", S, (x, 8), z, FLAT, colour=71)
                holders.append((bush, S, (x, 8), z))
            self.through(ax, holders)
        # 2L pins from each T-beam's stem into its vertical beam.
        for s, sign in (("out", 1), ("in", -1)):
            for y in (7, 6):
                self.b.pin(f"pin_t_{s}_{y}", leg_point(S, (0, y), sign * 30), f"tbeam_{s}", f"vertical_{s}",
                           rot=_module_rot(S, AXIAL_OUT), colour=0)

    # -- drive ----------------------------------------------------------------
    def _drive(self) -> None:
        S = SIDE
        self.plain("crankshaft", "32073", S, CRANKSHAFT, 0, AXIAL_OUT, colour=71)
        self.plain("gear40", "3649", S, CRANKSHAFT, L_MIDDLE, FLAT, colour=71)
        self.plain("gear24", "3648b", S, TRANSFER, L_MIDDLE, FLAT, colour=71)
        self.meshes.append(GearMesh(a="gear40", b="gear24"))
        # Half bushes between each crank and its vertical beam (30 to 40 LDU)
        # take up the crank's play toward the frame (Open Question 3).
        for side, z in (("out", 35), ("in", -35)):
            self.plain(f"crank_spacer_{side}", "32123b", S, CRANKSHAFT, z, FLAT, colour=71)
        self.through("crankshaft", [
            ("crank_spacer_out", S, CRANKSHAFT, 35),
            ("crank_spacer_in", S, CRANKSHAFT, -35),
            ("vertical_out", S, CRANKSHAFT, L_VERTICAL),
            ("gear40", S, CRANKSHAFT, L_MIDDLE),
            ("vertical_in", S, CRANKSHAFT, -L_VERTICAL),
        ])
        # The transfer axle: from the outer vertical beam's outer face inward.
        self.plain("transfer_axle", "3737", S, TRANSFER, 30 - 100, AXIAL_OUT, colour=71)
        self.through("transfer_axle", [
            ("vertical_out", S, TRANSFER, L_VERTICAL),
            ("gear24", S, TRANSFER, L_MIDDLE),
            ("vertical_in", S, TRANSFER, -L_VERTICAL),
        ])

    # -- motor and mount ------------------------------------------------------
    def _motor(self) -> None:
        """The large motor inward of the back leg, its output on the transfer
        axle and its body forward, held between two 11L beams pinned into
        its faces. The outer beam hangs from a 3x5 L riser tied to the
        horizontal beam by two 6L axles; the inner beam is pinned to the
        other side's inner beam at the robot's centre plane, so the two
        motors are the frame-to-frame member."""
        S = SIDE
        across = _module_rot(S, AXIAL_OUT)
        self.plain("motor", "95658", S, TRANSFER, L_HUB, MOTOR_ROT, colour=72)
        for pid, z in (("mount_out", L_MOUNT_OUT), ("mount_in", L_MOUNT_IN)):
            self.plain(pid, "32525", S, (4, 4), z, ALONG_X, colour=72)
            face = z - 10 if z > L_HUB else z + 10  # the beam's face on the motor
            for x, y in MOTOR_PINS:
                self.b.pin(f"pin_{pid}_{x}", leg_point(S, (x, y), face), pid, "motor", rot=across, colour=0)
        self.through("transfer_axle", [
            ("mount_out", S, TRANSFER, L_MOUNT_OUT),
            ("motor", S, TRANSFER, L_HUB),
        ])
        self.plain("riser", "32526", S, (3, 4), L_RISER, RISER_ROT, colour=72)
        self.b.pin("pin_riser", leg_point(S, (3, 4), (L_RISER + L_MOUNT_OUT) / 2), "riser", "mount_out",
                   rot=across, colour=0)
        for k, uv in enumerate(FRAME_TIES):
            ax = f"frame_tie_{k}"
            self.plain(ax, "3706", S, uv, (10 + L_RISER - 10) / 2, AXIAL_OUT, colour=71)
            self.through(ax, [("horizontal", S, uv, L_MIDDLE), ("riser", S, uv, L_RISER)])
        # The other side's inner beam, so the centre pins have both holes.
        self.plain("partner_mount_in", "32525", S, (4, 4), L_PARTNER, ALONG_X, colour=72)
        for x, y in CENTRE_PINS:
            self.b.pin(f"pin_centre_{x}", leg_point(S, (x, y), L_CENTRE), "mount_in", "partner_mount_in",
                       rot=across, colour=0)

    # -- legs -----------------------------------------------------------------
    def _leg(self, leg: str, base: Pose, s: Solved) -> None:
        t = self.template
        O, B, C, D = (s.at(j) for j in ("O", "B", "C", "D"))
        foot = s.at("foot")
        ux, uy = (C[0] - B[0]) / t.coupler_span, (C[1] - B[1]) / t.coupler_span

        def along(a: float) -> tuple[float, float]:
            return (B[0] + a * ux, B[1] + a * uy)

        p = f"{leg}_"
        self.link(p + "crank", "6632", base, L_CRANK, ALONG_X, (2, 3), (O, B))
        self.link(p + "coupler", "32524", base, L_COUPLER, ALONG_X, (2, 6), (B, C))
        # The L-beam's corner (hole 1) on the coupler, its long arm's end
        # (hole 4) at the foot and its short arm's hole (5) on C: of the two
        # ways to lay it, take the one that puts hole 5 on C.
        for rot in (ALONG_X, ALONG_X_FLIP):
            self.link(p + "foot_arm", "32140", base, L_FOOT_ARM, rot, (1, 4), (along(t.foot_along), foot))
            try:
                self.hole(p + "foot_arm", base, C, L_FOOT_ARM)
                break
            except ValueError:
                self._drop(p + "foot_arm")
        else:
            raise ValueError("the foot arm's short arm does not reach C")
        self.link(p + "rocker", "32525", base, L_ROCKER, ALONG_X, (1, 11), (D, C))

        # Crankshaft into the crank's axle hole.
        self.through("crankshaft", [(p + "crank", base, O, L_CRANK)])
        # B: axle-pin, axle end in the crank, pin end in the coupler.
        ap = p + "axle_pin"
        self.plain(ap, "3749", base, B, 50, AXIAL_OUT, colour=1)
        self.b.joint(ap, 1, p + "coupler", self.hole(p + "coupler", base, B, L_COUPLER), "pin")
        self.b.joint(ap, 2, p + "crank", self.hole(p + "crank", base, B, L_CRANK), "axle")
        # C: 3L pin through coupler, foot arm and rocker.
        coupler_deg = math.degrees(math.atan2(C[1] - B[1], C[0] - B[0]))
        self.moving_pin(p + "pin_c", "6558", base, C, 80, coupler_deg,
                        [p + "coupler", p + "foot_arm", p + "rocker"], colour=1)
        # The foot arm's corner pinned to the coupler at hole a.
        self.moving_pin(p + "pin_corner", "2780", base, along(t.foot_along), 70, coupler_deg,
                        [p + "coupler", p + "foot_arm"])
        # Rocker pivot: an 8L axle with its stop outside the rocker, through
        # the horizontal beam, with a bush on the beam's inner face.
        piv, bush = p + "pivot_axle", p + "pivot_bush"
        stop_face = L_ROCKER + 10  # outer face of the rocker
        # The stop is own x -80 to -74 LDU and the body starts at -74.
        # AXIAL_IN turns own +x inward, so own -74 lands on the rocker's
        # outer face with the origin 74 LDU inside it.
        self.plain(piv, "55013", base, D, stop_face - 74, AXIAL_IN, colour=71)
        self.plain(bush, "3713", base, D, -20, FLAT, colour=71)
        self.through(piv, [(p + "rocker", base, D, L_ROCKER), ("horizontal", SIDE, (D[0] if leg == "front" else -D[0], D[1]), L_MIDDLE),
                           (bush, base, D, -20)])

    # -- outputs --------------------------------------------------------------
    def assembly(self) -> Assembly:
        parts = [q.model_copy(update={"id": f"side/{q.id}"}) for q in self.b.parts]
        joints = [j.model_copy(update={"a": f"side/{j.a}", "b": f"side/{j.b}",
                                       "via": f"side/{j.via}" if j.via else None}) for j in self.b.joints]
        meshes = [GearMesh(a=f"side/{m.a}", b=f"side/{m.b}") for m in self.meshes]
        return Assembly(parts=parts, joints=joints, gear_meshes=meshes,
                        instances={"side": InstancePlacement(module_type="test.leg_side", pose=Pose())})

    def frame_of(self, pid: str) -> FloatFrame:
        return FloatFrame.of(self.b._by_id[pid].pose)


def foot_module(theta: float, leg: str = "front") -> tuple[float, float, float]:
    """The foot's position in the module frame (LDU) at crank angle theta."""
    l = lambda_linkage(DEFAULT_LEG)
    s = solve(l, theta if leg == "front" else 180 - theta)
    assert s is not None
    return leg_point(SIDE if leg == "front" else BACK, s.at("foot"), L_FOOT_ARM)


def _box_gap_2d(local: tuple, box, skip: int) -> float:
    """Distance (half-LDU) from a point to a box in the two local axes other
    than `skip`; 0 inside."""
    d2 = 0.0
    for i in range(3):
        if i == skip:
            continue
        lo, hi = box.min[i], box.max[i]
        d = max(lo - local[i], 0.0, local[i] - hi)
        d2 += d * d
    return math.sqrt(d2)


def back_leg_gap_to(side: Side, uv: tuple[float, float]) -> tuple[float, str]:
    """The smallest in-plane distance (studs) from the line through leg point
    uv along the leg z to the outline of a moving back-leg part, and which
    part. The rocker pivot (fixed) is left out."""
    axis = BACK.rotate((0, 0, 1))
    best = (math.inf, "")
    for part in side.b.parts:
        if not part.id.startswith("back_") or part.id.startswith("back_pivot"):
            continue
        frame = FloatFrame.of(part.pose)
        inv = frame.inverse()
        local_axis = inv.rotate(axis)
        skip = max(range(3), key=lambda i: abs(local_axis[i]))
        # Any point of the line will do: the gap is measured across it.
        world = [c * H for c in leg_point(SIDE, uv, 0)]
        local = inv.apply(world)
        for box in side.table.parts[part.ldraw_id].boxes:
            g = _box_gap_2d(local, box, skip) / (20 * H)
            if g < best[0]:
                best = (g, part.id)
    return best
