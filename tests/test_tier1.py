"""Tier 1 (docs/design/02-legs.md, "Tier 1" and "Test plan"): the default
walker passes, and each broken copy fails with its finding."""

from __future__ import annotations

from pathlib import Path

import pytest

from botspawn.geometry.pose import IDENTITY_ROT, Pose
from botspawn.geometry.types import PlacedPart
from botspawn.model.mechanism import foot_at
from botspawn.modules.locomotion.walker4 import WALKER4
from botspawn.sim import kinematic
from botspawn.sim.kinematic import MAX_ROCK_DEG, run_tier1, side_phases
from botspawn.sim.rest import rest
from botspawn.spec import ModuleInstance, RobotSpec
from botspawn.validators.base import validate

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def _mech(**params):
    return WALKER4.planar(WALKER4.with_defaults(params))


def _codes(res):
    return [f.code for f in res.findings]


def _one(res, code):
    [f] = [f for f in res.findings if f.code == code]
    return f


# --- rest ---------------------------------------------------------------------

SQUARE = [(-1.0, -1.0, 0.0), (1.0, -1.0, 0.0), (1.0, 1.0, 0.0), (-1.0, 1.0, 0.0)]


def test_a_level_square_rests_flat_on_all_four_corners():
    r = rest(SQUARE, (0.0, 0.0, 5.0), [], 0.1)
    assert r.tilt_deg == pytest.approx(0.0) and r.feet == (0, 1, 2, 3)


@pytest.mark.parametrize("order", [(0, 1, 2), (2, 1, 0)])
def test_the_centre_of_mass_is_inside_whichever_way_the_corners_run(order):
    tri = [SQUARE[i] for i in order]
    assert rest(tri, (0.2, -0.2, 3.0), [], 0.1) is not None


def test_a_centre_of_mass_outside_the_feet_tips():
    assert rest(SQUARE, (1.5, 0.0, 5.0), [], 0.1) is None


def test_a_high_corner_tilts_the_rest_and_the_body_clearance_is_measured():
    feet = [*SQUARE[:3], (-1.0, 1.0, 0.5)]
    r = rest(feet, (0.3, -0.3, 5.0), [(0.0, 0.0, 0.4)], 0.1)
    assert r.tilt_deg == pytest.approx(0.0) and r.feet == (0, 1, 2)
    assert r.clearance_studs == pytest.approx(0.4)


# --- the default walker -------------------------------------------------------------


def test_the_default_walker_passes_on_its_feet():
    res = run_tier1(_mech(), "walk")
    assert res.findings == []
    assert res.tipping_samples == 0
    assert res.worst_rock_deg == pytest.approx(3.7, abs=0.5)  # "The walker", W = 22
    assert {s.side_phase_deg for s in res.samples} == {150, 165, 180, 195, 210}
    assert len({s.com_fwd_studs for s in res.samples}) == 3
    status = {s.name: s.status for s in res.sub}
    assert status == {"classify": "ran", "solve": "ran", "collide": "skipped", "rest": "ran",
                      "clearance": "skipped", "metrics": "ran", "refine": "skipped"}
    m = res.legs["left_front"]
    assert m.stride_studs >= 4 and m.lift_studs >= 1 and m.min_transmission_deg >= 20


def test_side_phases_cover_the_band_in_fifteen_degree_steps():
    assert sorted(side_phases(180)) == [150, 165, 180, 195, 210]


def test_the_default_walker_passes_placed_with_collected_parts(walker_table):
    rs = validate(_walker_spec())
    assert [e.code for e in rs.errors] == []
    [run] = [c for c in rs.checks_run if c.name == "check_tier1"]
    assert [(s.name, s.status) for s in run.sub if s.status != "ran"] == [("refine", "skipped")]
    res = rs.tier1["walk"]
    assert res.com_source == "estimate" and res.min_clearance_studs >= kinematic.MIN_BELLY_CLEARANCE_STUDS


def test_a_robot_without_legs_has_no_tier1_check():
    spec = RobotSpec(name="d", task="drive", modules=[ModuleInstance(id="d", module="drivebase.2wd")])
    rs = validate(spec)
    assert "check_tier1" not in [c.name for c in rs.checks_run] and rs.tier1 == {}


def _walker_spec():
    return RobotSpec.model_validate_json((EXAMPLES / "walker4.json").read_text())


# --- broken copies --------------------------------------------------------------


