"""Shared fixtures. `test_table` points the geometry code at the synthetic
table in tests/fixtures/test_table.json (hand-computed, half-LDU)."""

from __future__ import annotations

from pathlib import Path

import pytest

from botspawn.geometry import table as table_mod

FIXTURES = Path(__file__).parent / "fixtures"
TEST_TABLE = FIXTURES / "test_table.json"


@pytest.fixture(scope="session")
def _walker_table_path(tmp_path_factory) -> Path:
    from tests.hand_parts import HAND_PARTS

    t = table_mod.load_table(table_mod.DEFAULT_TABLE)
    merged = t.model_copy(update={"parts": {**t.parts, **{k: v for k, v in HAND_PARTS.items() if k not in t.parts}}})
    path = tmp_path_factory.mktemp("walker") / "table.json"
    path.write_text(merged.model_dump_json())
    return path


@pytest.fixture
def walker_table(_walker_table_path):
    """The committed table plus hand records for the walker's parts that are
    not collected yet (tests/hand_parts.py); collected records win."""
    table_mod.use_table(_walker_table_path)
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
