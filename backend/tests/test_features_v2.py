"""Auth, roles, forecasts vs actuals, routing, pickups, alerts and model ops."""


def test_login_required_and_roles(raw_client, planner, driver):
    assert raw_client.get("/api/bins").status_code == 401
    assert raw_client.post("/api/auth/login", json={"email": "admin@wastewise.local", "password": "nope"}).status_code == 401
    assert driver.get("/api/bins").status_code == 200
    assert driver.get("/api/routes/optimize").status_code == 200
    assert driver.get("/api/analytics/summary").status_code == 403
    assert driver.get("/api/predictions").status_code == 403
    assert planner.get("/api/analytics/summary").status_code == 200
    assert planner.get("/api/users").status_code == 403
    assert planner.post("/api/model/retrain").status_code == 403
    me = driver.get("/api/auth/me").json()
    assert me["role"] == "driver" and me["truck_id"] == 1


def test_forecast_has_ranges_weather_and_actuals(client):
    latest = client.get("/api/predictions").json()
    assert latest["accuracy"] is None
    assert latest["weather"]["source"] == "recent"
    f = latest["forecasts"][0]
    assert f["lower_kg"] <= f["predicted_waste_kg"] <= f["upper_kg"]

    past = client.get("/api/predictions", params={"as_of": "2026-11-10"}).json()
    assert past["weather"]["source"] == "observed"
    acc = past["accuracy"]
    assert acc["bins_compared"] == 120
    assert 0 < acc["mae_kg"] < 30
    assert 50 <= acc["within_range_pct"] <= 100
    assert all(r["actual"] is not None for r in past["forecasts"])


def test_seven_day_outlook_with_schedule(client):
    s = client.get("/api/predictions/Z3-B01", params={"days": 7, "as_of": "2026-11-10"}).json()
    assert len(s["forecast"]) == 7
    assert s["collection_interval_days"] == 3
    assert any(p["scheduled_pickup"] for p in s["forecast"])
    assert all(p["actual_waste_kg"] is not None for p in s["forecast"])
    no_pickup = [p["cumulative_fill_pct"] for p in s["forecast"]]
    assert no_pickup == sorted(no_pickup)


def test_route_plan_ortools_trips_and_depots(client):
    plan = client.get("/api/routes/optimize", params={"threshold_pct": 70, "trucks": 3, "trips": 2}).json()
    assert plan["solver"] == "or-tools"
    assert plan["distance_source"] == "straight-line"
    assert len(plan["depots"]) == 2
    assigned = sum(len(t["stops"]) for t in plan["trucks"]) + len(plan["unassigned_bins"])
    assert assigned == plan["bins_selected"]
    for t in plan["trucks"]:
        assert t["duration_min"] <= 8 * 60 + 5
    again = client.get("/api/routes/optimize", params={"threshold_pct": 70, "trucks": 3, "trips": 2}).json()
    assert [s["bin_id"] for s in again["trucks"][0]["stops"]] == [s["bin_id"] for s in plan["trucks"][0]["stops"]]


def test_driver_records_pickup(driver):
    plan = driver.get("/api/routes/optimize").json()
    stop = plan["trucks"][0]["stops"][0]
    r = driver.post("/api/collections", json={"bin_id": stop["bin_id"], "date": plan["forecast_date"]})
    assert r.status_code == 201 and r.json()["truck_id"] == 1
    plan2 = driver.get("/api/routes/optimize").json()
    assert next(s for s in plan2["trucks"][0]["stops"] if s["bin_id"] == stop["bin_id"])["collected"] is True
    assert driver.delete(f"/api/collections/{r.json()['id']}").status_code == 204


def test_alerts_and_model_ops(client, planner):
    a = planner.get("/api/alerts").json()
    assert any(x["kind"] == "overflow_risk" for x in a["alerts"])
    assert a["channels"] == {"email": False, "webhook": False}
    assert client.post("/api/alerts/send").status_code == 400  # nothing configured
    d = client.get("/api/model/drift").json()
    assert d["status"] in ("no_new_data", "healthy", "watch", "drifting")
    m = client.get("/api/model/metrics").json()
    assert len(m["horizon_metrics"]) == 7
    assert m["calibration"]["method"] in ("none", "platt", "isotonic")
    assert client.get("/api/model/retrain/status").json()["state"] in ("idle", "done", "running", "failed")


