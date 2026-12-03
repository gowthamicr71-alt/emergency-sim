# backend/app/db/models.py
from sqlalchemy import BigInteger, ForeignKey, Numeric, SmallInteger, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    pass

class Station(Base):
    __tablename__ = "station"
    station_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    type: Mapped[str] = mapped_column(String(10))
    lat: Mapped[float]
    lon: Mapped[float]
    node_id: Mapped[int] = mapped_column(BigInteger)

class UnitType(Base):
    __tablename__ = "unit_type"
    type_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(30), unique=True)
    avg_speed_factor: Mapped[float] = mapped_column(Numeric(3, 2))

class Unit(Base):
    __tablename__ = "unit"
    unit_id: Mapped[int] = mapped_column(primary_key=True)
    type_id: Mapped[int] = mapped_column(ForeignKey("unit_type.type_id"))
    home_station_id: Mapped[int] = mapped_column(ForeignKey("station.station_id"))
    status: Mapped[str] = mapped_column(String(10), default="idle")
    current_node: Mapped[int | None] = mapped_column(BigInteger)

class IncidentType(Base):
    __tablename__ = "incident_type"
    itype_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(30), unique=True)
    required_unit_type: Mapped[int] = mapped_column(ForeignKey("unit_type.type_id"))
    base_severity: Mapped[int] = mapped_column(SmallInteger)

class SimRun(Base):
    __tablename__ = "sim_run"
    run_id: Mapped[int] = mapped_column(primary_key=True)
    strategy: Mapped[str] = mapped_column(String(10))
    params: Mapped[dict | None] = mapped_column(JSONB)

class Incident(Base):
    __tablename__ = "incident"
    incident_id: Mapped[int] = mapped_column(primary_key=True)
    itype_id: Mapped[int] = mapped_column(ForeignKey("incident_type.itype_id"))
    run_id: Mapped[int] = mapped_column(ForeignKey("sim_run.run_id"))
    severity: Mapped[int] = mapped_column(SmallInteger)
    lat: Mapped[float]
    lon: Mapped[float]
    node_id: Mapped[int] = mapped_column(BigInteger)
    reported_at: Mapped[float]
    status: Mapped[str] = mapped_column(String(10), default="waiting")

class Dispatch(Base):
    __tablename__ = "dispatch"
    dispatch_id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incident.incident_id"))
    unit_id: Mapped[int] = mapped_column(ForeignKey("unit.unit_id"))
    run_id: Mapped[int] = mapped_column(ForeignKey("sim_run.run_id"))
    assigned_at: Mapped[float]
    arrived_at: Mapped[float | None]
    completed_at: Mapped[float | None]
    predicted_eta_s: Mapped[float | None]
    actual_eta_s: Mapped[float | None]
    route_km: Mapped[float | None] = mapped_column(Numeric(6, 2))

class TrafficSnapshot(Base):
    __tablename__ = "traffic_snapshot"
    snap_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    run_id: Mapped[int | None] = mapped_column(ForeignKey("sim_run.run_id"))
    edge_u: Mapped[int] = mapped_column(BigInteger)
    edge_v: Mapped[int] = mapped_column(BigInteger)
    sim_time: Mapped[float]
    congestion_factor: Mapped[float] = mapped_column(Numeric(4, 2))
