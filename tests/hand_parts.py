"""Hand-entered geometry records for the walker's parts that are not
collected yet (source "test"), in the step-1 beam convention: a beam lies
along its own z with its holes along its own y, a pin or axle runs along
its own x. Outlines are boxes from the parts' nominal Technic sizes. The
collect run of stage 2 replaces them with real records; until then the
`walker_table` fixture (conftest.py) adds them to the committed table.
"""

from __future__ import annotations

from botspawn.geometry.types import Box, Connector, GearInfo, PartGeometry

H = 2  # half-LDU per LDU

# --------------------------------------------------------------------------
# Hand-entered records (half-LDU)
# --------------------------------------------------------------------------
_Y, _X = (0, 1, 0), (1, 0, 0)


def _hole(kind: str, z: int, x: int = 0, length: int = 40) -> Connector:
    return Connector(kind=kind, pos=(x, 0, z), z=_Y, x=_X, length=length, source="test")


def _male(kind: str, start: int, length: int) -> Connector:
    return Connector(kind=kind, pos=(start, 0, 0), z=_X, x=_Y, length=length, source="test")


def _box(lo, hi) -> Box:
    return Box(min=lo, max=hi)


HAND_PARTS: dict[str, PartGeometry] = {
    # Thin liftarm 1x3, axle holes at both ends, 10 LDU thick.
    "6632": PartGeometry(
        ldraw_id="6632",
        connectors=[_hole("pin_hole", 0, length=20), _hole("axle_hole", -40, length=20),
                    _hole("axle_hole", 40, length=20)],
        boxes=[_box((-18, -10, -58), (18, 10, 58))],
    ),
    # L-beam 2x4 thick: corner at the origin, long arm along +z (4 holes),
    # short arm along +x (the corner and one more hole).
    "32140": PartGeometry(
        ldraw_id="32140",
        connectors=[_hole("pin_hole", z) for z in (0, 40, 80, 120)] + [_hole("pin_hole", 0, x=40)],
        boxes=[_box((-18, -20, -18), (18, 20, 138)), _box((18, -20, -18), (58, 20, 18))],
    ),
    # Axle-pin: pin end along +x, axle end along -x, each one stud.
    "3749": PartGeometry(
        ldraw_id="3749",
        connectors=[_male("pin", 0, 40), _male("axle", -40, 40)],
        boxes=[_box((-40, -16, -16), (40, 16, 16))],
    ),
    # T-beam 3x3: bar along z, stem along +x.
    "60484": PartGeometry(
        ldraw_id="60484",
        connectors=[_hole("pin_hole", z) for z in (-40, 0, 40)]
        + [_hole("pin_hole", 0, x=40), _hole("pin_hole", 0, x=80)],
        boxes=[_box((-18, -20, -58), (18, 20, 58)), _box((18, -20, -18), (98, 20, 18))],
    ),
    # Axle 7L.
    "44294": PartGeometry(
        ldraw_id="44294", connectors=[_male("axle", -140, 280)],
        boxes=[_box((-139, -12, -12), (139, 12, 12))],
    ),
    # Axle 8L with stop at the -x end (the stop is 6 LDU thick).
    "55013": PartGeometry(
        ldraw_id="55013", connectors=[_male("axle", -148, 308)],
        boxes=[_box((-147, -12, -12), (159, 12, 12)), _box((-160, -18, -18), (-148, 18, 18))],
    ),
    # Axle 6L.
    "3706": PartGeometry(
        ldraw_id="3706", connectors=[_male("axle", -120, 240)],
        boxes=[_box((-119, -12, -12), (119, 12, 12))],
    ),
    # Axle 10L.
    "3737": PartGeometry(
        ldraw_id="3737", connectors=[_male("axle", -200, 400)],
        boxes=[_box((-199, -12, -12), (199, 12, 12))],
    ),
    # Half bush: axle hole along z, 10 LDU long.
    "32123b": PartGeometry(
        ldraw_id="32123b",
        connectors=[Connector(kind="axle_hole", pos=(0, 0, 0), z=(0, 0, 1), x=_X, length=20, source="test")],
        boxes=[_box((-16, -16, -10), (16, 16, 10))],
    ),
    # Gears: axle hole along z, 8 LDU thick, boxes to the tooth tips.
    "3649": PartGeometry(
        ldraw_id="3649",
        connectors=[Connector(kind="axle_hole", pos=(0, 0, 0), z=(0, 0, 1), x=_X, length=16, source="test")],
        boxes=[_box((-105, -105, -8), (105, 105, 8))],
        gear=GearInfo(teeth=40, kind="spur", centre=(0, 0, 0), axis=(0, 0, 1)),
    ),
    "3648b": PartGeometry(
        ldraw_id="3648b",
        connectors=[Connector(kind="axle_hole", pos=(0, 0, 0), z=(0, 0, 1), x=_X, length=16, source="test")],
        boxes=[_box((-65, -65, -8), (65, 65, 8))],
        gear=GearInfo(teeth=24, kind="spur", centre=(0, 0, 0), axis=(0, 0, 1)),
    ),
}
