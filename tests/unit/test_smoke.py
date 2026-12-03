"""Smoke test: every top-level package imports cleanly (Milestone M0)."""

import importlib

import pytest

PACKAGES = ["core", "sim", "db", "server", "server.routes"]


@pytest.mark.parametrize("name", PACKAGES)
def test_package_imports(name: str) -> None:
    """Each package can be imported and has a docstring explaining its purpose."""
    module = importlib.import_module(name)
    assert module.__doc__