def test_a_short_rocker_locks_and_names_the_rocker():
    res = run_tier1(_mech(rocker_span_studs=6), "walk")
    f = _one(res, "SIM_LINKAGE_LOCK")
    assert (f.param, f.direction, f.tier, f.stage) == ("rocker_span_studs", "increase", 1, "simulator")
    assert "to 7 " in f.hint
    assert 0 <= f.location.phase_deg < 360 and f.location.side_phase_deg == 180
    assert _codes(res) == ["SIM_LINKAGE_LOCK"]  # fail fast
    assert [s.status for s in res.sub[1:]] == ["skipped"] * 6


def test_a_low_pivot_has_a_low_transmission_angle():
    f = _one(run_tier1(_mech(rocker_pivot_dy_studs=7), "walk"), "SIM_LOW_TRANSMISSION")
    # pivot_dy back to 8 and rocker down to 9 both pass; the rocker comes first on a tie
    assert (f.param, f.direction) == ("rocker_span_studs", "decrease") and "to 9 " in f.hint
    assert f.location.phase_deg is not None


def test_a_foot_near_the_crank_has_a_short_stride():
    res = run_tier1(_mech(foot_along_studs=3, foot_across_studs=3), "walk")
    f = _one(res, "SIM_RANGE_SHORT")
    assert f.param is not None and f.direction is not None
    assert res.legs["left_front"].stride_studs < kinematic.MIN_STRIDE_STUDS


def test_sides_in_phase_tip():
    f = _one(run_tier1(_mech(side_phase_deg=0), "walk"), "SIM_TIPS")
    assert f.param is None and f.location.side_phase_deg in side_phases(0)


def test_a_centre_of_mass_far_forward_tips():
    mech = _mech().model_copy(update={"com_fwd_studs": 1.5})
    f = _one(run_tier1(mech, "walk"), "SIM_TIPS")
    assert "+" in f.message and f.location.phase_deg is not None


def test_too_much_rock_names_a_parameter_that_fixes_it():
    res = run_tier1(_mech(rocker_pivot_dy_studs=7), "walk")
    f = _one(res, "SIM_ROCK")
    assert res.worst_rock_deg > MAX_ROCK_DEG and f.param is not None
    # the named change really passes the rock gate
    field = next(k for k, v in _mech().param_of.items() if v == f.param)
    value = int(f.hint.split(" to ")[1].split(" ")[0])
    t = _mech(rocker_pivot_dy_studs=7).legs[0].template.with_field(field, value)
    assert kinematic.rock_gate(_mech())(t)


def test_a_low_body_touches_the_ground():
    mech = _mech()
    low = min(foot_at(s, a)[2] for s in mech.legs for a in range(0, 360, 5)) - kinematic.FOOT_DROP_STUDS
    body = [(x, y, low + 0.2) for x in (-5.0, 5.0) for y in (-2.0, 2.0)]
    res = run_tier1(mech, "walk", body=body)
    f = _one(res, "SIM_BELLY_CONTACT")
    assert res.min_clearance_studs < kinematic.MIN_BELLY_CLEARANCE_STUDS and f.location.phase_deg is not None
    assert {s.name: s.status for s in res.sub}["clearance"] == "ran"


def test_a_branch_flip_is_reported(monkeypatch):
    real = kinematic.branch_flips

    def flips(link, s):
        return ["C"] if s.theta_deg == 90 else real(link, s)

    monkeypatch.setattr(kinematic, "branch_flips", flips)
    f = _one(run_tier1(_mech(), "walk"), "SIM_BRANCH_FLIP")
    assert f.location.phase_deg == 90 and f.tier == 1


def test_an_obstacle_met_only_off_the_build_angle_collides(walker_table):
    rs = validate(_walker_spec())
    assert rs.errors == []
    mech = _mech()
    lf = next(s for s in mech.legs if s.id == "left_front")
    right, fwd, up = foot_at(lf, 180)
    bush = PlacedPart(id="walk/obstacle", ldraw_id="3713",
                      pose=Pose(pos=(round(right * 40), round(-up * 40), round(-fwd * 40)), rot=IDENTITY_ROT))
    asm = rs.assembly.model_copy(update={"parts": [*rs.assembly.parts, bush]})
    res = run_tier1(mech, "walk", fragment=WALKER4.mechanism(WALKER4.with_defaults({})), assembly=asm,
                    table=walker_table)
    hits = [f for f in res.findings if f.code == "SIM_SELF_COLLISION"]
    assert hits and all("walk/obstacle" in f.location.parts for f in hits)
    assert all(f.location.phase_deg != 0 for f in hits)


def test_refine_runs_the_solve_at_one_degree():
    res = run_tier1(_mech(), "walk", refine=True)
    assert {s.name: s.status for s in res.sub}["refine"] == "ran" and res.findings == []
