from itertools import product

from botspawn.geometry.pose import (
    IDENTITY,
    ROTATIONS,
    Pose,
    Rx,
    Ry,
    Rz,
    matmul,
    rot_index,
    rotation_from_axes,
)


def test_24_proper_rotations_identity_first():
    assert len(ROTATIONS) == 24 and len(set(ROTATIONS)) == 24
    assert ROTATIONS[0] == ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    assert Pose() == IDENTITY


def test_rotations_are_closed_under_product():
    for a, b in product(ROTATIONS, repeat=2):
        rot_index(matmul(a, b))  # raises if not one of the 24


def test_compose_and_inverse():
    p = Pose(pos=(10, -20, 40), rot=rot_index(matmul(Rx(90).matrix, Rz(90).matrix)))
    q = Pose(pos=(3, 4, 5), rot=Ry(270).rot)
    assert p @ p.inverse() == IDENTITY
    assert (p @ q).apply((1, 2, 3)) == p.apply(q.apply((1, 2, 3)))
    assert (p @ q).inverse() == q.inverse() @ p.inverse()


def test_axis_rotations():
    assert Rx(90).rotate((0, 1, 0)) == (0, 0, 1)
    assert Rz(90).rotate((1, 0, 0)) == (0, 1, 0)
    assert Ry(90).rotate((0, 0, 1)) == (1, 0, 0)
    assert Rx(180) @ Rx(180) == IDENTITY


def test_rotation_from_axes_has_given_columns():
    r = Pose(rot=rotation_from_axes((0, 1, 0), (1, 0, 0)))
    assert r.rotate((1, 0, 0)) == (0, 1, 0)
    assert r.rotate((0, 0, 1)) == (1, 0, 0)
    assert r.rotate((0, 1, 0)) == (0, 0, 1)  # y = z × x


def test_off_grid_socket_raises():
    import pytest
    from pydantic import ValidationError

    from botspawn.core.findings import HoleRef
    from botspawn.geometry.types import SocketFrame

    SocketFrame(name="top", pose=Pose(pos=(0, 0, 20)), holes=[HoleRef(part="b", number=1)])
    with pytest.raises(ValidationError):
        SocketFrame(name="top", pose=Pose(pos=(0, 0, 10)), holes=[HoleRef(part="b", number=1)])
