"""Load the trained models and turn bin history into forecasts."""
from __future__ import annotations

import json
import threading
from datetime import date, timedelta

import logging

import joblib
import numpy as np
import pandas as pd
import sklearn
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Reading, Zone
from app.services.bin_service import COMPLETE_DAY_SHARE, bins_frame, fill_status, latest_date, readings_frame
from app.services.weather_service import weather_for
from ml.config import EVALUATION_PATH, METRICS_PATH, MODEL_PATH
from ml.evaluation.evaluate import regression_metrics
from ml.evaluation.risk import interval, overflow_probability, widen
from ml.feature_engineering.features import (
    FEATURE_COLUMNS,
    HISTORY_DAYS,
    MAX_HORIZON,
    add_features,
    calendar_flags,
)

log = logging.getLogger("wastewise.model")
_lock = threading.Lock()
_bundle: dict | None = None
_bundle_mtime: float | None = None


class ModelNotTrained(RuntimeError):
    pass


def load_model(force: bool = False) -> dict:
    """Load the model bundle; reloads automatically when the file changes on disk."""
    global _bundle, _bundle_mtime
    with _lock:
        if not MODEL_PATH.exists():
            raise ModelNotTrained("No trained model found. Run `python -m ml.training.train` from the project root.")
        mtime = MODEL_PATH.stat().st_mtime
        if _bundle is None or force or mtime != _bundle_mtime:
            bundle = joblib.load(MODEL_PATH)
            if bundle.get("format") != 2:
                raise ModelNotTrained("The saved model is from an older version. Retrain with `python -m ml.training.train`.")
            trained_with = bundle.get("sklearn_version")
            if trained_with and trained_with != sklearn.__version__:
                log.warning(
                    "Model was trained with scikit-learn %s but %s is installed; predictions may be wrong. "
                    "Install scikit-learn==%s or retrain.", trained_with, sklearn.__version__, trained_with,
                )
            _bundle, _bundle_mtime = bundle, mtime
            _cache.clear()
    return _bundle


def model_metrics() -> dict:
    if not METRICS_PATH.exists():
        raise ModelNotTrained("Model metrics not found; train the model first.")
    return json.loads(METRICS_PATH.read_text())


def evaluation_report() -> dict:
    if not EVALUATION_PATH.exists():
        raise ModelNotTrained("Evaluation report not found; train the model first.")
    return json.loads(EVALUATION_PATH.read_text())


# ---------------------------------------------------------------- history prep
ATTRS = ["bin_id", "zone_id", "zone_type", "waste_type", "capacity_kg", "population_density"]


