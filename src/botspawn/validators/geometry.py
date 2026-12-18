"""Place the whole robot and run the geometry checks
(docs/design/01-geometry.md, "Attaching a module to a socket" and "Checks").

`assemble(rs)` puts every placed module in the robot frame; `check_geometry`
is the validator, registered last in DEFAULT_VALIDATORS.
"""

from __future__ import annotations

from botspawn.core.findings import Location, ValidationError
from botspawn.geometry.checks import assembly_checks
from botspawn.geometry.pose import IDENTITY, Pose, Rx, Rz
from botspawn.geometry.table import GeometryTable, load_table
from botspawn.geometry.types import (
    Assembly,
    Contact,
    GearMesh,
    InstancePlacement,
    Joint,
    JointKind,
    PlacedPart,
    SubModel,
)
from botspawn.validators.base import Checked, ResolvedSpec, SkipCheck

# A spec that does not resolve or attach has no geometry worth checking.
_SKIP_CODES = {"UNKNOWN_MODULE", "BAD_PARAMS", "DUPLICATE_INSTANCE_ID", "DESIGN_CHECK_FAILED"}
_SKIP_PREFIXES = ("ROOT_", "ATTACH_")


def attach_pose(parent: Pose, socket: Pose, turn_deg: int, mount: Pose) -> Pose:
    """P_B = P_A ∘ S ∘ Rz(turn) ∘ Rx(180°) ∘ inverse(M)."""
    return parent @ socket @ Rz(turn_deg) @ Rx(180) @ mount.inverse()


def _prefixed(inst: str, sub: SubModel) -> tuple[list[PlacedPart], list[Joint], list[GearMesh], list[Contact]]:
    def p(pid: str) -> str:
        return f"{inst}/{pid}"

    parts = [part.model_copy(update={"id": p(part.id)}) for part in sub.parts]
    joints = [
        j.model_copy(update={"a": p(j.a), "b": p(j.b), "via": p(j.via) if j.via else None})
        for j in sub.joints
    ]
    gears = [g.model_copy(update={"a": p(g.a), "b": p(g.b)}) for g in sub.gear_meshes]
    contacts = [c.model_copy(update={"a": p(c.a), "b": p(c.b)}) for c in sub.allowed_contacts]
    return parts, joints, gears, contacts


def _mount_joint_kind(table: GeometryTable | None, mount_part: PlacedPart, mount_n: int, sock_part: PlacedPart, sock_n: int) -> JointKind:
    if table is None or mount_part.ldraw_id not in table or sock_part.ldraw_id not in table:
        return "pin"
    try:
        male = table.parts[mount_part.ldraw_id].connector(mount_n).kind
        hole = table.parts[sock_part.ldraw_id].connector(sock_n).kind
    except IndexError:
        return "pin"
    if male == "axle":
        return "axle" if hole == "axle_hole" else "turn"
    if male == "ball":
        return "ball"
    return "pin"


