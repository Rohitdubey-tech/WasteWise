"""Shared paths and constants for the WasteWise ML pipeline."""
from pathlib import Path

ML_DIR = Path(__file__).resolve().parent
ROOT_DIR = ML_DIR.parent

DATASETS_DIR = ML_DIR / "datasets"
MODELS_DIR = ML_DIR / "saved_models"

ZONES_CSV = DATASETS_DIR / "zones.csv"
BINS_CSV = DATASETS_DIR / "bins.csv"
READINGS_CSV = DATASETS_DIR / "waste_readings.csv"

MODEL_PATH = MODELS_DIR / "waste_model.joblib"
METRICS_PATH = MODELS_DIR / "metrics.json"
EVALUATION_PATH = MODELS_DIR / "evaluation_report.json"

RANDOM_SEED = 42

# Simulation window: one year of daily readings ending the day before "today".
START_DATE = "2025-12-20"
N_DAYS = 365

# Days held out at the end of the series for testing (time-based split).
TEST_DAYS = 60

# Fill-level thresholds (fraction of capacity) used for bin status.
STATUS_THRESHOLDS = {"moderate": 0.50, "high": 0.75, "critical": 0.90}

# City centre and collection depot used for maps and route planning.
CITY_CENTER = (12.9716, 77.5946)
DEPOT = {"name": "Central Depot", "lat": 12.9530, "lon": 77.5800}
