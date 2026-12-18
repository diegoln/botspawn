"""Spike: a Chebyshev lambda leg with whole-stud links, solved by pylinkage.

Throwaway. Imports nothing from src/, and nothing imports it.
Run: python lambda_leg.py  (needs pylinkage==1.3.0)

Lengths are in studs. The lambda's classic ratios are
crank 1 : ground 2 : rocker 2.5 : coupler 2.5 (+2.5 to the foot);
doubled, they are whole studs: crank 2, ground 4, rocker 5, coupler 5 + 5.
"""

import math
import sys
import time

import pylinkage as pl

STEPS = 72  # one sample every 5 degrees


def build(crank=2.0, ground=4.0, rocker=5.0, coupler=5.0, foot=10.0):
    a = pl.Ground(0.0, 0.0, name="crank_axle")
    d = pl.Ground(ground, 0.0, name="rocker_pivot")
    b = pl.Crank(anchor=a, radius=crank, angular_velocity=2 * math.pi / STEPS,
                 initial_angle=0.0, name="crank_pin")
    c = pl.RRRDyad(b.output, d, distance1=coupler, distance2=rocker, name="knee")
    p = pl.FixedDyad(b.output, c, distance=foot, angle=0.0, name="foot")
    return pl.Linkage([a, d, b, c, p], name="lambda"), p


def run(**lengths):
    linkage, _ = build(**lengths)
    foot = []
    try:
        for positions in linkage.step(iterations=STEPS):
            x, y = positions[-1]
            if x is None:
                return None, "no position"
            foot.append((x, y))
    except pl.UnbuildableError as exc:
        return None, f"UnbuildableError: {exc}"
    return foot, None


def describe(foot):
    ys = [y for _, y in foot]
    xs = [x for x, _ in foot]
    low = min(ys)
    # the "ground" part of the path: samples within 0.25 stud of the lowest point
    ground = [x for x, y in foot if y - low <= 0.25]
    stride = max(ground) - min(ground)
    lift = max(ys) - low
    duty = len(ground) / len(foot)
    return dict(stride=round(stride, 2), lift=round(lift, 2), duty=round(duty, 2),
                width=round(max(xs) - min(xs), 2))


def main():
    print("pylinkage", pl.__version__ if hasattr(pl, "__version__") else "?")
    foot, err = run()
    if err:
        print("default lambda failed:", err)
        sys.exit(1)
    print("default (2,4,5,5+5):", describe(foot))
    print("foot path (x, y) every 30 deg:",
          [(round(x, 2), round(y, 2)) for x, y in foot[::6]])

    # a crank too long for the linkage should lock (no solution at some angle)
    for crank in (3.0, 4.0, 6.0):
        _, err = run(crank=crank)
        print(f"crank {crank}: {'locks: ' + err if err else 'completes the cycle'}")

    # speed: the L2 search will run thousands of candidates
    t = time.perf_counter()
    n = 200
    for _ in range(n):
        run()
    dt = (time.perf_counter() - t) / n
    print(f"one full cycle ({STEPS} samples): {dt * 1000:.2f} ms")

    # a small whole-stud grid around the default, as the search would do
    t = time.perf_counter()
    ok = bad = 0
    best = None
    for crank in (1, 2, 3):
        for ground in (3, 4, 5):
            for rocker in (4, 5, 6):
                for coupler in (4, 5, 6):
                    foot, err = run(crank=crank, ground=ground, rocker=rocker,
                                    coupler=coupler, foot=2 * coupler)
                    if err:
                        bad += 1
                        continue
                    ok += 1
                    d = describe(foot)
                    score = d["stride"] if d["lift"] >= 1.0 else 0
                    if best is None or score > best[0]:
                        best = (score, (crank, ground, rocker, coupler), d)
    print(f"grid of 81: {ok} complete, {bad} lock, "
          f"{(time.perf_counter() - t) * 1000:.0f} ms; best stride with lift >= 1: {best}")


if __name__ == "__main__":
    main()