def complete_history(hist: pd.DataFrame, attrs: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    """One row per bin per day from start to end.

    Sensors miss days (or a bin reports a day ahead of the rest). Lags only line
    up if every bin has a continuous calendar, so gaps are filled: waste by
    interpolation within the bin, fill level carried forward, weather from the
    other bins that day.
    """
    days = pd.date_range(start, end, freq="D")
    grid = pd.MultiIndex.from_product([attrs["bin_id"], days], names=["bin_id", "date"]).to_frame(index=False)
    h = hist[(hist["date"] >= pd.Timestamp(start)) & (hist["date"] <= pd.Timestamp(end))]
    out = grid.merge(h.drop(columns=[c for c in ATTRS if c != "bin_id"], errors="ignore"), on=["bin_id", "date"], how="left")
    out = out.merge(attrs[ATTRS], on="bin_id", how="left")
    out["imputed"] = out["waste_kg"].isna()
    out = out.sort_values(["bin_id", "date"])
    out["waste_kg"] = out.groupby("bin_id")["waste_kg"].transform(
        lambda s: s.interpolate(limit_direction="both").fillna(s.median())
    )
    out["fill_level_pct"] = out.groupby("bin_id")["fill_level_pct"].transform(lambda s: s.ffill().bfill()).fillna(0.0)
    city = h.groupby("date")[["temperature_c", "rainfall_mm"]].mean()
    for col in ("temperature_c", "rainfall_mm"):
        out[col] = out[col].fillna(out["date"].map(city[col])).ffill().bfill()
    for col in ("collected", "overflow", "local_event", "sensor_fault"):
        out[col] = out[col].fillna(False).astype(bool)
    flags = {d: calendar_flags(d.date()) for d in days}
    out["is_holiday"] = out["date"].map(lambda d: flags[d]["is_holiday"])
    out["is_festival_season"] = out["date"].map(lambda d: flags[d]["is_festival_season"])
    return out.reset_index(drop=True)


def _history(db: Session, as_of: date | None, bin_id: str | None = None):
    as_of = as_of or latest_date(db)
    bins = bins_frame(db)
    if bin_id:
        bins = bins[bins["bin_id"] == bin_id]
    raw = readings_frame(db, days=HISTORY_DAYS, bin_id=bin_id, end=as_of)
    if raw.empty:
        raise ValueError("No readings in the database.")
    start = as_of - timedelta(days=HISTORY_DAYS - 1)
    return as_of, bins, complete_history(raw, bins, start, as_of)


def _future_rows(attrs: pd.DataFrame, days: list[date], weather: dict[date, dict]) -> pd.DataFrame:
    frames = []
    for d in days:
        rows = attrs[ATTRS].copy()
        flags = calendar_flags(d)
        rows["date"] = pd.Timestamp(d)
        rows["waste_kg"] = np.nan
        rows["is_holiday"] = flags["is_holiday"]
        rows["is_festival_season"] = flags["is_festival_season"]
        rows["local_event"] = False
        rows["temperature_c"] = weather[d]["temperature_c"]
        rows["rainfall_mm"] = weather[d]["rainfall_mm"]
        frames.append(rows)
    return pd.concat(frames, ignore_index=True)


def _observed(db: Session, days: list[date], bin_id: str | None = None) -> pd.DataFrame:
    table = Reading.__table__
    stmt = select(*table.columns).where(table.c.date.in_(days))
    if bin_id:
        stmt = stmt.where(table.c.bin_id == bin_id)
    df = pd.DataFrame(db.execute(stmt).all(), columns=[c.name for c in table.columns])
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
    return df


def _city_observed(db: Session, days: list[date]) -> pd.DataFrame:
    """Readings for days that are complete city-wide (safe to use as observed weather)."""
    obs = _observed(db, days)
    if obs.empty:
        return obs
    n_bins = len(bins_frame(db))
    counts = obs.groupby("date")["bin_id"].nunique()
    complete = counts[counts >= max(1, int(n_bins * COMPLETE_DAY_SHARE))].index
    return obs[obs["date"].isin(complete)]


def _quantiles(bundle: dict, h: int, frame: pd.DataFrame):
    models = bundle["horizons"][h]
    X = frame[FEATURE_COLUMNS]
    p50 = np.clip(models["median"].predict(X), 0, None)
    p10, p90 = widen(
        np.clip(models["q10"].predict(X), 0, None), np.clip(models["q90"].predict(X), 0, None), models.get("offset", 0.0)
    )
    lo, hi = interval(p10, p50, p90)
    return p10, p50, p90, lo, hi


def _action(fill_pct: float, risk: float) -> str:
    if fill_pct >= 90 or risk >= 0.5:
        return "Collect today"
    if fill_pct >= 75 or risk >= 0.2:
        return "Collect within 24h"
    if fill_pct >= 50:
        return "Monitor"
    return "No action"


# ---------------------------------------------------------------- next day, all bins
def forecast_next_day(db: Session, as_of: date | None = None) -> dict:
    """Forecast the day after `as_of` for every bin, with the actual outcome when it is known."""
    bundle = load_model()
    as_of, bins, hist = _history(db, as_of)
    target = as_of + timedelta(days=1)
    observed = _observed(db, [target])
    complete = _city_observed(db, [target])
    weather = weather_for([target], hist, complete)

    future = _future_rows(bins, [target], weather)
    feats = add_features(pd.concat([hist, future], ignore_index=True), horizon=1)
    feats = feats[feats["date"] == pd.Timestamp(target)].reset_index(drop=True)
    p10, p50, p90, lo, hi = _quantiles(bundle, 1, feats)

    last = hist[hist["date"] == pd.Timestamp(as_of)].set_index("bin_id")
    feats = feats.merge(bins[["bin_id", "zone_name", "lat", "lon"]], on="bin_id")
    cap = feats["capacity_kg"].to_numpy()
    current_pct = feats["bin_id"].map(last["fill_level_pct"]).fillna(0.0).to_numpy()
    current_kg = current_pct / 100 * cap
    free = np.clip(cap - current_kg, 0, None)
    raw_risk = overflow_probability(free, p10, p50, p90)
    risk = bundle["calibrator"].predict(raw_risk)
    pred_fill = np.minimum(100.0, 100 * (current_kg + p50) / cap)

    obs = observed.set_index("bin_id") if not observed.empty else None
    records = []
    for i, r in feats.iterrows():
        rec = {
            "bin_id": r.bin_id, "zone_id": r.zone_id, "zone_name": r.zone_name, "zone_type": r.zone_type,
            "waste_type": r.waste_type, "capacity_kg": float(r.capacity_kg), "lat": r.lat, "lon": r.lon,
            "forecast_date": target,
            "current_fill_pct": round(float(current_pct[i]), 1),
            "predicted_waste_kg": round(float(p50[i]), 2),
            "lower_kg": round(float(lo[i]), 2),
            "upper_kg": round(float(hi[i]), 2),
            "predicted_fill_pct": round(float(pred_fill[i]), 1),
            "overflow_risk": round(float(risk[i]), 3),
            "days_to_full": round(float(free[i] / p50[i]), 1) if p50[i] > 0 else None,
            "status": fill_status(pred_fill[i] / 100),
            "action": _action(pred_fill[i], risk[i]),
            "actual": None,
        }
        if obs is not None and r.bin_id in obs.index:
            o = obs.loc[r.bin_id]
            rec["actual"] = {
                "waste_kg": round(float(o.waste_kg), 2),
                "fill_level_pct": round(float(o.fill_level_pct), 1),
                "overflow": bool(o.overflow),
                "collected": bool(o.collected),
                "within_range": bool(lo[i] <= o.waste_kg <= hi[i]),
            }
        records.append(rec)
    records.sort(key=lambda x: (x["overflow_risk"], x["predicted_fill_pct"]), reverse=True)
    return {
        "as_of": as_of,
        "forecast_date": target,
        "model_name": bundle["model_name"],
        "weather": weather[target],
        "total_predicted_kg": round(float(p50.sum()), 1),
        "bins_to_collect": sum(r["action"] in ("Collect today", "Collect within 24h") for r in records),
        "high_risk_bins": sum(r["overflow_risk"] >= 0.5 for r in records),
        # Day-level accuracy only once (nearly) every bin has reported for the day.
        "accuracy": _accuracy(records) if not complete.empty else None,
        "forecasts": records,
    }


def _accuracy(records: list[dict]) -> dict | None:
    """How the forecast did, when the forecast day has already happened."""
    done = [r for r in records if r["actual"]]
    if not done:
        return None
    y = np.array([r["actual"]["waste_kg"] for r in done])
    p = np.array([r["predicted_waste_kg"] for r in done])
    # Overflow alerts only matter for bins that were not emptied that morning.
    alerts = [(r["overflow_risk"] >= 0.5, r["actual"]["overflow"]) for r in done if not r["actual"]["collected"]]
    tp = sum(a and o for a, o in alerts)
    fp = sum(a and not o for a, o in alerts)
    fn = sum((not a) and o for a, o in alerts)
    m = regression_metrics(y, p)
    return {
        "bins_compared": len(done),
        "mae_kg": m["mae"],
        "wmape": m["wmape"],
        "within_range_pct": round(100 * float(np.mean([r["actual"]["within_range"] for r in done])), 1),
        "predicted_total_kg": round(float(p.sum()), 1),
        "actual_total_kg": round(float(y.sum()), 1),
        "overflows": {
            "actual": tp + fn, "alerted": tp + fp, "caught": tp, "false_alarms": fp, "missed": fn,
        },
    }


# ---------------------------------------------------------------- multi-day, one bin
def _pickup_schedule(history: pd.DataFrame, interval_days: int, as_of: date, days: int) -> set[date]:
    """Estimate the bin's scheduled pickup days from the last 4 weeks of collections."""
    collected = [d.date() for d in history.loc[history["collected"], "date"]]
    if interval_days <= 1:
        return {as_of + timedelta(days=i) for i in range(1, days + 1)}
    if not collected:
        return set()
    best = max(range(interval_days), key=lambda o: sum((d.toordinal() - o) % interval_days == 0 for d in collected))
    return {
        as_of + timedelta(days=i)
        for i in range(1, days + 1)
        if ((as_of + timedelta(days=i)).toordinal() - best) % interval_days == 0
    }


def forecast_bin(db: Session, bin_id: str, days: int = 7, as_of: date | None = None) -> dict:
    """Direct forecasts 1..days ahead for one bin, with fill projections with and without scheduled pickups."""
    bundle = load_model()
    days = min(days, MAX_HORIZON)
    as_of, bins, hist = _history(db, as_of, bin_id=bin_id)
    attrs = bins.iloc[0]
    capacity = float(attrs.capacity_kg)
    future_days = [as_of + timedelta(days=i) for i in range(1, days + 1)]
    observed = _observed(db, future_days, bin_id=bin_id)
    weather = weather_for(future_days, hist, _city_observed(db, future_days))
    work = pd.concat([hist, _future_rows(bins, future_days, weather)], ignore_index=True)

    interval_days = db.scalar(select(Zone.collection_interval_days).where(Zone.zone_id == attrs.zone_id)) or 1
    schedule = _pickup_schedule(hist[hist["date"] > pd.Timestamp(as_of - timedelta(days=28))], interval_days, as_of, days)

    current_pct = float(hist.loc[hist["date"] == pd.Timestamp(as_of), "fill_level_pct"].iloc[0])
    obs = observed.set_index("date") if not observed.empty else None
    fill_none = fill_sched = current_pct / 100 * capacity
    full_none = full_sched = None
    points = []
    for h, d in enumerate(future_days, start=1):
        feats = add_features(work, horizon=h)
        row = feats[feats["date"] == pd.Timestamp(d)]
        p10, p50, p90, lo, hi = (float(v[0]) for v in _quantiles(bundle, h, row))
        pickup = d in schedule
        fill_none += p50
        fill_sched = (0.0 if pickup else fill_sched) + p50
        if full_none is None and fill_none >= capacity:
            full_none = h
        if full_sched is None and fill_sched >= capacity:
            full_sched = h
        point = {
            "date": d,
            "predicted_waste_kg": round(p50, 2),
            "lower_kg": round(lo, 2),
            "upper_kg": round(hi, 2),
            "cumulative_fill_pct": round(min(100 * fill_none / capacity, 999.0), 1),
            "scheduled_fill_pct": round(min(100 * fill_sched / capacity, 999.0), 1),
            "scheduled_pickup": pickup,
            "weather_source": weather[d]["source"],
            "actual_waste_kg": None,
        }
        if obs is not None and pd.Timestamp(d) in obs.index:
            point["actual_waste_kg"] = round(float(obs.loc[pd.Timestamp(d), "waste_kg"]), 2)
        points.append(point)

    recent = hist[~hist["imputed"]].tail(30)
    return {
        "bin_id": bin_id,
        "as_of": as_of,
        "capacity_kg": capacity,
        "current_fill_pct": current_pct,
        "collection_interval_days": int(interval_days),
        "history": [
            {
                "date": r.date.date(), "waste_kg": float(r.waste_kg), "fill_level_pct": float(r.fill_level_pct),
                "collected": bool(r.collected), "overflow": bool(r.overflow),
                "temperature_c": float(r.temperature_c), "rainfall_mm": float(r.rainfall_mm),
                "sensor_fault": bool(r.sensor_fault),
            }
            for r in recent.itertuples()
        ],
        "forecast": points,
        "days_until_full": full_none,
        "days_until_full_with_schedule": full_sched,
    }


# ---------------------------------------------------------------- what-if
def what_if(payload) -> dict:
    """Score a hand-built scenario with the next-day models."""
    import math

    bundle = load_model()
    d = pd.Timestamp(payload.date)
    doy = d.dayofyear
    recent = payload.recent_avg_kg
    same_dow = payload.same_weekday_avg_kg if payload.same_weekday_avg_kg is not None else recent
    flags = calendar_flags(d.date())
    row = {
        "zone_type": payload.zone_type, "waste_type": payload.waste_type,
        "capacity_kg": payload.capacity_kg, "population_density": payload.population_density,
        "day_of_week": d.dayofweek, "is_weekend": int(d.dayofweek >= 5), "month": d.month,
        "doy_sin": math.sin(2 * math.pi * doy / 365.25), "doy_cos": math.cos(2 * math.pi * doy / 365.25),
        "is_holiday": int(payload.is_holiday), "is_festival_season": int(flags["is_festival_season"]),
        "local_event": int(payload.local_event), "temperature_c": payload.temperature_c,
        "rainfall_mm": payload.rainfall_mm, "lag_1": payload.yesterday_kg, "lag_2": recent,
        "lag_7": same_dow, "lag_14": same_dow, "roll_mean_7": recent, "roll_std_7": 0.12 * recent,
        "roll_mean_28": recent, "ewm_7": 0.3 * payload.yesterday_kg + 0.7 * recent,
        "same_weekday_mean_4": same_dow, "lag_1_pct_capacity": payload.yesterday_kg / payload.capacity_kg,
    }
    _, p50, _, lo, hi = _quantiles(bundle, 1, pd.DataFrame([row]))
    pred = float(p50[0])
    return {
        "predicted_waste_kg": round(pred, 2),
        "lower_kg": round(float(lo[0]), 2),
        "upper_kg": round(float(hi[0]), 2),
        "predicted_fill_pct_of_capacity": round(100 * pred / payload.capacity_kg, 1),
        "model_name": bundle["model_name"],
        "inputs_used": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in row.items()},
    }


