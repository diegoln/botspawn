"""A generic search over a discrete space with staged gates
(docs/design/02-legs.md, "The search").

`search` knows nothing of legs. A space is a set of integer fields with
their allowed values and a start; candidates are visited in rings of
growing L1 distance from the start, so a repair finds near solutions first
and the budget cuts the far ones. Each candidate goes through the
screening gates in order, cheapest first; the best `keep` survivors by
`objective` then go through the final gates (a gate with `final = True`),
and the winner is the best candidate that passes every gate.

A candidate that fails the first gate is pruned: counted, with its codes,
but not recorded. Every other candidate gets one record: its parameters,
the last gate it passed, its metrics and codes.
"""

from __future__ import annotations

import itertools
import json
import time
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, Field

Candidate = dict[str, int]


class SearchSpace(BaseModel):
    """Integer fields with their allowed values, a start, and an optional
    rule that drops combinations the fields alone cannot express."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    fields: dict[str, list[int]]
    start: dict[str, int]
    allowed: Callable[[Candidate], bool] | None = Field(default=None, exclude=True)

    def candidates(self) -> list[Candidate]:
        """Every allowed candidate, nearest the start first (L1 distance);
        ties in a fixed order so a run repeats."""
        names = list(self.fields)
        out = []
        for values in itertools.product(*(self.fields[n] for n in names)):
            c = dict(zip(names, values, strict=True))
            if self.allowed is None or self.allowed(c):
                out.append(c)
        out.sort(key=lambda c: (self.distance(c), tuple(c[n] for n in names)))
        return out

    def distance(self, c: Candidate) -> int:
        return sum(abs(c[n] - self.start[n]) for n in self.fields)


class GateResult(BaseModel):
    passed: bool
    metrics: dict[str, float] = Field(default_factory=dict)
    codes: list[str] = Field(default_factory=list)


class Gate(Protocol):
    name: str

    def __call__(self, candidate: Candidate) -> GateResult: ...


class Record(BaseModel):
    """One candidate that reached a gate after the first."""

    params: Candidate
    distance: int
    last_gate: str | None  # the last gate it passed
    failed_gate: str | None  # None when it passed every gate it met
    metrics: dict[str, float] = Field(default_factory=dict)
    codes: list[str] = Field(default_factory=list)


class SearchResult(BaseModel):
    winner: Candidate | None = None
    winner_metrics: dict[str, float] = Field(default_factory=dict)
    space_size: int = 0
    tried: int = 0  # candidates that met the first gate
    pruned: int = 0  # failed the first gate
    pruned_codes: dict[str, int] = Field(default_factory=dict)
    passed: dict[str, int] = Field(default_factory=dict)  # gate name -> candidates that passed it
    finalists: int = 0  # candidates sent to the final gates
    exhausted: bool = False  # every candidate screened and every finalist checked
    elapsed_s: float = 0.0
    records: list[Record] = Field(default_factory=list)


def _is_final(g: Gate) -> bool:
    return bool(getattr(g, "final", False))


def search(
    space: SearchSpace,
    gates: Sequence[Gate],
    objective: Callable[[dict[str, Any]], tuple],
    keep: int,
    budget_s: float,
    clock: Callable[[], float] = time.perf_counter,
) -> SearchResult:
    """Search `space` through `gates`; `objective` ranks a candidate from its
    merged metrics (lower is better). Stops screening when `budget_s` runs
    out, and checks no new finalist after it."""
    if not gates or _is_final(gates[0]):
        raise ValueError("the first gate must be a screening gate")
    screening = [g for g in gates if not _is_final(g)]
    final = [g for g in gates if _is_final(g)]
    t0 = clock()
    cands = space.candidates()
    res = SearchResult(space_size=len(cands), passed={g.name: 0 for g in gates})
    pruned = Counter()
    records: dict[tuple, Record] = {}
    survivors: list[tuple[Candidate, dict[str, float]]] = []
    names = list(space.fields)
    screened_all = True

    for c in cands:
        if clock() - t0 > budget_s:
            screened_all = False
            break
        res.tried += 1
        metrics: dict[str, float] = {}
        last = None
        for i, g in enumerate(screening):
            r = g(c)
            metrics.update(r.metrics)
            if not r.passed:
                if i == 0:
                    res.pruned += 1
                    pruned.update(r.codes or ["(none)"])
                else:
                    records[tuple(c[n] for n in names)] = Record(
                        params=c, distance=space.distance(c), last_gate=last, failed_gate=g.name,
                        metrics=metrics, codes=r.codes)
                break
            res.passed[g.name] += 1
            last = g.name
        else:
            if len(screening) > 1:
                records[tuple(c[n] for n in names)] = Record(
                    params=c, distance=space.distance(c), last_gate=last, failed_gate=None, metrics=metrics)
            survivors.append((c, metrics))

    survivors.sort(key=lambda s: objective({**s[0], **s[1]}))
    finalists = survivors[:keep] if final else survivors
    res.finalists = len(finalists) if final else 0
    winners: list[tuple[Candidate, dict[str, float]]] = []
    checked_all = True
    for c, metrics in finalists:
        if final and clock() - t0 > budget_s:
            checked_all = False
            break
        key = tuple(c[n] for n in names)
        rec = records.get(key) or Record(params=c, distance=space.distance(c), last_gate=screening[-1].name,
                                         failed_gate=None)
        metrics = dict(metrics)
        ok = True
        for g in final:
            r = g(c)
            metrics.update(r.metrics)
            if not r.passed:
                rec = rec.model_copy(update={"failed_gate": g.name, "metrics": metrics, "codes": r.codes})
                ok = False
                break
            res.passed[g.name] += 1
            rec = rec.model_copy(update={"last_gate": g.name, "metrics": metrics})
        records[key] = rec
        if ok:
            winners.append((c, metrics))

    if winners:
        c, m = min(winners, key=lambda w: objective({**w[0], **w[1]}))
        res.winner, res.winner_metrics = c, m
    res.exhausted = screened_all and checked_all
    res.pruned_codes = dict(pruned.most_common())
    res.records = sorted(records.values(), key=lambda r: (r.distance, tuple(r.params[n] for n in names)))
    res.elapsed_s = clock() - t0
    return res


def write_records(result: SearchResult, path: Path) -> None:
    """`search.jsonl`: one line per recorded candidate, nearest the start first."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        for r in result.records:
            f.write(json.dumps(r.model_dump(), sort_keys=True) + "\n")


__all__ = ["Candidate", "Gate", "GateResult", "Record", "SearchResult", "SearchSpace", "search", "write_records"]
