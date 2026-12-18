# backend/app/sim/snapshot.py   (owner: Macario)
"""The snapshot contract: engine -> WebSocket -> browser.

This is the shape in the team guide ("Snapshot JSON"). Ryan's Engine.snapshot() must
return it, the server sends it unchanged and the React app reads it.

Coordinates inside a snapshot are [lat, lon] (what Leaflet wants).
GeoJSON files in data/ use [lon, lat] (what the GeoJSON standard says). Do not mix them.

validate_snapshot() is used by the tests and, optionally, by the adapter to catch an
engine that drifts from the contract. Extra keys are allowed so the engine can add
fields (for example "corridor") without breaking older dashboards; missing or
wrongly-typed required keys are errors.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

UnitType = Literal["ambulance", "fire_engine", "patrol_car"]
UnitStatus = Literal["idle", "en_route", "on_scene", "returning"]
IncidentStatus = Literal["waiting", "assigned", "on_scene", "closed"]
StationType = Literal["hospital", "fire", "police"]
SignalState = Literal["RED", "GREEN", "AMBER"]

Lat = float
Lon = float


class _Model(BaseModel):
    model_config = ConfigDict(extra="allow")


class LatLonModel(_Model):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class StationOut(LatLonModel):
    id: int
    name: str
    type: StationType


class UnitOut(LatLonModel):
    id: int
    type: UnitType
    status: UnitStatus
    incident_id: int | None


class IncidentOut(LatLonModel):
    id: int
    type: str
    severity: int = Field(ge=1, le=5)
    status: IncidentStatus


class RouteOut(_Model):
    unit_id: int
    coords: list[tuple[Lat, Lon]]


class CongestedOut(_Model):
    coords: list[tuple[Lat, Lon]] = Field(min_length=2)
    factor: float = Field(ge=1.0)


class SignalOut(LatLonModel):
    node: int
    state: SignalState


class KpisOut(_Model):
    avg_response_min: float = Field(ge=0)
    units_busy: int = Field(ge=0)
    incidents_waiting: int = Field(ge=0)
    closed: int = Field(ge=0)


class Snapshot(_Model):
    sim_time: float = Field(ge=0)
    speed: float = Field(gt=0)
    paused: bool
    strategy: str
    stations: list[StationOut]
    units: list[UnitOut]
    incidents: list[IncidentOut]
    routes: list[RouteOut]
    congested: list[CongestedOut]
    signals: list[SignalOut]
    kpis: KpisOut


REQUIRED_KEYS: tuple[str, ...] = tuple(Snapshot.model_fields)


def validate_snapshot(data: dict) -> Snapshot:
    """Parse a snapshot dict; raises pydantic.ValidationError if it breaks the contract."""
    return Snapshot.model_validate(data)
