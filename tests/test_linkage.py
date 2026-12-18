"""The linkage model (docs/design/02-legs.md, Verification Plan items 1 and 2)."""

from __future__ import annotations

import math

import pytest

from botspawn.model.linkage import (
    DEFAULT_LEG,
    MIN_LIFT_STUDS,
    MIN_TRANSMISSION_DEG,
    Crank,
    Dyad,
    Ground,
    Link,
    Linkage,
    Point,
    branch_flips,
    classify,
    lambda_linkage,
    length_errors,
    nearest_first,
    nearest_passing,
    planar_family,
    planar_gate,
    planar_metrics,
    search_feet,
    search_fourbars,
    solve,
)


def _closes(t):
    return classify(lambda_linkage(t)).ok


# --- the default leg against the spike's numbers --------------------------


def test_default_leg_numbers():
    m = planar_metrics(DEFAULT_LEG)
    assert m.closes
    assert m.stride_studs == pytest.approx(4.27, abs=0.05)
    assert m.lift_studs == pytest.approx(1.25, abs=0.02)
    assert m.planar_duty == pytest.approx(0.51, abs=0.01)
    assert m.min_transmission_deg == pytest.approx(32.1, abs=0.2)
    assert m.coupler_clearance_studs == pytest.approx(0.88, abs=0.02)
    assert m.foot_y_min == pytest.approx(-5.02, abs=0.02)
    assert m.foot_y_max == pytest.approx(-3.76, abs=0.02)
    assert m.stance_x_min == pytest.approx(1.75, abs=0.02)
    assert m.stance_x_max == pytest.approx(6.02, abs=0.02)


def test_default_leg_walks_forward_as_theta_decreases():
    # Forward walking is decreasing theta: in stance the foot moves 0.029
    # stud per degree toward -x as theta decreases, i.e. +x per degree of
    # increasing theta.
    m = planar_metrics(DEFAULT_LEG)
    assert m.stance_dx_per_deg == pytest.approx(0.029, abs=0.002)


def test_default_leg_geometry_at_theta_zero():
    s = solve(lambda_linkage(DEFAULT_LEG), 0.0)
    assert s is not None
    assert s.joints["O"] == (0.0, 0.0)
    assert s.joints["B"] == pytest.approx((2.0, 0.0))
    bx, by = s.joints["B"]
    cx, cy = s.joints["C"]
    dx, dy = s.joints["D"]
    assert math.hypot(cx - bx, cy - by) == pytest.approx(4.0)
    assert math.hypot(cx - dx, cy - dy) == pytest.approx(10.0)
    # branch -1: C lies to the right of the directed line B -> D
    assert (dx - bx) * (cy - by) - (dy - by) * (cx - bx) < 0
    # the foot lies on the side of B -> C away from D
    fx, fy = s.points["foot"]
    side_d = (cx - bx) * (dy - by) - (cy - by) * (dx - bx)
    side_f = (cx - bx) * (fy - by) - (cy - by) * (fx - bx)
    assert side_d * side_f < 0


def test_lowest_joint_is_the_knee():
    lk = lambda_linkage(DEFAULT_LEG)
    lows = {j: min(solve(lk, th).joints[j][1] for th in range(360)) for j in ("B", "C")}
    # B at 2.0 below the crank axle; C just touches the same height
    assert lows["B"] == pytest.approx(-2.0)
    assert min(lows.values()) == pytest.approx(-2.0, abs=0.01)


# --- against pylinkage ----------------------------------------------------


def test_agrees_with_pylinkage_at_every_sample():
    pl = pytest.importorskip("pylinkage")
    t = DEFAULT_LEG
    ours = lambda_linkage(t)
    s0 = solve(ours, 0.0)
    a = pl.Ground(0.0, 0.0, name="O")
    d = pl.Ground(float(t.pivot_dx), float(t.pivot_dy), name="D")
    b = pl.Crank(anchor=a, radius=float(t.crank_span), angular_velocity=2 * math.pi / 360,
                 initial_angle=0.0, name="B")
    c = pl.RRRDyad(b.output, d, distance1=float(t.coupler_span), distance2=float(t.rocker_span),
                   x=s0.joints["C"][0], y=s0.joints["C"][1], name="C")
    across = -t.foot_across  # branch -1 puts the foot to the right of B -> C
    f = pl.FixedDyad(b.output, c, distance=math.hypot(t.foot_along, across),
                     angle=math.atan2(across, t.foot_along), name="foot")
    linkage = pl.Linkage([a, d, b, c, f], name="lambda")
    n = 0
    for positions in linkage.step(iterations=360):
        (bx, by), (cx, cy), (fx, fy) = positions[2], positions[3], positions[4]
        theta = math.degrees(math.atan2(by, bx))
        s = solve(ours, theta)
        assert s is not None
        assert s.joints["C"] == pytest.approx((cx, cy), abs=1e-6)
        assert s.points["foot"] == pytest.approx((fx, fy), abs=1e-6)
        n += 1
    assert n == 360


# --- chains, guards ------------------------------------------------------


def _two_dyad_chain() -> Linkage:
    # A lambda with a second dyad hung from C and the crank axle.
    return Linkage(
        joints=[
            Ground(id="O", x=0.0, y=0.0),
            Ground(id="D", x=4.0, y=8.0),
            Crank(id="B", centre="O", radius=2.0),
            Dyad(id="C", p1="B", r1=4.0, p2="D", r2=10.0, branch=-1),
            Dyad(id="E", p1="C", r1=3.0, p2="O", r2=4.0, branch=1),
        ],
        links=[
            Link(id="crank", joints=("O", "B")),
            Link(id="coupler", joints=("B", "C")),
            Link(id="rocker", joints=("D", "C")),
            Link(id="upper", joints=("C", "E")),
            Link(id="lower", joints=("O", "E")),
        ],
        points=[Point(id="foot", link="upper", along=5.0, across=0.0)],
        foot="foot",
    )


