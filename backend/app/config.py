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

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BACKEND_DIR / 'wastewise.db'}")
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "http://localhost:5190,http://127.0.0.1:5190,http://localhost:8080").split(",")
    if o.strip()
]
SEED_ON_STARTUP = os.getenv("SEED_ON_STARTUP", "true").lower() == "true"

# Route-planning defaults.
TRUCK_CAPACITY_KG = float(os.getenv("TRUCK_CAPACITY_KG", "6000"))
ROAD_DISTANCE_FACTOR = 1.3  # straight-line km -> approximate road km
TRUCK_FUEL_L_PER_KM = 0.35
DIESEL_CO2_KG_PER_L = 2.68
