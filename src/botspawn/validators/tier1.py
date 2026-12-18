"""Tier 1 as a validator (docs/design/02-legs.md, "Tier 1"): runs
`sim.kinematic.run_tier1` on every module that has a planar view (a
walker), after the geometry check has placed the robot."""

from __future__ import annotations

from botspawn.core.findings import SubCheck, ValidationError
from botspawn.geometry.table import load_table
from botspawn.modules.library import LIBRARY
from botspawn.sim.kinematic import run_tier1
from botspawn.validators.base import Checked, NotApplicable, ResolvedSpec, SkipCheck

# Tier 1 reads only the module's parameters, so it runs even when the
# module could not be placed; it skips when the spec itself is broken.
_SKIP_CODES = {"UNKNOWN_MODULE", "BAD_PARAMS", "DUPLICATE_INSTANCE_ID"}

REFINE = False
"""Set by `botspawn sim` (stage 8) to run the refine step."""


def check_tier1(rs: ResolvedSpec, refine: bool | None = None) -> Checked:
    walkers = [
        (inst, LIBRARY[inst.module])
        for inst in rs.spec.modules
        if inst.id in rs.resolved and LIBRARY.get(inst.module) is not None and LIBRARY[inst.module].planar
    ]
    if not walkers:
        raise NotApplicable("no module with legs")
    if any(e.code in _SKIP_CODES for e in rs.errors):
        raise SkipCheck("the spec does not resolve")
    findings: list[ValidationError] = []
    sub: list[SubCheck] = []
    for inst, mod in walkers:
        params = mod.with_defaults(dict(inst.params))
        mech = mod.planar(params)
        r = rs.resolved[inst.id]
        asm = rs.assembly
        placed = r.placed is not None and asm is not None and inst.id in asm.instances and mod.mechanism
        known = {
            frozenset(e.location.parts)
            for e in rs.errors
            if e.code == "GEOM_COLLISION" and e.location is not None and len(e.location.parts) == 2
        }
        res = run_tier1(
            mech,
            inst.id,
            fragment=mod.mechanism(params) if placed else None,
            assembly=asm if placed else None,
            table=load_table() if placed else None,
            missing_parts=r.missing_parts,
            known_collisions=known,
            refine=REFINE if refine is None else refine,
        )
        rs.tier1[inst.id] = res
        findings.extend(res.findings)
        prefix = f"{inst.id}." if len(walkers) > 1 else ""
        sub.extend(s.model_copy(update={"name": prefix + s.name}) for s in res.sub)
    return Checked(findings=findings, sub=sub)


__all__ = ["check_tier1"]
