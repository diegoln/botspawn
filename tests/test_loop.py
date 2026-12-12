from pathlib import Path

from botspawn.codegen.pybricks import generate
from botspawn.loop import Lessons, Trace, render_prompt, run_design_loop
from botspawn.proposers import ScriptedProposer
from botspawn.spec import ModuleInstance, Port, RobotSpec


def bad_then_good():
    bad = RobotSpec(
        name="r",
        task="follow a line",
        modules=[
            ModuleInstance(
                id="drive",
                module="drivebase.2wd",
                ports={"left_motor": Port.B, "right_motor": Port.B},
            ),
            ModuleInstance(id="eye", module="sensor.color_down", ports={"color": Port.S3}),
        ],
    )
    good = bad.model_copy(deep=True)
    good.modules[0].ports["right_motor"] = Port.C
    good.modules[1].attach_to = "drive.front"
    return bad, good


def test_loop_converges_and_feeds_errors_back(tmp_path: Path):
    bad, good = bad_then_good()
    proposer = ScriptedProposer([bad, good])
    trace = Trace(tmp_path / "trace.jsonl")
    result = run_design_loop("follow a line", proposer, trace=trace, max_iters=4)

    assert result.ok and result.iterations == 2
    # second call saw the first attempt's errors
    second_ctx = proposer.contexts[1]
    assert second_ctx.previous_spec is not None
    assert {e.code for e in second_ctx.previous_errors} == {"PORT_CONFLICT", "ATTACH_MISSING"}
    # trace persisted both attempts
    assert len(Trace(tmp_path / "trace.jsonl").attempts) == 2


def test_loop_gives_up_after_max_iters():
    bad, _ = bad_then_good()
    result = run_design_loop("follow a line", ScriptedProposer([bad]), max_iters=3)
    assert not result.ok and result.iterations == 3


def test_invalid_json_becomes_error_not_crash():
    _, good = bad_then_good()
    result = run_design_loop("x", ScriptedProposer(["not json", good]), max_iters=2)
    assert result.ok
    assert result.history[0].errors[0].code == "SPEC_INVALID_JSON"


def test_lessons_surface_repeated_mistakes_in_next_prompt(tmp_path: Path):
    bad, good = bad_then_good()
    trace = Trace(tmp_path / "trace.jsonl")
    # two runs that make the same mistake
    for _ in range(2):
        run_design_loop("follow a line", ScriptedProposer([bad, good]), trace=trace)
    rules = Lessons(trace).rules()
    assert "[PORT_CONFLICT] Assign a free port." in rules
    assert any(r.startswith("[ATTACH_MISSING]") for r in rules)

    # a third run gets those lessons in its context
    proposer = ScriptedProposer([good])
    run_design_loop("follow a line", proposer, trace=trace, lessons=Lessons(trace))
    prompt = render_prompt(proposer.contexts[0])
    assert "LESSONS FROM PAST RUNS" in prompt and "[PORT_CONFLICT]" in prompt
    assert "/32" not in prompt and "gear_center_distance" not in prompt


def test_codegen_uses_design_geometry():
    _, good = bad_then_good()
    result = run_design_loop("follow a line", ScriptedProposer([good]))
    code = generate(result.resolved)
    assert "Motor(Port.B)" in code and "Motor(Port.C)" in code
    assert "ColorSensor(Port.S3)" in code
    assert "DRIVE_DRIVE_GEAR_RATIO = 1.0" in code
    assert "DriveBase(" in code


def _crowded_then_fixed():
    _, good = bad_then_good()
    crowded = good.model_copy(deep=True)
    for i, port in [(1, Port.S1), (2, Port.S2)]:
        crowded.modules.append(
            ModuleInstance(id=f"ir{i}", module="sensor.ir_front", attach_to="drive.top",
                           ports={"distance": port})
        )
    fixed = crowded.model_copy(deep=True)
    del fixed.modules[3]  # the kit has one IR sensor
    return crowded, fixed


def test_socket_crowded_reaches_the_proposer_and_lessons(tmp_path: Path):
    crowded, fixed = _crowded_then_fixed()
    trace = Trace(tmp_path / "trace.jsonl")
    for _ in range(2):
        proposer = ScriptedProposer([crowded, fixed])
        result = run_design_loop("follow a line", proposer, trace=trace)
        assert result.ok and result.iterations == 2
        assert "SOCKET_CROWDED" in {e.code for e in proposer.contexts[1].previous_errors}
    assert any(r.startswith("[SOCKET_CROWDED]") for r in Lessons(trace).rules())


def test_module_author_error_stops_the_loop_and_teaches_nothing(tmp_path: Path, monkeypatch):
    from botspawn.modules import library
    from botspawn.modules.base import GearPair, Module, ModuleInfo, ResolvedModule

    def resolve(p):
        return ResolvedModule(
            module_id="test.gears", parts={}, mounts_on="beam_face",
            gear_pairs=[GearPair(driver_ldraw=library.G12, driven_ldraw=library.G36,
                                 center_distance_studs=1.5)],
        )

    monkeypatch.setitem(library.LIBRARY, "test.gears", Module(
        info=ModuleInfo(id="test.gears", summary="t", params=[], mounts_on="beam_face"),
        resolve=resolve,
    ))
    _, good = bad_then_good()
    buggy = good.model_copy(deep=True)
    buggy.modules.append(ModuleInstance(id="g", module="test.gears", attach_to="drive.top"))
    trace = Trace(tmp_path / "trace.jsonl")
    for _ in range(3):
        result = run_design_loop("x", ScriptedProposer([buggy, good]), trace=trace, max_iters=4)
        assert not result.ok and result.iterations == 1
        assert result.stopped_reason == "module_fault"
    assert Lessons(trace).rules() == []


def test_warnings_never_reach_the_proposer():
    bad, good = bad_then_good()
    bad.modules[1].ports["nonsense"] = Port.S4  # PORT_UNKNOWN_ROLE, a warning
    proposer = ScriptedProposer([bad, good])
    run_design_loop("follow a line", proposer, max_iters=2)
    prev = proposer.contexts[1].previous_errors
    assert prev and all(e.severity == "error" for e in prev)


def test_attempts_record_rules_version_and_checks(tmp_path: Path):
    from botspawn.loop import RULES_VERSION

    _, good = bad_then_good()
    trace = Trace(tmp_path / "trace.jsonl")
    run_design_loop("follow a line", ScriptedProposer([good]), trace=trace)
    [a] = Trace(tmp_path / "trace.jsonl").attempts
    assert a.rules_version == RULES_VERSION
    assert {c.name for c in a.checks_run} >= {"check_ports", "check_attachments"}


def test_broken_trace_line_is_skipped_and_counted(tmp_path: Path, capsys):
    _, good = bad_then_good()
    path = tmp_path / "trace.jsonl"
    run_design_loop("follow a line", ScriptedProposer([good]), trace=Trace(path))
    with path.open("a") as f:
        f.write('{"run_id": "half a line"\n')
    trace = Trace(path)
    assert len(trace.attempts) == 1 and trace.skipped_lines == 1
    assert "skipped 1 line" in capsys.readouterr().err
