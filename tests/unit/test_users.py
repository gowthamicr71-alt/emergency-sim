"""Tests for core/users.py: roles and permissions."""

from typing import Any

import pytest

from core.exceptions import AuthorizationError
from core.users import Admin, Dispatcher, Permission, Role, User

EVERYDAY = [
    Permission.REPORT_INCIDENT,
    Permission.VIEW_INCIDENTS,
    Permission.VIEW_UNITS,
    Permission.MANUAL_DISPATCH,
    Permission.VIEW_KPIS,
]
ADMIN_ONLY = [
    Permission.CHANGE_DISPATCH_RULES,
    Permission.CONTROL_SIMULATION,
    Permission.CONTROL_ROADS,
]


def test_user_is_abstract() -> None:
    abstract_class: Any = User
    with pytest.raises(TypeError, match="abstract"):
        abstract_class(user_id=1, username="asha")


def test_each_class_reports_its_own_role() -> None:
    users: list[User] = [Dispatcher(user_id=1, username="asha"), Admin(user_id=2, username="ravi")]
    assert [user.role for user in users] == [Role.DISPATCHER, Role.ADMIN]


def test_every_permission_is_covered_by_these_tests() -> None:
    """Adding a permission without deciding who gets it fails here."""
    assert set(Permission) == set(EVERYDAY + ADMIN_ONLY)


@pytest.mark.parametrize("permission", EVERYDAY)
def test_both_roles_have_everyday_permissions(permission: Permission) -> None:
    Dispatcher(user_id=1, username="asha").require(permission)
    Admin(user_id=2, username="ravi").require(permission)


@pytest.mark.parametrize("permission", ADMIN_ONLY)
def test_only_admin_has_control_permissions(permission: Permission) -> None:
    dispatcher = Dispatcher(user_id=1, username="asha")
    assert not dispatcher.has_permission(permission)
    with pytest.raises(AuthorizationError):
        dispatcher.require(permission)
    Admin(user_id=2, username="ravi").require(permission)
