"""API smoke tests against a temporary SQLite database seeded from ml/datasets."""
import os
import sys
from pathlib import Path

import pytest

TMP_DB = Path(__file__).parent / "test_wastewise.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TMP_DB}"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    TMP_DB.unlink(missing_ok=True)
    with TestClient(app) as c:
        yield c
    TMP_DB.unlink(missing_ok=True)


def test_health(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["model"]["loaded"] is True


def test_zones_and_bins(client):
    zones = client.get("/api/zones").json()
    assert len(zones) == 8
    bins = client.get("/api/bins").json()
    assert len(bins) == 120
    assert {"bin_id", "fill_level_pct", "status"} <= bins[0].keys()
    critical = client.get("/api/bins", params={"status": "critical"}).json()
    assert all(b["status"] == "critical" for b in critical)
    detail = client.get(f"/api/bins/{bins[0]['bin_id']}", params={"days": 14}).json()
    assert len(detail["history"]) == 14


def test_next_day_forecast(client):
    body = client.get("/api/predictions").json()
    assert len(body["forecasts"]) == 120
    f = body["forecasts"][0]
    assert 0 <= f["overflow_risk"] <= 1
    assert f["predicted_waste_kg"] >= 0


def test_bin_forecast_series(client):
    body = client.get("/api/predictions/Z1-B01", params={"days": 5}).json()
    assert len(body["forecast"]) == 5
    fills = [p["cumulative_fill_pct"] for p in body["forecast"]]
    assert fills == sorted(fills)


def test_what_if(client):
    payload = {"date": "2026-12-26", "zone_type": "market", "waste_type": "organic",
               "capacity_kg": 150, "recent_avg_kg": 70, "yesterday_kg": 75}
    body = client.post("/api/predictions/what-if", json=payload).json()
    assert body["predicted_waste_kg"] > 0


def test_route_plan(client):
    body = client.get("/api/routes/optimize", params={"threshold_pct": 70, "trucks": 3}).json()
    assert body["bins_selected"] > 0
    assert len(body["trucks"]) <= 3
    assigned = sum(len(t["stops"]) for t in body["trucks"]) + len(body["unassigned_bins"])
    assert assigned == body["bins_selected"]
    assert body["total_distance_km"] <= body["baseline_distance_km"]


def test_analytics(client):
    k = client.get("/api/analytics/summary").json()
    assert k["total_bins"] == 120
    assert len(client.get("/api/analytics/trends", params={"days": 30}).json()) == 30
    assert len(client.get("/api/analytics/weekday").json()) == 7
    assert client.get("/api/analytics/composition").json()
    assert client.get("/api/analytics/monthly").json()


def test_model_endpoints(client):
    m = client.get("/api/model/metrics").json()
    assert m["selected_model"] in m["model_comparison"]
    e = client.get("/api/model/evaluation").json()
    assert "overall" in e


def test_ingest_reading(client):
    before = client.get("/api/predictions").json()["forecast_date"]
    r = client.post("/api/bins/readings", json={
        "bin_id": "Z1-B01", "date": before, "waste_kg": 40.0, "fill_level_pct": 55.0})
    assert r.status_code == 201
    after = client.get("/api/predictions").json()["forecast_date"]
    assert after > before


def test_as_of_time_travel(client):
    data = client.get("/api/health").json()["data"]
    assert data["last_day"] >= "2026-12-19"  # the ingestion test may add a later day
    day = "2026-11-01"

    k = client.get("/api/analytics/summary", params={"as_of": day}).json()
    assert k["as_of"] == day
    latest = client.get("/api/analytics/summary").json()
    assert k["waste_7d_kg"] != latest["waste_7d_kg"]

    f = client.get("/api/predictions", params={"as_of": day}).json()
    assert f["forecast_date"] == "2026-11-02"

    trend = client.get("/api/analytics/trends", params={"days": 7, "as_of": day}).json()
    assert trend[-1]["date"] == day

    detail = client.get("/api/bins/Z1-B01", params={"as_of": day, "days": 5}).json()
    assert detail["history"][-1]["date"] == day
    assert detail["last_reading"] == day

    series = client.get("/api/predictions/Z1-B01", params={"as_of": day, "days": 3}).json()
    assert series["forecast"][0]["date"] == "2026-11-02"

    plan = client.get("/api/routes/optimize", params={"as_of": day}).json()
    assert plan["forecast_date"] == "2026-11-02"


def test_as_of_out_of_range(client):
    data = client.get("/api/health").json()["data"]
    assert client.get("/api/analytics/summary", params={"as_of": "2025-12-25"}).status_code == 422
    assert client.get("/api/predictions", params={"as_of": "2030-01-01"}).status_code == 422
    assert client.get("/api/bins", params={"as_of": data["earliest_as_of"]}).status_code == 200