def test_admin_manages_users(client):
    r = client.post("/api/users", json={"email": "new.driver@wastewise.local", "name": "New Driver",
                                        "role": "driver", "password": "long-enough-pw", "truck_id": 3})
    assert r.status_code == 201
    assert client.post("/api/users", json={"email": "new.driver@wastewise.local", "name": "Dup",
                                           "role": "driver", "password": "long-enough-pw"}).status_code == 409
    assert client.delete(f"/api/users/{r.json()['id']}").status_code == 204


def test_open_registration_signs_in_immediately(raw_client):
    body = {"name": "Meena", "email": "Meena.R@Example.org", "password": "a-strong-pass", "requested_role": "planner"}
    r = raw_client.post("/api/auth/register", json=body)
    assert r.status_code == 201
    data = r.json()
    assert data["status"] == "active" and data["user"]["role"] == "planner"
    headers = {"Authorization": f"Bearer {data['access_token']}"}
    assert raw_client.get("/api/analytics/summary", headers=headers).status_code == 200
    assert raw_client.post("/api/auth/register", json=body).status_code == 409
    assert raw_client.post("/api/auth/register", json={**body, "email": "x@y.org", "requested_role": "admin"}).status_code == 422
    login = raw_client.post("/api/auth/login", json={"email": "meena.r@example.org", "password": "a-strong-pass"})
    assert login.status_code == 200


def test_approval_mode_still_available(raw_client, client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "REGISTRATION_MODE", "approval")
    body = {"name": "Ravi Kumar", "email": "Ravi.K@Example.org", "password": "a-strong-pass", "requested_role": "planner"}
    r = raw_client.post("/api/auth/register", json=body)
    assert r.status_code == 201 and r.json()["status"] == "pending" and "access_token" not in r.json()
    assert raw_client.post("/api/auth/register", json=body).status_code == 201  # no probing
    login = {"email": "ravi.k@example.org", "password": "a-strong-pass"}
    r = raw_client.post("/api/auth/login", json=login)
    assert r.status_code == 403 and "approve" in r.json()["detail"]
    pending = [u for u in client.get("/api/users").json() if u["email"] == "ravi.k@example.org"]
    assert len(pending) == 1 and pending[0]["status"] == "pending"
    r = client.post(f"/api/users/{pending[0]['id']}/approve", json={"role": "driver", "truck_id": 2})
    assert r.status_code == 200 and r.json()["truck_id"] == 2
    assert raw_client.post("/api/auth/login", json=login).status_code == 200

    monkeypatch.setattr(config, "REGISTRATION_MODE", "off")
    assert raw_client.post("/api/auth/register", json={**body, "email": "z@y.org"}).status_code == 403


def test_health_reports_registration(raw_client):
    h = raw_client.get("/api/health").json()
    assert h["registration"] is True and h["registration_mode"] == "open"


def test_rejected_request_can_apply_again(raw_client, client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "REGISTRATION_MODE", "approval")
    body = {"name": "Temp", "email": "temp.person@example.org", "password": "another-pass", "requested_role": "driver"}
    raw_client.post("/api/auth/register", json=body)
    u = next(x for x in client.get("/api/users").json() if x["email"] == "temp.person@example.org")
    assert u["created_at"].endswith(("Z", "+00:00"))
    assert client.delete(f"/api/users/{u['id']}").status_code == 204
    assert not [x for x in client.get("/api/users").json() if x["email"] == "temp.person@example.org"]
    raw_client.post("/api/auth/register", json=body)
    assert [x for x in client.get("/api/users").json() if x["email"] == "temp.person@example.org"]


def test_demo_login(raw_client, monkeypatch):
    from app import config

    for role in ("admin", "planner", "driver"):
        r = raw_client.post("/api/auth/demo", json={"role": role})
        assert r.status_code == 200 and r.json()["user"]["role"] == role
    token = raw_client.post("/api/auth/demo", json={"role": "driver"}).json()["access_token"]
    assert raw_client.get("/api/routes/optimize", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert raw_client.post("/api/auth/demo", json={"role": "root"}).status_code == 422
    assert raw_client.get("/api/health").json()["demo_login"] is True
    monkeypatch.setattr(config, "DEMO_LOGIN", False)
    assert raw_client.post("/api/auth/demo", json={"role": "admin"}).status_code == 403
