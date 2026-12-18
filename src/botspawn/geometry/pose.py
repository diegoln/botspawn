"""Exact axis-aligned poses (docs/design/01-geometry.md, "Units, frame and poses").

A Pose is an integer position in half-LDU and one of the 24 proper
axis-aligned rotations, stored as an index into ROTATIONS. Composition and
inversion are exact integer arithmetic, so equality is equality.

Step 2 adds two float frames for the parts of a mechanism, which turn by
any angle about one axis (docs/design/02-legs.md, "Angled parts"):
PlanarPose, a part's pose as a step-1 plane plus a position and an angle in
that plane, and FloatFrame, any rotation and position. Every frame type has
the same interface (pos, matrix, apply, rotate, compose / @, inverse), so a
check that composes a part pose with a connector frame works for all three.

Frame: LDraw's, unchanged: right-handed, -Y up, -Z toward the robot's front.
"""

from __future__ import annotations

import math
from itertools import permutations, product

from pydantic import BaseModel, ConfigDict

from botspawn.geometry.units import HALF_LDU_PER_LDU, LDU_PER_STUD

Vec = tuple[int, int, int]
Mat = tuple[Vec, Vec, Vec]  # rows


def _det(m: Mat) -> int:
    (a, b, c), (d, e, f), (g, h, i) = m
    return a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)


def _generate() -> list[Mat]:
    out: list[Mat] = []
    for perm in permutations(range(3)):
        for signs in product((1, -1), repeat=3):
            rows = []
            for r in range(3):
                row = [0, 0, 0]
                row[perm[r]] = signs[r]
                rows.append(tuple(row))
            m: Mat = tuple(rows)  # type: ignore[assignment]
            if _det(m) == 1:
                out.append(m)
    out.sort(reverse=True)  # identity first, so Pose() is the identity
    return out


ROTATIONS: list[Mat] = _generate()
_INDEX: dict[Mat, int] = {m: i for i, m in enumerate(ROTATIONS)}
assert len(ROTATIONS) == 24 and len(_INDEX) == 24
assert ROTATIONS[0] == ((1, 0, 0), (0, 1, 0), (0, 0, 1))


def matmul(a: Mat, b: Mat) -> Mat:
    return tuple(  # type: ignore[return-value]
        tuple(sum(a[r][k] * b[k][c] for k in range(3)) for c in range(3)) for r in range(3)
    )


def transpose(m: Mat) -> Mat:
    return tuple(tuple(m[r][c] for r in range(3)) for c in range(3))  # type: ignore[return-value]


def mat_vec(m: Mat, v: tuple[float, float, float]) -> tuple:
    return tuple(sum(m[r][k] * v[k] for k in range(3)) for r in range(3))


def rot_index(m: Mat) -> int:
    """Index of a proper axis-aligned rotation matrix; ValueError otherwise."""
    m = tuple(tuple(int(x) for x in row) for row in m)  # type: ignore[assignment]
    try:
        return _INDEX[m]
    except KeyError:
        raise ValueError(f"not a proper axis-aligned rotation: {m}") from None


def rotation_from_axes(x: Vec, z: Vec) -> int:
    """The rotation whose columns are x, y = z cross x, z (a frame's axes)."""
    y = (z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0])
    return rot_index(((x[0], y[0], z[0]), (x[1], y[1], z[1]), (x[2], y[2], z[2])))


class Pose(BaseModel):
    """pos in half-LDU; rot is an index into ROTATIONS."""

    model_config = ConfigDict(frozen=True)

    pos: Vec = (0, 0, 0)
    rot: int = 0

    @property
    def matrix(self) -> Mat:
        return ROTATIONS[self.rot]

    def compose(self, other: AnyFrame) -> AnyFrame:
        """self ∘ other: first other, then self. A PlanarPose stays planar
        (its plane is composed); a FloatFrame stays a FloatFrame."""
        if isinstance(other, PlanarPose):
            return other.model_copy(update={"plane": self.compose(other.plane)})
        if isinstance(other, FloatFrame):
            return FloatFrame.of(self).compose(other)
        m = self.matrix
        p = mat_vec(m, other.pos)
        return Pose(
            pos=(p[0] + self.pos[0], p[1] + self.pos[1], p[2] + self.pos[2]),
            rot=_INDEX[matmul(m, other.matrix)],
        )

    def __matmul__(self, other: AnyFrame) -> AnyFrame:
        return self.compose(other)

    def inverse(self) -> Pose:
        mt = transpose(self.matrix)
        p = mat_vec(mt, self.pos)
        return Pose(pos=(-p[0], -p[1], -p[2]), rot=_INDEX[mt])

    def apply(self, v: tuple) -> tuple:
        """Transform a point (any numeric type) from this pose's frame."""
        p = mat_vec(self.matrix, v)
        return tuple(p[i] + self.pos[i] for i in range(3))

    def rotate(self, v: tuple) -> tuple:
        """Transform a direction (no translation)."""
        return mat_vec(self.matrix, v)

    @staticmethod
    def translation(x: int, y: int, z: int) -> Pose:
        return Pose(pos=(x, y, z))


FMat = tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]
FVec = tuple[float, float, float]

# Two float axes count as parallel when | |a . b| - 1 | is at most this.
AXIS_TOLERANCE_COS = 1e-6


