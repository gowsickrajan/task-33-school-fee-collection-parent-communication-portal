"""Pytest fixtures creating an isolated seeded test database per session."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture(scope="session")
def test_client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    """Provision an isolated seeded SQLite DB and return FastAPI TestClient."""
    db_file = tmp_path_factory.mktemp("db") / "test_school_portal.db"
    os.environ["DATABASE_PATH"] = str(db_file)
    os.environ["SESSION_SECRET"] = "test-session-secret-key"

    from database.seed import seed_database
    seed_database(force_reset=True)

    from backend.main import app
    with TestClient(app) as client:
        yield client
