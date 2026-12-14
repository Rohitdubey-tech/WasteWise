"""Import real smart-bin data in place of the synthetic dataset.

Checks three CSV files against the format WasteWise expects, reports every
problem it finds, and only then copies them into ml/datasets (the synthetic
files are backed up first). Then retrain and reseed:

    python -m ml.datasets.import_data --zones z.csv --bins b.csv --readings r.csv
    python -m ml.training.train
    rm backend/wastewise.db   # the API reseeds from ml/datasets on next start

Required columns
  zones.csv     zone_id, name, zone_type, lat, lon, population_density, collection_interval_days
  bins.csv      bin_id, zone_id, waste_type, capacity_kg, lat, lon, installed_on
  readings.csv  date, bin_id, zone_id, waste_kg, fill_level_pct, collected, overflow,
                temperature_c, rainfall_mm
                optional: overflow_kg, is_holiday, is_festival_season, local_event
"""
from __future__ import annotations

import argparse
import shutil
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

from ml.config import BINS_CSV, DATASETS_DIR, READINGS_CSV, ZONES_CSV
from ml.datasets.generate_data import WASTE_TYPES
from ml.feature_engineering.features import HISTORY_DAYS, calendar_flags

ZONE_TYPES = {"commercial", "market", "residential", "institutional", "industrial", "mixed"}
REQUIRED = {
    "zones": ["zone_id", "name", "zone_type", "lat", "lon", "population_density", "collection_interval_days"],
    "bins": ["bin_id", "zone_id", "waste_type", "capacity_kg", "lat", "lon", "installed_on"],
    "readings": ["date", "bin_id", "zone_id", "waste_kg", "fill_level_pct", "collected", "overflow",
                 "temperature_c", "rainfall_mm"],
}
MIN_DAYS = HISTORY_DAYS + 60 + 30 + 30  # history + test + validation + some training


def _bool(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().str.lower().isin(["1", "true", "t", "yes", "y"])


def validate(zones: pd.DataFrame, bins: pd.DataFrame, readings: pd.DataFrame) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    for name, df in (("zones", zones), ("bins", bins), ("readings", readings)):
        missing = [c for c in REQUIRED[name] if c not in df.columns]
        if missing:
            errors.append(f"{name}.csv is missing columns: {', '.join(missing)}")
    if errors:
        return errors, warnings

    bad_types = set(zones["zone_type"]) - ZONE_TYPES
    if bad_types:
        errors.append(f"zones.csv: unknown zone_type values {sorted(bad_types)} (allowed: {sorted(ZONE_TYPES)})")
    bad_waste = set(bins["waste_type"]) - set(WASTE_TYPES)
    if bad_waste:
        errors.append(f"bins.csv: unknown waste_type values {sorted(bad_waste)} (allowed: {WASTE_TYPES})")
    if zones["zone_id"].duplicated().any():
        errors.append("zones.csv: duplicate zone_id values")
    if bins["bin_id"].duplicated().any():
        errors.append("bins.csv: duplicate bin_id values")
    orphan_bins = set(bins["zone_id"]) - set(zones["zone_id"])
    if orphan_bins:
        errors.append(f"bins.csv: zone_id not in zones.csv: {sorted(orphan_bins)[:10]}")
    if (pd.to_numeric(bins["capacity_kg"], errors="coerce") <= 0).any():
        errors.append("bins.csv: capacity_kg must be a positive number")

    dates = pd.to_datetime(readings["date"], errors="coerce")
    if dates.isna().any():
        errors.append(f"readings.csv: {int(dates.isna().sum())} rows have an unreadable date (use YYYY-MM-DD)")
    unknown = set(readings["bin_id"]) - set(bins["bin_id"])
    if unknown:
        errors.append(f"readings.csv: {len(unknown)} bin_id values not in bins.csv, e.g. {sorted(unknown)[:5]}")
    for col in ("waste_kg", "fill_level_pct", "temperature_c", "rainfall_mm"):
        vals = pd.to_numeric(readings[col], errors="coerce")
        if vals.isna().mean() > 0.2:
            errors.append(f"readings.csv: more than 20% of {col} is missing or not a number")
        elif vals.isna().any():
            warnings.append(f"readings.csv: {int(vals.isna().sum())} missing {col} values will be interpolated")
    if not dates.isna().all():
        span = (dates.max() - dates.min()).days + 1
        if span < MIN_DAYS:
            errors.append(f"readings.csv covers {span} days; at least {MIN_DAYS} are needed to train and test")
        per_bin = readings.groupby("bin_id")["date"].nunique()
        sparse = per_bin[per_bin < span * 0.7]
        if len(sparse):
            warnings.append(f"{len(sparse)} bins have readings on fewer than 70% of days; gaps will be interpolated")
    if (pd.to_numeric(readings["fill_level_pct"], errors="coerce") > 100).any():
        warnings.append("readings.csv: fill_level_pct above 100 will be treated as full")
    return errors, warnings


def normalise(zones, bins, readings):
    readings = readings.copy()
    readings["date"] = pd.to_datetime(readings["date"]).dt.strftime("%Y-%m-%d")
    for col in ("collected", "overflow"):
        readings[col] = _bool(readings[col])
    readings["fill_level_pct"] = pd.to_numeric(readings["fill_level_pct"], errors="coerce").clip(0, 100)
    if "overflow_kg" not in readings:
        readings["overflow_kg"] = 0.0
    for col in ("is_holiday", "is_festival_season"):
        if col not in readings:
            flags = readings["date"].map(lambda d: calendar_flags(pd.Timestamp(d).date())[col])
            readings[col] = flags
        else:
            readings[col] = _bool(readings[col])
    readings["local_event"] = _bool(readings["local_event"]) if "local_event" in readings else False
    bins = bins.copy()
    bins["usage_level"] = bins.get("usage_level", 1.0)
    zones = zones.copy()
    zones["n_bins"] = zones["zone_id"].map(bins["zone_id"].value_counts()).fillna(0).astype(int)
    return zones, bins, readings


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--zones", required=True, type=Path)
    p.add_argument("--bins", required=True, type=Path)
    p.add_argument("--readings", required=True, type=Path)
    p.add_argument("--check-only", action="store_true", help="validate without installing")
    args = p.parse_args(argv)

    zones, bins, readings = (pd.read_csv(f) for f in (args.zones, args.bins, args.readings))
    errors, warnings = validate(zones, bins, readings)
    for w in warnings:
        print(f"warning: {w}")
    if errors:
        for e in errors:
            print(f"error: {e}")
        print("\nNothing was imported. Fix the errors above and run again.")
        return 1
    print(f"OK: {len(zones)} zones, {len(bins)} bins, {len(readings):,} readings")
    if args.check_only:
        return 0

    backup = DATASETS_DIR / f"backup_{datetime.now():%Y%m%d_%H%M%S}"
    backup.mkdir()
    for f in (ZONES_CSV, BINS_CSV, READINGS_CSV):
        if f.exists():
            shutil.copy2(f, backup / f.name)
    z, b, r = normalise(zones, bins, readings)
    z.to_csv(ZONES_CSV, index=False)
    b.to_csv(BINS_CSV, index=False)
    r.to_csv(READINGS_CSV, index=False)
    print(f"Imported into {DATASETS_DIR} (previous files saved in {backup.name}/).")
    print("Next: python -m ml.training.train, then delete backend/wastewise.db so the API reseeds.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
