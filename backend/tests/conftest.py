"""Shared fixtures: a temporary SQLite database seeded from ml/datasets, offline weather/routing."""
import os
import sys
from pathlib import Path

import pytest

TMP_DB = Path(__file__).parent / "test_wastewise.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TMP_DB}"
os.environ["WEATHER_PROVIDER"] = "off"
os.environ["ROUTING_PROVIDER"] = "straight"
os.environ["WASTEWISE_SECRET"] = "test-secret-for-the-api-test-suite-0123456789"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from app.database.seed_users import DEMO_USERS  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture(scope="session")
def raw_client():
    TMP_DB.unlink(missing_ok=True)
    with TestClient(app) as c:
        yield c
    TMP_DB.unlink(missing_ok=True)


def _token(client, role):
    user = next(u for u in DEMO_USERS if u["role"] == role)
    r = client.post("/api/auth/login", json={"email": user["email"], "password": user["password"]})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


class Authed:
    """TestClient wrapper that sends a bearer token on every request."""

    def __init__(self, client, headers):
        self.c, self.h = client, headers

    def get(self, url, **kw):
        return self.c.get(url, headers=self.h, **kw)

    def post(self, url, **kw):
        return self.c.post(url, headers=self.h, **kw)

    def delete(self, url, **kw):
        return self.c.delete(url, headers=self.h, **kw)


@pytest.fixture(scope="session")
def client(raw_client):
    return Authed(raw_client, _token(raw_client, "admin"))


@pytest.fixture(scope="session")
def planner(raw_client):
    return Authed(raw_client, _token(raw_client, "planner"))


@pytest.fixture(scope="session")
def driver(raw_client):
    return Authed(raw_client, _token(raw_client, "driver"))
