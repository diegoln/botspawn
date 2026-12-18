"""Stage 1 of step 2: one side of the walker, placed with angled parts and
swept through a crank turn (docs/design/02-legs.md, "Stages")."""

from __future__ import annotations

import itertools
import json
from collections import Counter
from pathlib import Path

import pytest

from botspawn.geometry.checks import check_assembly
from botspawn.geometry.pose import FloatFrame, Pose
from botspawn.geometry.types import PlacedPart
from tests import leg_side
from tests.leg_side import (
    BACK,
    L_CENTRE,
    SIDE,
    TRANSFER,
    Side,
    back_leg_gap_to,
    foot_module,
)


def _det(m) -> float:
    return (
        m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
        - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
        + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
    )


def _errors(side: Side) -> list:
    return check_assembly(side.assembly(), side.table)


def test_one_side_passes_every_check_through_a_turn():
    bad = {}
    for theta in range(360):
        for e in _errors(Side(theta)):
            bad.setdefault((e.code, e.message), theta)
    assert not bad, bad


def test_front_foot_moves_back_while_down_as_theta_decreases():
    # Forward walking turns the crank toward smaller theta; through the
    # middle of the stance (theta 320 down to 225) the foot is on its lowest
    # line and moves toward +Z, the module's rear, as the body moves to -Z.
    stance = range(320, 224, -1)
    assert all(foot_module(th)[1] > 99.0 for th in stance)
    zs = [foot_module(th)[2] for th in stance]
    assert all(b > a for a, b in itertools.pairwise(zs))
    assert zs[-1] - zs[0] > 2.5 * 20  # more than 2.5 studs


def test_back_leg_is_the_front_leg_turned_half_a_turn():
    assert _det(Pose(rot=BACK.rot).matrix) == 1
    for th in (0, 37, 90, 200, 311):
        fx, fy, fz = foot_module(180 - th)
        bx, by, bz = foot_module(th, "back")
        assert (bx, by, bz) == pytest.approx((-fx, fy, -fz))
    side = Side(37)
    for p in side.b.parts:
        if p.id.startswith("back_"):
            assert _det(FloatFrame.of(p.pose).rot) == pytest.approx(1.0)


def test_transfer_axle_clears_the_back_leg():
    # Open Question 1: the transfer axle at (0, 4) runs through the back
    # leg's layers. Its own outline is 0.3 stud about its centre line.
    gap = min(back_leg_gap_to(Side(th), TRANSFER)[0] for th in range(360))
    assert gap > 0.3 + 0.15


def _moved(side: Side, pid: str, du: float) -> list:
    asm = side.assembly()
    parts = []
    for p in asm.parts:
        if p.id == f"side/{pid}":
            p = PlacedPart(**{**p.model_dump(), "pose": p.pose.model_copy(update={"u_studs": p.pose.u_studs + du})})
        parts.append(p)
    return check_assembly(asm.model_copy(update={"parts": parts}), side.table)


def test_a_misplaced_rocker_loses_its_joints():
    codes = {e.code for e in _moved(Side(120), "back_rocker", 1.0)}
    assert "GEOM_CONNECTION_MISSING" in codes


def test_an_axle_in_the_legs_path_collides():
    # The transfer axle one stud lower, at (0, 3), is in the back crank's
    # sweep at some angle.
    hits = set()
    for th in range(0, 360, 10):
        side = Side(th)
        asm = side.assembly()
        parts = []
        for p in asm.parts:
            if p.id == "side/transfer_axle":
                down = SIDE.rotate((0, -40, 0))
                p = p.model_copy(update={"pose": Pose(pos=tuple(a + b for a, b in zip(p.pose.pos, down)), rot=p.pose.rot)})
            parts.append(p)
        for e in check_assembly(asm.model_copy(update={"parts": parts}), side.table):
            if e.code == "GEOM_COLLISION" and "transfer_axle" in e.message:
                hits.add(e.message)
    assert any("back_" in m for m in hits), hits


def _module_x_range(side: Side, pid: str) -> tuple[float, float]:
    """A part's extent along the module's X (LDU), from its boxes' corners."""
    part = side.b._by_id[pid]
    frame = FloatFrame.of(part.pose)
    xs = [frame.apply((bx, by, bz))[0] / 2
          for box in side.table.parts[part.ldraw_id].boxes
          for bx in (box.min[0], box.max[0]) for by in (box.min[1], box.max[1])
          for bz in (box.min[2], box.max[2])]
    return min(xs), max(xs)


def test_motor_output_is_on_the_transfer_axle():
    side = Side(0)
    kinds = {(j.a, j.b): j.kind for j in side.b.joints}
    assert kinds[("transfer_axle", "motor")] == "axle"
    assert kinds[("transfer_axle", "mount_out")] == "turn"


def test_nothing_crosses_the_robots_centre_plane():
    # Open Question 2: the other side is this one mirrored about the centre
    # plane, so if only the centre pins cross it the two sides cannot meet.
    # Leg z (outward, left) is module -X, so inward is +X.
    for th in (0, 90, 180, 270):
        side = Side(th)
        for part in side.b.parts:
            if part.id == "partner_mount_in" or part.id.startswith("pin_centre_"):
                continue
            assert _module_x_range(side, part.id)[1] <= -L_CENTRE + 0.5, part.id


def test_a_narrower_frame_collides(monkeypatch):
    monkeypatch.setattr(leg_side, "L_CENTRE", L_CENTRE + 10)
    monkeypatch.setattr(leg_side, "L_PARTNER", L_CENTRE)
    codes = {e.code for e in _errors(Side(90))}
    assert "GEOM_COLLISION" in codes


def test_two_sides_fit_the_kit():
    side = Side(90)
    use = Counter(p.ldraw_id for p in side.b.parts if p.id != "partner_mount_in")
    path = Path(__file__).parents[1] / "data" / "inventories" / "45544-45560.json"
    kit = {line["ldraw_id"]: line["qty"] for line in json.loads(path.read_text())["lines"]}
    over = {k: (2 * n, kit.get(k, 0)) for k, n in use.items() if 2 * n > kit.get(k, 0)}
    assert not over, over
