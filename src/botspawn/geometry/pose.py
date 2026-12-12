"""Exact axis-aligned poses (docs/design/01-geometry.md, "Units, frame and poses").

A Pose is an integer position in half-LDU and one of the 24 proper
axis-aligned rotations, stored as an index into ROTATIONS. Composition and
inversion are exact integer arithmetic, so equality is equality.

Frame: LDraw's, unchanged: right-handed, -Y up, -Z toward the robot's front.
"""

from __future__ import annotations

from itertools import permutations, product

from pydantic import BaseModel, ConfigDict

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

    def compose(self, other: Pose) -> Pose:
        """self ∘ other: first other, then self."""
        m = self.matrix
        p = mat_vec(m, other.pos)
        return Pose(
            pos=(p[0] + self.pos[0], p[1] + self.pos[1], p[2] + self.pos[2]),
            rot=_INDEX[matmul(m, other.matrix)],
        )

    def __matmul__(self, other: Pose) -> Pose:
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