def _assemble(rs: ResolvedSpec, table: GeometryTable | None = None) -> tuple[Assembly, list[ValidationError]]:
    asm = Assembly()
    errors: list[ValidationError] = []
    order = {inst.id: i for i, inst in enumerate(rs.spec.modules)}
    pending = [inst for inst in rs.spec.modules if inst.id in rs.resolved]
    poses: dict[str, Pose] = {}
    parents_unplaced: dict[str, str] = {}  # instance -> the unplaced ancestor

    # Place instances whose parent is settled, until nothing changes, so the
    # spec may list modules in any order.
    progress = True
    while pending and progress:
        progress = False
        for inst in list(pending):
            r = rs.resolved[inst.id]
            if r.mounts_on is None:
                parent = socket_name = None
            else:
                parent, _, socket_name = (inst.attach_to or "").partition(".")
                if parent not in poses and parent not in asm.unplaced:
                    continue  # parent not settled yet
            pending.remove(inst)
            progress = True
            if r.placed is None or (parent is not None and parent not in poses):
                asm.unplaced.append(inst.id)
                if parent is not None and parent not in poses:
                    parents_unplaced[inst.id] = parent
                continue
            if parent is None:
                pose = IDENTITY
            else:
                psub = rs.resolved[parent].placed
                sframe = next(s for s in psub.sockets if s.name == socket_name)
                mount = r.placed.mount
                pose = attach_pose(poses[parent], sframe.pose, sframe.turn_deg, mount.pose)
                # One joint per mount hole: the mount's pin held in the socket's hole.
                if len(mount.holes) > len(sframe.holes):
                    errors.append(
                        ValidationError(
                            code="GEOM_CONNECTION_MISSING",
                            message=(
                                f"{inst.id} mounts with {len(mount.holes)} holes but socket "
                                f"{inst.attach_to} has {len(sframe.holes)}"
                            ),
                            module=inst.id,
                            hint=f"Module bug in {inst.module}: fix place().",
                            route="module_author",
                            location=Location(instances=[parent, inst.id]),
                        )
                    )
                for mh, sh in zip(mount.holes, sframe.holes):
                    mp, sp = r.placed.part(mh.part), psub.part(sh.part)
                    asm.joints.append(
                        Joint(
                            a=f"{inst.id}/{mh.part}",
                            a_hole=mh.number,
                            b=f"{parent}/{sh.part}",
                            b_hole=sh.number,
                            via=None,
                            kind=_mount_joint_kind(table, mp, mh.number, sp, sh.number),
                        )
                    )
            poses[inst.id] = pose
            asm.instances[inst.id] = InstancePlacement(
                module_type=inst.module,
                pose=pose,
                parent=parent,
                socket=socket_name,
                order=order[inst.id],
            )
            parts, joints, gears, contacts = _prefixed(inst.id, r.placed)
            asm.parts.extend(p.model_copy(update={"pose": pose @ p.pose}) for p in parts)
            asm.joints.extend(joints)
            asm.gear_meshes.extend(gears)
            asm.contacts.extend(contacts)
    # Whatever is left never found its parent (a loop of attachments).
    for inst in pending:
        asm.unplaced.append(inst.id)
        parents_unplaced[inst.id] = (inst.attach_to or "").partition(".")[0]

    for inst_id in asm.unplaced:
        inst = next(i for i in rs.spec.modules if i.id == inst_id)
        if inst_id in parents_unplaced:
            parent = parents_unplaced[inst_id]
            parent_type = next((i.module for i in rs.spec.modules if i.id == parent), parent)
            msg = f"{inst_id} is not geometry-checked because {parent} is not placed"
            hint = f"Module bug in {parent_type}: fix place()."
            if parent in rs.resolved and rs.resolved[parent].not_placed:
                errors.append(
                    ValidationError(
                        code="GEOM_NOT_PLACED",
                        message=msg,
                        module=inst_id,
                        hint=f"Placing {parent} first: {rs.resolved[parent].not_placed}.",
                        severity="warning",
                        route="report",
                        location=Location(instances=[inst_id]),
                    )
                )
                continue
        elif rs.resolved[inst_id].not_placed:
            r = rs.resolved[inst_id]
            msg = f"{inst_id} is not geometry-checked: {r.not_placed}"
            if r.missing_parts:
                hint = "Collect the parts (scripts/extract_geometry.py collect)."
            else:
                hint = "See the simulator's findings for this module."
            errors.append(
                ValidationError(
                    code="GEOM_NOT_PLACED",
                    message=msg,
                    module=inst_id,
                    hint=hint,
                    severity="warning",
                    route="report",
                    location=Location(instances=[inst_id]),
                )
            )
            continue
        else:
            msg = f"{inst_id} ({inst.module}) has no place(); its parts are not geometry-checked"
            hint = f"Module bug in {inst.module}: fix place()."
        errors.append(
            ValidationError(
                code="GEOM_NOT_PLACED",
                message=msg,
                module=inst_id,
                hint=hint,
                severity="warning",
                route="module_author",
                location=Location(instances=[inst_id]),
            )
        )
    return asm, errors


def assemble(rs: ResolvedSpec, table: GeometryTable | None = None) -> Assembly:
    """Every placed instance in the robot frame, with ids prefixed by instance."""
    return _assemble(rs, table)[0]


def _should_skip(rs: ResolvedSpec) -> bool:
    return any(e.code in _SKIP_CODES or e.code.startswith(_SKIP_PREFIXES) for e in rs.errors)


def check_geometry(rs: ResolvedSpec) -> Checked:
    """Assemble the robot and run the assembly checks; a warning per
    unplaced instance. Lists the stance step as skipped for a robot
    without wheels."""
    if _should_skip(rs):
        raise SkipCheck("the spec does not resolve or attach")
    any_placed = any(r.placed is not None for r in rs.resolved.values())
    table = load_table() if any_placed else None
    asm, errors = _assemble(rs, table)
    rs.assembly = asm
    found, sub = assembly_checks(asm, table) if table is not None and asm.parts else ([], [])
    return Checked(findings=found + errors, sub=sub)


__all__ = ["assemble", "attach_pose", "check_geometry"]
