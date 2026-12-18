# COPY of Ryan's db/models.py (Ryan's schema is the team's canonical schema, decided 2026-12-05).
# Do not edit here: change it in Ryan's repository and copy it again. Gowthami's changes: none.
"""The nine database tables, as SQLAlchemy ORM models.

Normalisation (3NF): every non-key column depends on the key, the whole key
and nothing but the key. For example the unit type name is stored once in
``unit_type``, not repeated on every unit, and a dispatch does not store the
run id because it follows from its incident.

Rules the database enforces itself:
* primary keys and foreign keys (ON DELETE RESTRICT: rows still in use cannot
  be deleted, so no row is ever left pointing at nothing)
* NOT NULL and CHECK constraints (ranges and allowed values)
* unique usernames, call signs and station names; one dispatch per incident

Times named ``*_at`` with type Double are simulation seconds since the start
of the run; times with a time zone are real wall-clock times.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Double,
    ForeignKey,
    Identity,
    Integer,
    MetaData,
    SmallInteger,
    String,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Fixed names for constraints, so migrations can refer to them reliably.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

LAT_OK = "lat BETWEEN -90 AND 90"
LON_OK = "lon BETWEEN -180 AND 180"


class Base(DeclarativeBase):
    """Parent of all models."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class AppUser(Base):
    """A person who logs in. Only an Argon2id hash of the password is stored."""

    __tablename__ = "app_user"
    __table_args__ = (
        CheckConstraint("char_length(username) BETWEEN 3 AND 50", name="username_length"),
        CheckConstraint("role IN ('DISPATCHER', 'ADMIN')", name="role_allowed"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Station(Base):
    """A hospital, fire station or police station."""

    __tablename__ = "station"
    __table_args__ = (
        CheckConstraint("kind IN ('HOSPITAL', 'FIRE', 'POLICE')", name="kind_allowed"),
        CheckConstraint(LAT_OK, name="lat_range"),
        CheckConstraint(LON_OK, name="lon_range"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    kind: Mapped[str] = mapped_column(String(20))
    node_id: Mapped[int] = mapped_column(BigInteger)  # OpenStreetMap ids exceed 32 bits
    lat: Mapped[float] = mapped_column(Double)
    lon: Mapped[float] = mapped_column(Double)


class UnitType(Base):
    """Reference data: the three kinds of unit (filled by the migration)."""

    __tablename__ = "unit_type"
    __table_args__ = (
        CheckConstraint("code IN ('AMBULANCE', 'FIRE_ENGINE', 'POLICE_CAR')", name="code_allowed"),
    )

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(50))


class Unit(Base):
    """One vehicle, its home station and its last known status and position."""

    __tablename__ = "unit"
    __table_args__ = (
        CheckConstraint(
            "status IN ('IDLE', 'EN_ROUTE', 'ON_SCENE', 'RETURNING')", name="status_allowed"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    call_sign: Mapped[str] = mapped_column(String(20), unique=True)
    unit_type_id: Mapped[int] = mapped_column(ForeignKey("unit_type.id", ondelete="RESTRICT"))
    station_id: Mapped[int] = mapped_column(ForeignKey("station.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(20), server_default="IDLE")
    current_node: Mapped[int] = mapped_column(BigInteger)


class IncidentType(Base):
    """Reference data: the four kinds of incident (filled by the migration)."""

    __tablename__ = "incident_type"
    __table_args__ = (
        CheckConstraint(
            "code IN ('MEDICAL', 'TRAFFIC_ACCIDENT', 'FIRE', 'CRIME')", name="code_allowed"
        ),
    )

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(50))


class SimRun(Base):
    """One simulation run and the settings it used (for later comparison)."""

    __tablename__ = "sim_run"
    __table_args__ = (
        CheckConstraint("strategy IN ('NAIVE', 'SMART')", name="strategy_allowed"),
        CheckConstraint("policy IN ('FCFS', 'PRIORITY', 'PRIORITY_AGEING')", name="policy_allowed"),
        CheckConstraint("sim_hours > 0", name="sim_hours_positive"),
        CheckConstraint("rate_per_hour IS NULL OR rate_per_hour > 0", name="rate_positive"),
        CheckConstraint(
            "finished_at IS NULL OR finished_at >= started_at", name="finished_after_start"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    seed: Mapped[int] = mapped_column(BigInteger)
    strategy: Mapped[str] = mapped_column(String(20))
    policy: Mapped[str] = mapped_column(String(20))
    sim_hours: Mapped[float] = mapped_column(Double)
    # Incident rate the run was generated with (incidents per simulated hour). NULL only for runs
    # stored before this column existed; those are not comparable and are left out of the KPIs.
    rate_per_hour: Mapped[float | None] = mapped_column(Double)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))


class Incident(Base):
    """One reported emergency."""

    __tablename__ = "incident"
    __table_args__ = (
        CheckConstraint("severity BETWEEN 1 AND 5", name="severity_range"),
        CheckConstraint(LAT_OK, name="lat_range"),
        CheckConstraint(LON_OK, name="lon_range"),
        CheckConstraint("reported_at >= 0", name="reported_at_not_negative"),
        CheckConstraint("status IN ('OPEN', 'DISPATCHED', 'RESOLVED')", name="status_allowed"),
    )

    # Ids come from this identity's sequence (Repository.next_incident_id), so
    # the domain object can have its id before the row is written.
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("sim_run.id", ondelete="RESTRICT"))
    incident_type_id: Mapped[int] = mapped_column(
        ForeignKey("incident_type.id", ondelete="RESTRICT")
    )
    severity: Mapped[int] = mapped_column(SmallInteger)
    node_id: Mapped[int] = mapped_column(BigInteger)
    lat: Mapped[float] = mapped_column(Double)
    lon: Mapped[float] = mapped_column(Double)
    reported_at: Mapped[float] = mapped_column(Double)
    status: Mapped[str] = mapped_column(String(20), server_default="OPEN")
    reported_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Dispatch(Base):
    """A unit sent to an incident, and when it arrived and finished."""

    __tablename__ = "dispatch"
    __table_args__ = (
        CheckConstraint("assigned_at >= 0", name="assigned_at_not_negative"),
        CheckConstraint(
            "arrived_at IS NULL OR arrived_at >= assigned_at", name="arrived_after_assigned"
        ),
        CheckConstraint(
            "completed_at IS NULL OR (arrived_at IS NOT NULL AND completed_at >= arrived_at)",
            name="completed_after_arrived",
        ),
        CheckConstraint("route_time_s >= 0", name="route_time_not_negative"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    incident_id: Mapped[int] = mapped_column(
        ForeignKey("incident.id", ondelete="RESTRICT"), unique=True
    )
    unit_id: Mapped[int] = mapped_column(ForeignKey("unit.id", ondelete="RESTRICT"))
    assigned_at: Mapped[float] = mapped_column(Double)
    arrived_at: Mapped[float | None] = mapped_column(Double)
    completed_at: Mapped[float | None] = mapped_column(Double)
    route_time_s: Mapped[float] = mapped_column(Double)  # predicted travel time


class RequestLog(Base):
    """One HTTP request. Never stores passwords, tokens or request bodies."""

    __tablename__ = "request_log"
    __table_args__ = (
        CheckConstraint(
            "method IN ('GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS')",
            name="method_allowed",
        ),
        CheckConstraint("status_code BETWEEN 100 AND 599", name="status_code_range"),
        CheckConstraint("response_ms >= 0", name="response_ms_not_negative"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    logged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    request_id: Mapped[str | None] = mapped_column(String(36))
    method: Mapped[str] = mapped_column(String(10))
    endpoint: Mapped[str] = mapped_column(String(200))
    status_code: Mapped[int] = mapped_column(SmallInteger)
    response_ms: Mapped[float] = mapped_column(Double)
    client_ip: Mapped[str] = mapped_column(String(45))  # long enough for IPv6