def test_two_dyad_chain_solves():
    lk = _two_dyad_chain()
    assert classify(lk).ok
    for th in range(0, 360, 5):
        s = solve(lk, th)
        assert s is not None
        assert branch_flips(lk, s) == []
        assert length_errors(lk, s) == []
        ex, ey = s.joints["E"]
        assert math.hypot(ex, ey) == pytest.approx(4.0)


def test_branch_flip_is_reported():
    lk = lambda_linkage(DEFAULT_LEG)
    s = solve(lk, 30.0)
    assert branch_flips(lk, s) == []
    # mirror C across the line B -> D: the other assembly branch
    (bx, by), (dx, dy), (cx, cy) = s.joints["B"], s.joints["D"], s.joints["C"]
    ux, uy = dx - bx, dy - by
    n = math.hypot(ux, uy)
    ux, uy = ux / n, uy / n
    t = (cx - bx) * ux + (cy - by) * uy
    px, py = bx + t * ux, by + t * uy
    flipped = s.model_copy(update={"joints": {**s.joints, "C": (2 * px - cx, 2 * py - cy)}})
    assert branch_flips(lk, flipped) == ["C"]
    assert length_errors(lk, flipped) == []


def test_length_error_is_reported():
    lk = lambda_linkage(DEFAULT_LEG)
    s = solve(lk, 30.0)
    cx, cy = s.joints["C"]
    bent = s.model_copy(update={"joints": {**s.joints, "C": (cx, cy + 0.05)}})
    assert set(length_errors(lk, bent)) == {"coupler", "rocker"}


# --- classification and hints ---------------------------------------------


def test_rocker_six_locks_and_seven_is_nearest():
    t = DEFAULT_LEG.with_field("rocker_span", 6)
    c = classify(lambda_linkage(t))
    assert not c.ok
    assert c.reason in ("no_closure", "singular")
    assert c.joint == "C"
    assert c.theta_deg is not None
    assert nearest_passing(t, "rocker_span", _closes) == 7


def test_no_closure_is_rejected():
    t = DEFAULT_LEG.model_copy(update={"rocker_span": 4, "coupler_span": 2})
    c = classify(lambda_linkage(t))
    assert (c.ok, c.reason, c.joint) == (False, "no_closure", "C")


def test_singular_template_is_rejected():
    c = classify(lambda_linkage(DEFAULT_LEG.with_field("rocker_span", 6)))
    assert c.reason == "singular"


def test_rocker_that_turns_fully_is_rejected():
    # ground link shortest: a drag link, the "rocker" turns all the way round
    t = DEFAULT_LEG.model_copy(update={"pivot_dx": 1, "pivot_dy": 0, "coupler_span": 3, "rocker_span": 3})
    c = classify(lambda_linkage(t))
    assert (c.ok, c.reason, c.joint) == (False, "full_turn", "rocker")


def test_nearest_first_order():
    assert nearest_first(6, range(4, 15))[:5] == [7, 5, 8, 4, 9]


# --- the broken copies' planar numbers (Verification Plan item 6) ---------


def test_low_transmission_fixture():
    # pivot 1 stud lower: closes, but the transmission angle falls under 20
    m = planar_metrics(DEFAULT_LEG.with_field("pivot_dy", 7))
    assert m.closes
    assert m.min_transmission_deg < MIN_TRANSMISSION_DEG
    assert nearest_passing(
        DEFAULT_LEG.with_field("pivot_dy", 7), "pivot_dy", planar_gate("transmission")
    ) == 8


def test_short_lift_fixture():
    m = planar_metrics(DEFAULT_LEG.model_copy(update={"foot_along": 4, "foot_across": 1}))
    assert m.closes
    assert m.lift_studs < MIN_LIFT_STUDS


def test_default_passes_the_planar_gate():
    assert planar_gate("planar")(DEFAULT_LEG)


# --- the family path matches planar_metrics -------------------------------


@pytest.mark.parametrize(
    "fourbar",
    [
        DEFAULT_LEG,
        DEFAULT_LEG.model_copy(update={"rocker_span": 9}),
        DEFAULT_LEG.model_copy(update={"pivot_dx": 3, "pivot_dy": 9, "rocker_span": 10, "coupler_span": 3}),
    ],
)
def test_planar_family_matches_planar_metrics(fourbar):
    feet = search_feet(fourbar)
    fam = planar_family(fourbar, feet)
    assert fam is not None
    for res in fam:
        t = fourbar.model_copy(update={"foot_along": res.foot_along, "foot_across": res.foot_across})
        m = planar_metrics(t)
        assert m.closes
        assert res.stride_studs == pytest.approx(m.stride_studs, abs=1e-9)
        assert res.lift_studs == pytest.approx(m.lift_studs, abs=1e-9)
        assert res.planar_duty == pytest.approx(m.planar_duty, abs=1e-9)
        assert res.min_transmission_deg == pytest.approx(m.min_transmission_deg, abs=1e-9)
        assert res.coupler_clearance_studs == pytest.approx(m.coupler_clearance_studs, abs=1e-9)


def test_planar_family_rejects_what_classify_rejects():
    for t in search_fourbars(DEFAULT_LEG)[::37]:
        assert (planar_family(t, [(t.foot_along, t.foot_across)]) is None) == (not _closes(t))


def test_search_space_size():
    fourbars = search_fourbars(DEFAULT_LEG)
    assert len(fourbars) == 2695
    assert sum(len(search_feet(t)) for t in fourbars) == 97020
