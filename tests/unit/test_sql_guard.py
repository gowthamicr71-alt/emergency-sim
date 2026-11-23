"""Tests for scripts/check_sql_formatting.py (the 'no formatted SQL' CI guard)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_sql_formatting.py"


def _load_guard() -> ModuleType:
    """Import the guard script as a module (scripts/ is not a package)."""
    spec = importlib.util.spec_from_file_location("check_sql_formatting", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


guard = _load_guard()


@pytest.mark.parametrize(
    "bad_line",
    [
        'q = f"SELECT * FROM incident WHERE id = {incident_id}"',
        'q = "DELETE FROM unit WHERE id = %s" % unit_id',
        'q = "UPDATE unit SET status = {}".format(status)',
    ],
)
def test_guard_flags_formatted_sql(tmp_path: Path, bad_line: str) -> None:
    """f-strings, %-formatting and .format() inside SQL are all reported."""
    source = tmp_path / "bad.py"
    source.write_text(bad_line + "\n", encoding="utf-8")
    assert guard.find_violations(source)


def test_guard_allows_bound_parameters(tmp_path: Path) -> None:
    """Bound parameters (``:name``) and ordinary f-strings are allowed."""
    source = tmp_path / "good.py"
    source.write_text(
        'q = text("SELECT * FROM incident WHERE id = :incident_id")\n'
        'msg = f"Dispatched unit {unit_id}"\n',
        encoding="utf-8",
    )
    assert guard.find_violations(source) == []


def test_project_has_no_formatted_sql() -> None:
    """The real code base passes the guard (same check CI runs)."""
    assert guard.main([]) == 0
