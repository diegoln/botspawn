"""The search's gates for a module with legs (docs/design/02-legs.md, "The
search"), and `tune`, which runs `loop.search` on one module instance of
a spec and writes the winner back into a copy of it.

Gates, cheapest first:

1.  **planar**: the leg alone, in its leg frame: closes, transmission,
    stride and lift, planar duty, coupler clearance, and the kit has the
    parts (`links.leg_parts`). Each four-bar is solved once for every foot
    choice. A candidate that fails here is pruned.
2.  **rest**: the walker with that leg on all four corners rests on its
    feet over the side-phase band and the centre-of-mass band without
    tipping and rocks no more than `MAX_ROCK_DEG`.
3.  **placed** (final, on the best `SEARCH_KEEP` only): the whole spec,
    validated with the leg: placement, geometry and tier 1 with its 1°
    refine step. Where the parts are not collected, the walker is not
    placed and tier 1 runs its planar steps only; the `placed` metric says
    which.

The objective ranks by lowest worst rock, then longer stride, then larger
transmission angle. Open Question 5's criterion: the winner's worst rock
is no higher than the module defaults' through the same gates.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, Field

from botspawn.loop.search import (
    Candidate,
    GateResult,
    SearchResult,
    SearchSpace,
    search,
)
from botspawn.model.linkage import (
    MIN_COUPLER_CLEARANCE_STUDS,
    MIN_LIFT_STUDS,
    MIN_PLANAR_DUTY,
    MIN_STRIDE_STUDS,
    MIN_TRANSMISSION_DEG,
    LegTemplate,
    PlanarResult,
    planar_family,
)
from botspawn.modules.base import Module
from botspawn.modules.library import LIBRARY
from botspawn.modules.locomotion.links import UnbuildableLeg, leg_parts
from botspawn.sim.kinematic import MAX_ROCK_DEG, rest_sweep
from botspawn.spec import RobotSpec
from botspawn.validators.base import DEFAULT_VALIDATORS, hard_errors, validate

SEARCH_KEEP = 20
SEARCH_BUDGET_S = 120.0


@dataclass
class FnGate:
    name: str
    fn: Callable[[Candidate], GateResult]
    final: bool = False

    def __call__(self, candidate: Candidate) -> GateResult:
        return self.fn(candidate)


def objective(m: dict[str, Any]) -> tuple:
    """Lowest worst rock, then longer stride, then larger transmission."""
    return (round(m.get("worst_rock_deg", 1e9), 6), -m.get("stride_studs", 0.0),
            -m.get("min_transmission_deg", 0.0))


class LegGates:
    """The three gates for one module instance of `spec`."""

    def __init__(self, spec: RobotSpec, instance: str):
        self.spec = spec
        self.instance = instance
        inst = next((m for m in spec.modules if m.id == instance), None)
        if inst is None:
            raise ValueError(f"no module instance {instance!r} in spec {spec.name!r}")
        mod = LIBRARY.get(inst.module)
        if mod is None or mod.search_space is None or mod.planar is None:
            raise ValueError(f"module {inst.module!r} has no search space")
        self.inst, self.mod = inst, mod
        self.base = mod.with_defaults(dict(inst.params))
        self.space: SearchSpace = mod.search_space(self.base)
        self.param_of: dict[str, str] = mod.planar(self.base).param_of  # template field -> param
        self._families: dict[tuple, dict[tuple[int, int], PlanarResult] | None] = {}
        self.gates = [FnGate("planar", self.planar), FnGate("rest", self.rest),
                      FnGate("placed", self.placed, final=True)]

    def params(self, c: Candidate) -> dict[str, Any]:
        return {**self.base, **c}

    def template(self, c: Candidate) -> LegTemplate:
        p = self.params(c)
        return LegTemplate(**{field: int(p[name]) for field, name in self.param_of.items()})

    def _feet(self) -> list[tuple[int, int]]:
        f = self.space.fields
        return [(a, b) for a in f[self.param_of["foot_along"]] for b in f[self.param_of["foot_across"]]]

    def planar(self, c: Candidate) -> GateResult:
        t = self.template(c)
        key = (t.crank_span, t.pivot_dx, t.pivot_dy, t.rocker_span, t.coupler_span, t.branch)
        if key not in self._families:
            fam = planar_family(t, self._feet())
            self._families[key] = None if fam is None else {(r.foot_along, r.foot_across): r for r in fam}
        fam = self._families[key]
        if fam is None:
            return GateResult(passed=False, codes=["SIM_LINKAGE_LOCK"])
        r = fam.get((t.foot_along, t.foot_across))
        if r is None:  # a foot outside the space's own list: measure it alone
            r = planar_family(t, [(t.foot_along, t.foot_across)])[0]
        m = {"stride_studs": r.stride_studs, "lift_studs": r.lift_studs, "planar_duty": r.planar_duty,
             "min_transmission_deg": r.min_transmission_deg,
             "coupler_clearance_studs": r.coupler_clearance_studs}
        codes = []
        if r.min_transmission_deg < MIN_TRANSMISSION_DEG:
            codes.append("SIM_LOW_TRANSMISSION")
        if r.stride_studs < MIN_STRIDE_STUDS or r.lift_studs < MIN_LIFT_STUDS:
            codes.append("SIM_RANGE_SHORT")
        if r.planar_duty < MIN_PLANAR_DUTY:
            codes.append("PLANAR_DUTY")
        if r.coupler_clearance_studs < MIN_COUPLER_CLEARANCE_STUDS:
            codes.append("PLANAR_COUPLER_CLEARANCE")
        if not codes:
            try:
                leg_parts(t)
            except UnbuildableLeg:
                codes.append("UNBUILDABLE_LEG")
        return GateResult(passed=not codes, metrics=m, codes=codes)

    def rest(self, c: Candidate) -> GateResult:
        samples = rest_sweep(self.mod.planar(self.params(c)))
        tilts = [s.tilt_deg for s in samples if s.tilt_deg is not None]
        tips = len(samples) - len(tilts)
        worst = max(tilts, default=0.0)
        codes = (["SIM_TIPS"] if tips else []) + (["SIM_ROCK"] if worst > MAX_ROCK_DEG else [])
        return GateResult(passed=not codes, metrics={"worst_rock_deg": worst, "tipping_samples": float(tips)},
                          codes=codes)

    def spec_with(self, c: Candidate) -> RobotSpec:
        """The spec with `c` written into the instance's params: a field is
        written when the spec set it or it differs from the module default."""
        defaults = self.mod.with_defaults({})
        params = dict(self.inst.params)
        for name, v in c.items():
            if name in params or defaults.get(name) != v:
                params[name] = v
        modules = [m.model_copy(update={"params": params}) if m.id == self.instance else m
                   for m in self.spec.modules]
        return self.spec.model_copy(update={"modules": modules})

    def placed(self, c: Candidate) -> GateResult:
        rs = validate(self.spec_with(c), validators=_refined_validators())
        errs = hard_errors(rs)
        m: dict[str, float] = {"placed": float(rs.resolved.get(self.instance) is not None
                                               and rs.resolved[self.instance].placed is not None)}
        t1 = rs.tier1.get(self.instance)
        if t1 is not None:
            if t1.worst_rock_deg is not None:
                m["worst_rock_deg"] = t1.worst_rock_deg
            if t1.min_clearance_studs is not None:
                m["min_clearance_studs"] = t1.min_clearance_studs
        return GateResult(passed=not errs, metrics=m, codes=sorted({e.code for e in errs}))


def _refined_validators() -> list:
    from botspawn.validators.tier1 import check_tier1

    def refined(rs):
        return check_tier1(rs, refine=True)

    refined.__name__ = "check_tier1"
    return [refined if getattr(v, "__name__", "") == "check_tier1" else v for v in DEFAULT_VALIDATORS]


class TuneResult(BaseModel):
    spec: str
    instance: str
    module: str
    start: Candidate
    search: SearchResult
    reference: Candidate  # the module defaults
    reference_metrics: dict[str, float] = Field(default_factory=dict)
    reference_passed: bool = False
    tuned: RobotSpec | None = None
    meets_criterion: bool | None = None  # Open Question 5; None without a winner or a reference

    def summary(self) -> str:
        s = self.search
        passed = ", ".join(f"{k} {v}" for k, v in s.passed.items())
        ended = "space exhausted" if s.exhausted else "stopped at the budget"
        lines = [f"tried {s.tried} of {s.space_size} candidates in {s.elapsed_s:.1f} s ({ended}); passed: {passed}"]
        if s.winner is None:
            lines.append("no candidate passed every gate")
        else:
            w = s.winner_metrics
            changed = {k: v for k, v in s.winner.items() if self.start.get(k) != v}
            moved = ", ".join(f"{k} {v}" for k, v in changed.items()) or "the start, unchanged"
            lines.append(f"winner: {moved}" +
                         f"; worst rock {w.get('worst_rock_deg', float('nan')):.2f} deg, "
                         f"stride {w.get('stride_studs', 0):.2f} studs, "
                         f"lift {w.get('lift_studs', 0):.2f} studs")
            ref = self.reference_metrics.get("worst_rock_deg")
            if ref is not None:
                lines.append(f"defaults' worst rock {ref:.2f} deg: "
                             f"{'met' if self.meets_criterion else 'not met'}")
        return "\n".join(lines)


def tune(spec: RobotSpec, instance: str, budget_s: float = SEARCH_BUDGET_S, keep: int = SEARCH_KEEP) -> TuneResult:
    g = LegGates(spec, instance)
    res = search(g.space, g.gates, objective, keep=keep, budget_s=budget_s)
    defaults = g.mod.with_defaults({})
    ref = {name: int(defaults[name]) for name in g.space.fields}
    ref_metrics: dict[str, float] = {}
    ref_ok = True
    for gate in g.gates:
        r = gate(ref)
        ref_metrics.update(r.metrics)
        if not r.passed:
            ref_ok = False
            break
    meets = None
    if res.winner is not None and ref_ok and "worst_rock_deg" in ref_metrics:
        meets = res.winner_metrics["worst_rock_deg"] <= ref_metrics["worst_rock_deg"] + 1e-9
    return TuneResult(
        spec=spec.name, instance=instance, module=g.inst.module, start=dict(g.space.start), search=res,
        reference=ref, reference_metrics=ref_metrics, reference_passed=ref_ok,
        tuned=None if res.winner is None else g.spec_with(res.winner), meets_criterion=meets,
    )


def module_of(spec: RobotSpec, instance: str) -> Module:
    return LegGates(spec, instance).mod


__all__ = ["SEARCH_BUDGET_S", "SEARCH_KEEP", "LegGates", "TuneResult", "objective", "tune"]
