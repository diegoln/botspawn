"""Units and tolerances (docs/design/01-geometry.md, "Units, frame and poses").

Inside geometry/, lengths are LDraw units (LDU): 1 stud = 20 LDU = 8 mm.
Positions are stored as integers in half-LDU, because extracted connector
positions are rounded to 0.5 LDU.
"""

from __future__ import annotations

LDU_PER_STUD = 20
HALF_LDU_PER_LDU = 2
MM_PER_STUD = 8
MM_PER_LDU = MM_PER_STUD / LDU_PER_STUD  # 0.4
GRID_LDU = 10  # half a stud: socket and mount origins sit on this grid
POSE_TOLERANCE_LDU = 0.5
COLLISION_TOLERANCE_LDU = 2
GEAR_MESH_TOLERANCE_LDU = 0.5
MAX_TILT_DEG = 3.0  # a robot on wheels + caster may lean this much, no more


def gear_center_distance_ldu(t1: int, t2: int) -> float:
    """Centre distance of two meshing Technic gears: (t1 + t2) x 1.25 LDU.

    A Technic gear has 8 teeth per stud of pitch diameter, so its pitch
    radius is teeth / 16 studs and two meshing gears sit (t1 + t2) / 16
    studs apart. 12 and 36 teeth: 60 LDU = 3 studs.
    """
    return (t1 + t2) * LDU_PER_STUD / 16


def gear_center_distance_studs(t1: int, t2: int) -> float:
    """(t1 + t2) / 16 studs; see gear_center_distance_ldu."""
    return gear_center_distance_ldu(t1, t2) / LDU_PER_STUD


def gear_pitch_radius_studs(teeth: int) -> float:
    """teeth / 16 studs: 8 teeth -> 0.5 stud, 24 teeth -> 1.5 studs."""
    return gear_center_distance_studs(teeth, 0)


def ldu_to_half(ldu: float) -> int:
    """LDU to integer half-LDU, rounding to the nearest half LDU."""
    return round(ldu * HALF_LDU_PER_LDU)


def half_to_ldu(half: int) -> float:
    return half / HALF_LDU_PER_LDU


def ldu_to_mm(ldu: float) -> float:
    return ldu * MM_PER_LDU


def studs_to_ldu(studs: float) -> float:
    return studs * LDU_PER_STUD
