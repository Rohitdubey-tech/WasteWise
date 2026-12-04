"""Clean raw sensor readings and join bin/zone metadata.

Steps
1. Parse dates and drop retransmitted duplicate rows (same bin, same day).
2. Flag sensor spikes: readings more than 3.5x the bin's local rolling median.
3. Impute missing/faulty readings by per-bin linear interpolation, falling
   back to the bin median at the edges.
4. Join bin attributes (capacity, waste stream) and zone attributes.
"""
from __future__ import annotations

import pandas as pd

from ml.config import BINS_CSV, READINGS_CSV, ZONES_CSV

SPIKE_FACTOR = 3.5
SPIKE_WINDOW = 15


def load_raw() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load raw CSVs, generating the synthetic dataset first if it is missing."""
    if not READINGS_CSV.exists():
        from ml.datasets.generate_data import generate

        generate()
    zones = pd.read_csv(ZONES_CSV)
    bins = pd.read_csv(BINS_CSV)
    readings = pd.read_csv(READINGS_CSV, parse_dates=["date"])
    return zones, bins, readings


def clean_readings(readings: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = readings.copy()
    df["date"] = pd.to_datetime(df["date"])
    n_raw = len(df)
    df = df.drop_duplicates(subset=["bin_id", "date"], keep="first")
    n_dupes = n_raw - len(df)
    df = df.sort_values(["bin_id", "date"]).reset_index(drop=True)

    missing_before = int(df["waste_kg"].isna().sum())

    local_median = df.groupby("bin_id")["waste_kg"].transform(
        lambda s: s.rolling(SPIKE_WINDOW, center=True, min_periods=5).median()
    )
    spikes = df["waste_kg"] > SPIKE_FACTOR * local_median
    negatives = df["waste_kg"] < 0
    df["sensor_fault"] = spikes | negatives | df["waste_kg"].isna()
    df.loc[spikes | negatives, "waste_kg"] = pd.NA

    df["waste_kg"] = df.groupby("bin_id")["waste_kg"].transform(
        lambda s: s.interpolate(limit_direction="both").fillna(s.median())
    )
    df["waste_kg"] = df["waste_kg"].astype(float).round(2)

    for col in ("collected", "overflow", "is_holiday", "is_festival_season", "local_event"):
        if col in df:
            df[col] = df[col].astype(bool)

    report = {
        "raw_rows": n_raw,
        "duplicates_removed": n_dupes,
        "missing_readings": missing_before,
        "spikes_removed": int(spikes.sum()),
        "clean_rows": len(df),
    }
    return df, report


def attach_metadata(df: pd.DataFrame, bins: pd.DataFrame, zones: pd.DataFrame) -> pd.DataFrame:
    bin_cols = bins[["bin_id", "waste_type", "capacity_kg"]]
    zone_cols = zones[["zone_id", "zone_type", "population_density"]]
    out = df.merge(bin_cols, on="bin_id", how="left").merge(zone_cols, on="zone_id", how="left")
    return out


def load_clean_dataset() -> tuple[pd.DataFrame, dict]:
    zones, bins, readings = load_raw()
    clean, report = clean_readings(readings)
    return attach_metadata(clean, bins, zones), report


if __name__ == "__main__":
    data, rep = load_clean_dataset()
    print(rep)
    print(data.head())


def load_from_database(database_url: str) -> tuple[pd.DataFrame, dict]:
    """Load already-cleaned readings plus bin/zone attributes from the app database.

    Used for retraining from live data (including readings ingested by sensors).
    """
    from sqlalchemy import create_engine

    engine = create_engine(database_url)
    with engine.connect() as conn:
        readings = pd.read_sql("SELECT * FROM readings", conn, parse_dates=["date"])
        bins = pd.read_sql("SELECT bin_id, waste_type, capacity_kg FROM bins", conn)
        zones = pd.read_sql("SELECT zone_id, zone_type, population_density FROM zones", conn)
    engine.dispose()
    readings = readings.drop(columns=["id"], errors="ignore")
    readings = readings.drop_duplicates(subset=["bin_id", "date"]).sort_values(["bin_id", "date"])
    for col in ("collected", "overflow", "is_holiday", "is_festival_season", "local_event", "sensor_fault"):
        if col in readings:
            readings[col] = readings[col].astype(bool)
    data = attach_metadata(readings.reset_index(drop=True), bins, zones)
    return data, {"source": "database", "clean_rows": len(data)}
