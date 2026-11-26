"""Load the trained model and turn bin history into forecasts."""
from __future__ import annotations

import json
import math
import threading
from datetime import date, timedelta

import joblib
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.services.bin_service import bins_frame, fill_status, readings_frame
from ml.config import EVALUATION_PATH, METRICS_PATH, MODEL_PATH
from ml.feature_engineering.features import FEATURE_COLUMNS, HISTORY_DAYS, add_features, calendar_flags

# Relative forecast error (sigma / prediction), taken from the test set's
# weighted MAPE: wMAPE ~= 0.8 * sigma for normal errors.
DEFAULT_RELATIVE_SIGMA = 0.17

_lock = threading.Lock()
_bundle: dict | None = None


class ModelNotTrained(RuntimeError):
    pass


def load_model(force: bool = False) -> dict:
    global _bundle
    with _lock:
        if _bundle is None or force:
            if not MODEL_PATH.exists():
                raise ModelNotTrained(
                    "No trained model found. Run `python -m ml.training.train` from the project root."
                )
            _bundle = joblib.load(MODEL_PATH)
            _bundle["relative_sigma"] = _relative_sigma()
    return _bundle


def _relative_sigma() -> float:
    try:
        wmape = json.loads(METRICS_PATH.read_text())["test_metrics"]["wmape"]
        return round(wmape / 100 / 0.8, 3)
    except (OSError, KeyError, ValueError):
        return DEFAULT_RELATIVE_SIGMA


def model_metrics() -> dict:
    if not METRICS_PATH.exists():
        raise ModelNotTrained("Model metrics not found; train the model first.")
    return json.loads(METRICS_PATH.read_text())


def evaluation_report() -> dict:
    if not EVALUATION_PATH.exists():
        raise ModelNotTrained("Evaluation report not found; train the model first.")
    return json.loads(EVALUATION_PATH.read_text())


def _predict(frame: pd.DataFrame) -> np.ndarray:
    bundle = load_model()
    return np.clip(bundle["pipeline"].predict(frame[FEATURE_COLUMNS]), 0, None)


def _overflow_probability(free_kg: float, predicted_kg: float, sigma_rel: float) -> float:
    """P(actual waste > free space) under a normal forecast error."""
    sigma = max(2.0, sigma_rel * predicted_kg)
    z = (free_kg - predicted_kg) / sigma
    return 0.5 * math.erfc(z / math.sqrt(2))


def _weather_outlook(history: pd.DataFrame) -> tuple[float, float]:
    """Persistence forecast: mean of the last 7 days of city weather."""
    city = history.groupby("date")[["temperature_c", "rainfall_mm"]].first().sort_index().tail(7)
    return float(city["temperature_c"].mean()), float(city["rainfall_mm"].mean())


def _history_with_attrs(
    db: Session, bin_id: str | None = None, as_of: date | None = None
) -> tuple[pd.DataFrame, pd.DataFrame]:
    bins = bins_frame(db)
    hist = readings_frame(db, days=HISTORY_DAYS, bin_id=bin_id, end=as_of)
    if hist.empty:
        raise ValueError("No readings in the database.")
    attrs = bins[["bin_id", "zone_type", "waste_type", "capacity_kg", "population_density"]]
    hist = hist.merge(attrs, on="bin_id", how="inner")
    return bins, hist


def _future_rows(last: pd.DataFrame, day: date, temp: float, rain: float) -> pd.DataFrame:
    flags = calendar_flags(day)
    rows = last[["bin_id", "zone_id", "zone_type", "waste_type", "capacity_kg", "population_density"]].copy()
    rows["date"] = pd.Timestamp(day)
    rows["waste_kg"] = np.nan
    rows["is_holiday"] = flags["is_holiday"]
    rows["is_festival_season"] = flags["is_festival_season"]
    rows["local_event"] = False
    rows["temperature_c"] = temp
    rows["rainfall_mm"] = rain
    return rows


