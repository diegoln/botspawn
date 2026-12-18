"""`locomotion.walker4_crank`: four lambda legs, two per side, each side's
pair on one crankshaft driven by a large motor through 24T and 40T gears
(docs/design/02-legs.md, "The walker").

The left side is built at crank angle `build_angle_deg` and the right at
`build_angle_deg - side_phase_deg`; each back leg at 180 degrees minus its
crankshaft's angle. `mechanism()` returns the fragment that lets tier 1
move the legs with `pose_moving` without placing the walker again.
"""

from __future__ import annotations

from typing import Any

from botspawn.geometry.gears import gear_ratio
from botspawn.geometry.pose import Pose
from botspawn.geometry.table import GeometryTable, load_table
from botspawn.geometry.types import DevicePlacement, SubModel
from botspawn.loop.search import SearchSpace
from botspawn.model.linkage import FIELD_RANGES, LegTemplate, lambda_linkage, solve
from botspawn.model.mechanism import (
    Crankshaft,
    LegInstance,
    LegSheet,
    LegSpot,
    LinkageOpen,
    MechanismFragment,
    PlanarMechanism,
    SheetHole,
)
from botspawn.modules.base import (
    CannotPlace,
    Device,
    DeviceKind,
    Module,
    ModuleInfo,
    ParamSpec,
    ResolvedModule,
    Socket,
)
from botspawn.modules.locomotion.frame import (
    ALONG_X,
    AXIAL_OUT,
    BEAM9,
    BLUE,
    BRICK,
    BRICK_MASS_G,
    BRICK_ROW_Y,
    BRICK_X_CHOICES,
    CENTRE_PINS,
    COM_X_TARGET_STUDS,
    CRANKSHAFT,
    DARK_GREY,
    FRAME_AXLES_X,
    FRAME_TIES,
    GEAR_TEETH,
    HORIZONTAL_HOLES_X,
    L_MOUNT_IN,
    L_TIE,
    MOTOR_L,
    MOTOR_L_MASS_G,
    PIN3,
    PIVOT_ROW_Y,
    REST_AT,
    SOCKET_HOLES_X,
    TRANSFER,
    W_STUDS,
    H,
    SideBuilder,
    com_estimate,
    free_pivot_dx,
    leg_point,
    module_rot,
    part_centre,
)
from botspawn.modules.locomotion.links import (
    UnbuildableLeg,
    leg_parts,
    one_leg_parts,
    place_leg,
)
from botspawn.modules.placed import _Builder, _socket

MODULE_ID = "locomotion.walker4_crank"

# Template field -> ParamSpec name.
PARAM_OF = {
    "crank_span": "crank_span_studs",
    "pivot_dx": "rocker_pivot_dx_studs",
    "pivot_dy": "rocker_pivot_dy_studs",
    "rocker_span": "rocker_span_studs",
    "coupler_span": "coupler_span_studs",
    "foot_along": "foot_along_studs",
    "foot_across": "foot_across_studs",
    "branch": "branch",
}

SIDES = (("left", 1), ("right", -1))

# Parts every walker uses whatever its legs (the frame, drive and mount).
FRAME_PARTS = ("40490", "32525", "32524", "60484", "32526", "2780", "6558", "3749", "32073", "3706", "44294",
               "55013", "3737", "3713", "32123b", "3649", "3648b", "95658", "6632", "95646c01")
REST_MASS_G = 300.0  # everything but the brick and the motors


class MissingParts(CannotPlace):
    """The geometry table has no record for parts the walker needs: they
    have not been collected yet (scripts/extract_geometry.py collect)."""

    def __init__(self, ids: list[str]):
        super().__init__(f"the geometry table has no record for {', '.join(ids)}; collect them first", ids)
        self.ids = ids


def template_of(p: dict[str, Any]) -> LegTemplate:
    return LegTemplate(**{field: int(p[name]) for field, name in PARAM_OF.items()})


def _needed(t: LegTemplate) -> set[str]:
    lp = leg_parts(t)
    return set(FRAME_PARTS) | {lp.crank, lp.coupler, lp.foot_arm, lp.rocker}


_cache: dict[tuple, tuple[SubModel, MechanismFragment]] = {}


def build(p: dict[str, Any], table: GeometryTable | None = None) -> tuple[SubModel, MechanismFragment]:
    """The walker placed at its build angles, and its mechanism fragment."""
    table = table or load_table()
    key = (id(table), tuple(sorted((k, p[k]) for k in (*PARAM_OF.values(), "side_phase_deg", "build_angle_deg"))))
    if key not in _cache:
        _cache.clear()
        _cache[key] = _build(p, table)
    return _cache[key]


