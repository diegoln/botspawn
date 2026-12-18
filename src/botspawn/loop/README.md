# loop/

## Overview

The learning loop. In step 2 it is a package with two parts:

*   `design.py`: step 1's design loop (`run_design_loop`, `Trace`,
    `Attempt`, `Lessons`, `Proposer`), moved unchanged from `loop.py`.
*   `search.py`: a generic search over a discrete space with staged gates,
    the L2 parameter search of
    [architecture.md](../../../docs/architecture.md#nested-loops).

The loop engine, check registry, stagnation and repetition stops and
search priors are deferred to step 3, which reuses `search.py`. See
[docs/design/02-legs.md](../../../docs/design/02-legs.md), "The search as
built (stage 7)".

## Interface

`search.py`

*   `SearchSpace(fields: dict[str, list[int]], start: dict[str, int])`.
*   `Gate` (protocol): `name` and `__call__(candidate) ->
    GateResult(passed, metrics, codes)`; a gate with `final = True` runs
    only on the finalists.
*   `search(space, gates, objective, keep, budget_s, clock) ->
    SearchResult`: visits candidates in rings of growing L1 distance from
    `start`; runs the screening gates in order; runs the final gates on the
    best `keep`; the winner is the best candidate that passes every gate.
*   `Record` (parameters, last gate passed, metrics, codes) and
    `SearchResult` (winner and its metrics, space size, candidates tried
    and pruned, pruned counts by code, passes per gate, finalists,
    `exhausted`, elapsed time, records); `write_records(result, path)`
    writes `search.jsonl`.

`loop/__init__.py` re-exports `design.py`'s names lazily, so
`from botspawn.loop import run_design_loop` keeps working.

## Invariants

*   `search.py` knows nothing of LEGO: no imports from `modules/`, `sim/`,
    `model/` or `geometry/`. Callers supply the space, the gates and the
    objective.
*   Deterministic for a given space, gates and objective, unless the budget
    cuts the visit; the clock is injectable for tests.
*   A candidate that fails the first gate is pruned: counted with its codes,
    not recorded. Every other candidate gets exactly one record.
*   The re-export is lazy because the walker imports `loop.search`, and an
    eager import of `design.py` would import the module library in a cycle.

## Side Effects

`write_records` writes one file. `design.py` appends to
`.botspawn/trace.jsonl`, as in step 1.

## Verification

`tests/test_search.py` (fake gates, ring order, budget, pruning, records,
the walker's tune) and `tests/test_loop.py` (the design loop).
