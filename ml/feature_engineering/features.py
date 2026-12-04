"""Feature engineering shared by training and the live prediction API.

The model predicts the kilograms of waste a bin will receive on a given day,
using only information available the evening before: the bin's recent history
(lags, rolling statistics), the calendar, the weather forecast and static bin
and zone attributes. The same `add_features` function is used for training and
for inference, so the two can never drift apart.
"""
from __future__ import annotations

from datetime import date as Date

import numpy as np
import pandas as pd

from ml.datasets.generate_data import FESTIVAL_SEASON, PUBLIC_HOLIDAYS

TARGET = "waste_kg"

CATEGORICAL_FEATURES = ["zone_type", "waste_type"]

NUMERIC_FEATURES = [
    "capacity_kg",
    "population_density",
    "day_of_week",
    "is_weekend",
    "month",
    "doy_sin",
    "doy_cos",
    "is_holiday",
    "is_festival_season",
    "local_event",
    "temperature_c",
    "rainfall_mm",
    "lag_1",
    "lag_2",
    "lag_7",
    "lag_14",
    "roll_mean_7",
    "roll_std_7",
    "roll_mean_28",
    "ewm_7",
    "same_weekday_mean_4",
    "lag_1_pct_capacity",
]

FEATURE_COLUMNS = CATEGORICAL_FEATURES + NUMERIC_FEATURES

# Days of history needed to compute every feature for one new day.
HISTORY_DAYS = 35

# Furthest day ahead the direct models forecast (lag_7 must stay known).
MAX_HORIZON = 7

_HOLIDAYS = set(pd.to_datetime(PUBLIC_HOLIDAYS).date)
_FESTIVAL = (pd.Timestamp(FESTIVAL_SEASON[0]).date(), pd.Timestamp(FESTIVAL_SEASON[1]).date())


def calendar_flags(day: Date) -> dict:
    """Known calendar context for any date (used for future days)."""
    return {
        "is_holiday": day in _HOLIDAYS,
        "is_festival_season": _FESTIVAL[0] <= day <= _FESTIVAL[1],
    }


def add_features(df: pd.DataFrame, horizon: int = 1) -> pd.DataFrame:
    """Add model features to a frame of daily readings for one or many bins.

    `horizon` is how many days ahead the row's target lies from the last known
    day. With horizon h, every history feature only uses waste up to h days
    before the row, so one model per horizon can forecast directly (no feeding
    predictions back in). `lag_1` always means "the most recent known day".

    Required columns: bin_id, date, waste_kg, zone_type, waste_type,
    capacity_kg, population_density, is_holiday, is_festival_season,
    local_event, temperature_c, rainfall_mm.
    Rows whose waste_kg is NaN (future days) get features but no target.
    """
    if not 1 <= horizon <= MAX_HORIZON:
        raise ValueError(f"horizon must be 1..{MAX_HORIZON}")
    h = horizon
    out = df.sort_values(["bin_id", "date"]).copy()
    out["date"] = pd.to_datetime(out["date"])
    d = out["date"]

    out["day_of_week"] = d.dt.dayofweek
    out["is_weekend"] = (out["day_of_week"] >= 5).astype(int)
    out["month"] = d.dt.month
    doy = d.dt.dayofyear
    out["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    out["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)
    for col in ("is_holiday", "is_festival_season", "local_event"):
        out[col] = out[col].fillna(False).astype(int)

    g = out.groupby("bin_id")["waste_kg"]
    known = g.shift(h)  # most recent day whose waste is known
    out["lag_1"] = known
    out["lag_2"] = g.shift(h + 1)
    out["lag_7"] = g.shift(7)
    out["lag_14"] = g.shift(14)

    kg = known.groupby(out["bin_id"])
    out["roll_mean_7"] = kg.transform(lambda s: s.rolling(7, min_periods=3).mean())
    out["roll_std_7"] = kg.transform(lambda s: s.rolling(7, min_periods=3).std())
    out["roll_mean_28"] = kg.transform(lambda s: s.rolling(28, min_periods=7).mean())
    out["ewm_7"] = kg.transform(lambda s: s.ewm(span=7, adjust=False).mean())
    same_dow = [g.shift(k) for k in (7, 14, 21, 28)]
    out["same_weekday_mean_4"] = pd.concat(same_dow, axis=1).mean(axis=1)
    out["lag_1_pct_capacity"] = out["lag_1"] / out["capacity_kg"]
    return out


def training_frame(df: pd.DataFrame, horizon: int = 1) -> pd.DataFrame:
    """Features for model training: drops warm-up rows lacking history."""
    feats = add_features(df, horizon=horizon)
    needed = ["lag_14", "roll_mean_28", "same_weekday_mean_4", TARGET]
    return feats.dropna(subset=needed).reset_index(drop=True)
