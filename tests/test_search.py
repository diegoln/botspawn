"""The search (docs/design/02-legs.md, "The search"): the generic engine
on fake gates, the walker's space and gates, and CUJ 3 on
examples/walker4-lock.json."""

from __future__ import annotations

import itertools
import json
from pathlib import Path

import pytest

from botspawn.loop.search import GateResult, SearchSpace, search, write_records
from botspawn.model.linkage import DEFAULT_LEG, planar_gate, planar_metrics
from botspawn.modules.locomotion.frame import free_pivot_dx
from botspawn.modules.locomotion.walker4 import WALKER4
from botspawn.sim.kinematic import best_change
from botspawn.sim.tune import SEARCH_BUDGET_S, LegGates, objective, tune
from botspawn.spec import RobotSpec
from botspawn.validators.base import validate

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class _Gate:
    def __init__(self, name, fn, final=False):
        self.name, self.fn, self.final, self.calls = name, fn, final, []

    def __call__(self, c):
        self.calls.append(dict(c))
        return self.fn(c)


def _space(**kw):
    return SearchSpace(fields={"a": list(range(4)), "b": list(range(4))}, start={"a": 1, "b": 1}, **kw)


def _lock():
    return RobotSpec.model_validate_json((EXAMPLES / "walker4-lock.json").read_text())


# --- the engine -------------------------------------------------------------


def test_candidates_come_in_rings_of_growing_distance():
    cands = _space().candidates()
    dists = [abs(c["a"] - 1) + abs(c["b"] - 1) for c in cands]
    assert cands[0] == {"a": 1, "b": 1} and dists == sorted(dists) and len(cands) == 16


def test_the_allowed_rule_drops_candidates():
    cands = _space(allowed=lambda c: c["a"] <= c["b"]).candidates()
    assert len(cands) == 10 and all(c["a"] <= c["b"] for c in cands)


def test_a_candidate_that_fails_the_first_gate_is_counted_not_recorded():
    first = _Gate("cheap", lambda c: GateResult(passed=c["a"] > 0, codes=[] if c["a"] > 0 else ["A_ZERO"]))
    second = _Gate("rest", lambda c: GateResult(passed=c["b"] > 1, metrics={"m": float(c["a"] + c["b"])},
                                                codes=[] if c["b"] > 1 else ["B_LOW"]))
    res = search(_space(), [first, second], lambda m: (m["m"],), keep=5, budget_s=60)
    assert res.pruned == 4 and res.pruned_codes == {"A_ZERO": 4}
    assert res.tried == 16 and res.passed == {"cheap": 12, "rest": 6}
    assert len(res.records) == 12  # every candidate that reached the second gate
    failed = [r for r in res.records if r.failed_gate == "rest"]
    assert len(failed) == 6 and all(r.codes == ["B_LOW"] and r.last_gate == "cheap" for r in failed)
    assert res.winner == {"a": 1, "b": 2} and res.exhausted


def test_final_gates_see_only_the_best_kept_and_can_reorder_them():
    screen = _Gate("cheap", lambda c: GateResult(passed=True, metrics={"score": float(c["a"] + c["b"])}))
    # the final gate rejects the best screened candidate and rescores the rest
    final = _Gate("placed", lambda c: GateResult(
        passed=(c["a"], c["b"]) != (0, 0), metrics={"score": 10.0 - c["a"]}), final=True)
    res = search(_space(), [screen, final], lambda m: (m["score"],), keep=3, budget_s=60)
    assert len(final.calls) == 3 and res.finalists == 3
    assert final.calls[0] == {"a": 0, "b": 0}
    # of (0, 1) and (1, 0), the final score prefers a = 1
    assert res.winner == {"a": 1, "b": 0} and res.passed["placed"] == 2
    assert next(r for r in res.records if r.failed_gate == "placed").params == {"a": 0, "b": 0}


def test_the_budget_stops_the_search_and_says_so():
    ticks = itertools.count()
    gate = _Gate("cheap", lambda c: GateResult(passed=True, metrics={"s": 0.0}))
    res = search(_space(), [gate], lambda m: (m["s"],), keep=1, budget_s=5, clock=lambda: float(next(ticks)))
    assert not res.exhausted and 0 < res.tried < 16


def test_the_first_gate_cannot_be_final():
    with pytest.raises(ValueError):
        search(_space(), [_Gate("x", lambda c: GateResult(passed=True), final=True)], lambda m: (), 1, 1)


# --- the walker's space and gates ---------------------------------------------


