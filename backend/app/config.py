"""Backend settings. Values can be overridden with environment variables."""
from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = Path(os.getenv("WASTEWISE_ROOT", BACKEND_DIR.parent)).resolve()

# Make the shared `ml` package importable (feature engineering, model paths).
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

_raw_db_url = os.getenv("DATABASE_URL", f"sqlite:///{BACKEND_DIR / 'wastewise.db'}")
if _raw_db_url.startswith("postgres://"):
    _raw_db_url = "postgresql+psycopg2://" + _raw_db_url[len("postgres://"):]
elif _raw_db_url.startswith("postgresql://"):
    _raw_db_url = "postgresql+psycopg2://" + _raw_db_url[len("postgresql://"):]
DATABASE_URL = _raw_db_url
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "http://localhost:5190,http://127.0.0.1:5190,http://localhost:8080").split(",")
    if o.strip()
]
SEED_ON_STARTUP = os.getenv("SEED_ON_STARTUP", "true").lower() == "true"

# Authentication. Set WASTEWISE_SECRET in production; AUTH_ENABLED=false turns
# sign-in off for quick local experiments.
AUTH_ENABLED = os.getenv("AUTH_ENABLED", "true").lower() == "true"
SECRET_KEY = os.getenv("WASTEWISE_SECRET", "")
TOKEN_HOURS = int(os.getenv("TOKEN_HOURS", "12"))
# Self-registration from the sign-in page:
#   open     - new accounts can sign in straight away with the role they picked (crew or planner)
#   approval - new accounts wait until an admin approves them
#   off      - no registration; admins create accounts
REGISTRATION_MODE = os.getenv("REGISTRATION_MODE", "open").lower()
if REGISTRATION_MODE not in ("open", "approval", "off"):
    REGISTRATION_MODE = "open"

# One-click "Try the demo" sign-in as the seeded demo admin / planner / driver.
# Turn off (DEMO_LOGIN=false) anywhere real data is involved.
DEMO_LOGIN = os.getenv("DEMO_LOGIN", "true").lower() == "true"

# Model operations: retrain every N hours from the database (0 = only on demand).
RETRAIN_EVERY_HOURS = float(os.getenv("RETRAIN_EVERY_HOURS", "0"))

# Alert delivery (both optional). Email via SMTP; any webhook (Slack, Teams, an
# SMS gateway) receives a JSON POST.
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
ALERT_EMAIL_FROM = os.getenv("ALERT_EMAIL_FROM", "")
ALERT_EMAIL_TO = [a.strip() for a in os.getenv("ALERT_EMAIL_TO", "").split(",") if a.strip()]
ALERT_WEBHOOK_URL = os.getenv("ALERT_WEBHOOK_URL", "")

# Weather for forecast days: "openmeteo" (live forecast, falls back to recent
# weather) or "off" (recent weather only, used by tests).
WEATHER_PROVIDER = os.getenv("WEATHER_PROVIDER", "openmeteo").lower()

# Route-planning defaults.
TRUCK_CAPACITY_KG = float(os.getenv("TRUCK_CAPACITY_KG", "6000"))
ROAD_DISTANCE_FACTOR = 1.3  # straight-line km -> approximate road km
TRUCK_FUEL_L_PER_KM = 0.35
AVG_SPEED_KMH = float(os.getenv("AVG_SPEED_KMH", "22"))  # city driving incl. traffic
SERVICE_MINUTES_PER_STOP = 4

# Road distances: "osrm" (falls back to straight-line if unreachable) or "straight".
ROUTING_PROVIDER = os.getenv("ROUTING_PROVIDER", "osrm").lower()
OSRM_URL = os.getenv("OSRM_URL", "https://router.project-osrm.org").rstrip("/")

# Collection depots; trucks are spread across them.
DEPOTS = [
    {"name": "Central Depot", "lat": 12.9530, "lon": 77.5800},
    {"name": "North Transfer Station", "lat": 13.0010, "lon": 77.6030},
]
DIESEL_CO2_KG_PER_L = 2.68
