"""Write an Assembly as an LDraw multi-part file (docs/design/01-geometry.md,
"Files written"). Written only; never read back.

One `0 FILE <instance>.ldr` sub-model per placed instance, with its parts in
the instance's own frame; the main model places each sub-model at its
assembly pose. A `0 !BOTSPAWN ID <instance>/<part>` line comes before each part
line (viewers ignore it). Coordinates are written in LDU.

A part placed by a PlanarPose (a mechanism part, step 2) is written with its
float rotation matrix and position, each number rounded to 6 decimals; every
other part keeps step 1's integer matrices, so step-1 files do not change.
"""

from __future__ import annotations

from botspawn.geometry.pose import AnyFrame, FloatFrame, Pose
from botspawn.geometry.types import Assembly
from botspawn.geometry.units import HALF_LDU_PER_LDU

INHERIT = 16  # LDraw colour code for "use the parent's colour"
RUBBER_BLACK = 256

# Composite LDraw parts written as their pieces, at the pieces' own placement
# in the composite file. BrickLink Studio's bundled library predates 56145c02
# (added to LDraw in 2023-06) and silently drops it; the kit has the two
# pieces separately anyway. Each piece: (LDraw id, colour, its pose in the
# composite's frame).
SPLIT_ON_WRITE: dict[str, list[tuple[str, int, Pose]]] = {
    "56145c02": [("56145", INHERIT, Pose()), ("44309", RUBBER_BLACK, Pose())],
}


def _num(half: int) -> str:
    v = half / HALF_LDU_PER_LDU
    return str(int(v)) if v == int(v) else f"{v:g}"


def _float(v: float) -> str:
    s = f"{v:.6f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _type1(colour: int, pose: AnyFrame, ref: str) -> str:
    if not isinstance(pose, Pose):
        f = FloatFrame.of(pose)
        rot = " ".join(_float(f.rot[r][c]) for r in range(3) for c in range(3))
        pos = " ".join(_float(c / HALF_LDU_PER_LDU) for c in f.pos)
        return f"1 {colour} {pos} {rot} {ref}"
    m = pose.matrix
    rot = " ".join(str(m[r][c]) for r in range(3) for c in range(3))
    pos = " ".join(_num(c) for c in pose.pos)
    return f"1 {colour} {pos} {rot} {ref}"


def _file_name(instance: str) -> str:
    return instance.replace("/", "_") + ".ldr"


def _file_header(file_name: str) -> list[str]:
    # Studio's importer only resolves a sub-model reference when the sub-file
    # carries the standard `0 Name:` header; without it the reference falls
    # through to the parts library and the import hangs.
    return [f"0 Name: {file_name}", "0 Author: Botspawn"]


def write_mpd(assembly: Assembly, header: dict[str, str], name: str = "model") -> str:
    """The .mpd text. `header` becomes `0 !BOTSPAWN <KEY> <value>` lines."""
    lines = [f"0 FILE {name}.ldr", f"0 {name}", *_file_header(f"{name}.ldr"), "0 !BOTSPAWN SCHEMA 1"]
    lines += [f"0 !BOTSPAWN {k.upper()} {v}" for k, v in header.items()]
    for inst, placement in assembly.instances.items():
        lines.append(_type1(INHERIT, placement.pose, _file_name(inst)))
    lines.append("0 NOFILE")
    for inst, placement in assembly.instances.items():
        lines += [f"0 FILE {_file_name(inst)}", f"0 {inst} ({placement.module_type})"]
        lines += _file_header(_file_name(inst))
        to_local = placement.pose.inverse()
        for part in assembly.parts:
            if assembly.instance_of(part.id) != inst:
                continue
            lines.append(f"0 !BOTSPAWN ID {part.id}")
            local = to_local @ part.pose
            pieces = SPLIT_ON_WRITE.get(part.ldraw_id)
            if pieces is None:
                lines.append(_type1(part.colour, local, f"{part.ldraw_id}.dat"))
                continue
            for ldraw, colour, at in pieces:
                c = part.colour if colour == INHERIT else colour
                lines.append(_type1(c, local @ at, f"{ldraw}.dat"))
        lines.append("0 NOFILE")
    return "\n".join(lines) + "\n"
