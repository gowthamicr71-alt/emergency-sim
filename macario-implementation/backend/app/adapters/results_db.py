"""Results from the database, computed by Gowthami's own code.

Macario's backend and Gowthami's backend are both Python packages named `app`, so they cannot be
imported into one process. This adapter runs Gowthami's `app.db.crud.kpis_by_strategy` in a
separate process, using Gowthami's own interpreter and working folder, and reads its JSON output.
No KPI formula is duplicated here.

Configuration (environment):
    RESULTS_SOURCE=gowthami
    GOWTHAMI_BACKEND   folder that contains Gowthami's app/ package (gowthami-implementation/backend)
    GOWTHAMI_PYTHON    Python that has Gowthami's requirements installed (her .venv)
    DATABASE_URL       the main database (not the _test one)
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)

CODE = "import json; from app.db.crud import kpis_by_strategy; print(json.dumps(kpis_by_strategy(), default=float))"
TIMEOUT_S = 120


class ResultsDbError(RuntimeError):
    """The results could not be read from the database (unreachable, or the query failed)."""


class ResultsConfigError(ResultsDbError):
    """The results source is not configured correctly (missing or invalid settings). Nothing was queried."""


def kpis_from_gowthami(backend: str | Path | None = None, python: str | Path | None = None) -> list[dict]:
    backend = Path(backend or os.environ.get("GOWTHAMI_BACKEND", ""))
    python = Path(python or os.environ.get("GOWTHAMI_PYTHON", ""))
    if not str(backend) or not (backend / "app" / "db" / "crud.py").exists():
        raise ResultsConfigError("GOWTHAMI_BACKEND must point at gowthami-implementation/backend")
    if not python.exists():
        raise ResultsConfigError("GOWTHAMI_PYTHON must point at the Python in Gowthami's environment")
    url = os.environ.get("DATABASE_URL", "")
    # Check the scheme only. The value itself is never printed or logged.
    if not url:
        raise ResultsConfigError("DATABASE_URL is not set")
    if not url.startswith(("postgresql://", "postgresql+", "postgres://")):
        raise ResultsConfigError("DATABASE_URL is set but is not a PostgreSQL URL")
    try:
        done = subprocess.run([str(python), "-c", CODE], cwd=str(backend), capture_output=True,
                              text=True, timeout=TIMEOUT_S, env=os.environ.copy())
    except subprocess.TimeoutExpired as e:
        raise ResultsDbError(f"results query timed out after {TIMEOUT_S} s") from e
    if done.returncode != 0:
        tail = (done.stderr or "").strip().splitlines()[-1:] or ["unknown error"]
        raise ResultsDbError(f"results query failed: {tail[0]}")
    try:
        rows = json.loads(done.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError) as e:
        raise ResultsDbError("results query returned unreadable output") from e
    return rows
