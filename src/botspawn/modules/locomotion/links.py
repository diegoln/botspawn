"""The parts of one lambda leg (docs/design/02-legs.md, "Leg parts and
joints"), placed on a side at the leg's solved positions.

Links: the crank (thin 1x3 liftarm, O to B), the coupler (a straight beam,
B to C), the foot arm (an L-beam, rigid with the coupler: its corner pinned
at `foot_along` on the coupler, its short arm on C, its long arm's end at
the foot) and the rocker (a straight beam, D to C). `leg_parts` picks the
kit's parts for a template; the default leg uses a 7L coupler, a 2x4 foot
arm and an 11L rocker. Every moving part rides on one
link; its Rider (model/mechanism.py) lets tier 1 move it without placing
the walker again.
"""

from __future__ import annotations

import math

from pydantic import BaseModel, ConfigDict

from botspawn.geometry.pose import PlanarPose
from botspawn.model.linkage import LegTemplate, Linkage, Solved
from botspawn.model.mechanism import LegInstance, make_rider
from botspawn.modules.locomotion.frame import (
    ALONG_X,
    ALONG_X_FLIP,
    AXLE8_STOP,
    AXLE_PIN,
    BEAM7,
    BEAM11,
    BEAM_L35,
    BLACK,
    BLUE,
    BUSH,
    FLAT,
    L_AXLE_PIN,
    L_COUPLER,
    L_CRANK,
    L_FOOT_ARM,
    L_MIDDLE,
    L_PIN_C,
    L_PIN_CORNER,
    L_ROCKER,
    L_VERTICAL,
    LBEAM24,
    LIGHT_GREY,
    PIN,
    PIN3,
    THIN3,
    SideBuilder,
)

# Straight beams by hole count; holes are numbered 1..n along the beam.
BEAMS_BY_HOLES = {3: "32523", 5: "32316", 7: BEAM7, 9: "40490", 11: BEAM11, 13: "41239", 15: "32278"}
CRANK_HOLES = (2, 3)  # 6632: an axle hole on O and one on B, two studs apart


class UnbuildableLeg(ValueError):
    """No part in the kit makes this template's link; `field` names the
    template field to change."""

    def __init__(self, field: str, value: int, why: str):
        super().__init__(f"{field}={value}: {why}")
        self.field = field
        self.value = value


class LegParts(BaseModel):
    """The parts that make a template's links, with the holes on its joints."""

    model_config = ConfigDict(frozen=True)

    crank: str
    crank_holes: tuple[int, int]
    coupler: str
    coupler_holes: tuple[int, int]  # B, C
    coupler_corner: int  # the hole at foot_along
    foot_arm: str
    foot_arm_holes: tuple[int, int]  # corner, the long arm's end (the foot)
    foot_arm_short: int  # the short arm's hole on C
    rocker: str
    rocker_holes: tuple[int, int]  # D, C


# L-beams: (part, corner hole, long arm's end, {studs from the corner: short arm hole}, long arm studs)
FOOT_ARMS = (
    (LBEAM24, 3, 5, {1: 4}, 3),  # 32140: hole 3 the corner, 5 the long arm's axle-hole end
    (BEAM_L35, 5, 1, {1: 6, 2: 7}, 4),
)


def leg_parts(t: LegTemplate) -> LegParts:
    """Pick the kit's parts for a template's links, or raise UnbuildableLeg."""
    if t.crank_span != 2:
        raise UnbuildableLeg("crank_span", t.crank_span, "the crank is a 1x3 thin liftarm, two studs between its axle holes")
    # Coupler: hole 2 on B, so hole 1 sits one stud behind B, and holes up
    # to max(k, a) ahead of it.
    n = max(t.coupler_span, t.foot_along) + 2
    coupler = _beam(n, "coupler_span" if t.coupler_span >= t.foot_along else "foot_along", n)
    gap = abs(t.foot_along - t.coupler_span)
    for part, corner, end, short, long_studs in FOOT_ARMS:
        if long_studs == t.foot_across and gap in short:
            foot = (part, corner, end, short[gap])
            break
    else:
        raise UnbuildableLeg("foot_across", t.foot_across,
                             f"no L-beam in the kit has a {t.foot_across}-stud arm with a hole {gap} studs along the other")
    rocker = _beam(t.rocker_span + 1, "rocker_span", t.rocker_span)
    return LegParts(
        crank=THIN3, crank_holes=CRANK_HOLES,
        coupler=coupler, coupler_holes=(2, 2 + t.coupler_span), coupler_corner=2 + t.foot_along,
        foot_arm=foot[0], foot_arm_holes=(foot[1], foot[2]), foot_arm_short=foot[3],
        rocker=rocker, rocker_holes=(1, 1 + t.rocker_span),
    )


def _beam(holes: int, field: str, value: int) -> str:
    for n in sorted(BEAMS_BY_HOLES):
        if n >= holes:
            return BEAMS_BY_HOLES[n]
    raise UnbuildableLeg(field, value, f"no straight beam in the kit has {holes} holes")


def one_leg_parts(t: LegTemplate) -> dict[str, int]:
    """The parts of one leg as place_leg lays them: the four links, the
    axle-pin at B, the 3L pin at C, the pin at the foot arm's corner, and
    the rocker pivot's stop axle and bush (LDraw id -> quantity)."""
    lp = leg_parts(t)
    out: dict[str, int] = {}
    for part in (lp.crank, lp.coupler, lp.foot_arm, lp.rocker, AXLE_PIN, PIN3, PIN, AXLE8_STOP, BUSH):
        out[part] = out.get(part, 0) + 1
    return out