def _action(fill_pct: float, risk: float) -> str:
    if fill_pct >= 90 or risk >= 0.5:
        return "Collect today"
    if fill_pct >= 75 or risk >= 0.2:
        return "Collect within 24h"
    if fill_pct >= 50:
        return "Monitor"
    return "No action"


def forecast_next_day(db: Session, as_of: date | None = None) -> dict:
    """Forecast the day after `as_of` (default: latest day) for every bin."""
    bundle = load_model()
    bins, hist = _history_with_attrs(db, as_of=as_of)
    last_date = hist["date"].max().date()
    target = last_date + timedelta(days=1)
    temp, rain = _weather_outlook(hist)

    last = hist.sort_values("date").groupby("bin_id").tail(1)
    future = _future_rows(last, target, temp, rain)
    feats = add_features(pd.concat([hist, future], ignore_index=True))
    feats = feats[feats["date"] == pd.Timestamp(target)].copy()
    feats["predicted_waste_kg"] = _predict(feats)

    current = last.set_index("bin_id")["fill_level_pct"]
    out = feats.merge(bins[["bin_id", "zone_name", "lat", "lon"]], on="bin_id")
    out["current_fill_pct"] = out["bin_id"].map(current).fillna(0.0)

    sigma_rel = bundle["relative_sigma"]
    records = []
    for r in out.itertuples():
        current_kg = r.current_fill_pct / 100 * r.capacity_kg
        free_kg = max(r.capacity_kg - current_kg, 0.0)
        pred_fill = min(100.0, 100 * (current_kg + r.predicted_waste_kg) / r.capacity_kg)
        risk = _overflow_probability(free_kg, r.predicted_waste_kg, sigma_rel)
        days_to_full = round(free_kg / r.predicted_waste_kg, 1) if r.predicted_waste_kg > 0 else None
        records.append(
            {
                "bin_id": r.bin_id, "zone_id": r.zone_id, "zone_name": r.zone_name,
                "zone_type": r.zone_type, "waste_type": r.waste_type, "capacity_kg": r.capacity_kg,
                "lat": r.lat, "lon": r.lon, "forecast_date": target,
                "current_fill_pct": round(r.current_fill_pct, 1),
                "predicted_waste_kg": round(float(r.predicted_waste_kg), 2),
                "predicted_fill_pct": round(pred_fill, 1),
                "overflow_risk": round(risk, 3),
                "days_to_full": days_to_full,
                "status": fill_status(pred_fill / 100),
                "action": _action(pred_fill, risk),
            }
        )
    records.sort(key=lambda x: (x["overflow_risk"], x["predicted_fill_pct"]), reverse=True)
    return {
        "forecast_date": target,
        "model_name": bundle["model_name"],
        "total_predicted_kg": round(sum(r["predicted_waste_kg"] for r in records), 1),
        "bins_to_collect": sum(r["action"] in ("Collect today", "Collect within 24h") for r in records),
        "high_risk_bins": sum(r["overflow_risk"] >= 0.5 for r in records),
        "forecasts": records,
    }


