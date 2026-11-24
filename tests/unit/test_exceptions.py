"""Tests for core/exceptions.py."""

import pytest

from core import exceptions


@pytest.mark.parametrize(
    "name",
    [
        "NoUnitAvailableError",
        "InvalidIncidentError",
        "UnitAlreadyAssignedError",
        "RouteNotFoundError",
        "InvalidStateTransitionError",
        "AuthorizationError",
    ],
)
def test_every_domain_error_can_be_caught_as_dispatch_error(name: str) -> None:
    error_class = getattr(exceptions, name)
    with pytest.raises(exceptions.DispatchError, match="what went wrong"):
        raise error_class("what went wrong")


def test_dispatch_error_does_not_hide_programming_errors() -> None:
    """Catching DispatchError must not swallow bugs such as ValueError."""
    assert not issubclass(ValueError, exceptions.DispatchError)
    assert exceptions.DispatchError.__bases__ == (Exception,)
