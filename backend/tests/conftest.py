"""Pytest fixtures. Uses an isolated temp SQLite DB seeded with demo data.

Environment is configured BEFORE importing app modules so the cached settings
and engine bind to the test database.
"""
import os
import tempfile

# Configure an isolated test DB before any app import.
_TEST_DB = os.path.join(tempfile.gettempdir(), "ci_platform_test.db")
if os.path.exists(_TEST_DB):
    try:
        os.remove(_TEST_DB)
    except OSError:
        pass
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB.replace(os.sep, '/')}"
os.environ["SEED_ON_STARTUP"] = "true"
os.environ.setdefault("SECRET_KEY", "test-secret-key")

import pytest  # noqa: E402

from app.db.base import SessionLocal, init_db  # noqa: E402
from app.services.seeding import seed_if_empty  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _prepare_db():
    init_db()
    seed_if_empty()
    yield


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def analyst_headers(client):
    r = client.post("/auth/login",
                    json={"email": "analyst@theiss.example", "password": "analyst123"})
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def manager_headers(client):
    r = client.post("/auth/login",
                    json={"email": "manager@theiss.example", "password": "manager123"})
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