def check_frame(t: LegTemplate) -> None:
    """Raise UnbuildableLeg when the side frame cannot hold the rocker
    pivot: it sits on the horizontal beam's row, in a hole the frame's own
    axles and ties leave free for both legs."""
    if t.pivot_dy != PIVOT_ROW_Y:
        raise UnbuildableLeg("pivot_dy", t.pivot_dy, f"the frame holds the rocker pivot on its horizontal beam, "
                             f"{PIVOT_ROW_Y} studs above the crankshaft")
    if t.pivot_dx not in free_pivot_dx():
        free = " or ".join(str(x) for x in free_pivot_dx())
        raise UnbuildableLeg("pivot_dx", t.pivot_dx, f"the frame's axles and ties use that hole for one of the "
                             f"legs; the free holes are {free} studs from the crankshaft")


def buildable_values() -> dict[str, list[int]]:
    """Template field -> the values the walker can build: its ParamSpec
    range, and for the rocker pivot only the holes the frame leaves free."""
    specs = {s.name: s for s in WALKER4.info.params}
    out = {}
    for field, name in PARAM_OF.items():
        if field == "branch":
            continue
        values = list(range(int(specs[name].min), int(specs[name].max) + 1))
        if field == "pivot_dx":
            values = [v for v in values if v in free_pivot_dx()]
        out[field] = values
    return out


def _build(p: dict[str, Any], table: GeometryTable) -> tuple[SubModel, MechanismFragment]:
    t = template_of(p)
    check_frame(t)
    missing = sorted(_needed(t) - set(table.parts))
    if missing:
        raise MissingParts(missing)
    linkage = lambda_linkage(t)
    build_deg = float(p["build_angle_deg"])
    phase = float(p["side_phase_deg"])
    angles = {"left_crankshaft": build_deg % 360, "right_crankshaft": (build_deg - phase) % 360}

    b = _Builder(table)
    sides: dict[str, SideBuilder] = {}
    legs: list[LegInstance] = []
    for name, sign in SIDES:
        side = SideBuilder(b, table, name, sign)
        sides[name] = side
        side.frame()
        side.drive()
        side.motor()
        theta = angles[f"{name}_crankshaft"]
        for leg, a in (("front", theta), ("back", 180 - theta)):
            s = solve(linkage, a)
            if s is None:
                raise LinkageOpen(f"{name}_{leg}", a)
            legs.append(place_leg(side, leg, t, linkage, s))

    # The centre beam between the two inner mount beams, 3L pins through all
    # three. In the left side's frame the robot's centre plane is the layer
    # -W/2 studs, one beam inward of its inner mount beam.
    left = sides["left"]
    centre_layer = -W_STUDS * 10
    assert centre_layer == L_MOUNT_IN - 20
    b.add("centre_beam", BEAM9, module_rot(left.front, ALONG_X), leg_point(left.front, (3, 4), centre_layer),
          colour=DARK_GREY)
    for x, y in CENTRE_PINS:
        b.pin(f"pin_centre_{x}", leg_point(left.front, (x, y), centre_layer), "left_mount_in", "centre_beam",
              ldraw=PIN3, rot=module_rot(left.front, AXIAL_OUT), colour=BLUE, extra="right_mount_in")

    # The brick on top, at the rail position that brings the centre of mass
    # nearest its target.
    brick_x, com = _brick_x(table, left)
    b.add("brick", BRICK, Pose().rot, leg_point(left.front, (brick_x, BRICK_ROW_Y), centre_layer))
    for side in sides.values():
        side.brick_mount("brick", brick_x)

    # The sensor socket: the right top tie's inner face at its two front
    # holes, x toward the rear and z inward, as drivebase.2wd's `top`.
    right = sides["right"]
    hole_at = [right.point(right.front, (x, BRICK_ROW_Y), L_TIE) for x in SOCKET_HOLES_X]
    socket = _socket(b, "front", [("right_top_tie", at) for at in hole_at],
                     origin=right.point(right.front, (SOCKET_HOLES_X[0], BRICK_ROW_Y), L_TIE - 10),
                     x=(0, 0, 1), z=(-1, 0, 0))

    mechanism = [pid for s in sides.values() for pid in s.mechanism]
    meshes = [m for s in sides.values() for m in s.meshes]
    sub = SubModel(
        parts=b.parts,
        joints=b.joints,
        gear_meshes=meshes,
        devices={
            "left_drive": DevicePlacement(part="left_motor", facing=(-1, 0, 0)),
            "right_drive": DevicePlacement(part="right_motor", facing=(1, 0, 0)),
        },
        mechanism_parts=mechanism,
        sockets=[socket],
    )
    crankshafts = []
    for name, _ in SIDES:
        ratio = gear_ratio(sub, table, f"{name}_motor", f"{name}_crankshaft")
        crankshafts.append(Crankshaft(id=f"{name}_crankshaft", axle_part=f"{name}_crankshaft",
                                      motor_port_role=f"{name}_drive", ratio=ratio))
    sub = sub.model_copy(update={"measured": {
        "side_spacing_studs": float(W_STUDS),
        "outer_track_studs": float(W_STUDS + 8),
        "inner_track_studs": float(W_STUDS - 8),
        "crank_gear_ratio": crankshafts[0].ratio,
        "brick_x_studs": float(brick_x),
        "com_x_studs": round(com[0], 3),
        "com_up_studs": round(com[1], 3),
    }})
    fragment = MechanismFragment(
        module=MODULE_ID,
        legs=legs,
        crankshafts=crankshafts,
        side_phase_deg=phase,
        build_angles=angles,
        param_of=PARAM_OF,
    )
    return sub, fragment


