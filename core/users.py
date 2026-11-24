"""People who use the system and what each role may do.

Users hold no passwords: hashing and tokens belong to server/auth.py (M7).
Thread safety: users are never changed after creation.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum

from core.exceptions import AuthorizationError


class Role(Enum):
    """The two kinds of account."""

    DISPATCHER = "DISPATCHER"
    ADMIN = "ADMIN"


class Permission(Enum):
    """Everything a user can be allowed to do."""

    REPORT_INCIDENT = "REPORT_INCIDENT"
    VIEW_INCIDENTS = "VIEW_INCIDENTS"
    VIEW_UNITS = "VIEW_UNITS"
    MANUAL_DISPATCH = "MANUAL_DISPATCH"
    VIEW_KPIS = "VIEW_KPIS"
    CHANGE_DISPATCH_RULES = "CHANGE_DISPATCH_RULES"  # strategy and policy
    CONTROL_SIMULATION = "CONTROL_SIMULATION"  # start, pause, resume, stop
    CONTROL_ROADS = "CONTROL_ROADS"  # close, reopen, jam


class User(ABC):
    """Parent class of all users."""

    def __init__(self, user_id: int, username: str) -> None:
        """Create a user."""
        self.user_id = user_id
        self.username = username

    @property
    @abstractmethod
    def role(self) -> Role:
        """The role of this user."""

    @abstractmethod
    def permissions(self) -> frozenset[Permission]:
        """Return everything this user may do."""

    def has_permission(self, permission: Permission) -> bool:
        """Return True if this user may do ``permission``."""
        return permission in self.permissions()

    def require(self, permission: Permission) -> None:
        """Raise AuthorizationError if this user may not do ``permission``."""
        if not self.has_permission(permission):
            raise AuthorizationError(f"{self.role.value} may not {permission.value}")


class Dispatcher(User):
    """Reports incidents, watches units and can dispatch by hand."""

    @property
    def role(self) -> Role:
        """The dispatcher role."""
        return Role.DISPATCHER

    def permissions(self) -> frozenset[Permission]:
        """Return the everyday permissions, listed one by one.

        Listing them means a new permission is denied until someone adds it.
        """
        return frozenset(
            {
                Permission.REPORT_INCIDENT,
                Permission.VIEW_INCIDENTS,
                Permission.VIEW_UNITS,
                Permission.MANUAL_DISPATCH,
                Permission.VIEW_KPIS,
            }
        )


class Admin(User):
    """May do everything, including controlling the simulation."""

    @property
    def role(self) -> Role:
        """The admin role."""
        return Role.ADMIN

    def permissions(self) -> frozenset[Permission]:
        """Return every permission."""
        return frozenset(Permission)
