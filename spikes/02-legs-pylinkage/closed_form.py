"""Closed-form lambda leg and quasi-static walker check (spike, step 2).

Pure numpy. Units are studs. Frame of one leg: crank pivot at (0, 0),
rocker pivot at (ground, 0), y up. The foot hole sits on the coupler line,
`foot` studs beyond the knee. Branch +1 puts the knee above the ground line.
"""
from __future__ import annotations

import itertools
import math
import sys

import numpy as np

CONTACT_TOL = 0.1   # studs: a foot within this of the support plane is "down"
FOOT_DROP = 0.5     # studs: beam end below the foot hole centre


def four_bar(theta, crank, ground, rocker, coupler, branch=+1):
    """Return (crank_pin, knee) or None when the linkage cannot close."""
    a = np.array([crank * math.cos(theta), crank * math.sin(theta)])
    b0 = np.array([ground, 0.0])
    d = b0 - a
    dist = math.hypot(*d)
    if dist > coupler + rocker or dist < abs(coupler - rocker) or dist == 0:
        return None
    x = (coupler**2 - rocker**2 + dist**2) / (2 * dist)
    h = math.sqrt(max(coupler**2 - x**2, 0.0))
    u = d / dist
    n = np.array([-u[1], u[0]])
    knee = a + x * u + branch * h * n
    return a, knee


def leg_path(crank, ground, rocker, coupler, foot, branch=+1, step_deg=1):
    pts, tangles = [], []
    for k in range(0, 360, step_deg):
        th = math.radians(k)
        r = four_bar(th, crank, ground, rocker, coupler, branch)
        if r is None:
            return None, None
        a, knee = r
        u = (knee - a) / coupler
        p = knee + foot * u
        pts.append(p)
        # transmission angle: between coupler and rocker at the knee
        v1 = a - knee
        v2 = np.array([ground, 0.0]) - knee
        c = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))
        mu = math.degrees(math.acos(max(-1, min(1, c))))
        tangles.append(min(mu, 180 - mu))
    return np.array(pts), np.array(tangles)


def grashof_crank_rocker(crank, ground, rocker, coupler):
    s = sorted([crank, ground, rocker, coupler])
    return crank == s[0] and s[0] + s[3] < s[1] + s[2]


def describe(path, band=CONTACT_TOL):
    y = path[:, 1]
    low = y.min()
    down = y <= low + band
    xs = path[down, 0]
    return dict(
        duty=down.mean(),
        stride=xs.max() - xs.min() if len(xs) else 0.0,
        lift=y.max() - low,
    )