def _brick_x(table: GeometryTable, left: SideBuilder) -> tuple[int, tuple[float, float]]:
    """Of BRICK_X_CHOICES, the brick's leg x whose centre-of-mass estimate
    is nearest COM_X_TARGET_STUDS, and that estimate (leg x and height above
    the crankshafts, studs). Both motors sit at the same leg x and y."""
    motor = part_centre(table, MOTOR_L, left.b._by_id["left_motor"].pose)
    best = None
    for x in BRICK_X_CHOICES:
        at = leg_point(left.front, (x, BRICK_ROW_Y), -W_STUDS * 10)
        pose = Pose(pos=tuple(round(c * H) for c in at))
        com = com_estimate([(BRICK_MASS_G, part_centre(table, BRICK, pose)),
                            (2 * MOTOR_L_MASS_G, motor), (REST_MASS_G, REST_AT)])
        if best is None or abs(com[0] - COM_X_TARGET_STUDS) < abs(best[1][0] - COM_X_TARGET_STUDS):
            best = (x, com)
    return best


# The centre of mass's height above the crankshafts when the parts are not
# collected yet: the estimate with the default leg (docs/design/02-legs.md,
# "Body and centre of mass").
COM_UP_DEFAULT_STUDS = 8.6


def planar(p: dict[str, Any]) -> PlanarMechanism:
    """Tier 1's planar view. Front legs on the outer faces at W/2 + 4 from
    the centre plane, back legs on the inner faces at W/2 - 4; the centre of
    mass from the placed parts when they are collected, else the target."""
    t = template_of(p)
    legs = [
        LegSpot(id=f"{name}_{leg}", template=t, back=leg == "back", crankshaft=f"{name}_crankshaft",
                right_studs=-sign * (W_STUDS / 2 + (4 if leg == "front" else -4)))
        for name, sign in SIDES for leg in ("front", "back")
    ]
    try:
        sub, _ = build(p)
        com = (sub.measured["com_x_studs"], sub.measured["com_up_studs"], "estimate")
    except (MissingParts, LinkageOpen, UnbuildableLeg):  # tier 1 still runs on the target
        com = (COM_X_TARGET_STUDS, COM_UP_DEFAULT_STUDS, "target")
    return PlanarMechanism(
        module=MODULE_ID,
        legs=legs,
        crankshafts=[f"{name}_crankshaft" for name, _ in SIDES],
        side_phase_deg=float(p["side_phase_deg"]),
        param_of=PARAM_OF,
        com_fwd_studs=com[0],
        com_up_studs=com[1],
        com_source=com[2],
        field_values=buildable_values(),
    )


def place(p: dict[str, Any]) -> SubModel:
    try:
        return build(p)[0]
    except LinkageOpen as e:
        raise CannotPlace(f"leg {e.leg} does not close at its build angle ({e.angle_deg:g} degrees)") from e
    except UnbuildableLeg as e:
        raise CannotPlace(f"{PARAM_OF.get(e.field, e.field)}={e.value} cannot be built: {e.args[0].split(': ', 1)[-1]}") from e


def mechanism(p: dict[str, Any]) -> MechanismFragment:
    return build(p)[1]


def resolve(p: dict[str, Any]) -> ResolvedModule:
    """Part counts are a template's; place() replaces them with the placed
    parts."""
    return ResolvedModule(
        module_id=MODULE_ID,
        parts={MOTOR_L: 2},
        sockets=[Socket(name="front", kind="beam_face", load_capacity="light")],
        devices=[
            Device(role="left_drive", kind=DeviceKind.MOTOR_LARGE),
            Device(role="right_drive", kind=DeviceKind.MOTOR_LARGE),
        ],
        geometry={"crank_gear_ratio": -GEAR_TEETH["3648b"] / GEAR_TEETH["3649"],
                  "mass_g": REST_MASS_G + BRICK_MASS_G + 2 * MOTOR_L_MASS_G},
        load="heavy",
    )