def place_leg(side: SideBuilder, leg: str, t: LegTemplate, linkage: Linkage, s: Solved) -> LegInstance:
    """Place leg `leg` ("front" or "back") of `side` at the solved positions
    `s` and return its LegInstance."""
    lp = leg_parts(t)
    base = side.front if leg == "front" else side.back
    O, B, C, D = (s.at(j) for j in ("O", "B", "C", "D"))
    foot = s.at("foot")
    ux, uy = (C[0] - B[0]) / t.coupler_span, (C[1] - B[1]) / t.coupler_span

    def along(a: float) -> tuple[float, float]:
        return (B[0] + a * ux, B[1] + a * uy)

    p = f"{leg}_"
    riders: list[tuple[str, str, PlanarPose]] = []  # local id, link, pose

    def ride(local: str, link: str, pose: PlanarPose) -> None:
        riders.append((local, link, pose))

    ride(p + "crank", "crank", side.link(p + "crank", lp.crank, base, L_CRANK, ALONG_X, lp.crank_holes, (O, B)))
    ride(p + "coupler", "coupler",
         side.link(p + "coupler", lp.coupler, base, L_COUPLER, ALONG_X, lp.coupler_holes, (B, C)))
    # The L-beam's corner on the coupler, its long arm's end at the foot and
    # its short arm's hole on C: of the two ways to lay it, take the one
    # that puts the short arm's hole on C.
    for rot in (ALONG_X, ALONG_X_FLIP):
        pose = side.link(p + "foot_arm", lp.foot_arm, base, L_FOOT_ARM, rot, lp.foot_arm_holes,
                         (along(t.foot_along), foot))
        try:
            side.hole(p + "foot_arm", base, C, L_FOOT_ARM)
            break
        except ValueError:
            side.drop(p + "foot_arm")
    else:
        raise ValueError(f"{side.name} {leg}: the foot arm's short arm does not reach C")
    ride(p + "foot_arm", "coupler", pose)
    ride(p + "rocker", "rocker", side.link(p + "rocker", lp.rocker, base, L_ROCKER, ALONG_X, lp.rocker_holes, (D, C)))

    # The crankshaft into the crank's axle hole.
    side.through("crankshaft", [(p + "crank", base, O, L_CRANK)])
    # B: an axle-pin, its axle end in the crank and its pin end in the
    # coupler, turned with the crank.
    crank_deg = math.degrees(math.atan2(B[1] - O[1], B[0] - O[0]))
    ap = p + "axle_pin"
    ride(ap, "crank", side.planar(ap, AXLE_PIN, base, B, L_AXLE_PIN, crank_deg, side.out_axial, colour=BLUE))
    # The shadow library draws 3749 as one axle-shaped cylinder (its one
    # connector), so its pin end turns in the coupler as a "turn" joint.
    side.b.joint(side.id(ap), 1, side.id(p + "coupler"), side.hole(p + "coupler", base, B, L_COUPLER), "turn")
    side.b.joint(side.id(ap), 1, side.id(p + "crank"), side.hole(p + "crank", base, B, L_CRANK), "axle")
    # C: a 3L pin through coupler, foot arm and rocker.
    coupler_deg = math.degrees(math.atan2(C[1] - B[1], C[0] - B[0]))
    ride(p + "pin_c", "coupler", side.moving_pin(p + "pin_c", PIN3, base, C, L_PIN_C, coupler_deg,
                                                 [p + "coupler", p + "foot_arm", p + "rocker"], colour=BLUE))
    # The foot arm's corner pinned to the coupler.
    ride(p + "pin_corner", "coupler",
         side.moving_pin(p + "pin_corner", PIN, base, along(t.foot_along), L_PIN_CORNER, coupler_deg,
                         [p + "coupler", p + "foot_arm"], colour=BLACK))
    # Rocker pivot: an 8L axle with its stop outside the rocker, through the
    # horizontal beam, with a bush on the beam's inner face. The stop is own
    # x -80 to -74 LDU and the body starts at -74; turned inward, own -74
    # lands on the rocker's outer face with the origin 74 LDU inside it.
    piv, bush = p + "pivot_axle", p + "pivot_bush"
    side.plain(piv, AXLE8_STOP, base, D, L_ROCKER + 10 - 74, side.in_axial, colour=LIGHT_GREY)
    side.plain(bush, BUSH, base, D, -L_VERTICAL, FLAT, colour=LIGHT_GREY)
    on_horizontal = (D[0] if leg == "front" else -D[0], D[1])
    side.through(piv, [(p + "rocker", base, D, L_ROCKER), ("horizontal", side.front, on_horizontal, L_MIDDLE),
                       (bush, base, D, -L_VERTICAL)])

    leg_id = f"{side.name}_{leg}"
    return LegInstance(
        id=leg_id,
        template=t,
        linkage=linkage,
        plane=base,
        back=leg == "back",
        crankshaft=f"{side.name}_crankshaft",
        parts={
            "crank": side.id(p + "crank"),
            "coupler": side.id(p + "coupler"),
            "rocker": side.id(p + "rocker"),
            "foot": side.id(p + "foot_arm"),
        },
        riders=[make_rider(side.id(local), pose, linkage, s, link) for local, link, pose in riders],
    )