def walker_tilt(path, spacing, width, side_phase_deg, com=(0.0, 0.0)):
    """Max body tilt (deg) when the walker rests on its lowest feet.

    Legs: front at x=+spacing/2, back at x=-spacing/2; left y=+w/2, right
    y=-w/2. On a side, front and back are 180 deg apart; the right side lags
    the left by side_phase_deg. Feet are contact points FOOT_DROP below the
    hole. The body rests on the facet of the lower convex hull that the
    vertical through the centre of mass hits.
    """
    n = len(path)
    off = {
        "FL": 0, "BL": n // 2,
        "FR": int(round(side_phase_deg / 360 * n)) % n,
    }
    off["BR"] = (off["FR"] + n // 2) % n
    cx = 0.5 * (path[:, 0].max() + path[:, 0].min())  # centre the foot paths
    pos = {"FL": (spacing / 2, width / 2), "BL": (-spacing / 2, width / 2),
           "FR": (spacing / 2, -width / 2), "BR": (-spacing / 2, -width / 2)}
    worst, contacts_min = 0.0, 4
    for k in range(n):
        feet = []
        for leg, (x0, y0) in pos.items():
            p = path[(k + off[leg]) % n]
            feet.append((x0 + p[0] - cx, y0, p[1] - FOOT_DROP))
        feet = np.array(feet)
        best = None
        for tri in itertools.combinations(range(4), 3):
            P = feet[list(tri)]
            nrm = np.cross(P[1] - P[0], P[2] - P[0])
            if abs(nrm[2]) < 1e-9:
                continue
            if nrm[2] < 0:
                nrm = -nrm
            # plane must have every foot on or above it
            if any(np.dot(f - P[0], nrm) < -1e-9 for f in feet):
                continue
            # com projection inside the triangle (barycentric, 2D)
            A, B, C = P[:, :2]
            v0, v1, v2 = C - A, B - A, np.array(com) - A
            d00, d01, d02 = v0 @ v0, v0 @ v1, v0 @ v2
            d11, d12 = v1 @ v1, v1 @ v2
            den = d00 * d11 - d01 * d01
            if abs(den) < 1e-12:
                continue
            u = (d11 * d02 - d01 * d12) / den
            v = (d00 * d12 - d01 * d02) / den
            if u >= -1e-9 and v >= -1e-9 and u + v <= 1 + 1e-9:
                tilt = math.degrees(math.acos(nrm[2] / np.linalg.norm(nrm)))
                touching = sum(abs(np.dot(f - P[0], nrm) / np.linalg.norm(nrm)) <= CONTACT_TOL for f in feet)
                if best is None or tilt < best[0]:
                    best = (tilt, touching)
        if best is None:
            return None  # centre of mass outside every resting triangle
        worst = max(worst, best[0])
        contacts_min = min(contacts_min, best[1])
    return worst, contacts_min



# --- Mirrored back leg on the same crankshaft (found while drafting) ---------
# The back leg is the front leg reflected about the crank axle (x -> -x),
# keyed on the same axle with its crank arm turned delta_deg from the front
# arm. Axle holes are 4-fold, so delta is a multiple of 90. The sign
# convention of delta here is the spike's; the design re-checks it on the
# placed model.

def mirrored_paths(leg, delta_deg, branch=+1):
    n = 360
    P, _ = leg_path(*leg, branch=branch, step_deg=1)
    back = np.array([[-P[(180 - k - delta_deg) % n][0], P[(180 - k - delta_deg) % n][1]]
                     for k in range(n)])
    return P, back


def stance(path, band=CONTACT_TOL):
    y = path[:, 1]
    return y <= y.min() + band


def stance_vx(path):
    """Median foot x-velocity (studs per degree) while down, no wrap-around."""
    s = stance(path); n = len(path)
    v = [path[(k + 1) % n, 0] - path[k, 0] for k in range(n) if s[k] and s[(k + 1) % n]]
    return float(np.median(v))


def tilt4(fl, bl, fr, br, width):
    """Worst rest-facet tilt (deg) over the cycle for four feet; None = tips."""
    worst = 0.0
    for k in range(len(fl)):
        feet = np.array([(fl[k][0], width / 2, fl[k][1] - FOOT_DROP),
                         (bl[k][0], width / 2, bl[k][1] - FOOT_DROP),
                         (fr[k][0], -width / 2, fr[k][1] - FOOT_DROP),
                         (br[k][0], -width / 2, br[k][1] - FOOT_DROP)])
        best = None
        for tri in itertools.combinations(range(4), 3):
            Pp = feet[list(tri)]
            nr = np.cross(Pp[1] - Pp[0], Pp[2] - Pp[0])
            if abs(nr[2]) < 1e-9:
                continue
            if nr[2] < 0:
                nr = -nr
            if any(np.dot(f - Pp[0], nr) < -1e-9 for f in feet):
                continue  # not a lower facet
            A, B, C = Pp[:, :2]
            v0, v1, v2 = C - A, B - A, -A  # centre of mass at the origin
            d00, d01, d02, d11, d12 = v0 @ v0, v0 @ v1, v0 @ v2, v1 @ v1, v1 @ v2
            den = d00 * d11 - d01 * d01
            if abs(den) < 1e-12:
                continue
            u = (d11 * d02 - d01 * d12) / den
            v = (d00 * d12 - d01 * d02) / den
            if u >= -1e-9 and v >= -1e-9 and u + v <= 1 + 1e-9:
                t = math.degrees(math.acos(nr[2] / np.linalg.norm(nr)))
                best = t if best is None else min(best, t)
        if best is None:
            return None
        worst = max(worst, best)
    return worst


def mirrored_scan(leg, width=10):
    """Rock for every arm offset and side phase (15 deg steps), best first."""
    res = []
    fr, _ = leg_path(*leg, step_deg=1)
    for delta in (0, 90, 180, 270):
        fr, bk = mirrored_paths(leg, delta)
        for s in range(0, 360, 15):
            rot = lambda a: np.roll(a, -s, axis=0)
            t = tilt4(fr, bk, rot(fr), rot(bk), width)
            res.append((float("inf") if t is None else round(t, 1), delta, s))
    res.sort()
    return res


if __name__ == "__main__":
    default = (2, 4, 5, 5, 5)
    path, mu = leg_path(*default)
    d = describe(path)
    print("default", default, {k: round(v, 3) for k, v in d.items()},
          "min transmission", round(mu.min(), 1))
    for c in range(1, 9):
        p, m = leg_path(c, 4, 5, 5, 5)
        print(" crank", c, "grashof crank-rocker", grashof_crank_rocker(c, 4, 5, 5),
              "closes" if p is not None else "locks",
              "" if m is None else f"min mu {m.min():.1f}")
    for spacing in (6, 8, 10):
        for width in (8, 10):
            for ph in (0, 90, 180):
                r = walker_tilt(path, spacing, width, ph)
                print(f" spacing {spacing} width {width} side phase {ph}:",
                      "CoM falls outside" if r is None else f"max tilt {r[0]:.1f} deg, min feet touching {r[1]}")

    print("\n--- mirrored back leg on the same crankshaft ---")
    leg = (2, 4, 5, 5, 5)
    f, b = mirrored_paths(leg, 270)
    print(f"front stance vx {stance_vx(f):+.3f}, back stance vx {stance_vx(b):+.3f} stud/deg")
    r = mirrored_scan(leg)
    by = {(d, s): t for t, d, s in r}
    for d in (270, 0):
        band = lambda w: max(by[(d, (180 + o) % 360)] for o in range(-w, w + 1, 15))
        print(f"offset {d:3d}: rock at side phase 180 = {by[(d, 180)]}, "
              f"worst +-15 = {band(15)}, +-30 = {band(30)}, +-45 = {band(45)}")