# The coupler bounds the foot's corner: at most two studs past the rocker pin.
FOOT_ALONG_PAST_COUPLER = 2


def search_space(p: dict[str, Any]) -> SearchSpace:
    """The leg parameters the search may change, from `p` (docs/design/02-legs.md,
    "The search"): each field's FIELD_RANGES cut to what the walker can
    build (`buildable_values`), so every candidate is a valid spec; the
    foot's corner up to the coupler plus two; branch, side phase and build
    angle stay as they are."""
    buildable = buildable_values()
    fields: dict[str, list[int]] = {}
    for field, name in PARAM_OF.items():
        if field == "branch":
            continue
        if field == "foot_along":
            lo, hi = -1, FIELD_RANGES["coupler_span"][1] + FOOT_ALONG_PAST_COUPLER
        else:
            lo, hi = FIELD_RANGES[field]
        fields[name] = [v for v in buildable[field] if lo <= v <= hi]
    along, coupler = PARAM_OF["foot_along"], PARAM_OF["coupler_span"]
    return SearchSpace(
        fields=fields,
        start={name: int(p[name]) for name in fields},
        allowed=lambda c: c[along] <= c[coupler] + FOOT_ALONG_PAST_COUPLER,
    )


def _int(name: str, default: int, lo: int, hi: int, what: str) -> ParamSpec:
    return ParamSpec(name=name, type="int", description=what, default=default, min=lo, max=hi)


def leg_sheet(p: dict[str, Any]) -> LegSheet:
    """The printed leg sheet: the front leg, the side frame's holes around
    it in the front leg frame, and one leg's parts."""
    t = template_of(p)
    check_frame(t)
    ties = {x for x, _ in FRAME_TIES}
    holes = [SheetHole(x=CRANKSHAFT[0], y=CRANKSHAFT[1], use="crankshaft"),
             SheetHole(x=TRANSFER[0], y=TRANSFER[1], use="transfer axle")]
    for x in HORIZONTAL_HOLES_X:
        use = ("rocker pivot" if x == t.pivot_dx else "frame axle" if x in FRAME_AXLES_X
               else "frame tie" if x in ties else "free")
        holes.append(SheetHole(x=x, y=PIVOT_ROW_Y, use=use))
    return LegSheet(template=t, holes=holes, parts=one_leg_parts(t))


WALKER4 = Module(
    info=ModuleInfo(
        id=MODULE_ID,
        summary="Four-legged walker: two Chebyshev lambda legs per side on one crankshaft, each side "
        "driven by a large motor through 24T and 40T gears. Root module.",
        params=[
            _int("crank_span_studs", 2, 2, 2, "Crank length, studs (the kit's thin 1x3 liftarm makes 2)."),
            _int("rocker_pivot_dx_studs", 4, -4, 4, "Rocker pivot ahead of the crankshaft, studs: a hole on the "
                 "side frame's horizontal beam that its axles and ties leave free (4 or -4)."),
            _int("rocker_pivot_dy_studs", 8, 8, 8, "Rocker pivot above the crankshaft, studs: the side frame's "
                 "horizontal beam row."),
            _int("rocker_span_studs", 10, 4, 14, "Rocker length, pivot to coupler, studs."),
            _int("coupler_span_studs", 4, 2, 12, "Coupler length, crank pin to rocker pin, studs."),
            _int("foot_along_studs", 5, 1, 12, "Foot arm's corner along the coupler from the crank pin, studs."),
            _int("foot_across_studs", 3, 3, 4, "Foot arm's reach away from the rocker pivot, studs."),
            ParamSpec(name="branch", type="enum", description="Which of the two ways the coupler and rocker close.",
                      default=-1, choices=[1, -1]),
            ParamSpec(name="side_phase_deg", type="float", description="Right crank behind the left, degrees.",
                      default=180.0, min=0.0, max=360.0),
            ParamSpec(name="build_angle_deg", type="float",
                      description="Left crank angle the model is built at, degrees.", default=0.0, min=0.0, max=360.0),
        ],
        mounts_on=None,
        provides_sockets=["front:beam_face"],
    ),
    resolve=resolve,
    tags=["drive", "root", "legs"],
    place=place,
    mechanism=mechanism,
    planar=planar,
    search_space=search_space,
    leg_sheet=leg_sheet,
)
