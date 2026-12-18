"""Shared fixtures. `test_table` points the geometry code at the synthetic
table in tests/fixtures/test_table.json (hand-computed, half-LDU)."""

from __future__ import annotations

from pathlib import Path

import pytest

from botspawn.geometry import table as table_mod

FIXTURES = Path(__file__).parent / "fixtures"
TEST_TABLE = FIXTURES / "test_table.json"


# The walker's parts that the stage-2 collect added (data/geometry/lock.json).
WALKER_PARTS = ("32123b", "32140", "3648b", "3649", "3706", "3737", "3749", "44294", "55013", "60484", "6632")


@pytest.fixture
def walker_table():
    """The committed table, which holds the walker's collected parts."""
    table_mod.use_table(None)
    try:
        yield table_mod.load_table()
    finally:
        table_mod.use_table(None)


@pytest.fixture(scope="session")
def _uncollected_table_path(tmp_path_factory) -> Path:
    t = table_mod.load_table(table_mod.DEFAULT_TABLE)
    kept = t.model_copy(update={"parts": {k: v for k, v in t.parts.items() if k not in WALKER_PARTS}})
    path = tmp_path_factory.mktemp("uncollected") / "table.json"
    path.write_text(kept.model_dump_json())
    return path


@pytest.fixture
def uncollected_table(_uncollected_table_path):
    """The committed table without the walker's parts, as before the collect:
    the walker is not placed and the checks that need its parts say why."""
    table_mod.use_table(_uncollected_table_path)
    try:
        yield table_mod.load_table()
    finally:
        table_mod.use_table(None)


@pytest.fixture
def test_table():
    table_mod.use_table(TEST_TABLE)
    try:
        yield table_mod.load_table()
    finally:
        table_mod.use_table(None)


def _ldraw_library_skip_reason() -> str | None:
    import importlib.util

    if importlib.util.find_spec("ldraw") is None:  # pyldraw3's package
        return "pyldraw3 is not installed (uv sync --extra geometry)"
    if not (Path(__file__).resolve().parents[1] / "data" / "ldraw" / "MANIFEST.json").exists():
        return "data/ldraw has not been collected yet (scripts/extract_geometry.py collect)"
    return None


def _missing_parts(ids: tuple[str, ...]) -> list[str]:
    parts = table_mod.load_table(table_mod.DEFAULT_TABLE).parts
    return sorted(set(ids) - set(parts))


def pytest_collection_modifyitems(config, items):
    reason = _ldraw_library_skip_reason()
    for item in items:
        if reason is not None and "ldraw_library" in item.keywords:
            item.add_marker(pytest.mark.skip(reason=reason))
        for mark in item.iter_markers("needs_parts"):
            missing = _missing_parts(mark.args)
            if missing:
                why = f"parts not in the geometry table yet: {', '.join(missing)} (run the collect)"
                item.add_marker(pytest.mark.skip(reason=why))
                item.warn(pytest.PytestWarning(f"{item.nodeid}: skipped, {why}"))