# ---------------------------------------------------------------- drift monitoring
def recent_performance(db: Session, window_days: int = 28) -> dict:
    """Next-day error on data the model has never seen (days after its training data).

    Compared with the test-period error: if recent error is 25% higher, the
    model is flagged as drifting and should be retrained.
    """
    bundle = load_model()
    trained_until = date.fromisoformat(bundle["data_end_date"])
    end = latest_date(db)
    baseline = bundle["test_mae_h1"]
    base = {"trained_until": trained_until, "latest_data": end, "baseline_mae_kg": baseline}
    if end is None or end <= trained_until:
        return {**base, "status": "no_new_data", "days_evaluated": 0, "recent_mae_kg": None, "daily": [],
                "message": f"No readings after {trained_until} yet; the model has seen all available data."}

    start = max(trained_until + timedelta(days=1), end - timedelta(days=window_days - 1))
    bins = bins_frame(db)
    raw = readings_frame(db, days=(end - start).days + HISTORY_DAYS, end=end)
    hist = complete_history(raw, bins, start - timedelta(days=HISTORY_DAYS - 1), end)
    feats = add_features(hist, horizon=1)
    feats = feats[(feats["date"] >= pd.Timestamp(start)) & (~feats["imputed"])]
    _, p50, _, _, _ = _quantiles(bundle, 1, feats)
    feats = feats.assign(prediction=p50, abs_err=np.abs(feats["waste_kg"] - p50))
    daily = feats.groupby("date")["abs_err"].mean().round(2)
    recent = round(float(feats["abs_err"].mean()), 3)
    ratio = recent / baseline if baseline else 1.0
    status = "drifting" if ratio > 1.25 else "watch" if ratio > 1.1 else "healthy"
    return {
        **base, "status": status, "days_evaluated": int(daily.size), "recent_mae_kg": recent,
        "error_ratio": round(ratio, 3),
        "daily": [{"date": d.date(), "mae_kg": float(v)} for d, v in daily.items()],
        "message": {
            "healthy": "Recent error is in line with the test period.",
            "watch": "Recent error is slightly above the test period. Keep an eye on it.",
            "drifting": "Recent error is well above the test period. Retrain the model.",
        }[status],
    }


# ---------------------------------------------------------------- cache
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
