# backend/tests/conftest.py   (owner: Gowthami)
"""Shared fixtures.

Database tests run only when TEST_DATABASE_URL is set. They DROP and recreate the public schema,
so the URL must name a dedicated test database (name ends in _test, never emergency_sim).
destructive_test_url() in app.db.session enforces that rule.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))


@pytest.fixture(scope="session")
def test_db_url() -> str:
    if not os.environ.get("TEST_DATABASE_URL"):
        pytest.skip("TEST_DATABASE_URL not set; database tests skipped")
    from app.db.session import destructive_test_url
    return destructive_test_url()


@pytest.fixture(scope="session")
def fresh_db(test_db_url):
    """Drop and recreate the public schema in the TEST database, then apply schema.sql."""
    import psycopg2
    from app.db import session as S

    conn = psycopg2.connect(test_db_url)
    conn.autocommit = True
    conn.cursor().execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
    conn.cursor().execute((BACKEND / "app" / "db" / "schema.sql").read_text(encoding="utf-8"))
    conn.close()
    S.configure(test_db_url)
    yield test_db_url
    S.dispose()


@pytest.fixture(scope="session")
def graph():
    from app.fake_engine import SyntheticRoadGraph
    return SyntheticRoadGraph()