def forecast_bin(db: Session, bin_id: str, days: int = 7, as_of: date | None = None) -> dict:
    """Recursive multi-day forecast for one bin from `as_of`, assuming no collection."""
    bundle = load_model()
    bins, hist = _history_with_attrs(db, bin_id=bin_id, as_of=as_of)
    hist = hist.sort_values("date")
    capacity = float(hist["capacity_kg"].iloc[0])
    current_pct = float(hist["fill_level_pct"].iloc[-1])
    temp, rain = _weather_outlook(hist)
    sigma_rel = bundle["relative_sigma"]

    work = hist.copy()
    fill_kg = current_pct / 100 * capacity
    points, days_until_full = [], None
    day = hist["date"].max().date()
    for step in range(1, days + 1):
        day = day + timedelta(days=1)
        future = _future_rows(work.tail(1), day, temp, rain)
        feats = add_features(pd.concat([work, future], ignore_index=True))
        row = feats[feats["date"] == pd.Timestamp(day)]
        pred = float(_predict(row)[0])
        # Error grows with horizon as predictions feed later lags.
        sigma = max(2.0, sigma_rel * pred * math.sqrt(step))
        fill_kg += pred
        if days_until_full is None and fill_kg >= capacity:
            days_until_full = step
        points.append(
            {
                "date": day,
                "predicted_waste_kg": round(pred, 2),
                "cumulative_fill_pct": round(min(100 * fill_kg / capacity, 999.0), 1),
                "lower_kg": round(max(pred - 1.28 * sigma, 0), 2),
                "upper_kg": round(pred + 1.28 * sigma, 2),
            }
        )
        future = future.assign(waste_kg=pred)
        work = pd.concat([work, future], ignore_index=True)

    history = hist.tail(30)
    return {
        "bin_id": bin_id,
        "capacity_kg": capacity,
        "current_fill_pct": current_pct,
        "history": [
            {
                "date": r.date.date(), "waste_kg": r.waste_kg, "fill_level_pct": r.fill_level_pct,
                "collected": bool(r.collected), "overflow": bool(r.overflow),
                "temperature_c": r.temperature_c, "rainfall_mm": r.rainfall_mm,
                "sensor_fault": bool(r.sensor_fault),
            }
            for r in history.itertuples()
        ],
        "forecast": points,
        "days_until_full": days_until_full,
    }


def what_if(payload) -> dict:
    """Score a hand-built scenario directly with the model."""
    bundle = load_model()
    d = pd.Timestamp(payload.date)
    doy = d.dayofyear
    recent = payload.recent_avg_kg
    same_dow = payload.same_weekday_avg_kg if payload.same_weekday_avg_kg is not None else recent
    flags = calendar_flags(d.date())
    row = {
        "zone_type": payload.zone_type,
        "waste_type": payload.waste_type,
        "capacity_kg": payload.capacity_kg,
        "population_density": payload.population_density,
        "day_of_week": d.dayofweek,
        "is_weekend": int(d.dayofweek >= 5),
        "month": d.month,
        "doy_sin": math.sin(2 * math.pi * doy / 365.25),
        "doy_cos": math.cos(2 * math.pi * doy / 365.25),
        "is_holiday": int(payload.is_holiday),
        "is_festival_season": int(flags["is_festival_season"]),
        "local_event": int(payload.local_event),
        "temperature_c": payload.temperature_c,
        "rainfall_mm": payload.rainfall_mm,
        "lag_1": payload.yesterday_kg,
        "lag_2": recent,
        "lag_7": same_dow,
        "lag_14": same_dow,
        "roll_mean_7": recent,
        "roll_std_7": 0.12 * recent,
        "roll_mean_28": recent,
        "ewm_7": 0.3 * payload.yesterday_kg + 0.7 * recent,
        "same_weekday_mean_4": same_dow,
        "lag_1_pct_capacity": payload.yesterday_kg / payload.capacity_kg,
    }
    pred = float(_predict(pd.DataFrame([row]))[0])
    return {
        "predicted_waste_kg": round(pred, 2),
        "predicted_fill_pct_of_capacity": round(100 * pred / payload.capacity_kg, 1),
        "model_name": bundle["model_name"],
        "inputs_used": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in row.items()},
    }


# --- Small cache so the dashboard, forecasts and route planner share one run.
_cache: dict = {}
_CACHE_SIZE = 16
_data_version = 0


def invalidate_cache() -> None:
    """Call after new readings arrive or the model is reloaded."""
    global _data_version
    _data_version += 1
    _cache.clear()


def cached_forecast(db: Session, as_of: date | None = None) -> dict:
    key = (_data_version, load_model()["trained_at"], as_of)
    if key not in _cache:
        if len(_cache) >= _CACHE_SIZE:
            _cache.pop(next(iter(_cache)))
        _cache[key] = forecast_next_day(db, as_of)
    return _cache[key]