class FloatFrame(BaseModel):
    """Any proper rotation (rows, floats) and a position in half-LDU (floats,
    like Pose.pos), for a connector or box on a planar part."""

    model_config = ConfigDict(frozen=True)

    rot: FMat = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    pos: FVec = (0.0, 0.0, 0.0)

    @staticmethod
    def of(frame: AnyFrame) -> FloatFrame:
        if isinstance(frame, FloatFrame):
            return frame
        if isinstance(frame, PlanarPose):
            return frame.frame
        m = frame.matrix
        return FloatFrame(
            rot=tuple(tuple(float(x) for x in row) for row in m),  # type: ignore[arg-type]
            pos=tuple(float(c) for c in frame.pos),  # type: ignore[arg-type]
        )

    @property
    def matrix(self) -> FMat:
        return self.rot

    def compose(self, other: AnyFrame) -> FloatFrame:
        o = FloatFrame.of(other)
        p = mat_vec(self.rot, o.pos)
        return FloatFrame(
            rot=matmul(self.rot, o.rot),  # type: ignore[arg-type]
            pos=tuple(p[i] + self.pos[i] for i in range(3)),  # type: ignore[arg-type]
        )

    def __matmul__(self, other: AnyFrame) -> FloatFrame:
        return self.compose(other)

    def inverse(self) -> FloatFrame:
        mt = transpose(self.rot)
        p = mat_vec(mt, self.pos)
        return FloatFrame(rot=mt, pos=(-p[0], -p[1], -p[2]))  # type: ignore[arg-type]

    def apply(self, v: tuple) -> tuple:
        p = mat_vec(self.rot, v)
        return tuple(p[i] + self.pos[i] for i in range(3))

    def rotate(self, v: tuple) -> tuple:
        return mat_vec(self.rot, v)


class PlanarPose(BaseModel):
    """A mechanism part's pose: first the part's own axis-aligned rotation
    into the plane (part_rot, an index into ROTATIONS: a beam's length along
    the plane's x and its hole axes along the plane's z), then a turn of
    angle_deg about the plane's z, then a move of (u_studs, v_studs) along
    the plane's x and y, then the plane (a step-1 Pose) into the frame it is
    placed in:

        world(q) = plane.apply(T(20u, 20v, 0) . Rz(angle) . R_part . q)   (LDU)
    """

    model_config = ConfigDict(frozen=True)

    plane: Pose
    u_studs: float
    v_studs: float
    angle_deg: float
    part_rot: int = 0

    @property
    def frame(self) -> FloatFrame:
        a = math.radians(self.angle_deg)
        c, s = math.cos(a), math.sin(a)
        k = LDU_PER_STUD * HALF_LDU_PER_LDU
        local = FloatFrame(
            rot=((c, -s, 0.0), (s, c, 0.0), (0.0, 0.0, 1.0)),
            pos=(k * self.u_studs, k * self.v_studs, 0.0),
        )
        return FloatFrame.of(self.plane).compose(local).compose(Pose(rot=self.part_rot))

    @property
    def pos(self) -> FVec:
        return self.frame.pos

    @property
    def matrix(self) -> FMat:
        return self.frame.rot

    def compose(self, other: AnyFrame) -> FloatFrame:
        """A connector or box frame on this part. Never another PlanarPose."""
        if isinstance(other, PlanarPose):
            raise TypeError("a PlanarPose is never composed into another PlanarPose")
        return self.frame.compose(other)

    def __matmul__(self, other: AnyFrame) -> FloatFrame:
        return self.compose(other)

    def inverse(self) -> FloatFrame:
        return self.frame.inverse()

    def apply(self, v: tuple) -> tuple:
        return self.frame.apply(v)

    def rotate(self, v: tuple) -> tuple:
        return self.frame.rotate(v)


AnyFrame = Pose | PlanarPose | FloatFrame


def is_exact(frame: AnyFrame) -> bool:
    """A step-1 Pose: integer positions and an axis-aligned rotation."""
    return isinstance(frame, Pose)


def parallel(a: tuple, b: tuple) -> bool:
    """Two unit axes are parallel: exactly for integer axes, within
    AXIS_TOLERANCE_COS otherwise."""
    d = sum(x * y for x, y in zip(a, b))
    if all(isinstance(c, int) for c in (*a, *b)):
        return abs(d) == 1
    return abs(abs(d) - 1) <= AXIS_TOLERANCE_COS


IDENTITY_ROT = rot_index(((1, 0, 0), (0, 1, 0), (0, 0, 1)))
IDENTITY = Pose(pos=(0, 0, 0), rot=IDENTITY_ROT)


def _axis_rotation(axis: str, deg: int) -> Pose:
    q = (deg // 90) % 4
    c, s = ((1, 0), (0, 1), (-1, 0), (0, -1))[q]
    if axis == "x":
        m = ((1, 0, 0), (0, c, -s), (0, s, c))
    elif axis == "y":
        m = ((c, 0, s), (0, 1, 0), (-s, 0, c))
    elif axis == "z":
        m = ((c, -s, 0), (s, c, 0), (0, 0, 1))
    else:
        raise ValueError(axis)
    if deg % 90:
        raise ValueError("step-1 poses are axis-aligned: multiples of 90 degrees only")
    return Pose(rot=rot_index(m))


def Rx(deg: int) -> Pose:
    return _axis_rotation("x", deg)


def Ry(deg: int) -> Pose:
    return _axis_rotation("y", deg)


def Rz(deg: int) -> Pose:
    return _axis_rotation("z", deg)
