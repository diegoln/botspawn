"""Time the planar gate over the whole leg search space (design 02-legs,
stage 0). Pure Python; prints the counts and the wall time.

Run: uv run python scripts/time_planar_gate.py
"""

from __future__ import annotations

import time

from botspawn.model.linkage import DEFAULT_LEG, planar_family, search_feet, search_fourbars


def main() -> None:
    start = time.perf_counter()
    fourbars = search_fourbars(DEFAULT_LEG)
    templates = closes = passing = 0
    for t in fourbars:
        feet = search_feet(t)
        templates += len(feet)
        results = planar_family(t, feet)
        if results is None:
            continue
        closes += 1
        passing += sum(r.passes() for r in results)
    elapsed = time.perf_counter() - start
    print(f"{len(fourbars)} four-bars, {templates} templates")
    print(f"{closes} four-bars classify; {passing} templates pass the planar gate")
    print(f"{elapsed:.1f} s")


if __name__ == "__main__":
    main()
