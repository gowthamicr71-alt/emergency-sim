"""The Alembic migration builds exactly the schema the models describe."""

from __future__ import annotations

from typing import Any

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect, text

from db.migrate import downgrade_to_base, upgrade_to_head
from db.models import Base

pytestmark = pytest.mark.postgres

TABLES = {
    "app_user",
    "station",
    "unit_type",
    "unit",
    "incident_type",
    "sim_run",
    "incident",
    "dispatch",
    "request_log",
}
# Created by db/sql/postgres_objects.sql, not by the models.
SQL_FILE_INDEXES = {"idx_incident_run", "idx_dispatch_unit", "uq_dispatch_one_open_per_unit"}


def test_all_nine_tables_exist(engine: Engine) -> None:
    assert set(inspect(engine).get_table_names()) >= TABLES
    assert set(Base.metadata.tables) == TABLES


def test_migration_matches_the_models(engine: Engine) -> None:
    def include(obj: Any, name: str | None, kind: str, reflected: bool, other: Any) -> bool:
        return not (kind == "index" and name in SQL_FILE_INDEXES)

    with engine.connect() as connection:
        context = MigrationContext.configure(
            connection, opts={"include_object": include, "compare_type": True}
        )
        assert compare_metadata(context, Base.metadata) == []


def test_view_trigger_and_indexes_exist(engine: Engine) -> None:
    inspector = inspect(engine)
    assert "v_open_incidents" in inspector.get_view_names()
    indexes = {
        index["name"]
        for table in ("incident", "dispatch")
        for index in inspector.get_indexes(table)
    }
    assert indexes >= SQL_FILE_INDEXES
    with engine.connect() as connection:
        triggers = connection.execute(
            text("SELECT tgname FROM pg_trigger WHERE NOT tgisinternal")
        ).scalars()
        assert "trg_mark_unit_busy" in set(triggers)


def test_reference_data_is_loaded(engine: Engine) -> None:
    with engine.connect() as connection:
        unit_types = set(connection.execute(text("SELECT code FROM unit_type")).scalars())
        incident_types = set(connection.execute(text("SELECT code FROM incident_type")).scalars())
    assert unit_types == {"AMBULANCE", "FIRE_ENGINE", "POLICE_CAR"}
    assert incident_types == {"MEDICAL", "TRAFFIC_ACCIDENT", "FIRE", "CRIME"}


def test_downgrade_removes_everything_and_upgrade_restores_it(
    engine: Engine, database_url: str
) -> None:
    downgrade_to_base(database_url)
    inspector = inspect(engine)
    assert set(inspector.get_table_names()) <= {"alembic_version"}
    assert inspector.get_view_names() == []
    upgrade_to_head(database_url)
    assert set(inspect(engine).get_table_names()) >= TABLES