def test_the_walker_space_is_what_the_frame_and_params_can_build():
    g = LegGates(_lock(), "walk")
    f = g.space.fields
    assert f["rocker_pivot_dx_studs"] == [4] and f["rocker_pivot_dy_studs"] == [8]
    assert f["crank_span_studs"] == [2] and f["rocker_span_studs"] == list(range(4, 15))
    assert f["foot_across_studs"] == [3, 4] and f["coupler_span_studs"] == list(range(2, 9))
    assert g.space.start["rocker_span_studs"] == 6
    cands = g.space.candidates()
    assert len(cands) == 1078
    assert all(c["foot_along_studs"] <= c["coupler_span_studs"] + 2 for c in cands)
    specs = {s.name: s for s in WALKER4.info.params}
    assert all(specs[k].min <= v <= specs[k].max for c in cands for k, v in c.items())


def test_the_frame_leaves_two_pivot_holes():
    assert free_pivot_dx() == (-4, 4)


def test_the_planar_gate_matches_planar_metrics_on_the_default_leg():
    g = LegGates(_lock(), "walk")
    c = {**g.space.start, "rocker_span_studs": 10}
    r = g.planar(c)
    m = planar_metrics(DEFAULT_LEG)
    assert r.passed and r.metrics["stride_studs"] == pytest.approx(m.stride_studs, abs=1e-9)
    assert r.metrics["coupler_clearance_studs"] == pytest.approx(m.coupler_clearance_studs, abs=1e-9)
    assert g.planar(g.space.start).codes == ["SIM_LINKAGE_LOCK"]


def test_the_objective_ranks_rock_then_stride_then_transmission():
    a = {"worst_rock_deg": 3.0, "stride_studs": 4.0, "min_transmission_deg": 30.0}
    assert objective(a) < objective({**a, "worst_rock_deg": 3.1})
    assert objective(a) < objective({**a, "stride_studs": 3.9})
    assert objective(a) < objective({**a, "min_transmission_deg": 29.0})


def test_hints_name_only_values_the_module_lists():
    t = DEFAULT_LEG.with_field("rocker_span", 6)
    assert best_change(t, ["rocker_span"], planar_gate("closure")) == ("rocker_span", 7)
    allowed = {"rocker_span": [4, 5, 6, 9, 10]}
    assert best_change(t, ["rocker_span"], planar_gate("closure"), allowed) == ("rocker_span", 9)


def test_a_pivot_the_frame_cannot_hold_is_not_placed():
    r = WALKER4.resolve_with_defaults({"rocker_pivot_dx_studs": 2})
    assert r.placed is None and "free holes are -4 or 4" in r.not_placed


# --- CUJ 3 ------------------------------------------------------------------------


@pytest.fixture(scope="module")
def tuned():
    return tune(_lock(), "walk")


def test_the_search_repairs_the_locked_leg(tuned):
    s = tuned.search
    assert s.winner is not None and s.exhausted and s.elapsed_s < SEARCH_BUDGET_S
    assert s.winner["rocker_span_studs"] != 6
    assert tuned.meets_criterion  # Open Question 5: rocks no more than the defaults
    assert tuned.search.winner_metrics["worst_rock_deg"] <= tuned.reference_metrics["worst_rock_deg"]
    rs = validate(tuned.tuned)
    assert [e.code for e in rs.errors if e.severity == "error"] == []


def test_the_search_records_every_candidate_past_the_first_gate(tuned):
    s = tuned.search
    assert len(s.records) == s.passed["planar"]
    assert s.tried == s.pruned + s.passed["planar"] == s.space_size
    assert "SIM_LINKAGE_LOCK" in s.pruned_codes
    assert "winner" in tuned.summary() and "met" in tuned.summary()


def test_the_tuned_spec_keeps_the_rest_of_the_spec(tuned):
    spec = tuned.tuned
    lock = _lock()
    assert [m.id for m in spec.modules] == [m.id for m in lock.modules]
    assert spec.modules[1] == lock.modules[1]
    assert set(spec.modules[0].params) <= set(tuned.search.winner) | set(lock.modules[0].params)


def test_search_jsonl_has_one_line_per_record(tuned, tmp_path):
    path = tmp_path / "search.jsonl"
    write_records(tuned.search, path)
    lines = [json.loads(x) for x in path.read_text().splitlines()]
    assert len(lines) == len(tuned.search.records)
    assert {"params", "distance", "last_gate", "failed_gate", "metrics", "codes"} <= set(lines[0])


def test_the_search_places_the_winner_with_collected_parts(walker_table):
    res = tune(_lock(), "walk", keep=2)
    assert res.search.winner_metrics["placed"] == 1.0 and res.meets_criterion
    assert res.search.winner_metrics["min_clearance_studs"] > 0.5
