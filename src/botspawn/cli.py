"""botspawn — command line entry point.

    botspawn design "follow a black line and stop at a red marker" --out out/
    botspawn validate spec.json [--out DIR]
    botspawn library
    botspawn lessons
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from botspawn.codegen.pybricks import generate
from botspawn.loop import Lessons, Trace, run_design_loop
from botspawn.modules.library import describe_library
from botspawn.spec import RobotSpec
from botspawn.validators.base import validate

TRACE_PATH = Path(".botspawn/trace.jsonl")


def _print_errors(errors) -> None:
    for e in errors:
        print("  " + str(e))


def cmd_library(_: argparse.Namespace) -> int:
    print(describe_library())
    return 0


def _geometry_header(spec_name: str) -> dict[str, str]:
    from botspawn.geometry.table import DEFAULT_TABLE, geometry_fingerprint

    lock_path = DEFAULT_TABLE.parent / "lock.json"
    lock = json.loads(lock_path.read_text()) if lock_path.exists() else {}
    try:
        fingerprint = geometry_fingerprint()
    except FileNotFoundError:
        fingerprint = "none"
    return {
        "spec": spec_name,
        "geometry": fingerprint,
        "ldraw": (lock.get("ldraw") or {}).get("release") or "unpinned",
        "shadow": (lock.get("shadow") or {}).get("commit") or "unpinned",
        "pyldraw3": lock.get("pyldraw3") or "unpinned",
    }


def write_outputs(rs, out: Path) -> list[str]:
    """model.mpd, bom.json and findings.json for a validated spec."""
    from botspawn.geometry.mpd import write_mpd
    from botspawn.geometry.types import Assembly

    out.mkdir(parents=True, exist_ok=True)
    asm = rs.assembly if rs.assembly is not None else Assembly()
    (out / "model.mpd").write_text(write_mpd(asm, _geometry_header(rs.spec.name)))
    (out / "bom.json").write_text(
        json.dumps({"schema_version": 1, "parts": rs.total_parts()}, indent=2, sort_keys=True) + "\n"
    )
    from botspawn.core.findings import findings_schema_version

    findings = {
        "schema_version": findings_schema_version(rs.errors, rs.checks_run),
        "findings": [e.model_dump(mode="json") for e in rs.errors],
        "checks_run": [c.model_dump(mode="json") for c in rs.checks_run],
    }
    (out / "findings.json").write_text(json.dumps(findings, indent=2) + "\n")
    return ["model.mpd", "bom.json", "findings.json"]


def cmd_validate(a: argparse.Namespace) -> int:
    spec = RobotSpec.model_validate_json(Path(a.spec).read_text())
    rs = validate(spec)
    _print_errors(rs.errors)
    print("checks: " + ", ".join(f"{c.name} {c.status}" for c in rs.checks_run))
    hard = [e for e in rs.errors if e.severity == "error"]
    if a.out:
        files = write_outputs(rs, Path(a.out))
        print(f"wrote {', '.join(files)} to {a.out}")
    print("OK" if not hard else f"{len(hard)} error(s)")
    return 0 if not hard else 1


def cmd_lessons(_: argparse.Namespace) -> int:
    trace = Trace(TRACE_PATH)
    rules = Lessons(trace).rules()
    print(f"{len(trace.attempts)} attempts in trace; {len(rules)} lessons:")
    for r in rules:
        print("  - " + r)
    return 0


def cmd_design(a: argparse.Namespace) -> int:
    from botspawn.proposers import ClaudeProposer

    trace = Trace(TRACE_PATH)
    proposer = ClaudeProposer(model=a.model)
    result = run_design_loop(a.task, proposer, kit=a.kit, max_iters=a.iters, trace=trace)
    for att in result.history:
        hard = [e for e in att.errors if e.severity == "error"]
        print(f"iteration {att.iteration}: {'ok' if att.ok else f'{len(hard)} error(s)'}")
        _print_errors(att.errors)
    if not result.ok or result.spec is None or result.resolved is None:
        print("no valid design", file=sys.stderr)
        return 1
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "spec.json").write_text(json.dumps(result.spec.model_dump(mode="json"), indent=2))
    (out / "main.py").write_text(generate(result.resolved))
    bom = result.resolved.total_parts()
    (out / "bom.json").write_text(json.dumps(bom, indent=2, sort_keys=True))
    print(f"wrote {out}/spec.json, main.py, bom.json after {result.iterations} iteration(s)")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="botspawn")
    sub = p.add_subparsers(required=True)

    s = sub.add_parser("library", help="print the module library")
    s.set_defaults(fn=cmd_library)

    s = sub.add_parser("validate", help="validate a spec.json")
    s.add_argument("spec")
    s.add_argument("--out", default=None, help="write model.mpd, bom.json and findings.json here")
    s.set_defaults(fn=cmd_validate)

    s = sub.add_parser("lessons", help="show lessons distilled from the trace")
    s.set_defaults(fn=cmd_lessons)

    s = sub.add_parser("design", help="run the design loop with Claude")
    s.add_argument("task")
    s.add_argument("--kit", default="45544-45560")
    s.add_argument("--iters", type=int, default=6)
    s.add_argument("--model", default=None)
    s.add_argument("--out", default="out")
    s.set_defaults(fn=cmd_design)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
